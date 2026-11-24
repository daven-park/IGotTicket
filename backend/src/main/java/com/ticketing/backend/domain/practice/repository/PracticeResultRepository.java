package com.ticketing.backend.domain.practice.repository;

import com.ticketing.backend.domain.practice.entity.PracticeResult;
import org.springframework.data.jpa.repository.JpaRepository;
import java.time.LocalDateTime;

public interface PracticeResultRepository extends JpaRepository<PracticeResult, Long> {
    long countByUserIdAndCreatedAtGreaterThanEqual(Long userId, LocalDateTime cutoff);
}
