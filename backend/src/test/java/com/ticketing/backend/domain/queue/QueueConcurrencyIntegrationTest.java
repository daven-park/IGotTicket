package com.ticketing.backend.domain.queue;

import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.entity.ConcertStatus;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.queue.config.QueueProperties;
import com.ticketing.backend.domain.queue.dto.QueueEnterRequest;
import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.queue.model.QueueAdmission;
import com.ticketing.backend.domain.queue.scheduler.QueueAdmissionScheduler;
import com.ticketing.backend.domain.queue.service.QueueAdmissionService;
import com.ticketing.backend.domain.queue.service.QueueService;
import com.ticketing.backend.domain.user.entity.UserRole;
import com.ticketing.backend.global.exception.QueueAdmissionDeniedException;
import com.ticketing.backend.global.security.AuthenticatedUser;
import com.ticketing.backend.support.IntegrationTestSupport;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;

import java.time.Duration;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import static org.assertj.core.api.Assertions.assertThat;

class QueueConcurrencyIntegrationTest extends IntegrationTestSupport {
    @Autowired QueueService queues;
    @Autowired QueueAdmissionService admissions;
    @Autowired QueueAdmissionScheduler scheduler;
    @Autowired QueueProperties properties;
    @Autowired ConcertRepository concerts;
    @Autowired StringRedisTemplate redis;

    @Test
    void simultaneousEntriesForOneUserCreateExactlyOneSessionAndOneOwner() throws Exception {
        Concert concert = concert();
        List<Callable<com.ticketing.backend.domain.queue.dto.QueueEnterResponse>> tasks = new ArrayList<>();
        for (int i = 0; i < 8; i++) {
            String client = "tab-" + i;
            tasks.add(() -> queues.enter(auth(1L), new QueueEnterRequest(concert.getId(), client)));
        }
        var entries = concurrent(tasks);
        assertThat(entries.stream().map(entry -> entry.uuid()).distinct().count()).isEqualTo(1L);
        assertThat(entries.stream().filter(entry -> !entry.reused()).count()).isEqualTo(1L);
        assertThat(entries.stream().filter(entry -> entry.owner()).count()).isEqualTo(1L);
        UUID uuid = entries.getFirst().uuid();
        assertThat(redis.opsForZSet().zCard(QueueRedisKeys.waiting(concert.getId()))).isEqualTo(1L);
        assertThat(redis.opsForValue().get(QueueRedisKeys.userConcertSession(1L, concert.getId()))).isEqualTo(uuid.toString());
        assertThat(redis.keys("queue:session:*")).containsExactly(QueueRedisKeys.session(uuid));
    }

    @Test
    void simultaneousClaimsAllowExactlyOneWinnerAndReleaseAllowsRetry() throws Exception {
        Concert concert = concert();
        var entry = queues.enter(auth(1L), new QueueEnterRequest(concert.getId(), "owner"));
        scheduler.processQueues();
        var token = queues.issueToken(auth(1L), entry.uuid(), "owner");
        List<Callable<QueueAdmission>> tasks = new ArrayList<>();
        for (int i = 0; i < 8; i++) {
            tasks.add(() -> {
                try {
                    return admissions.validate(token.token(), 1L);
                } catch (QueueAdmissionDeniedException expected) {
                    return null;
                }
            });
        }
        var results = concurrent(tasks);
        var winners = results.stream().filter(java.util.Objects::nonNull).toList();
        assertThat(winners).hasSize(1);
        assertThat(redis.opsForValue().get(QueueRedisKeys.admissionClaim(token.token())))
                .isEqualTo(entry.uuid().toString());
        admissions.releaseAdmissionClaim(winners.getFirst());
        QueueAdmission retry = admissions.validate(token.token(), 1L);
        assertThat(retry.sessionUuid()).isEqualTo(entry.uuid());
        admissions.completeAdmission(retry);
        assertThat(redis.hasKey(QueueRedisKeys.token(token.token()))).isFalse();
        assertThat(redis.hasKey(QueueRedisKeys.admissionClaim(token.token()))).isFalse();
        assertThat(redis.opsForSet().size(QueueRedisKeys.active(concert.getId()))).isZero();
    }

