package com.ticketing.backend.domain.queue;


import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.entity.ConcertStatus;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.queue.config.QueueProperties;
import com.ticketing.backend.domain.queue.dto.*;
import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.queue.model.QueueAdmission;
import com.ticketing.backend.domain.queue.model.QueueSessionStatus;
import com.ticketing.backend.domain.queue.scheduler.QueueAdmissionScheduler;
import com.ticketing.backend.domain.queue.service.QueueAdmissionService;
import com.ticketing.backend.domain.queue.service.QueueService;
import com.ticketing.backend.domain.user.entity.User;
import com.ticketing.backend.domain.user.entity.UserRole;
import com.ticketing.backend.global.exception.ForbiddenException;
import com.ticketing.backend.global.exception.QueueAdmissionDeniedException;
import com.ticketing.backend.global.exception.QueueAdmissionNotReadyException;
import com.ticketing.backend.global.exception.QueueSessionExpiredException;
import com.ticketing.backend.global.security.AuthenticatedUser;
import com.ticketing.backend.support.IntegrationTestSupport;
import io.micrometer.core.instrument.MeterRegistry;
import jakarta.persistence.EntityNotFoundException;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.RedisScript;
import com.ticketing.backend.global.observability.TicketingMetrics;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import com.ticketing.backend.global.exception.QueueEntryContendedException;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.mock;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.test.util.ReflectionTestUtils;

import java.time.Instant;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.stream.IntStream;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

public class QueueLifecycleIntegrationTest extends IntegrationTestSupport {

    @Autowired
    private StringRedisTemplate redisTemplate;
    @Autowired
    private QueueService queueService;
    @Autowired
    private ConcertRepository concertRepository;
    @Autowired
    private QueueAdmissionScheduler queueAdmissionScheduler;
    @Autowired
    private QueueAdmissionService queueAdmissionService;
    @Autowired
    private QueueProperties queueProperties;
    @Autowired
    private MeterRegistry meterRegistry;

    @Test
    void redisContainerIsConnected(){
        redisTemplate.opsForValue().set("test:connection", "ok");

        assertThat(redisTemplate.opsForValue().get("test:connection"))
                .isEqualTo("ok");
    }

    @Test
    void obs21RecordsWaitOnlyWhenRedisAdmitsARealSession() {
        Concert concert = createConcert();
        Authentication owner = authentication(1L);
        QueueEnterResponse entered = queueService.enter(owner, new QueueEnterRequest(concert.getId()));
        redisTemplate.opsForHash().put(QueueRedisKeys.session(entered.uuid()), "createdAt",
                Instant.now().minusSeconds(10).toString());
        var timer = meterRegistry.get("queue.admission.wait").timer();
        long baseline = timer.count();
        queueAdmissionScheduler.processQueues();
        assertThat(queueService.getStatus(owner, entered.uuid()).status()).isEqualTo(QueueSessionStatus.READY);
        assertThat(timer.count()).isEqualTo(baseline + 1);
        queueAdmissionScheduler.processQueues();
        assertThat(timer.count()).isEqualTo(baseline + 1);
    }

    @Test
    void otherUserCannotAccessQueueSession() {
        Concert concert = createConcert();

        Authentication owner = authentication(1L);
        Authentication otherUser = authentication(2L);

        QueueEnterResponse entered = queueService.enter(
                owner,
                new QueueEnterRequest(concert.getId())
        );

        assertThatThrownBy(() ->
                queueService.getStatus(otherUser, entered.uuid())
        ).isInstanceOf(ForbiddenException.class);

        assertThatThrownBy(() ->
                queueService.exit(otherUser, new QueueExitRequest(entered.uuid()))
        ).isInstanceOf(ForbiddenException.class);

        assertThatThrownBy(() ->
                queueService.issueToken(otherUser, entered.uuid())
        ).isInstanceOf(ForbiddenException.class);

        QueueStatusResponse ownerStatus = queueService.getStatus(owner, entered.uuid());

        assertThat(ownerStatus.status()).isEqualTo(QueueSessionStatus.WAITING);
    }

    @Test
    void exitRemovesReadySessionAndAdmissionToken(){
        Long userId = 1L;
        Concert concert = createConcert();
        Authentication authentication = authentication(userId);

        QueueEnterResponse entered = queueService.enter(
                authentication,
                new QueueEnterRequest(concert.getId())
        );

        queueAdmissionScheduler.processQueues();

        QueueTokenResponse issuedToken = queueService.issueToken(
                authentication,
                entered.uuid()
        );

        assertThat(redisTemplate.hasKey(
                QueueRedisKeys.token(issuedToken.token())
        )).isTrue();

        queueService.exit(
                authentication,
                new QueueExitRequest(entered.uuid())
        );

        assertThat(redisTemplate.opsForSet().isMember(
                QueueRedisKeys.active(concert.getId()),
                entered.uuid().toString()
        )).isFalse();

        assertThat(redisTemplate.hasKey(
                QueueRedisKeys.token(issuedToken.token())
        )).isFalse();

        assertThat(redisTemplate.hasKey(
                QueueRedisKeys.session(entered.uuid())
        )).isFalse();

        assertThat(redisTemplate.hasKey(
                QueueRedisKeys.userConcertSession(userId, concert.getId())
        )).isFalse();

        assertThatThrownBy(() ->
                queueService.getStatus(authentication, entered.uuid())
        ).isInstanceOf(EntityNotFoundException.class);

    }

