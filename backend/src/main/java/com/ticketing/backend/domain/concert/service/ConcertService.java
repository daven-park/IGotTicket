package com.ticketing.backend.domain.concert.service;

import com.ticketing.backend.domain.booking.repository.BookingRepository;
import com.ticketing.backend.domain.concert.dto.ConcertCreateRequest;
import com.ticketing.backend.domain.concert.dto.ConcertResponse;
import com.ticketing.backend.domain.concert.dto.ConcertUpdateRequest;
import com.ticketing.backend.domain.concert.dto.SeatPlanRequest;
import com.ticketing.backend.domain.concert.dto.SeatResponse;
import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.entity.Seat;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.concert.repository.SeatRepository;
import com.ticketing.backend.global.response.PageResponse;
import jakarta.persistence.EntityNotFoundException;
import lombok.RequiredArgsConstructor;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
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

    public PageResponse<ConcertResponse> getConcerts(String search, int page, int size) {
        Pageable pageable = PageRequest.of(page, size, Sort.by(Sort.Direction.ASC, "concertDate"));

        Page<Concert> concertPage;
        if (StringUtils.hasText(search)) {
            String trimmedSearch = search.trim();
            concertPage = concertRepository.findByTitleContainingIgnoreCaseOrArtistContainingIgnoreCase(
                    trimmedSearch,
                    trimmedSearch,
                    pageable
            );
        } else {
            concertPage = concertRepository.findAll(pageable);
        }

        Page<ConcertResponse> responsePage = concertPage.map(ConcertResponse::from);
        return PageResponse.from(responsePage);
    }

    public ConcertResponse getConcert(Long concertId) {
        Concert concert = findConcert(concertId);
        return ConcertResponse.from(concert);
    }

    public List<SeatResponse> getSeats(Long concertId) {
        findConcert(concertId);
        return seatRepository.findByConcertIdOrderBySectionAscSeatRowAscSeatNumberAsc(concertId)
                .stream()
                .map(SeatResponse::from)
                .toList();
    }

    @Transactional
    public ConcertResponse createConcert(ConcertCreateRequest request) {
        validateSeatPlanConsistency(request.totalSeats(), request.availableSeats(), request.seatPlans());

        Concert concert = Concert.builder()
                .title(request.title().trim())
                .artist(request.artist().trim())
                .venue(request.venue().trim())
                .concertDate(request.concertDate())
                .totalSeats(request.totalSeats())
                .availableSeats(request.availableSeats())
                .price(request.price())
                .imageUrl(request.imageUrl())
                .status(request.status())
                .build();

        List<Seat> seats = createSeats(concert, request.seatPlans());
        concert.replaceSeats(seats);

        return ConcertResponse.from(concertRepository.save(concert));
    }

    @Transactional
    public ConcertResponse updateConcert(Long concertId, ConcertUpdateRequest request) {
        validateSeatPlanConsistency(request.totalSeats(), request.availableSeats(), request.seatPlans());

        Concert concert = findConcert(concertId);
        if (bookingRepository.existsByConcertId(concertId)) {
            throw new IllegalArgumentException("예매 이력이 있는 콘서트는 좌석 구성을 변경할 수 없습니다.");
        }

        concert.update(request);
        List<Seat> seats = createSeats(concert, request.seatPlans());
        concert.replaceSeats(seats);

        return ConcertResponse.from(concert);
    }

    @Transactional
    public void deleteConcert(Long concertId) {
        Concert concert = findConcert(concertId);
        concertRepository.delete(concert);
    }

    private Concert findConcert(Long concertId) {
        return concertRepository.findById(concertId)
                .orElseThrow(() -> new EntityNotFoundException("콘서트를 찾을 수 없습니다. id=" + concertId));
    }

    private void validateSeatPlanConsistency(int totalSeats, int availableSeats, List<SeatPlanRequest> seatPlans) {
        if (availableSeats > totalSeats) {
            throw new IllegalArgumentException("availableSeats는 totalSeats보다 클 수 없습니다.");
        }
        if (availableSeats != totalSeats) {
            throw new IllegalArgumentException("좌석 자동 생성 방식에서는 availableSeats와 totalSeats가 같아야 합니다.");
        }
        int planSeatCount = seatPlans.stream()
                .mapToInt(SeatPlanRequest::seatCount)
                .sum();
        if (planSeatCount != totalSeats) {
            throw new IllegalArgumentException("seatPlans의 총 좌석 수 합계가 totalSeats와 일치해야 합니다.");
        }

        Set<String> sections = new HashSet<>();
        for (SeatPlanRequest seatPlan : seatPlans) {
            String normalizedSection = seatPlan.section().trim().toUpperCase();
            if (!sections.add(normalizedSection)) {
                throw new IllegalArgumentException("section 값은 중복될 수 없습니다. section=" + seatPlan.section());
            }
        }
    }

    private List<Seat> createSeats(Concert concert, List<SeatPlanRequest> seatPlans) {
        List<Seat> seats = new ArrayList<>();
        for (SeatPlanRequest seatPlan : seatPlans) {
            String section = seatPlan.section().trim();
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
