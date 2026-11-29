package com.ticketing.backend.domain.queue.service;

import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.queue.config.QueueProperties;
import com.ticketing.backend.domain.queue.dto.QueueEnterRequest;
import com.ticketing.backend.domain.queue.dto.QueueExitRequest;
import com.ticketing.backend.domain.queue.dto.QueueTakeoverRequest;
import com.ticketing.backend.domain.queue.infrastructure.redis.QueueRedisKeys;
import com.ticketing.backend.domain.queue.model.QueueSessionStatus;
import com.ticketing.backend.global.exception.ForbiddenException;
import com.ticketing.backend.global.exception.QueueAdmissionNotReadyException;
import com.ticketing.backend.global.exception.QueueSessionExpiredException;
import com.ticketing.backend.global.exception.UnauthorizedException;
import com.ticketing.backend.global.observability.TicketingMetrics;
import com.ticketing.backend.global.security.AuthenticatedUser;
import jakarta.persistence.EntityNotFoundException;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.NullAndEmptySource;
import org.junit.jupiter.params.provider.ValueSource;
import org.mockito.ArgumentMatchers;
import org.springframework.data.redis.core.HashOperations;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.ZSetOperations;
import org.springframework.data.redis.core.script.RedisScript;
import org.springframework.security.core.Authentication;

import java.util.HashMap;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.*;

class QueueReleaseCharacterizationTest {
    private static final long USER = 7L;
    private static final long CONCERT = 42L;
    private final UUID sessionId = UUID.randomUUID();
    private final String key = QueueRedisKeys.session(sessionId);
    private final StringRedisTemplate redis = mock(StringRedisTemplate.class);
    @SuppressWarnings("unchecked")
    private final HashOperations<String, Object, Object> hashes = mock(HashOperations.class);
    private final ConcertRepository concerts = mock(ConcertRepository.class);
    private final TicketingMetrics metrics = mock(TicketingMetrics.class);
    private final Authentication identity = mock(Authentication.class);
    private final QueueService queue = new QueueService(redis, concerts,
            new QueueProperties(10, 2, 60, 1000, 1000, 60, 60, 60), metrics);

    @ParameterizedTest
    @NullAndEmptySource
    @ValueSource(strings = {"invalid"})
    @DisplayName("EC2-SPLIT-03-BE-02 invalid create reply never becomes an admitted session")
    void failsOnInvalidCreateReply(String result) {
        authenticate();
        concertExists();
        replies(result);

        assertThatThrownBy(() -> queue.enter(identity, new QueueEnterRequest(CONCERT, "new-tab")))
                .isInstanceOf(IllegalStateException.class);
        verifyNoInteractions(metrics, hashes);
    }

    @ParameterizedTest
    @CsvSource({"100,WAITING", "42,BROKEN", "42,EXPIRED", "42,WAITING"})
    @DisplayName("EC2-SPLIT-03-BE-02 stale indexes are rechecked without adopting another session")
    void rechecksIndexBeforeCreatingNewSession(String storedConcert, String status) {
        authenticate();
        concertExists();
        when(redis.opsForHash()).thenReturn(hashes);
        when(hashes.get(key, "userId")).thenReturn(Long.toString(USER));
        when(hashes.get(key, "concertId")).thenReturn(storedConcert);
        when(hashes.get(key, "status")).thenReturn(status);
        when(hashes.get(key, "ownerClientId")).thenReturn("original-tab");
        @SuppressWarnings("unchecked") ZSetOperations<String, String> positions = mock(ZSetOperations.class);
        when(redis.opsForZSet()).thenReturn(positions);
        when(positions.rank(QueueRedisKeys.waiting(CONCERT), sessionId.toString())).thenReturn(null);
        doReturn("E:" + sessionId, "C:0:1").when(redis)
                .execute(ArgumentMatchers.<RedisScript<String>>any(), anyList(), any(Object[].class));

        var result = queue.enter(identity, new QueueEnterRequest(CONCERT, "new-tab"));
        assertThat(result.uuid()).isNotEqualTo(sessionId);
        assertThat(result.owner()).isTrue();
        assertThat(result.reused()).isFalse();
        assertThat(result.ownerClientId()).isEqualTo("new-tab");
        assertThat(result.status()).isEqualTo(QueueSessionStatus.WAITING);
        assertThat(result.position()).isEqualTo(1L);
        assertThat(result.totalWaiting()).isEqualTo(1L);
        verify(hashes, never()).put(eq(key), any(), any());
    }