    @Test
    void expiredReadySessionRevokesAdmissionTokenAndReleasesActiveSlot(){
        Long userId = 1L;
        Concert concert = createConcert();
        Authentication authentication = authentication(userId);

        QueueEnterResponse entered = queueService.enter(
                authentication,
                new QueueEnterRequest(concert.getId())
        );

        queueAdmissionScheduler.processQueues();

        QueueTokenResponse issuedToken = queueService.issueToken(
                authentication,
                entered.uuid()
        );

        assertThat(redisTemplate.hasKey(
                QueueRedisKeys.token(issuedToken.token())
        )).isTrue();

        redisTemplate.opsForHash().put(
                QueueRedisKeys.session(entered.uuid()),
                "readyAt",
                Instant.now()
                        .minusSeconds(
                                queueProperties.readyTtlSeconds() + 1
                        )
                        .toString()
        );
        redisTemplate.opsForZSet().add(
                QueueRedisKeys.readyExpiration(concert.getId()),
                entered.uuid().toString(),
                Instant.now().minusSeconds(1).toEpochMilli()
        );

        queueAdmissionScheduler.processQueues();

        QueueStatusResponse statusResponse = queueService.getStatus(
                authentication,
                entered.uuid()
        );

        assertThat(statusResponse.status()).isEqualTo(QueueSessionStatus.EXPIRED);

        assertThat(redisTemplate.opsForSet().isMember(
                QueueRedisKeys.active(concert.getId()),
                entered.uuid().toString()
        )).isFalse();
        assertThat(redisTemplate.opsForZSet().rank(
                QueueRedisKeys.readyExpiration(concert.getId()),
                entered.uuid().toString()
        )).isNull();

        assertThat(redisTemplate.hasKey(
                QueueRedisKeys.token(issuedToken.token())
        )).isFalse();

        assertThat(redisTemplate.hasKey(
                QueueRedisKeys.userConcertSession(userId, concert.getId())
        )).isFalse();

        assertThatThrownBy(() ->
                queueService.issueToken(authentication, entered.uuid())
        ).isInstanceOf(QueueSessionExpiredException.class);
    }

    @Test
    void expiredWaitingSessionReleasesQueueMembershipAndDuplicateEntryIndex() {
        Long userId = 1L;
        Concert concert = createConcert();
        Authentication authentication = authentication(userId);

        QueueEnterResponse entered = queueService.enter(
                authentication,
                new QueueEnterRequest(concert.getId())
        );

        redisTemplate.opsForHash().put(
                QueueRedisKeys.session(entered.uuid()),
                "createdAt",
                Instant.now()
                        .minusSeconds(queueProperties.waitingTtlSeconds() + 1)
                        .toString()
        );
        redisTemplate.opsForZSet().add(
                QueueRedisKeys.waitingExpiration(concert.getId()),
                entered.uuid().toString(),
                Instant.now().minusSeconds(1).toEpochMilli()
        );

        queueAdmissionScheduler.processQueues();

        QueueStatusResponse statusResponse = queueService.getStatus(
                authentication,
                entered.uuid()
        );

        assertThat(statusResponse.status()).isEqualTo(QueueSessionStatus.EXPIRED);

        assertThat(redisTemplate.opsForZSet().rank(
                QueueRedisKeys.waiting(concert.getId()),
                entered.uuid().toString()
        )).isNull();
        assertThat(redisTemplate.opsForZSet().rank(
                QueueRedisKeys.waitingExpiration(concert.getId()),
                entered.uuid().toString()
        )).isNull();

        assertThat(redisTemplate.opsForSet().isMember(
                QueueRedisKeys.active(concert.getId()),
                entered.uuid().toString()
        )).isFalse();

        assertThat(redisTemplate.hasKey(
                QueueRedisKeys.userConcertSession(userId, concert.getId())
        )).isFalse();
    }

    @Test
    void enterThenSchedulerMovesWaitingSessionToReady(){
        Concert concert = createConcert();
        Authentication authentication = authentication(1L);

        QueueEnterResponse entered = queueService.enter(
                authentication,
                new QueueEnterRequest(concert.getId())
        );

        assertThat(redisTemplate.opsForZSet().rank(
                QueueRedisKeys.waiting(concert.getId()),
                entered.uuid().toString()
        )).isEqualTo(0L);

        queueAdmissionScheduler.processQueues();

        QueueStatusResponse status = queueService.getStatus(
                authentication,
                entered.uuid()
        );

        assertThat(status.status()).isEqualTo(QueueSessionStatus.READY);

        assertThat(redisTemplate.opsForZSet().rank(
                QueueRedisKeys.waiting(concert.getId()),
                entered.uuid().toString()
        )).isNull();

        assertThat(redisTemplate.opsForSet().isMember(
                QueueRedisKeys.active(concert.getId()),
                entered.uuid().toString()
        )).isTrue();
    }

