package com.ticketing.backend.domain.aggregator.collector;

import com.ticketing.backend.domain.aggregator.entity.ConcertSource;
import lombok.RequiredArgsConstructor;

import java.util.List;

/** Melon Ticket concert list. The JSON endpoint returns the whole list in one response (AGG-06). */
@RequiredArgsConstructor
public class MelonTicketCollector implements ConcertSourceCollector {

    static final String LIST_URL = "https://ticket.melon.com/performance/ajax/prodList.json"
            + "?commCode=&sortType=HIT&perfGenreCode=GENRE_CON_ALL&perfThemeCode=&filterCode=FILTER_ALL&v=1";

    private final PageFetcher fetcher;
    private final RequestPacer pacer;
    private final MelonTicketParser parser;

    @Override
    public ConcertSource source() {
        return ConcertSource.MELON_TICKET;
    }

    /** maxPages is ignored: the endpoint has no paging. */
    @Override
    public List<ScrapedConcert> collect(int maxPages) {
        pacer.awaitTurn();
        return parser.parse(fetcher.fetch(LIST_URL));
    }
}
