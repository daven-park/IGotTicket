package com.ticketing.backend.domain.user.repository;

import com.ticketing.backend.domain.user.entity.User;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import com.ticketing.backend.domain.practice.service.RankingNames;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import java.util.Optional;

@Repository
public interface UserRepository extends JpaRepository<User, Long>, RankingNames {
    interface PublicName {
        Long getId();
        String getName();
    }

    List<PublicName> findByIdIn(List<Long> ids);

    default Map<Long, String> publicNames(List<Long> ids) {
        return findByIdIn(ids).stream().collect(Collectors.toMap(PublicName::getId, PublicName::getName));
    }

    Optional<User> findByEmail(String email);
    boolean existsByEmail(String email);
}