    @Test
    @DisplayName("스케줄러는 한 번 실행할 때 초당 입장 허용 수만큼만 세션을 READY로 전환한다")
    void schedulerAdmitsAtMostConfiguredRatePerRun() {
        Concert concert = createConcert();

        List<QueueEntry> queueEntries = new ArrayList<>();
        for (long userId = 1; userId <= queueProperties.admitRatePerSecond() + 1L; userId++){
            Authentication authentication = authentication(userId);
            QueueEnterResponse response = queueService.enter(
                    authentication,
                    new QueueEnterRequest(concert.getId()));
            queueEntries.add(new QueueEntry(authentication, response));
        }
        queueAdmissionScheduler.processQueues();
        int admitCount = queueProperties.admitRatePerSecond();
        for (int index = 0; index < admitCount; index++) {
            QueueEntry admitted = queueEntries.get(index);

            QueueStatusResponse status = queueService.getStatus(
                    admitted.authentication(),
                    admitted.response.uuid()
            );

            assertThat(status.status()).isEqualTo(QueueSessionStatus.READY);
            assertThat(redisTemplate.opsForSet().isMember(
                    QueueRedisKeys.active(concert.getId()),
                    admitted.response().uuid().toString()
            )).isTrue();
        }
        QueueEntry stillWaiting = queueEntries.get(admitCount);

        QueueStatusResponse status = queueService.getStatus(
                stillWaiting.authentication(),
                stillWaiting.response().uuid()
        );

        assertThat(status.status()).isEqualTo(QueueSessionStatus.WAITING);

        assertThat(redisTemplate.opsForZSet().rank(
                QueueRedisKeys.waiting(concert.getId()),
                stillWaiting.response().uuid().toString()
        )).isEqualTo(0L);

        assertThat(redisTemplate.opsForSet().size(
                QueueRedisKeys.active(concert.getId())
        )).isEqualTo((long) admitCount);
        assertThat(redisTemplate.opsForZSet().zCard(
                QueueRedisKeys.waiting(concert.getId())
        )).isEqualTo(1L);
    }

    @Test
    @DisplayName("admission batch는 손상된 waiting member를 정리하고 뒤의 정상 세션을 READY로 전환한다")
    void schedulerBatchSkipsStaleWaitingMember() {
        Concert concert = createConcert();
        String staleUuid = "not-a-queue-session";
        redisTemplate.opsForZSet().add(QueueRedisKeys.waiting(concert.getId()), staleUuid, 0);
        redisTemplate.opsForZSet().add(
                QueueRedisKeys.waitingExpiration(concert.getId()),
                staleUuid,
                Instant.now().plusSeconds(queueProperties.waitingTtlSeconds()).toEpochMilli()
        );

        Authentication authentication = authentication(1L);
        QueueEnterResponse entered = queueService.enter(
                authentication, new QueueEnterRequest(concert.getId())
        );

        queueAdmissionScheduler.processQueues();

        assertThat(redisTemplate.opsForZSet().score(QueueRedisKeys.waiting(concert.getId()), staleUuid))
                .isNull();
        assertThat(redisTemplate.opsForZSet().score(QueueRedisKeys.waitingExpiration(concert.getId()), staleUuid))
                .isNull();
        assertThat(queueService.getStatus(authentication, entered.uuid()).status())
                .isEqualTo(QueueSessionStatus.READY);
    }

    @Test
    @DisplayName("활성 세션이 최대 인원에 도달하면 스케줄러는 추가 세션을 READY로 전환하지 않는다")
    void schedulerDoesNotAdmitWhenActiveSessionsAreFull() {
        Concert concert = createConcert();

        // 수정: Scheduler는 session HASH가 없는 active member를 stale 데이터로 정리한다.
        // 따라서 active SET뿐 아니라 만료되지 않은 READY session HASH도 함께 만들어 실제 점유 slot을 구성한다.
        IntStream.range(0, queueProperties.maxConcurrent())
                .forEach(index -> {
                    UUID activeSessionUuid = UUID.randomUUID();
                    redisTemplate.opsForSet().add(
                            QueueRedisKeys.active(concert.getId()),
                            activeSessionUuid.toString()
                    );
                    redisTemplate.opsForHash().putAll(
                            QueueRedisKeys.session(activeSessionUuid),
                            Map.of(
                                    "userId", String.valueOf(index + 1000L),
                                    "concertId", concert.getId().toString(),
                                    "status", QueueSessionStatus.READY.name(),
                                    "readyAt", Instant.now().toString()
                            )
                    );
                });

        Long userId = 1L;
        Authentication authentication = authentication(userId);
        QueueEnterResponse waitingEntry = queueService.enter(
                authentication,
                new QueueEnterRequest(concert.getId())
        );

        queueAdmissionScheduler.processQueues();

        // 수정: maxConcurrent만큼의 slot이 이미 사용 중이므로 새 세션은 WAITING으로 남아야 한다.
        QueueStatusResponse status = queueService.getStatus(
                authentication,
                waitingEntry.uuid()
        );
        assertThat(status.status()).isEqualTo(QueueSessionStatus.WAITING);

        assertThat(redisTemplate.opsForZSet().rank(
                QueueRedisKeys.waiting(concert.getId()),
                waitingEntry.uuid().toString()
        )).isEqualTo(0L);

        assertThat(redisTemplate.opsForSet().isMember(
                QueueRedisKeys.active(concert.getId()),
                waitingEntry.uuid().toString()
        )).isFalse();

        assertThat(redisTemplate.opsForSet().size(
                QueueRedisKeys.active(concert.getId())
        )).isEqualTo((long) queueProperties.maxConcurrent());
    }

