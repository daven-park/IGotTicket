package com.ticketing.backend.domain.practice.repository;

import com.ticketing.backend.domain.practice.entity.PracticeBest;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import java.util.Optional;

public interface PracticeBestRepository extends JpaRepository<PracticeBest, Long> {
    Optional<PracticeBest> findByUserIdAndModeAndSiteIdAndVenueId(Long userId, String mode, String siteId, String venueId);

    // 아직 최고 기록 행이 없는 첫 제출도 동일 사용자 단위로 직렬화한다.
    @Query(value = "SELECT 1 FROM pg_advisory_xact_lock(:userId)", nativeQuery = true)
    int lockUser(@Param("userId") Long userId);
}
