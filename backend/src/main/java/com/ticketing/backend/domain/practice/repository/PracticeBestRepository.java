package com.ticketing.backend.domain.practice.repository;

import com.ticketing.backend.domain.practice.entity.PracticeBest;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import java.util.Optional;
import java.util.List;
import java.time.LocalDateTime;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

public interface PracticeBestRepository extends JpaRepository<PracticeBest, Long> {
    Optional<PracticeBest> findByUserIdAndModeAndSiteIdAndVenueId(Long userId, String mode, String siteId, String venueId);

    List<PracticeBest> findAllByUserId(Long userId);

    List<PracticeBest> findByModeAndSiteIdAndVenueId(String mode, String siteId, String venueId, Pageable page);

    List<PracticeBest> findByModeAndSiteIdAndVenueIdAndUpdatedAtGreaterThanEqual(
            String mode, String siteId, String venueId, LocalDateTime since, Pageable page);

    default List<PracticeBest> findRanking(String mode, String siteId, String venueId, LocalDateTime since, int limit) {
        var order = Sort.by(Sort.Order.desc("reachedRound"), Sort.Order.asc("totalMs"), Sort.Order.asc("userId"));
        var page = PageRequest.of(0, limit, order);
        return since == null ? findByModeAndSiteIdAndVenueId(mode, siteId, venueId, page)
                : findByModeAndSiteIdAndVenueIdAndUpdatedAtGreaterThanEqual(mode, siteId, venueId, since, page);
    }

    // 아직 최고 기록 행이 없는 첫 제출도 동일 사용자 단위로 직렬화한다.
    @Query(value = "SELECT 1 FROM pg_advisory_xact_lock(:userId)", nativeQuery = true)
    int lockUser(@Param("userId") Long userId);
}