    @Test
    @DisplayName("활성 인원이 최대치에 근접하면 스케줄러는 남은 슬롯만큼만 입장을 허가한다")
    void schedulerAdmitsOnlyRemainingActiveSlotsWhenCapacityIsNearlyFull() throws Exception {
        Concert concert = createConcert();

        int remainingSlots = 2;
        int activeCount = queueProperties.maxConcurrent() - remainingSlots;

        IntStream.range(0, activeCount)
                .forEach(index -> {
                    UUID activeSessionUuid = UUID.randomUUID();
                    redisTemplate.opsForSet().add(
                            QueueRedisKeys.active(concert.getId()),
                            activeSessionUuid.toString()
                    );
                    redisTemplate.opsForHash().putAll(
                            QueueRedisKeys.session(activeSessionUuid),
                            Map.of(
                                    "userId", String.valueOf(index + 1_000L),
                                    "concertId", concert.getId().toString(),
                                    "status", QueueSessionStatus.READY.name(),
                                    "readyAt", Instant.now().toString()
                            )
                    );
                });

        List<QueueEntry> waitingEntries = new ArrayList<>();

        IntStream.range(0, remainingSlots + 1)
                .forEach(index -> {
                    Long userId = index + 1L;
                    Authentication authentication = authentication(userId);

                    QueueEnterResponse response =
                            queueService.enter(authentication, new QueueEnterRequest(concert.getId()));

                    waitingEntries.add(new QueueEntry(authentication, response));
                });

        queueAdmissionScheduler.processQueues();

        assertThat(redisTemplate.opsForSet().size(QueueRedisKeys.active(concert.getId())))
                .isEqualTo((long) queueProperties.maxConcurrent());

        for (int index = 0; index < remainingSlots; index++) {
            QueueEntry admitted = waitingEntries.get(index);

            assertThat(queueService.getStatus(
                    admitted.authentication(),
                    admitted.response().uuid()
            ).status()).isEqualTo(QueueSessionStatus.READY);
        }

        QueueEntry stillWaiting = waitingEntries.get(remainingSlots);

        assertThat(queueService.getStatus(
                stillWaiting.authentication(),
                stillWaiting.response().uuid()
        ).status()).isEqualTo(QueueSessionStatus.WAITING);

        assertThat(redisTemplate.opsForZSet().rank(
                QueueRedisKeys.waiting(concert.getId()),
                stillWaiting.response().uuid().toString()
        )).isEqualTo(0L);
    }

    @Test
    @DisplayName("기존 READY 권한을 교체하면 이전 token과 active 세션을 정리하고 새 WAITING 세션을 만든다")
    void replaceReadySessionCreatesOnlyOneNewWaitingSession() {
        Concert concert = createConcert();
        Authentication authentication = authentication(1L);
        QueueEnterResponse entered = queueService.enter(
                authentication, new QueueEnterRequest(concert.getId(), "owner-tab")
        );
        queueAdmissionScheduler.processQueues();
        QueueTokenResponse previousToken = queueService.issueToken(
                authentication, entered.uuid(), "owner-tab"
        );

        QueueEnterResponse replaced = queueService.replace(
                authentication,
                new QueueReplaceRequest(entered.uuid(), concert.getId(), "other-tab")
        );

        assertThat(replaced.uuid()).isNotEqualTo(entered.uuid());
        assertThat(replaced.status()).isEqualTo(QueueSessionStatus.WAITING);
        assertThat(replaced.owner()).isTrue();
        assertThat(redisTemplate.hasKey(QueueRedisKeys.token(previousToken.token()))).isFalse();
        assertThat(redisTemplate.hasKey(QueueRedisKeys.session(entered.uuid()))).isFalse();
        assertThat(redisTemplate.opsForSet().isMember(
                QueueRedisKeys.active(concert.getId()), entered.uuid().toString()
        )).isFalse();
        assertThat(redisTemplate.opsForZSet().zCard(QueueRedisKeys.waiting(concert.getId()))).isEqualTo(1L);
    }

    @Test
    @DisplayName("takeover 뒤에는 이전 owner의 token을 무효화하고 새 owner만 token을 발급할 수 있다")
    void takeoverRevokesPreviousOwnerToken() {
        Concert concert = createConcert();
        Authentication authentication = authentication(1L);
        QueueEnterResponse entered = queueService.enter(
                authentication, new QueueEnterRequest(concert.getId(), "owner-tab")
        );
        queueAdmissionScheduler.processQueues();
        QueueTokenResponse previousToken = queueService.issueToken(
                authentication, entered.uuid(), "owner-tab"
        );

        QueueEnterResponse takenOver = queueService.takeOver(
                authentication, new QueueTakeoverRequest(entered.uuid(), "other-tab")
        );

        assertThat(takenOver.status()).isEqualTo(QueueSessionStatus.READY);
        assertThat(takenOver.owner()).isTrue();
        assertThat(redisTemplate.hasKey(QueueRedisKeys.token(previousToken.token()))).isFalse();
        assertThatThrownBy(() -> queueService.issueToken(authentication, entered.uuid(), "owner-tab"))
                .isInstanceOf(ForbiddenException.class);
        assertThat(queueService.issueToken(authentication, entered.uuid(), "other-tab").token()).isNotBlank();
    }

