package com.ticketing.backend.domain.concert.service;

import com.ticketing.backend.domain.concert.entity.Seat;
import com.ticketing.backend.domain.concert.entity.SeatStatus;
import com.ticketing.backend.domain.concert.repository.SeatRepository;
import com.ticketing.backend.global.exception.BookingConflictException;
import jakarta.persistence.EntityNotFoundException;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@RequiredArgsConstructor
@Transactional(readOnly = true)
public class SeatService {

    private final SeatRepository seatRepository;

    @Transactional
    public Seat lockAvailableSeat(Long concertId, Long seatId) {
        Seat seat = seatRepository.findByIdForUpdate(seatId)
                .orElseThrow(() -> new EntityNotFoundException("좌석을 찾을 수 없습니다. id=" + seatId));

        if (!seat.getConcert().getId().equals(concertId)) {
            throw new IllegalArgumentException("선택한 좌석이 해당 콘서트에 속하지 않습니다.");
        }

        if (seat.getStatus() != SeatStatus.AVAILABLE) {
            throw new BookingConflictException("이미 예약된 좌석입니다. 현재 상태: " + seat.getStatus());
        }

        return seat;
    }
}
