package com.ticketing.backend.domain.aggregator.collector;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.ticketing.backend.domain.aggregator.entity.ConcertSource;

import java.util.ArrayList;
import java.util.List;

/** Maps Melon Ticket's prodList.json response (AGG-04). */
public class MelonTicketParser {

    private static final String POSTER_HOST = "https://cdnticket.melon.co.kr";
    private static final String DETAIL_URL = "https://ticket.melon.com/performance/index.htm?prodId=";

    private final ObjectMapper objectMapper = new ObjectMapper();

    public List<ScrapedConcert> parse(String body) {
        List<ScrapedConcert> concerts = new ArrayList<>();
        for (JsonNode item : readItems(body)) {
            String prodId = text(item, "prodId");
            if (prodId == null) {
                continue;
            }
            ScrapedConcert.of(
                    ConcertSource.MELON_TICKET,
                    prodId,
                    text(item, "title"),
                    text(item, "placeName"),
                    text(item, "periodInfo"),
                    posterUrl(text(item, "posterImg")),
                    DETAIL_URL + prodId
            ).ifPresent(concerts::add);
        }
        return concerts;
    }

    private JsonNode readItems(String body) {
        JsonNode root;
        try {
            root = objectMapper.readTree(body);
        } catch (JsonProcessingException e) {
            // The parser message can quote the body, so the cause is not attached.
            throw new SourceCollectionException("Melon response is not JSON");
        }

        JsonNode result = root.path("result");
        if (!result.isInt() || result.intValue() != 0) {
            throw new SourceCollectionException("Melon response result is not 0");
        }
        JsonNode data = root.path("data");
        if (!data.isArray()) {
            throw new SourceCollectionException("Melon response has no data array");
        }
        return data;
    }

    /** Stripped text, or null when absent or blank, so URLs are built from normalized values. */
    private static String text(JsonNode item, String field) {
        JsonNode value = item.get(field);
        if (value == null || value.isNull()) {
            return null;
        }
        String text = value.asText().strip();
        return text.isEmpty() ? null : text;
    }

    private static String posterUrl(String path) {
        if (path == null) {
            return null;
        }
        return path.startsWith("/") ? POSTER_HOST + path : path;
    }
}