    @Test
    @DisplayName("예매 claim이 있는 READY 세션은 만료 정리와 중복 예매 검증에서 보호된다")
    void admissionClaimPreventsDuplicateValidationAndReadyExpiration() {
        Concert concert = createConcert();
        Authentication authentication = authentication(1L);
        QueueEnterResponse entered = queueService.enter(
                authentication, new QueueEnterRequest(concert.getId(), "owner-tab")
        );
        queueAdmissionScheduler.processQueues();
        QueueTokenResponse token = queueService.issueToken(authentication, entered.uuid(), "owner-tab");

        QueueAdmission admission = queueAdmissionService.validate(token.token(), 1L);
        assertThatThrownBy(() -> queueAdmissionService.validate(token.token(), 1L))
                .isInstanceOf(QueueAdmissionDeniedException.class);
        assertThatThrownBy(() -> queueService.exit(authentication, new QueueExitRequest(entered.uuid())))
                .isInstanceOf(QueueAdmissionNotReadyException.class);

        redisTemplate.opsForZSet().add(
                QueueRedisKeys.readyExpiration(concert.getId()),
                entered.uuid().toString(),
                Instant.now().minusSeconds(1).toEpochMilli()
        );
        queueAdmissionScheduler.processQueues();

        assertThat(queueService.getStatus(authentication, entered.uuid()).status())
                .isEqualTo(QueueSessionStatus.READY);
        assertThat(redisTemplate.hasKey(QueueRedisKeys.token(token.token()))).isTrue();

        queueAdmissionService.releaseAdmissionClaim(admission);
        queueAdmissionScheduler.processQueues();

        assertThat(queueService.getStatus(authentication, entered.uuid()).status())
                .isEqualTo(QueueSessionStatus.EXPIRED);
        assertThat(redisTemplate.hasKey(QueueRedisKeys.token(token.token()))).isFalse();
    }


    /** Investigation #96: real Lua followed by a competing legal exit before Java HGET. */
    @Test
    void existingSessionDeletedAfterAtomicLookupRetriesWithoutDuplicateSession() {
        Concert concert = createConcert();
        Authentication owner = authentication(1L);
        QueueEnterRequest request = new QueueEnterRequest(concert.getId());
        QueueEnterResponse original = queueService.enter(owner, request);
        AtomicBoolean intercepted = new AtomicBoolean();
        StringRedisTemplate interleaved = new StringRedisTemplate(redisTemplate.getConnectionFactory()) {
            @Override
            public <T> T execute(RedisScript<T> script, List<String> keys, Object... args) {
                T result = super.execute(script, keys, args);
                if (result instanceof String value && value.startsWith("E:")
                        && intercepted.compareAndSet(false, true)) {
                    assertThat(value).isEqualTo("E:" + original.uuid());
                    queueService.exit(owner, new QueueExitRequest(original.uuid()));
                    assertThat(redisTemplate.hasKey(QueueRedisKeys.session(original.uuid()))).isFalse();
                }
                return result;
            }
        };
        QueueService contender = new QueueService(interleaved, concertRepository, queueProperties,
                mock(TicketingMetrics.class));
        QueueEnterResponse retried = contender.enter(owner, request);
        assertThat(intercepted).isTrue();
        assertThat(retried.uuid()).isNotEqualTo(original.uuid());
        assertThat(retried.reused()).isFalse();
        assertThat(redisTemplate.opsForValue().get(QueueRedisKeys.userConcertSession(1L, concert.getId())))
                .isEqualTo(retried.uuid().toString());
        assertThat(redisTemplate.opsForZSet().zCard(QueueRedisKeys.waiting(concert.getId()))).isEqualTo(1L);
        assertThat(queueService.enter(owner, request).uuid()).isEqualTo(retried.uuid());
    }

    @Test
    void existingSessionWithoutConcurrentExitIsReusedSuccessfully() {
        Concert concert = createConcert();
        Authentication owner = authentication(1L);
        QueueEnterRequest request = new QueueEnterRequest(concert.getId());
        QueueEnterResponse original = queueService.enter(owner, request);
        QueueEnterResponse repeated = queueService.enter(owner, request);
        assertThat(repeated.uuid()).isEqualTo(original.uuid());
        assertThat(repeated.reused()).isTrue();
    }

