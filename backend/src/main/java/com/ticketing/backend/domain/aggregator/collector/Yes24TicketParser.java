package com.ticketing.backend.domain.aggregator.collector;

import com.ticketing.backend.domain.aggregator.entity.ConcertSource;
import org.jsoup.Jsoup;
import org.jsoup.nodes.Element;
import org.jsoup.select.Elements;

import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Maps YES24's GenreList_Data.aspx HTML fragment (AGG-05). Each listing is an anchor whose onclick
 * holds the performance id; the first p.list-b-tit2 is the period and the second is the venue.
 */
public class Yes24TicketParser {

    private static final String DETAIL_URL = "https://ticket.yes24.com/Perf/";
    private static final Pattern PERFORMANCE_ID = Pattern.compile("jsf_base_GoToPerfDetail\\((\\d+)\\)");
    private static final int PERIOD_INDEX = 0;
    private static final int VENUE_INDEX = 1;

    public List<ScrapedConcert> parse(String html) {
        List<ScrapedConcert> concerts = new ArrayList<>();
        for (Element listing : Jsoup.parseBodyFragment(html).select("a[onclick]")) {
            Matcher id = PERFORMANCE_ID.matcher(listing.attr("onclick"));
            if (!id.find()) {
                continue;
            }
            String performanceId = id.group(1);
            Elements details = listing.select("p.list-b-tit2");
            ScrapedConcert.of(
                    ConcertSource.YES24,
                    performanceId,
                    textOf(listing.selectFirst("p.list-b-tit1")),
                    textAt(details, VENUE_INDEX),
                    textAt(details, PERIOD_INDEX),
                    posterUrl(listing.selectFirst("img[data-src]")),
                    DETAIL_URL + performanceId
            ).ifPresent(concerts::add);
        }
        return concerts;
    }

    private static String textOf(Element element) {
        return element == null ? null : element.text();
    }

    private static String textAt(Elements elements, int index) {
        return index < elements.size() ? elements.get(index).text() : null;
    }

    private static String posterUrl(Element image) {
        if (image == null) {
            return null;
        }
        String source = image.attr("data-src");
        return source.startsWith("//") ? "https:" + source : source;
    }
}
