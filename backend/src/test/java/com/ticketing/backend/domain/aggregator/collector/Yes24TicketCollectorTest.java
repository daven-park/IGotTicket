package com.ticketing.backend.domain.aggregator.collector;

import com.ticketing.backend.domain.aggregator.entity.ConcertSource;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

import java.io.IOException;

import static com.ticketing.backend.domain.aggregator.collector.MelonTicketParserTest.fixture;
import static com.ticketing.backend.domain.aggregator.collector.Yes24TicketParserTest.withTotal;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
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
    @DisplayName("AGG-06 페이지 × 20이 전체 건수 이상이면 다음 페이지를 요청하지 않는다")
    void collect_stopsWhenTotalCountReached() throws IOException {
        // fixture: ListTotalCnt=6, so page 1 already covers everything
        given(fetcher.fetch(Yes24TicketCollector.pageUrl(1))).willReturn(fixture("aggregator/yes24-genre-list.html"));

        assertThat(collector.collect(3)).hasSize(3);

        InOrder order = inOrder(pacer, fetcher);
        order.verify(pacer).awaitTurn();
        order.verify(fetcher).fetch(Yes24TicketCollector.pageUrl(1));
        verify(fetcher, times(1)).fetch(anyString());
    }

    @Test
    @DisplayName("AGG-06 원본 항목이 0개인 페이지를 만나면 멈춘다")
    void collect_stopsAtEmptyPage() throws IOException {
        given(fetcher.fetch(Yes24TicketCollector.pageUrl(1))).willReturn(withTotal(100, validListing(1)));
        given(fetcher.fetch(Yes24TicketCollector.pageUrl(2))).willReturn(fixture("aggregator/yes24-empty-page.html"));

        assertThat(collector.collect(3)).extracting(ScrapedConcert::externalId).containsExactly("1");

        InOrder order = inOrder(pacer, fetcher);
        order.verify(pacer).awaitTurn();
        order.verify(fetcher).fetch(Yes24TicketCollector.pageUrl(1));
        order.verify(pacer).awaitTurn();
        order.verify(fetcher).fetch(Yes24TicketCollector.pageUrl(2));
        verify(fetcher, times(2)).fetch(anyString());
    }

    @Test
    @DisplayName("AGG-06 항목이 모두 불량인 중간 페이지에서는 멈추지 않는다")
    void collect_allInvalidMiddlePage_continues() {
        given(fetcher.fetch(Yes24TicketCollector.pageUrl(1))).willReturn(withTotal(45, invalidListing(1)));
        given(fetcher.fetch(Yes24TicketCollector.pageUrl(2))).willReturn(withTotal(45, validListing(2)));
        given(fetcher.fetch(Yes24TicketCollector.pageUrl(3))).willReturn(withTotal(45, validListing(3)));

        assertThat(collector.collect(5)).extracting(ScrapedConcert::externalId).containsExactly("2", "3");
        verify(fetcher, times(3)).fetch(anyString());
    }

    @Test
    @DisplayName("AGG-06 중간 페이지의 구조 오류는 예외로 전파되어 부분 결과를 돌려주지 않는다")
    void collect_unexpectedMiddlePage_throwsException() {
        given(fetcher.fetch(Yes24TicketCollector.pageUrl(1))).willReturn(withTotal(45, validListing(1)));
        given(fetcher.fetch(Yes24TicketCollector.pageUrl(2))).willReturn("<html><body>점검 중</body></html>");

        assertThatThrownBy(() -> collector.collect(3)).isInstanceOf(SourceCollectionException.class);
    }

    @Test
    @DisplayName("AGG-06 maxPages까지만 요청한다")
    void collect_stopsAtMaxPages() {
        given(fetcher.fetch(anyString())).willReturn(withTotal(1000, validListing(1)));

        assertThat(collector.collect(2)).hasSize(2);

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
                .contains("pPageSize=20")
                .contains("pCurPage=4");
    }

    private static String validListing(int id) {
        return "<a onclick='jsf_base_GoToPerfDetail(" + id + ");'><p class='list-b-tit1'>공연 " + id + "</p>"
                + "<p class='list-b-tit2'>2027.01.03 ~ 2027.01.04</p><p class='list-b-tit2'>공연장</p></a>";
    }

    private static String invalidListing(int id) {
        return "<a onclick='jsf_base_GoToPerfDetail(" + id + ");'><p class='list-b-tit1'>기간 미정</p>"
                + "<p class='list-b-tit2'>추후 공지</p></a>";
    }
}