    @Test
    void repeatedExitRacesStopAfterThreeAttemptsWithRetryableFailure() {
        Concert concert = createConcert();
        Authentication owner = authentication(1L);
        QueueEnterRequest request = new QueueEnterRequest(concert.getId());
        queueService.enter(owner, request);
        AtomicInteger attempts = new AtomicInteger();
        StringRedisTemplate interleaved = new StringRedisTemplate(redisTemplate.getConnectionFactory()) {
            @Override
            public <T> T execute(RedisScript<T> script, List<String> keys, Object... args) {
                T result = super.execute(script, keys, args);
                if (result instanceof String value && value.startsWith("E:")) {
                    attempts.incrementAndGet();
                    queueService.exit(owner, new QueueExitRequest(UUID.fromString(value.substring(2))));
                }
                return result;
            }

        };
        // Recreate before each subsequent Lua, not before HGET, to force exactly three lost snapshots.
        StringRedisTemplate racing = new StringRedisTemplate(redisTemplate.getConnectionFactory()) {
            @Override
            public <T> T execute(RedisScript<T> script, List<String> keys, Object... args) {
                if (attempts.get() > 0) {
                    queueService.enter(owner, request);
                }
                return interleaved.execute(script, keys, args);
            }
        };
        TicketingMetrics recorded = mock(TicketingMetrics.class);
        QueueService contender = new QueueService(racing, concertRepository, queueProperties, recorded);
        assertThatThrownBy(() -> contender.enter(owner, request)).isInstanceOf(QueueEntryContendedException.class);
        assertThat(attempts.get()).isEqualTo(3);
        verify(recorded, times(3)).queueEntryContention("snapshot_unavailable");
        verify(recorded).queueEntryContention("retry_exhausted");
        assertThat(redisTemplate.hasKey(QueueRedisKeys.userConcertSession(1L, concert.getId()))).isFalse();
    }

    @Test
    void exitImmediatelyBeforeStatusSnapshotAlsoRetries() {
        Concert concert = createConcert();
        Authentication owner = authentication(1L);
        QueueEnterRequest request = new QueueEnterRequest(concert.getId());
        QueueEnterResponse original = queueService.enter(owner, request);
        AtomicBoolean intercepted = new AtomicBoolean();
        StringRedisTemplate interleaved = new StringRedisTemplate(redisTemplate.getConnectionFactory()) {
            @Override
            public <T> T execute(RedisScript<T> script, List<String> keys, Object... args) {
                if (script.getScriptAsString().startsWith("local status =")
                        && intercepted.compareAndSet(false, true)) {
                    queueService.exit(owner, new QueueExitRequest(original.uuid()));
                }
                return super.execute(script, keys, args);
            }
        };
        QueueService contender = new QueueService(interleaved, concertRepository, queueProperties,
                mock(TicketingMetrics.class));
        QueueEnterResponse retried = contender.enter(owner, request);
        assertThat(intercepted).isTrue();
        assertThat(retried.uuid()).isNotEqualTo(original.uuid());
        assertThat(redisTemplate.opsForZSet().zCard(QueueRedisKeys.waiting(concert.getId()))).isEqualTo(1L);
    }

    @Test
    void retryReusesAnotherTabsReadySessionWithoutTakingOwnershipOrRevokingToken() {
        Concert concert = createConcert();
        Authentication owner = authentication(1L);
        QueueEnterRequest firstTab = new QueueEnterRequest(concert.getId(), "first-tab");
        QueueEnterRequest secondTab = new QueueEnterRequest(concert.getId(), "second-tab");
        QueueEnterResponse original = queueService.enter(owner, firstTab);
        AtomicInteger attempts = new AtomicInteger();
        java.util.concurrent.atomic.AtomicReference<QueueEnterResponse> replacement =
                new java.util.concurrent.atomic.AtomicReference<>();
        java.util.concurrent.atomic.AtomicReference<QueueTokenResponse> token =
                new java.util.concurrent.atomic.AtomicReference<>();
        StringRedisTemplate interleaved = new StringRedisTemplate(redisTemplate.getConnectionFactory()) {
            @Override
            public <T> T execute(RedisScript<T> script, List<String> keys, Object... args) {
                if (attempts.get() == 1) {
                    replacement.set(queueService.enter(owner, secondTab));
                    queueAdmissionScheduler.processQueues();
                    token.set(queueService.issueToken(owner, replacement.get().uuid(), "second-tab"));
                }
                T result = super.execute(script, keys, args);
                if (result instanceof String value && value.startsWith("E:")
                        && attempts.incrementAndGet() == 1) {
                    queueService.exit(owner, new QueueExitRequest(original.uuid()));
                }
                return result;
            }
        };
        QueueService contender = new QueueService(interleaved, concertRepository, queueProperties,
                mock(TicketingMetrics.class));
        QueueEnterResponse response = contender.enter(owner, firstTab);
        assertThat(response.uuid()).isEqualTo(replacement.get().uuid());
        assertThat(response.status()).isEqualTo(QueueSessionStatus.READY);
        assertThat(response.reused()).isTrue();
        assertThat(response.owner()).isFalse();
        assertThat(response.ownerClientId()).isEqualTo("second-tab");
        assertThat(redisTemplate.hasKey(QueueRedisKeys.token(token.get().token()))).isTrue();
        assertThat(redisTemplate.opsForSet().size(QueueRedisKeys.active(concert.getId()))).isEqualTo(1L);
    }

    @Test
    void corruptExistingUuidIsAnIntegrityErrorRatherThanRetryableContention() {
        Concert concert = createConcert();
        Authentication owner = authentication(1L);
        QueueEnterRequest request = new QueueEnterRequest(concert.getId());
        QueueEnterResponse original = queueService.enter(owner, request);
        // Local-only corruption fixture; production cleanup never performs this mutation.
        redisTemplate.rename(QueueRedisKeys.session(original.uuid()), "queue:session:invalid-uuid");
        redisTemplate.opsForValue().set(QueueRedisKeys.userConcertSession(1L, concert.getId()), "invalid-uuid");
        TicketingMetrics recorded = mock(TicketingMetrics.class);
        QueueService contender = new QueueService(redisTemplate, concertRepository, queueProperties, recorded);
        assertThatThrownBy(() -> contender.enter(owner, request))
                .isInstanceOf(IllegalStateException.class)
                .hasMessage("대기열 세션을 원자적으로 생성할 수 없습니다.");
        org.mockito.Mockito.verifyNoInteractions(recorded);
    }

