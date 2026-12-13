package com.ticketing.backend.domain.aggregator.config;

import com.ticketing.backend.domain.aggregator.collector.JsoupPageFetcher;
import com.ticketing.backend.domain.aggregator.collector.MelonTicketCollector;
import com.ticketing.backend.domain.aggregator.collector.MelonTicketParser;
import com.ticketing.backend.domain.aggregator.collector.PageFetcher;
import com.ticketing.backend.domain.aggregator.collector.RequestPacer;
import com.ticketing.backend.domain.aggregator.collector.Yes24TicketCollector;
import com.ticketing.backend.domain.aggregator.collector.Yes24TicketParser;
import com.ticketing.backend.global.config.ServerClockConfig;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;

import java.time.Clock;

/**
 * Wires the collectors. Each source gets its own pacer so the request interval is per site.
 * Collectors only make requests when the scheduler (concert-aggregator.enabled) calls them.
 */
@Configuration
@Import(ServerClockConfig.class)
public class ConcertAggregatorConfig {

    @Bean
    public PageFetcher concertPageFetcher(ConcertAggregatorProperties properties) {
        return new JsoupPageFetcher(properties.userAgent(), properties.timeout());
    }

    @Bean
    public MelonTicketCollector melonTicketCollector(PageFetcher concertPageFetcher,
                                                     ConcertAggregatorProperties properties,
                                                     @Qualifier("serverClock") Clock serverClock) {
        return new MelonTicketCollector(concertPageFetcher,
                new RequestPacer(properties.requestInterval(), serverClock), new MelonTicketParser());
    }

    @Bean
    public Yes24TicketCollector yes24TicketCollector(PageFetcher concertPageFetcher,
                                                     ConcertAggregatorProperties properties,
                                                     @Qualifier("serverClock") Clock serverClock) {
        return new Yes24TicketCollector(concertPageFetcher,
                new RequestPacer(properties.requestInterval(), serverClock), new Yes24TicketParser());
    }
}
