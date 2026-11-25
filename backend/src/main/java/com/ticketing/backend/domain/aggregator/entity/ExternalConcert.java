package com.ticketing.backend.domain.aggregator.entity;

import com.ticketing.backend.domain.aggregator.collector.ScrapedConcert;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;
import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

import java.time.LocalDate;
import java.time.LocalDateTime;

/** A concert listed on an external ticket site. Read-only for users; never bookable here. */
@Entity
@Table(name = "external_concerts")
@NoArgsConstructor(access = AccessLevel.PROTECTED)
@Getter
public class ExternalConcert {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private ConcertSource source;

    @Column(nullable = false, length = 50)
    private String externalId;

    @Column(nullable = false, length = 300)
    private String title;

    @Column(length = 200)
    private String venue;

    @Column(nullable = false)
    private LocalDate startDate;

    @Column(nullable = false)
    private LocalDate endDate;

    @Column(length = 500)
    private String posterUrl;

    @Column(nullable = false, length = 500)
    private String detailUrl;

    @Column(nullable = false)
    private LocalDateTime lastSeenAt;

    @CreationTimestamp
    @Column(nullable = false, updatable = false)
    private LocalDateTime createdAt;

    @UpdateTimestamp
    @Column(nullable = false)
    private LocalDateTime updatedAt;

    private ExternalConcert(ConcertSource source, String externalId) {
        this.source = source;
        this.externalId = externalId;
    }

    public static ExternalConcert create(ScrapedConcert scraped, LocalDateTime seenAt) {
        if (scraped.source() == ConcertSource.INTERNAL) {
            throw new IllegalArgumentException("INTERNAL 공연은 외부 공연으로 저장하지 않습니다.");
        }
        ExternalConcert concert = new ExternalConcert(scraped.source(), scraped.externalId());
        concert.apply(scraped, seenAt);
        return concert;
    }

    public void refresh(ScrapedConcert scraped, LocalDateTime seenAt) {
        boolean sameListing = scraped.source() == source && scraped.externalId().equals(externalId);
        if (!sameListing) {
            throw new IllegalArgumentException("다른 출처나 외부 ID로 갱신할 수 없습니다.");
        }
        apply(scraped, seenAt);
    }

    private void apply(ScrapedConcert scraped, LocalDateTime seenAt) {
        this.title = scraped.title();
        this.venue = scraped.venue();
        this.startDate = scraped.startDate();
        this.endDate = scraped.endDate();
        this.posterUrl = scraped.posterUrl();
        this.detailUrl = scraped.detailUrl();
        this.lastSeenAt = seenAt;
    }
}
