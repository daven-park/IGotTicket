package com.ticketing.backend.domain.queue;


import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.entity.ConcertStatus;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.queue.dto.QueueEnterRequest;
import com.ticketing.backend.domain.queue.dto.QueueEnterResponse;
import com.ticketing.backend.domain.queue.dto.QueueStatusResponse;
import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.queue.model.QueueSessionStatus;
import com.ticketing.backend.domain.queue.scheduler.QueueAdmissionScheduler;
import com.ticketing.backend.domain.queue.service.QueueService;
import com.ticketing.backend.domain.user.entity.User;
import com.ticketing.backend.domain.user.entity.UserRole;
import com.ticketing.backend.global.security.AuthenticatedUser;
import com.ticketing.backend.support.IntegrationTestSupport;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.test.util.ReflectionTestUtils;

import java.time.LocalDateTime;

import static org.assertj.core.api.Assertions.assertThat;

public class QueueLifecycleIntegrationTest extends IntegrationTestSupport {

    @Autowired
    private StringRedisTemplate redisTemplate;
    @Autowired
    private QueueService queueService;
    @Autowired
    private ConcertRepository concertRepository;
    @Autowired
    private QueueAdmissionScheduler queueAdmissionScheduler;


    @Test
    void redisContainerIsConnected(){
        redisTemplate.opsForValue().set("test:connection", "ok");

        assertThat(redisTemplate.opsForValue().get("test:connection"))
                .isEqualTo("ok");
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
