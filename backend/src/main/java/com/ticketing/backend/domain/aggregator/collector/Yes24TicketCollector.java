package com.ticketing.backend.domain.aggregator.collector;

import com.ticketing.backend.domain.aggregator.collector.Yes24TicketParser.Yes24Page;
import com.ticketing.backend.domain.aggregator.entity.ConcertSource;
import lombok.RequiredArgsConstructor;

import java.util.ArrayList;
import java.util.List;

/**
 * YES24 concert list (genre 15456 = all concerts), read page by page (AGG-06).
 * Paging ends on a page with no listings or once the reported total is covered, never because a page's
 * listings were all invalid. A structure error on any page propagates, so no partial result is synced.
 */
@RequiredArgsConstructor
public class Yes24TicketCollector implements ConcertSourceCollector {

    private static final int PAGE_SIZE = 20;
    private static final String LIST_URL = "https://ticket.yes24.com/New/Genre/Ajax/GenreList_Data.aspx"
            + "?genre=15456&sort=3&area=&genretype=1&pPageSize=" + PAGE_SIZE + "&pCurPage=";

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
            Yes24Page result = parser.parse(fetcher.fetch(pageUrl(page)));
            concerts.addAll(result.concerts());
            if (isLastPage(page, result)) {
                break;
            }
        }
        return concerts;
    }

    private static boolean isLastPage(int page, Yes24Page result) {
        return result.listingCount() == 0 || (long) page * PAGE_SIZE >= result.totalCount();
    }
}
