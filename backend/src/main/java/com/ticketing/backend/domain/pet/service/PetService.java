package com.ticketing.backend.domain.pet.service;

import com.ticketing.backend.domain.pet.dto.PetCollectResponse;
import com.ticketing.backend.domain.pet.dto.PetCollectResponse.Reward;
import com.ticketing.backend.domain.pet.dto.PetFeedResponse;
import com.ticketing.backend.domain.pet.dto.PetState;
import com.ticketing.backend.domain.pet.entity.Pet;
import com.ticketing.backend.domain.pet.entity.PetItem;
import com.ticketing.backend.domain.pet.entity.PetPurchase;
import com.ticketing.backend.domain.pet.entity.PetSpecies;
import com.ticketing.backend.domain.pet.repository.PetPurchaseRepository;
import com.ticketing.backend.domain.pet.repository.PetRepository;
import com.ticketing.backend.domain.point.entity.PointSourceType;
import com.ticketing.backend.domain.point.repository.PointLedgerRepository;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.temporal.ChronoUnit;
import java.util.UUID;

import static com.ticketing.backend.domain.point.entity.PointSourceType.PET_IDLE;
import static com.ticketing.backend.domain.point.entity.PointSourceType.PET_SPEND;
import static org.springframework.http.HttpStatus.CONFLICT;
import static org.springframework.http.HttpStatus.NOT_FOUND;

@Service
@Transactional(readOnly = true)
public class PetService {

    private static final ZoneId SEOUL = ZoneId.of("Asia/Seoul");
    private static final int DAILY_CAP = 12;
    private static final int MAX_IDLE_HOURS = 8;
    private static final int POINTS_PER_HOUR = 2;
    private static final int XP_PER_HOUR = 5;

    private final PetRepository pets;
    private final PetPurchaseRepository purchases;
    private final PointLedgerRepository ledger;
    private final Clock clock;

    public PetService(PetRepository pets, PetPurchaseRepository purchases, PointLedgerRepository ledger,
                      @Qualifier("pointsClock") Clock clock) {
        this.pets = pets;
        this.purchases = purchases;
        this.ledger = ledger;
        this.clock = clock;
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public PetState get(long userId) {
        return state(userId, pets.findById(userId).orElse(null), now());
    }

    @Transactional
    public Adoption adopt(long userId, PetSpecies species) {
        ledger.lockUser(userId);
        Instant at = now();
        var existing = pets.findById(userId);
        if (existing.isPresent()) {
            Pet pet = existing.get();
            if (pet.getSpecies() != species) {
                throw new PetException(CONFLICT, "PET_ALREADY_ADOPTED", "이미 다른 종류의 펫을 입양했습니다.");
            }
            return new Adoption(state(userId, pet, at), false);
        }
        Pet pet = pets.save(Pet.builder().userId(userId).species(species).at(at).build());
        return new Adoption(state(userId, pet, at), true);
    }

    @Transactional
    public PetFeedResponse feed(long userId, PetItem item, UUID requestId) {
        ledger.lockUser(userId);
        Instant at = now();
        Pet pet = pets.findById(userId).orElseThrow(
                () -> new PetException(NOT_FOUND, "PET_NOT_FOUND", "펫을 먼저 입양해주세요."));
        var existing = purchases.findByUserIdAndRequestId(userId, requestId);
        if (existing.isPresent()) {
            PetPurchase purchase = existing.get();
            if (purchase.getItemId() != item) {
                throw new PetException(CONFLICT, "PET_REQUEST_CONFLICT", "같은 요청 ID로 다른 아이템을 구매할 수 없습니다.");
            }
            return PetFeedResponse.from(state(userId, pet, at), purchase);
        }

        boolean decoration = item.getKind() == PetItem.Kind.DECORATION;
        if (decoration && pet.getDecorationId() == item) {
            throw new PetException(CONFLICT, "PET_ITEM_ALREADY_OWNED", "이미 장착한 꾸미기 아이템입니다.");
        }
        if (totals(userId, at).getBalance() < item.getPrice()) {
            throw new PetException(CONFLICT, "PET_INSUFFICIENT_POINTS", "포인트가 부족합니다.");
        }

        PetPurchase purchase = purchases.save(PetPurchase.builder()
                .userId(userId).requestId(requestId).item(item).at(at).build());
        if (decoration) {
            pet.equip(item);
        } else {
            pet.gainXp(purchase.getXpGained());
        }
        writeLedger(userId, -purchase.getPointsSpent(), PET_SPEND, "pet-spend:" + purchase.getId(), at);
        return PetFeedResponse.from(state(userId, pet, at), purchase);
    }

    @Transactional
    public PetCollectResponse collect(long userId) {
        ledger.lockUser(userId);
        Instant at = now();
        Pet pet = pets.findById(userId).orElse(null);
        if (pet == null) {
            return new PetCollectResponse(state(userId, null, at), new Reward(0, 0, 0));
        }

        Instant previous = pet.getLastSeenAt();
        int hours = Math.clamp(Duration.between(previous, at).toHours(), 0, MAX_IDLE_HOURS);
        var totals = totals(userId, at);
        int points = (int) Math.min(POINTS_PER_HOUR * hours, Math.max(0, DAILY_CAP - totals.getIdlePoints()));
        int xp = XP_PER_HOUR * hours;
        pet.gainXp(xp);
        pet.recordPresence(at);
        if (points > 0) {
            long previousMicros = ChronoUnit.MICROS.between(Instant.EPOCH, previous);
            writeLedger(userId, points, PET_IDLE, "pet-idle:" + userId + ":" + previousMicros, at);
        }
        PetState state = PetState.from(pet, totals.getBalance() + points, totals.getIdlePoints() + points, DAILY_CAP);
        return new PetCollectResponse(state, new Reward(hours, points, xp));
    }

    private void writeLedger(long userId, int amount, PointSourceType source, String key, Instant at) {
        if (ledger.insertGrant(userId, amount, source.name(), key, at) != 1) {
            throw new IllegalStateException("Pet ledger entry was not inserted");
        }
    }

    private PetState state(long userId, Pet pet, Instant at) {
        var totals = totals(userId, at);
        return PetState.from(pet, totals.getBalance(), totals.getIdlePoints(), DAILY_CAP);
    }

    private PetRepository.LedgerTotals totals(long userId, Instant at) {
        var date = at.atZone(SEOUL).toLocalDate();
        return pets.ledgerTotals(userId, date.atStartOfDay(SEOUL).toInstant(),
                date.plusDays(1).atStartOfDay(SEOUL).toInstant());
    }

    private Instant now() {
        return clock.instant().truncatedTo(ChronoUnit.MICROS);
    }

    public record Adoption(PetState state, boolean created) {}
}
