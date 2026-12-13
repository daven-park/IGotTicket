package com.ticketing.backend.domain.pet.repository;

import com.ticketing.backend.domain.pet.entity.PetPurchase;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.Optional;
import java.util.UUID;

public interface PetPurchaseRepository extends JpaRepository<PetPurchase, Long> {

    Optional<PetPurchase> findByUserIdAndRequestId(long userId, UUID requestId);
}
