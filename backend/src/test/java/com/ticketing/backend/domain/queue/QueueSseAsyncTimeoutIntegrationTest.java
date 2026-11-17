package com.ticketing.backend.domain.queue;

import ch.qos.logback.classic.Level;
import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.entity.ConcertStatus;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.queue.dto.QueueEnterRequest;
import com.ticketing.backend.domain.queue.dto.QueueEnterResponse;
import com.ticketing.backend.domain.queue.service.QueueService;
import com.ticketing.backend.domain.user.entity.UserRole;
import com.ticketing.backend.global.exception.GlobalExceptionHandler;
import com.ticketing.backend.global.security.AuthenticatedUser;
import com.ticketing.backend.global.util.JwtUtil;
import com.ticketing.backend.support.IntegrationTestSupport;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;

import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.time.LocalDateTime;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = {
                "queue.sse-timeout-ms=100",
                "spring.task.scheduling.enabled=false",
                "queue.scheduler.enabled=false"
        }
)
class QueueSseAsyncTimeoutIntegrationTest extends IntegrationTestSupport {

    @Autowired
    private ConcertRepository concertRepository;
    @Autowired
    private QueueService queueService;
    @Autowired
    private JwtUtil jwtUtil;
    @LocalServerPort
    private int port;

    @Test
    @DisplayName("짧은 SSE timeout의 ASYNC dispatch는 범용 500 JSON 오류를 기록하지 않는다")
    void asyncTimeoutDoesNotReachGenericJsonErrorHandler() throws Exception {
        Long userId = 1L;
        String email = "sse-timeout@test.com";
        Concert concert = concertRepository.save(Concert.builder()
                .title("SSE timeout test")
                .artist("artist")
                .venue("venue")
                .concertDate(LocalDateTime.now().plusDays(1))
                .totalSeats(10)
                .availableSeats(10)
                .price(10000)
                .status(ConcertStatus.AVAILABLE)
                .build());

        AuthenticatedUser principal = AuthenticatedUser.fromClaims(userId, email, UserRole.USER.name());
        QueueEnterResponse queueSession = queueService.enter(
                new UsernamePasswordAuthenticationToken(principal, null, principal.getAuthorities()),
                new QueueEnterRequest(concert.getId(), "timeout-test-tab")
        );
        String token = jwtUtil.createAccessToken(userId, email, UserRole.USER.name());

        Logger logger = (Logger) LoggerFactory.getLogger(GlobalExceptionHandler.class);
        ListAppender<ILoggingEvent> logs = new ListAppender<>();
        logs.start();
        logger.addAppender(logs);
        try {
            HttpRequest request = HttpRequest.newBuilder(
                            URI.create("http://localhost:" + port + "/api/queue/status/"
                                    + queueSession.uuid() + "?token=" + token))
                    .timeout(Duration.ofSeconds(3))
                    .GET()
                    .build();

            HttpResponse<InputStream> response = HttpClient.newHttpClient().send(
                    request, HttpResponse.BodyHandlers.ofInputStream()
            );
            assertThat(response.statusCode()).isEqualTo(200);

            // production 30분 대신 100ms timeout을 기다려 실제 Tomcat ASYNC dispatch를 발생시킨다.
            Thread.sleep(500);
            response.body().close();

            assertThat(logs.list)
                    .noneMatch(event -> event.getLevel().isGreaterOrEqual(Level.ERROR));
        } finally {
            logger.detachAppender(logs);
            logs.stop();
        }
    }
}
