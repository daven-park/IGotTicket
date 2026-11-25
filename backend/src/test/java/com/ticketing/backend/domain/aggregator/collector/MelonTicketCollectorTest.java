package com.ticketing.backend.domain.aggregator.collector;

import com.ticketing.backend.domain.aggregator.entity.ConcertSource;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

import java.io.IOException;

import static com.ticketing.backend.domain.aggregator.collector.MelonTicketParserTest.fixture;
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

class MelonTicketCollectorTest {

    private final PageFetcher fetcher = mock(PageFetcher.class);
    private final RequestPacer pacer = mock(RequestPacer.class);
    private final MelonTicketCollector collector = new MelonTicketCollector(fetcher, pacer, new MelonTicketParser());

    @Test
    @DisplayName("AGG-06 멜론은 출처 MELON_TICKET을 담당한다")
    void source_isMelonTicket() {
        assertThat(collector.source()).isEqualTo(ConcertSource.MELON_TICKET);
    }

    @Test
    @DisplayName("AGG-06 maxPages와 관계없이 콘서트 목록을 pacer 뒤 1회 요청한다")
    void collect_requestsListOnceAfterPacer() throws IOException {
        given(fetcher.fetch(anyString())).willReturn(fixture("aggregator/melon-prod-list.json"));

        assertThat(collector.collect(5)).hasSize(2);

        InOrder order = inOrder(pacer, fetcher);
        order.verify(pacer).awaitTurn();
        order.verify(fetcher).fetch(MelonTicketCollector.LIST_URL);
        verify(fetcher, times(1)).fetch(anyString());
        assertThat(MelonTicketCollector.LIST_URL)
                .startsWith("https://ticket.melon.com/performance/ajax/prodList.json?")
                .contains("perfGenreCode=GENRE_CON_ALL");
    }
}