    @Test
    @DisplayName("EC2-SPLIT-03-BE-02 a legacy session adopts exactly one owner while other tabs reuse it")
    void legacySessionKeepsItsFirstAdoptedOwner() {
        var concert = createConcert();
        var owner = authentication(1L);
        var original = queueService.enter(owner, new QueueEnterRequest(concert.getId(), "legacy"));
        var key = QueueRedisKeys.session(original.uuid());
        redisTemplate.opsForHash().delete(key, "ownerClientId");

        var adopted = queueService.enter(owner, new QueueEnterRequest(concert.getId(), "first-tab"));
        assertThat(adopted.uuid()).isEqualTo(original.uuid());
        assertThat(adopted.reused()).isTrue();
        assertThat(adopted.owner()).isTrue();
        assertThat(adopted.ownerClientId()).isEqualTo("first-tab");
        var second = queueService.enter(owner, new QueueEnterRequest(concert.getId(), "second-tab"));
        assertThat(second.uuid()).isEqualTo(original.uuid());
        assertThat(second.reused()).isTrue();
        assertThat(second.owner()).isFalse();
        assertThat(second.ownerClientId()).isEqualTo("first-tab");
        assertThat(redisTemplate.opsForHash().get(key, "ownerClientId")).isEqualTo("first-tab");
        assertThat(redisTemplate.opsForZSet().zCard(QueueRedisKeys.waiting(concert.getId()))).isEqualTo(1L);
    }

    @Test
    @DisplayName("QUEUE-OWNER-01/02 Redis adoption checks identity, lifecycle and membership atomically")
    void legacyOwnerClaimRequiresConsistentLiveRedisState() {
        @SuppressWarnings("unchecked")
        RedisScript<String> claim = (RedisScript<String>) ReflectionTestUtils.getField(QueueService.class, "CLAIM_LEGACY_OWNER_SCRIPT");
        long concertId = createConcert().getId();
        var uuid = UUID.randomUUID();
        String member = uuid.toString();
        String session = QueueRedisKeys.session(uuid);
        String index = QueueRedisKeys.userConcertSession(1L, concertId);
        String waiting = QueueRedisKeys.waiting(concertId);
        String active = QueueRedisKeys.active(concertId);
        String waitingExpiration = QueueRedisKeys.waitingExpiration(concertId);
        String readyExpiration = QueueRedisKeys.readyExpiration(concertId);
        List<String> keys = List.of(session, index, waiting, active, waitingExpiration, readyExpiration);
        java.util.function.Function<String, String> execute = client -> redisTemplate.execute(
                claim, keys, "1", Long.toString(concertId), member, client);

        redisTemplate.opsForValue().set(index, member);
        assertThat(execute.apply("first-tab")).isEqualTo("N");
        assertThat(redisTemplate.hasKey(session)).isFalse();

        redisTemplate.opsForHash().putAll(session, Map.of("userId", "1", "concertId", Long.toString(concertId), "status", "EXPIRED"));
        assertThat(execute.apply("first-tab")).isEqualTo("N");
        redisTemplate.opsForHash().put(session, "status", "WAITING");
        assertThat(execute.apply("first-tab")).isEqualTo("N");
        redisTemplate.opsForZSet().add(waiting, member, 8);
        double past = Instant.now().minusSeconds(30).toEpochMilli();
        double future = Instant.now().plusSeconds(60).toEpochMilli();
        redisTemplate.opsForZSet().add(waitingExpiration, member, past);
        assertThat(execute.apply("first-tab")).isEqualTo("N");
        redisTemplate.opsForZSet().add(waitingExpiration, member, future);

        redisTemplate.opsForHash().put(session, "userId", "2");
        assertThat(execute.apply("first-tab")).isEqualTo("N");
        redisTemplate.opsForHash().put(session, "userId", "1");
        redisTemplate.opsForHash().put(session, "concertId", Long.toString(concertId + 1));
        assertThat(execute.apply("first-tab")).isEqualTo("N");
        redisTemplate.opsForHash().put(session, "concertId", Long.toString(concertId));
        redisTemplate.opsForValue().set(index, UUID.randomUUID().toString());
        assertThat(execute.apply("first-tab")).isEqualTo("N");
        redisTemplate.opsForValue().set(index, member);

        redisTemplate.opsForHash().put(session, "status", "READY");
        assertThat(execute.apply("first-tab")).isEqualTo("N");
        redisTemplate.opsForSet().add(active, member);
        redisTemplate.opsForZSet().add(readyExpiration, member, past);
        assertThat(execute.apply("first-tab")).isEqualTo("N");
        assertThat(redisTemplate.opsForHash().hasKey(session, "ownerClientId")).isFalse();

        redisTemplate.opsForZSet().add(readyExpiration, member, future);
        redisTemplate.opsForHash().put(session, "admissionToken", "fixture-token-marker");
        assertThat(execute.apply("first-tab")).isEqualTo("O:first-tab");
        assertThat(execute.apply("second-tab")).isEqualTo("O:first-tab");
        assertThat(redisTemplate.opsForHash().entries(session)).containsEntry("ownerClientId", "first-tab")
                .containsEntry("status", "READY").containsEntry("admissionToken", "fixture-token-marker");
        assertThat(redisTemplate.opsForZSet().score(readyExpiration, member)).isEqualTo(future);
        assertThat(redisTemplate.opsForZSet().score(waiting, member)).isEqualTo(8);
    }