    @ParameterizedTest
    @NullAndEmptySource
    @ValueSource(strings = {"inconsistent"})
    @DisplayName("EC2-SPLIT-03-BE-02 inconsistent status snapshots fail closed")
    void doesNotReturnStaleWaitingSnapshot(String reply) {
        ownedSession("WAITING");
        replies(reply);

        assertThatThrownBy(() -> queue.getStatus(identity, sessionId)).isInstanceOf(IllegalStateException.class);
        verifyNoInteractions(metrics);
    }

    @Test
    @DisplayName("EC2-SPLIT-03-BE-02 a lost ownership or state race cannot issue a token")
    void tokenRefusesConcurrentOwnerAndStateChanges() {
        ownedSession("READY");
        doReturn("F", "N").when(redis)
                .execute(ArgumentMatchers.<RedisScript<String>>any(), anyList(), any(Object[].class));

        assertThatThrownBy(() -> queue.issueToken(identity, sessionId, "original-tab"))
                .isInstanceOf(ForbiddenException.class);
        assertThatThrownBy(() -> queue.issueToken(identity, sessionId, "original-tab"))
                .isInstanceOf(QueueAdmissionNotReadyException.class);
        verifyNoInteractions(metrics);
    }

    @Test
    @DisplayName("EC2-SPLIT-03-BE-02 concurrent expiry or deletion does not return a takeover or exit success")
    void noSuccessAfterTakeoverOrExitRace() {
        ownedSession("WAITING");
        doReturn("X", "N", "N").when(redis)
                .execute(ArgumentMatchers.<RedisScript<String>>any(), anyList(), any(Object[].class));

        var request = new QueueTakeoverRequest(sessionId, "second-tab");
        assertThatThrownBy(() -> queue.takeOver(identity, request)).isInstanceOf(QueueSessionExpiredException.class);
        assertThatThrownBy(() -> queue.takeOver(identity, request)).isInstanceOf(EntityNotFoundException.class);
        assertThatThrownBy(() -> queue.exit(identity, new QueueExitRequest(sessionId))).isInstanceOf(EntityNotFoundException.class);
        verify(hashes, never()).put(eq(key), any(), any());
        verifyNoInteractions(metrics);
    }

    @Test
    @DisplayName("EC2-SPLIT-03-BE-02 unauthenticated or corrupt session fields cannot mutate queue state")
    void rejectsInvalidIdentityAndCorruptStoredFields() {
        assertThatThrownBy(() -> queue.getStatus(null, sessionId)).isInstanceOf(UnauthorizedException.class);
        assertThatThrownBy(() -> queue.getStatus(identity, sessionId)).isInstanceOf(UnauthorizedException.class);
        verifyNoInteractions(redis);
        var fields = ownedSession("WAITING");
        fields.remove("userId");
        assertThatThrownBy(() -> queue.getStatus(identity, sessionId)).isInstanceOf(IllegalStateException.class);
        fields.put("userId", "invalid");
        assertThatThrownBy(() -> queue.getStatus(identity, sessionId)).isInstanceOf(IllegalStateException.class)
                .hasCauseInstanceOf(NumberFormatException.class);
        fields.put("userId", Long.toString(USER));
        fields.put("status", "invalid");
        assertThatThrownBy(() -> queue.getStatus(identity, sessionId)).isInstanceOf(IllegalStateException.class)
                .hasCauseInstanceOf(IllegalArgumentException.class);
        verify(redis, never()).execute(ArgumentMatchers.<RedisScript<String>>any(), anyList(), any(Object[].class));
        verifyNoInteractions(metrics);
    }

    private void authenticate() {
        var principal = mock(AuthenticatedUser.class);
        when(principal.getId()).thenReturn(USER);
        when(identity.getPrincipal()).thenReturn(principal);
    }

    private void concertExists() {
        var concert = mock(Concert.class);
        when(concert.getId()).thenReturn(CONCERT);
        when(concerts.findById(CONCERT)).thenReturn(Optional.of(concert));
    }

    private Map<Object, Object> ownedSession(String status) {
        authenticate();
        var fields = new HashMap<Object, Object>(Map.of("userId", Long.toString(USER),
                "concertId", Long.toString(CONCERT), "status", status, "ownerClientId", "original-tab"));
        when(redis.opsForHash()).thenReturn(hashes);
        when(hashes.entries(key)).thenReturn(fields);
        return fields;
    }

    private void replies(String result) {
        doReturn(result).when(redis).execute(ArgumentMatchers.<RedisScript<String>>any(), anyList(), any(Object[].class));
    }
}
