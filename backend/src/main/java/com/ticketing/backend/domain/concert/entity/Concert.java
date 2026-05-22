package com.ticketing.backend.domain.concert.entity;

import jakarta.persistence.*;
import lombok.Builder;
import lombok.Getter;
import lombok.NoArgsConstructor;
import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

import java.time.LocalDateTime;

@Entity
@Table(name = "concerts")
@NoArgsConstructor(access = lombok.AccessLevel.PROTECTED)
@Getter
public class Concert {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 200)
    private String title;

    @Column(nullable = false, length = 100)
    private String artist;

    @Column(nullable = false, length = 200)
    private String venue;

    @Column(nullable = false)
    private LocalDateTime concertDate;

    @Column(nullable = false)
    private int totalSeats;

    @Column(nullable = false)
    private int availableSeats;

    @Column(nullable = false)
    private int price;

    @Column(length = 500)
    private String imageUrl;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private ConcertStatus status;

    @CreationTimestamp
    @Column(nullable = false, updatable = false)
    private LocalDateTime createdAt;

    @UpdateTimestamp
    @Column(nullable = false)
    private LocalDateTime updatedAt;

    @Builder
    public Concert(String title, String artist, String venue, LocalDateTime concertDate,
                   int totalSeats, int availableSeats, int price, String imageUrl, ConcertStatus status) {
        this.title = title;
        this.artist = artist;
        this.venue = venue;
        this.concertDate = concertDate;
        this.totalSeats = totalSeats;
        this.availableSeats = availableSeats;
        this.price = price;
        this.imageUrl = imageUrl;
        this.status = status != null ? status : ConcertStatus.AVAILABLE;
    }

    public void decreaseAvailableSeats() {
        if (this.availableSeats <= 0) {
            throw new IllegalStateException("잔여 좌석이 없습니다.");
        }
        this.availableSeats--;
        if (this.availableSeats == 0) {
            this.status = ConcertStatus.SOLD_OUT;
        }
    }

    public void increaseAvailableSeats() {
        this.availableSeats++;
        if (this.status == ConcertStatus.SOLD_OUT) {
            this.status = ConcertStatus.AVAILABLE;
        }
    }

    public void update(String title, String artist, String venue, LocalDateTime concertDate,
                       int totalSeats, int availableSeats, int price, String imageUrl, ConcertStatus status) {
        this.title = title;
        this.artist = artist;
        this.venue = venue;
        this.concertDate = concertDate;
        this.totalSeats = totalSeats;
        this.availableSeats = availableSeats;
        this.price = price;
        this.imageUrl = imageUrl;
        this.status = status != null ? status : ConcertStatus.AVAILABLE;
    }
}