    @Test
    void repeatedSchedulerRunsRespectExistingRateWindowThenResumeAfterExpiry() {
        Concert concert = concert();
        int rate = properties.admitRatePerSecond();
        assertThat(properties.maxConcurrent()).isGreaterThan(rate);
        for (long id = 1; id <= rate + 1L; id++) {
            queues.enter(auth(id), new QueueEnterRequest(concert.getId(), "owner"));
        }
        // Seed an already exhausted window with a long TTL so this test never races the real 1s clock.
        String window = QueueRedisKeys.admissionRateWindow(concert.getId());
        redis.opsForValue().set(window, Integer.toString(rate), Duration.ofSeconds(30));
        scheduler.processQueues();
        scheduler.processQueues();
        assertThat(redis.opsForSet().size(QueueRedisKeys.active(concert.getId()))).isZero();
        assertThat(redis.opsForZSet().zCard(QueueRedisKeys.waiting(concert.getId()))).isEqualTo(rate + 1L);
        // Deletion deterministically represents Redis having expired the window, without a timing sleep.
        redis.delete(window);
        scheduler.processQueues();
        assertThat(redis.opsForSet().size(QueueRedisKeys.active(concert.getId()))).isEqualTo((long) rate);
        assertThat(redis.opsForZSet().zCard(QueueRedisKeys.waiting(concert.getId()))).isEqualTo(1L);
        assertThat(redis.opsForValue().get(window)).isEqualTo(Integer.toString(rate));
    }

    @Test
    void parallelSchedulerRunsShareTheRemainingRateBudget() throws Exception {
        Concert concert = concert();
        int rate = properties.admitRatePerSecond();
        assertThat(rate).isGreaterThan(1);
        assertThat(properties.maxConcurrent()).isGreaterThanOrEqualTo(rate);
        for (long id = 1; id <= rate + 1L; id++) {
            queues.enter(auth(id), new QueueEnterRequest(concert.getId(), "owner"));
        }
        String window = QueueRedisKeys.admissionRateWindow(concert.getId());
        redis.opsForValue().set(window, "1", Duration.ofSeconds(30));
        concurrent(List.of(() -> { scheduler.processQueues(); return true; },
                () -> { scheduler.processQueues(); return true; }));
        assertThat(redis.opsForValue().get(window)).isEqualTo(Integer.toString(rate));
        assertThat(redis.opsForSet().size(QueueRedisKeys.active(concert.getId()))).isEqualTo(rate - 1L);
        assertThat(redis.opsForZSet().zCard(QueueRedisKeys.waiting(concert.getId()))).isEqualTo(2L);
    }

    private <T> List<T> concurrent(List<Callable<T>> tasks) throws Exception {
        var pool = Executors.newFixedThreadPool(tasks.size());
        CountDownLatch ready = new CountDownLatch(tasks.size());
        CountDownLatch start = new CountDownLatch(1);
        List<Future<T>> futures = new ArrayList<>();
        try {
            for (Callable<T> task : tasks) {
                futures.add(pool.submit(() -> {
                    ready.countDown();
                    if (!start.await(10, TimeUnit.SECONDS)) throw new IllegalStateException("start barrier timed out");
                    return task.call();
                }));
            }
            assertThat(ready.await(10, TimeUnit.SECONDS)).isTrue();
            start.countDown();
            List<T> results = new ArrayList<>();
            for (Future<T> future : futures) results.add(future.get(20, TimeUnit.SECONDS));
            return results;
        } finally {
            start.countDown();
            futures.forEach(future -> future.cancel(true));
            pool.shutdownNow();
            assertThat(pool.awaitTermination(10, TimeUnit.SECONDS)).isTrue();
        }
    }

    private Authentication auth(Long id) {
        AuthenticatedUser user = AuthenticatedUser.fromClaims(id, "queue-race@example.test", UserRole.USER.name());
        return new UsernamePasswordAuthenticationToken(user, null, user.getAuthorities());
    }

    private Concert concert() {
        return concerts.save(Concert.builder().title("Queue race").artist("Artist").venue("Venue")
                .concertDate(LocalDateTime.now().plusDays(1)).totalSeats(10).availableSeats(10)
                .price(10000).status(ConcertStatus.AVAILABLE).build());
    }
}
