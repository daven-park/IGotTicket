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

class Yes24TicketCollectorTest {

    private final PageFetcher fetcher = mock(PageFetcher.class);
    private final RequestPacer pacer = mock(RequestPacer.class);
    private final Yes24TicketCollector collector = new Yes24TicketCollector(fetcher, pacer, new Yes24TicketParser());

    @Test
    @DisplayName("AGG-06 YES24는 출처 YES24를 담당한다")
    void source_isYes24() {
        assertThat(collector.source()).isEqualTo(ConcertSource.YES24);
    }

    @Test
    @DisplayName("AGG-06 항목이 없는 페이지를 만나면 순회를 멈춘다")
    void collect_stopsAtEmptyPage() throws IOException {
        given(fetcher.fetch(Yes24TicketCollector.pageUrl(1))).willReturn(fixture("aggregator/yes24-genre-list.html"));
        given(fetcher.fetch(Yes24TicketCollector.pageUrl(2))).willReturn(fixture("aggregator/yes24-empty-page.html"));

        assertThat(collector.collect(3)).hasSize(3);

        InOrder order = inOrder(pacer, fetcher);
        order.verify(pacer).awaitTurn();
        order.verify(fetcher).fetch(Yes24TicketCollector.pageUrl(1));
        order.verify(pacer).awaitTurn();
        order.verify(fetcher).fetch(Yes24TicketCollector.pageUrl(2));
        verify(fetcher, times(2)).fetch(anyString());
    }

    @Test
    @DisplayName("AGG-06 maxPages까지만 요청한다")
    void collect_stopsAtMaxPages() throws IOException {
        given(fetcher.fetch(anyString())).willReturn(fixture("aggregator/yes24-genre-list.html"));

        assertThat(collector.collect(2)).hasSize(6);

        verify(pacer, times(2)).awaitTurn();
        verify(fetcher).fetch(Yes24TicketCollector.pageUrl(1));
        verify(fetcher).fetch(Yes24TicketCollector.pageUrl(2));
        verify(fetcher, times(2)).fetch(anyString());
    }

    @Test
    @DisplayName("AGG-06 페이지 URL은 콘서트 전체 장르와 페이지 번호를 담는다")
    void pageUrl_containsGenreAndPage() {
        assertThat(Yes24TicketCollector.pageUrl(4))
                .startsWith("https://ticket.yes24.com/New/Genre/Ajax/GenreList_Data.aspx?")
                .contains("genre=15456")
                .contains("pCurPage=4");
    }
}
