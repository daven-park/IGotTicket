package com.ticketing.backend.domain.aggregator.collector;

import com.ticketing.backend.domain.aggregator.entity.ConcertSource;
import lombok.RequiredArgsConstructor;

import java.util.ArrayList;
import java.util.List;

/** YES24 concert list (genre 15456 = all concerts), read page by page until an empty page (AGG-06). */
@RequiredArgsConstructor
public class Yes24TicketCollector implements ConcertSourceCollector {

    private static final String LIST_URL = "https://ticket.yes24.com/New/Genre/Ajax/GenreList_Data.aspx"
            + "?genre=15456&sort=3&area=&genretype=1&pPageSize=20&pCurPage=";

    private final PageFetcher fetcher;
    private final RequestPacer pacer;
    private final Yes24TicketParser parser;

    static String pageUrl(int page) {
        return LIST_URL + page;
    }

    @Override
    public ConcertSource source() {
        return ConcertSource.YES24;
    }

    @Override
    public List<ScrapedConcert> collect(int maxPages) {
        List<ScrapedConcert> concerts = new ArrayList<>();
        for (int page = 1; page <= maxPages; page++) {
            pacer.awaitTurn();
            List<ScrapedConcert> pageConcerts = parser.parse(fetcher.fetch(pageUrl(page)));
            if (pageConcerts.isEmpty()) {
                break;
            }
            concerts.addAll(pageConcerts);
        }
        return concerts;
    }
}
