package com.ticketing.backend.domain.aggregator.collector;

import com.ticketing.backend.domain.aggregator.entity.ConcertSource;
import org.jsoup.Jsoup;
import org.jsoup.nodes.Document;
import org.jsoup.nodes.Element;
import org.jsoup.select.Elements;

import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Maps YES24's GenreList_Data.aspx HTML fragment (AGG-05). Each listing is an anchor whose onclick
 * holds the performance id; the first p.list-b-tit2 is the period and the second is the venue.
 * Every real page, including an empty one, carries the total listing count in #ListTotalCnt.
 */
public class Yes24TicketParser {

    /**
     * @param concerts     valid, normalized listings
     * @param listingCount listings on the page before validation, invalid ones included
     * @param totalCount   total listings for the genre across all pages
     */
    public record Yes24Page(List<ScrapedConcert> concerts, int listingCount, int totalCount) {
    }

    private static final String DETAIL_URL = "https://ticket.yes24.com/Perf/";
    private static final String LISTING = "a[onclick*=jsf_base_GoToPerfDetail]";
    private static final Pattern PERFORMANCE_ID = Pattern.compile("jsf_base_GoToPerfDetail\\((\\d+)\\)");
    private static final int PERIOD_INDEX = 0;
    private static final int VENUE_INDEX = 1;

    public Yes24Page parse(String html) {
        Document document = Jsoup.parseBodyFragment(html);
        int totalCount = totalCount(document);

        Elements listings = document.select(LISTING);
        List<ScrapedConcert> concerts = new ArrayList<>();
        for (Element listing : listings) {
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
        return new Yes24Page(concerts, listings.size(), totalCount);
    }

    /** A missing or non-numeric marker means the page is not the expected list fragment (maintenance, error, redesign). */
    private static int totalCount(Document document) {
        Element marker = document.getElementById("ListTotalCnt");
        if (marker == null) {
            throw new SourceCollectionException("YES24 page has no ListTotalCnt");
        }
        try {
            return Integer.parseInt(marker.attr("value").strip());
        } catch (NumberFormatException e) {
            throw new SourceCollectionException("YES24 ListTotalCnt is not a number");
        }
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
        String source = image.attr("data-src").strip();
        return source.startsWith("//") ? "https:" + source : source;
    }
}
