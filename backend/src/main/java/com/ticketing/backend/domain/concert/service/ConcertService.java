package com.ticketing.backend.domain.concert.service;

import com.ticketing.backend.domain.booking.repository.BookingRepository;
import com.ticketing.backend.domain.concert.dto.ConcertCreateRequest;
import com.ticketing.backend.domain.concert.dto.ConcertResponse;
import com.ticketing.backend.domain.concert.dto.ConcertUpdateRequest;
import com.ticketing.backend.domain.concert.dto.SeatPlanRequest;
import com.ticketing.backend.domain.concert.dto.SeatResponse;
import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.entity.ConcertKind;
import com.ticketing.backend.domain.concert.entity.ConcertStatus;
import com.ticketing.backend.domain.concert.entity.Seat;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.concert.repository.SeatRepository;
import com.ticketing.backend.domain.real.repository.RealRoomRepository;
import com.ticketing.backend.global.exception.ConcertUpdateNotAllowedException;
import com.ticketing.backend.global.response.PageResponse;
import com.ticketing.backend.global.security.AuthenticatedUser;
import jakarta.persistence.EntityNotFoundException;
import lombok.RequiredArgsConstructor;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

@Service
@RequiredArgsConstructor
@Transactional(readOnly = true)
public class ConcertService {

    private final BookingRepository bookingRepository;
    private final ConcertRepository concertRepository;
    private final SeatRepository seatRepository;
    private final RealRoomRepository realRoomRepository;

    public PageResponse<ConcertResponse> getConcerts(String search, int page, int size) {
        Pageable pageable = PageRequest.of(page, size, Sort.by(Sort.Direction.ASC, "concertDate"));

        Page<Concert> concertPage;
        if (StringUtils.hasText(search)) {
            String trimmedSearch = search.trim();
            concertPage = concertRepository.findByKindAndTitleContainingIgnoreCaseOrKindAndArtistContainingIgnoreCase(
                    ConcertKind.NORMAL, trimmedSearch, ConcertKind.NORMAL, trimmedSearch, pageable
            );
        } else {
            concertPage = concertRepository.findByKind(ConcertKind.NORMAL, pageable);
        }

        Page<ConcertResponse> responsePage = concertPage.map(ConcertResponse::from);
        return PageResponse.from(responsePage);
    }

    public ConcertResponse getConcert(Long concertId) {
        Concert concert = findVisibleConcert(concertId);
        return ConcertResponse.from(concert);
    }

    public List<SeatResponse> getSeats(Long concertId) {
        findVisibleConcert(concertId);
        return seatRepository.findByConcertIdOrderBySectionAscSeatRowAscSeatNumberAsc(concertId)
                .stream()
                .map(SeatResponse::from)
                .toList();
    }

    @Transactional
    public ConcertResponse createConcert(ConcertCreateRequest request) {
        return createConcert(request, ConcertKind.NORMAL);
    }

    @Transactional
    public ConcertResponse createConcert(ConcertCreateRequest request, ConcertKind kind) {
        validateAdminManagedStatus(request.status());
        int totalSeats = validateSeatPlanConsistency(request.seatPlans());

        Concert concert = Concert.builder()
                .title(request.title().trim())
                .artist(request.artist().trim())
                .venue(request.venue().trim())
                .concertDate(request.concertDate())
                .totalSeats(totalSeats)
                .availableSeats(totalSeats)
                .price(request.price())
                .imageUrl(request.imageUrl())
                .status(request.status())
                .kind(kind)
                .build();

        List<Seat> seats = createSeats(concert, request.seatPlans());
        concert.replaceSeats(seats);

        return ConcertResponse.from(concertRepository.save(concert));
    }

    @Transactional
    public ConcertResponse updateConcert(Long concertId, ConcertUpdateRequest request) {
        validateAdminManagedStatus(request.status());
        int totalSeats = validateSeatPlanConsistency(request.seatPlans());

        Concert concert = findConcert(concertId);
        if (bookingRepository.existsByConcertId(concertId)) {
            throw new ConcertUpdateNotAllowedException("예매 이력이 있는 콘서트는 좌석 구성을 변경할 수 없습니다.");
        }

        concert.replaceSeats(List.of());
        // Flush orphan deletes before inserting seats that reuse the same positions.
        seatRepository.flush();
        concert.update(request, totalSeats, totalSeats);
        concert.replaceSeats(createSeats(concert, request.seatPlans()));

        return ConcertResponse.from(concert);
    }

    @Transactional
    public void deleteConcert(Long concertId) {
        Concert concert = findConcert(concertId);
        concertRepository.delete(concert);
    }

    private Concert findVisibleConcert(Long concertId) {
        Concert concert = findConcert(concertId);
        if (concert.getKind() == ConcertKind.REAL) {
            Authentication caller = SecurityContextHolder.getContext().getAuthentication();
            if (caller == null || !caller.isAuthenticated()
                    || !(caller.getPrincipal() instanceof AuthenticatedUser user)
                    || !realRoomRepository.existsByConcertIdAndUserId(concertId, user.getId())) {
                throw concertNotFound(concertId);
            }
        }
        return concert;
    }

    private Concert findConcert(Long concertId) {
        return concertRepository.findById(concertId).orElseThrow(() -> concertNotFound(concertId));
    }

    private EntityNotFoundException concertNotFound(Long concertId) {
        return new EntityNotFoundException("콘서트를 찾을 수 없습니다. id=" + concertId);
    }

    private int validateSeatPlanConsistency(List<SeatPlanRequest> seatPlans) {
        int planSeatCount = seatPlans.stream()
                .mapToInt(SeatPlanRequest::seatCount)
                .sum();

        Set<String> sections = new HashSet<>();
        for (SeatPlanRequest seatPlan : seatPlans) {
            String normalizedSection = seatPlan.section().trim().toUpperCase();
            if (!sections.add(normalizedSection)) {
                throw new IllegalArgumentException("section 값은 중복될 수 없습니다. section=" + seatPlan.section());
            }
        }
        return planSeatCount;
    }

    private void validateAdminManagedStatus(ConcertStatus status) {
        if (status == ConcertStatus.SOLD_OUT) {
            throw new IllegalArgumentException("SOLD_OUT 상태는 잔여 좌석이 0이 될 때 서버에서 자동 설정됩니다.");
        }
    }

    private List<Seat> createSeats(Concert concert, List<SeatPlanRequest> seatPlans) {
        List<Seat> seats = new ArrayList<>();
        for (SeatPlanRequest seatPlan : seatPlans) {
            String section = seatPlan.section().trim().toUpperCase();
            int seatCount = seatPlan.seatCount();
            int seatsPerRow = seatPlan.seatsPerRow();

            for (int i = 0; i < seatCount; i++) {
                int row = (i / seatsPerRow) + 1;
                int seatNumber = (i % seatsPerRow) + 1;

                seats.add(Seat.builder()
                        .concert(concert)
                        .section(section)
                        .seatRow(String.valueOf(row))
                        .seatNumber(seatNumber)
                        .grade(seatPlan.grade())
                        .price(seatPlan.price())
                        .build());
            }
        }
        return seats;
    }
}
