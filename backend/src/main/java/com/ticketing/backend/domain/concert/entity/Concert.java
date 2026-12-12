package com.ticketing.backend.domain.concert.entity;

import com.ticketing.backend.domain.concert.dto.ConcertUpdateRequest;
import jakarta.persistence.*;
import lombok.Builder;
import lombok.Getter;
import lombok.NoArgsConstructor;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.jpa.domain.support.AuditingEntityListener;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "concerts")
@EntityListeners(AuditingEntityListener.class)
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

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private ConcertKind kind;

    @OneToMany(mappedBy = "concert", cascade = CascadeType.ALL, orphanRemoval = true)
    private final List<Seat> seats = new ArrayList<>();

    @CreatedDate
    @Column(nullable = false, updatable = false)
    private LocalDateTime createdAt;

    @LastModifiedDate
    @Column(nullable = false)
    private LocalDateTime updatedAt;

    @Builder
    public Concert(String title, String artist, String venue, LocalDateTime concertDate,
                   int totalSeats, int availableSeats, int price, String imageUrl, ConcertStatus status,
                   ConcertKind kind) {
        this.title = title;
        this.artist = artist;
        this.venue = venue;
        this.concertDate = concertDate;
        this.totalSeats = totalSeats;
        this.availableSeats = availableSeats;
        this.price = price;
        this.imageUrl = imageUrl;
        this.status = status != null ? status : ConcertStatus.AVAILABLE;
        this.kind = kind != null ? kind : ConcertKind.NORMAL;
    }

    public void update(ConcertUpdateRequest request, int totalSeats, int availableSeats) {
        this.title = request.title().trim();
        this.artist = request.artist().trim();
        this.venue = request.venue().trim();
        this.concertDate = request.concertDate();
        this.totalSeats = totalSeats;
        this.availableSeats = availableSeats;
        this.price = request.price();
        this.imageUrl = request.imageUrl();
        this.status = request.status() != null ? request.status() : ConcertStatus.AVAILABLE;
    }

    public void replaceSeats(List<Seat> newSeats) {
        this.seats.clear();
        this.seats.addAll(newSeats);
    }
}
