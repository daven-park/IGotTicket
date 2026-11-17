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
     * ZSET: WAITING 세션 UUID의 만료 시각(epoch millis)을 score로 보관한다.
     * Scheduler는 전체 waiting ZSET을 순회하지 않고 만료 후보만 조회한다.
     */
    public static String waitingExpiration(Long concertId) {
        return PREFIX + ":{" + concertId + "}:waiting:expires";
    }

    /**
     * ZSET: READY 세션 UUID의 만료 시각(epoch millis)을 score로 보관한다.
     */
    public static String readyExpiration(Long concertId) {
        return PREFIX + ":{" + concertId + "}:ready:expires";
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
     * STRING with 1 second TTL: 다중 scheduler 인스턴스에서도 콘서트별 admission rate를 공유한다.
     */
    public static String admissionRateWindow(Long concertId) {
        return PREFIX + ":{" + concertId + "}:admit:window";
    }

    /**
     * STRING: 중복 입장을 막기 위한 현재 세션 UUID 인덱스
     */
    public static String userConcertSession(Long userId, Long concertId) {
        return PREFIX + ":{" + concertId + "}:user:" + userId + ":session";
    }

    /**
     * STRING with short TTL: 예매 처리 중인 admission token의 단일 소비 claim이다.
     */
    public static String admissionClaim(String token) {
        return PREFIX + ":admission:claim:" + token;
    }
}
