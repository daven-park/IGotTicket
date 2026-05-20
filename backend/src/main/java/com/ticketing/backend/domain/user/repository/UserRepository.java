package com.ticketing.backend.domain.user.repository;

import com.ticketing.backend.domain.user.entity.User;
import org.springframework.data.jpa.repository.JpaRepository;

import java.math.BigInteger;
import java.util.Optional;

public interface UserRepository extends JpaRepository<User, BigInteger> {
    Optional<User> findByEmail(String email);
    boolean existsByEmail(String email);
}
