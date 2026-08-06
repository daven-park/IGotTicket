package com.ticketing.backend.domain.queue.infrastructure.redis;

import java.util.UUID;

public final class QueueRedisKeys {
    private static final String PREFIX = "queue";

    private QueueRedisKeys() {
    }

    /**
     * ZSET: 콘서트별 대기 세션 UUID를 입장 순서대로 보관한다.
     */
    public static String waiting(Long concertId) {
        return PREFIX + ":{" + concertId + "}:waiting";
    }

    /**
     * SET: 입장 권한(READY)을 받은 콘서트별 세션 UUID를 보관한다.
     */
    public static String active(Long concertId) {
        return PREFIX + ":{" + concertId + "}:active";
    }

    /**
     * HASH: 대기열 세션의 사용자·콘서트·상태·생성 시각과 현재 유효 admissionToken을 보관한다.
     */
    public static String session(UUID uuid) {
        return PREFIX + ":session:" + uuid;
    }

    /**
     * STRING with TTL: 입장 토큰으로 세션 UUID를 조회한다.
     */
    public static String token(String token) {
        return PREFIX + ":token:" + token;
    }

    /**
     * STRING: waiting ZSET score로 사용할 증가 순번
     */
    public static String sequence(Long concertId) {
        return PREFIX + ":{" + concertId + "}:sequence";
    }

    /**
     * STRING: 중복 입장을 막기 위한 현재 세션 UUID 인덱스
     */
    public static String userConcertSession(Long userId, Long concertId) {
        return PREFIX + ":{" + concertId + "}:user:" + userId + ":session";
    }
}
