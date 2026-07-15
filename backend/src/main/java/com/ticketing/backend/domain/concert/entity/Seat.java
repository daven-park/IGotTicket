package com.ticketing.backend.domain.concert.entity;

import jakarta.persistence.*;
import lombok.AccessLevel;
import lombok.Builder;
import lombok.Getter;
import lombok.NoArgsConstructor;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.jpa.domain.support.AuditingEntityListener;

import java.time.LocalDateTime;

@Entity
@Table(
    name = "seats",
    uniqueConstraints = @UniqueConstraint(columnNames = {"concert_id", "section", "seat_row", "seat_number"})
)
@EntityListeners(AuditingEntityListener.class)
@NoArgsConstructor(access = AccessLevel.PROTECTED)
@Getter
public class Seat {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "concert_id", nullable = false)
    private Concert concert;

    @Column(nullable = false, length = 10)
    private String section;

    @Column(name = "seat_row", nullable = false, length = 10)
    private String seatRow;

    @Column(name = "seat_number", nullable = false)
    private int seatNumber;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 10)
    private SeatGrade grade;

    @Column(nullable = false)
    private int price;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 10)
    private SeatStatus status;

    @CreatedDate
    @Column(nullable = false, updatable = false)
    private LocalDateTime createdAt;

    @LastModifiedDate
    @Column(nullable = false)
    private LocalDateTime updatedAt;

    @Column(name = "hold_user_id")
    private Long holdUserId;

    @Builder
    public Seat(Concert concert, String section, String seatRow, int seatNumber,
                SeatGrade grade, int price) {
        this.concert = concert;
        this.section = section;
        this.seatRow = seatRow;
        this.seatNumber = seatNumber;
        this.grade = grade;
        this.price = price;
        this.status = SeatStatus.AVAILABLE;
    }

    public void reserve() {
        if (this.status != SeatStatus.AVAILABLE) {
            throw new IllegalStateException("예약 불가능한 좌석입니다. 현재 상태: " + this.status);
        }
        this.status = SeatStatus.RESERVED;
    }

    public void confirm() {
        if (this.status != SeatStatus.AVAILABLE && this.status != SeatStatus.HOLD) {
            throw new IllegalStateException("예매 확정 불가능한 좌석입니다. 현재 상태: " + this.status);
        }
        this.status = SeatStatus.SOLD;
        this.holdUserId = null;
    }

    public void hold(Long userId){
        if (this.status != SeatStatus.AVAILABLE){
            throw new IllegalStateException("선점 불가능한 좌석입니다. 현재 상태: " + this.status);
        }
        this.status = SeatStatus.HOLD;
        this.holdUserId = userId;
    }

    public void release() {
        this.status = SeatStatus.AVAILABLE;
        this.holdUserId = null;
    }
}
