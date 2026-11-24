package com.ticketing.backend.domain.aggregator.collector;

import org.jsoup.Connection;
import org.jsoup.Jsoup;

import java.io.IOException;
import java.time.Duration;

/** HTTP GET with a fixed User-Agent and timeout (AGG-08). */
public class JsoupPageFetcher implements PageFetcher {

    // The Melon list response is about 1.5 MB; jsoup's default body limit would truncate it.
    private static final int MAX_BODY_BYTES = 10 * 1024 * 1024;

    private final String userAgent;
    private final int timeoutMillis;

    public JsoupPageFetcher(String userAgent, Duration timeout) {
        this.userAgent = userAgent;
        this.timeoutMillis = Math.toIntExact(timeout.toMillis());
    }

    @Override
    public String fetch(String url) {
        Connection.Response response;
        try {
            response = Jsoup.connect(url)
                    .method(Connection.Method.GET)
                    .userAgent(userAgent)
                    .timeout(timeoutMillis)
                    .maxBodySize(MAX_BODY_BYTES)
                    .ignoreContentType(true)
                    .ignoreHttpErrors(true)
                    .execute();
        } catch (IOException e) {
            throw new SourceCollectionException("request failed: " + e.getClass().getSimpleName(), e);
        }

        if (response.statusCode() / 100 != 2) {
            throw new SourceCollectionException("HTTP " + response.statusCode());
        }
        return response.body();
    }
}