    @Test
    @DisplayName("EC2-SPLIT-03-BE-02 expiry repair removes corrupt indexes and preserves valid sessions")
    void expiryIndexesDoNotDropValidOppositeStateMembership() {
        var concertId = createConcert().getId();
        var readyOwner = authentication(1L);
        var waitingOwner = authentication(2L);
        var ready = queueService.enter(readyOwner, new QueueEnterRequest(concertId));
        queueAdmissionScheduler.processQueues();
        assertThat(queueService.getStatus(readyOwner, ready.uuid()).status()).isEqualTo(QueueSessionStatus.READY);
        var waiting = queueService.enter(waitingOwner, new QueueEnterRequest(concertId));
        double expiredAt = Instant.now().minusSeconds(2).toEpochMilli();
        var wrongReady = waiting.uuid().toString();
        var wrongWaiting = ready.uuid().toString();
        redisTemplate.opsForSet().add(QueueRedisKeys.active(concertId), wrongReady);
        redisTemplate.opsForZSet().add(QueueRedisKeys.readyExpiration(concertId), wrongReady, expiredAt);
        redisTemplate.opsForZSet().add(QueueRedisKeys.waiting(concertId), wrongWaiting, 0);
        redisTemplate.opsForZSet().add(QueueRedisKeys.waitingExpiration(concertId), wrongWaiting, expiredAt);

        UUID missingHash = UUID.randomUUID();
        UUID missingUser = UUID.randomUUID();
        UUID invalidUser = UUID.randomUUID();
        redisTemplate.opsForHash().put(QueueRedisKeys.session(missingUser), "status", "WAITING");
        redisTemplate.opsForHash().putAll(QueueRedisKeys.session(invalidUser), Map.of("status", "WAITING", "userId", "invalid"));
        var corrupt = List.of("invalid-uuid", missingHash.toString(), missingUser.toString(), invalidUser.toString());
        for (String member : corrupt) {
            redisTemplate.opsForSet().add(QueueRedisKeys.active(concertId), member);
            redisTemplate.opsForZSet().add(QueueRedisKeys.readyExpiration(concertId), member, expiredAt);
            redisTemplate.opsForZSet().add(QueueRedisKeys.waiting(concertId), member, 0);
            redisTemplate.opsForZSet().add(QueueRedisKeys.waitingExpiration(concertId), member, expiredAt);
        }

        queueAdmissionScheduler.processQueues();

        for (String member : corrupt) {
            assertThat(redisTemplate.opsForSet().isMember(QueueRedisKeys.active(concertId), member)).isFalse();
            assertThat(redisTemplate.opsForZSet().score(QueueRedisKeys.readyExpiration(concertId), member)).isNull();
            assertThat(redisTemplate.opsForZSet().score(QueueRedisKeys.waiting(concertId), member)).isNull();
            assertThat(redisTemplate.opsForZSet().score(QueueRedisKeys.waitingExpiration(concertId), member)).isNull();
        }
        assertThat(queueService.getStatus(readyOwner, ready.uuid()).status()).isEqualTo(QueueSessionStatus.READY);
        assertThat(queueService.getStatus(waitingOwner, waiting.uuid()).status()).isEqualTo(QueueSessionStatus.READY);
        assertThat(redisTemplate.opsForSet().members(QueueRedisKeys.active(concertId)))
                .containsExactlyInAnyOrder(wrongReady, wrongWaiting);
        assertThat(redisTemplate.opsForZSet().score(QueueRedisKeys.waiting(concertId), wrongWaiting)).isNull();
        assertThat(redisTemplate.opsForZSet().score(QueueRedisKeys.readyExpiration(concertId), wrongReady)).isGreaterThan(expiredAt);
    }

    private Concert createConcert(){
        return concertRepository.save(
                Concert.builder()
                        .title("테스트 콘서트")
                        .artist("테스트 아티스트")
                        .venue("테스트 공연장")
                        .concertDate(LocalDateTime.now().plusDays(1))
                        .totalSeats(10)
                        .availableSeats(10)
                        .price(10000)
                        .status(ConcertStatus.AVAILABLE)
                        .build()
        );
    }

    private Authentication authentication(Long userId) {
        User user = User.builder()
                .email("user" + userId + "@test.com")
                .password("encoded-password")
                .name("테스트 사용자")
                .role(UserRole.USER)
                .build();

        ReflectionTestUtils.setField(user, "id", userId);
        AuthenticatedUser principal = AuthenticatedUser.from(user);

        return new UsernamePasswordAuthenticationToken(
                principal,
                null,
                principal.getAuthorities());
    }

    private record QueueEntry(Authentication authentication, QueueEnterResponse response) {}
}
