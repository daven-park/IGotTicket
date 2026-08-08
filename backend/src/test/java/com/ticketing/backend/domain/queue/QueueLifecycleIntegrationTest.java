package com.ticketing.backend.domain.queue;


import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.entity.ConcertStatus;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.queue.config.QueueProperties;
import com.ticketing.backend.domain.queue.dto.*;
import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.queue.model.QueueSessionStatus;
import com.ticketing.backend.domain.queue.scheduler.QueueAdmissionScheduler;
import com.ticketing.backend.domain.queue.service.QueueService;
import com.ticketing.backend.domain.user.entity.User;
import com.ticketing.backend.domain.user.entity.UserRole;
import com.ticketing.backend.global.exception.ForbiddenException;
import com.ticketing.backend.global.exception.QueueSessionExpiredException;
import com.ticketing.backend.global.security.AuthenticatedUser;
import com.ticketing.backend.support.IntegrationTestSupport;
import jakarta.persistence.EntityNotFoundException;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.test.util.ReflectionTestUtils;

import java.time.Instant;
import java.time.LocalDateTime;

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
    private QueueProperties queueProperties;


    @Test
    void redisContainerIsConnected(){
        redisTemplate.opsForValue().set("test:connection", "ok");

        assertThat(redisTemplate.opsForValue().get("test:connection"))
                .isEqualTo("ok");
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

        assertThat(redisTemplate.opsForSet().isMember(
                QueueRedisKeys.active(concert.getId()),
                entered.uuid().toString()
        )).isFalse();

        assertThat(redisTemplate.hasKey(
                QueueRedisKeys.userConcertSession(userId, concert.getId())
        )).isFalse();
    }

    @AfterEach
    void clearRedis(){
        redisTemplate.getConnectionFactory()
                .getConnection()
                .serverCommands()
                .flushDb();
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
}
