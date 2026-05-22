package com.ticketing.backend.domain.concert.service;

import com.ticketing.backend.domain.concert.dto.ConcertCreateRequest;
import com.ticketing.backend.domain.concert.dto.ConcertResponse;
import com.ticketing.backend.domain.concert.dto.ConcertUpdateRequest;
import com.ticketing.backend.domain.concert.dto.SeatResponse;
import com.ticketing.backend.domain.concert.entity.Concert;
import com.ticketing.backend.domain.concert.entity.ConcertStatus;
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

import java.util.List;

@Service
@RequiredArgsConstructor
@Transactional(readOnly = true)
public class ConcertService {

    private final ConcertRepository concertRepository;
    private final SeatRepository seatRepository;

    public PageResponse<ConcertResponse> getConcerts(String search, int page, int size) {
        Pageable pageable = PageRequest.of(page, size, Sort.by(Sort.Direction.ASC, "concertDate"));

        Page<Concert> concertPage;
        if (StringUtils.hasText(search)) {
            concertPage = concertRepository.findByTitleContainingIgnoreCaseOrArtistContainingIgnoreCase(
                    search.trim(),
                    search.trim(),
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
        validateSeatCounts(request.totalSeats(), request.availableSeats());

        Concert concert = Concert.builder()
                .title(request.title().trim())
                .artist(request.artist().trim())
                .venue(request.venue().trim())
                .concertDate(request.concertDate())
                .totalSeats(request.totalSeats())
                .availableSeats(request.availableSeats())
                .price(request.price())
                .imageUrl(request.imageUrl())
                .status(request.status() == null ? ConcertStatus.AVAILABLE : request.status())
                .build();

        return ConcertResponse.from(concertRepository.save(concert));
    }

    @Transactional
    public ConcertResponse updateConcert(Long concertId, ConcertUpdateRequest request) {
        validateSeatCounts(request.totalSeats(), request.availableSeats());

        Concert concert = findConcert(concertId);
        concert.update(
                request.title().trim(),
                request.artist().trim(),
                request.venue().trim(),
                request.concertDate(),
                request.totalSeats(),
                request.availableSeats(),
                request.price(),
                request.imageUrl(),
                request.status()
        );

        return ConcertResponse.from(concert);
    }

    @Transactional
    public void deleteConcert(Long concertId) {
        Concert concert = findConcert(concertId);
        seatRepository.deleteByConcertId(concertId);
        concertRepository.delete(concert);
    }

    private Concert findConcert(Long concertId) {
        return concertRepository.findById(concertId)
                .orElseThrow(() -> new EntityNotFoundException("콘서트를 찾을 수 없습니다. id=" + concertId));
    }

    private void validateSeatCounts(int totalSeats, int availableSeats) {
        if (availableSeats > totalSeats) {
            throw new IllegalArgumentException("availableSeats는 totalSeats보다 클 수 없습니다.");
        }
    }
}
