package com.ticketing.backend.domain.aggregator.config;

import com.ticketing.backend.domain.aggregator.config.ConcertAggregatorProperties.SourceSettings;
import com.ticketing.backend.domain.aggregator.entity.ConcertSource;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.boot.context.properties.bind.Binder;
import org.springframework.boot.context.properties.bind.PropertySourcesPlaceholdersResolver;
import org.springframework.boot.context.properties.source.ConfigurationPropertySources;
import org.springframework.boot.context.properties.source.MapConfigurationPropertySource;
import org.springframework.boot.env.YamlPropertySourceLoader;
import org.springframework.core.env.PropertySource;
import org.springframework.core.io.ClassPathResource;

import java.io.IOException;
import java.time.Duration;
import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class ConcertAggregatorPropertiesTest {

    private static final String PREFIX = "concert-aggregator";

    @Test
    @DisplayName("AGG-11 출처별 설정을 kebab-case 키로 바인딩한다")
    void bind_sourceSettingsByKebabKey() {
        Binder binder = new Binder(new MapConfigurationPropertySource(Map.of(
                "concert-aggregator.enabled", "true",
                "concert-aggregator.lock-at-most-for", "PT7M",
                "concert-aggregator.sources.melon-ticket.enabled", "true",
                "concert-aggregator.sources.melon-ticket.cron", "0 0 1 * * *",
                "concert-aggregator.sources.melon-ticket.max-pages", "2",
                "concert-aggregator.sources.yes24.enabled", "false")));

        ConcertAggregatorProperties properties = binder.bind(PREFIX, ConcertAggregatorProperties.class).get();

        assertThat(properties.enabled()).isTrue();
        assertThat(properties.lockAtMostFor()).isEqualTo(Duration.ofMinutes(7));
        assertThat(properties.settingsFor(ConcertSource.MELON_TICKET))
                .contains(new SourceSettings(true, "0 0 1 * * *", 2));
        assertThat(properties.settingsFor(ConcertSource.YES24))
                .hasValueSatisfying(settings -> {
                    assertThat(settings.enabled()).isFalse();
                    assertThat(settings.maxPages()).isEqualTo(3);
                });
        assertThat(properties.settingsFor(ConcertSource.NOL_TICKET)).isEmpty();
    }

    @Test
    @DisplayName("AGG-11 값이 없으면 비활성과 기본 User-Agent·timeout·요청 간격을 쓴다")
    void bind_noValues_usesSafeDefaults() {
        Binder binder = new Binder(new MapConfigurationPropertySource(Map.of()));

        ConcertAggregatorProperties properties = binder.bindOrCreate(PREFIX, ConcertAggregatorProperties.class);

        assertThat(properties.enabled()).isFalse();
        assertThat(properties.userAgent()).isEqualTo("VirtualRoomConcertAggregator/1.0");
        assertThat(properties.timeout()).isEqualTo(Duration.ofSeconds(10));
        assertThat(properties.requestInterval()).isEqualTo(Duration.ofSeconds(3));
        assertThat(properties.lockAtMostFor()).isEqualTo(Duration.ofMinutes(10));
        assertThat(properties.sources()).isEmpty();
    }

    @Test
    @DisplayName("AGG-11 lock-at-most-for가 고정 최소 보유 PT5M보다 짧으면 설정 오류, 같으면 허용")
    void lockAtMostFor_shorterThanMinimumHold_throwsException() {
        assertThatThrownBy(() -> new ConcertAggregatorProperties(false, "agent", Duration.ofSeconds(10),
                Duration.ofSeconds(3), Duration.ofMinutes(4), Map.of()))
                .isInstanceOf(IllegalArgumentException.class);
        assertThat(new ConcertAggregatorProperties(false, "agent", Duration.ofSeconds(10),
                Duration.ofSeconds(3), Duration.ofMinutes(5), Map.of()).lockAtMostFor())
                .isEqualTo(Duration.ofMinutes(5));
    }

    @Test
    @DisplayName("AGG-11 maxPages가 1보다 작으면 설정 오류")
    void sourceSettings_maxPagesBelowOne_throwsException() {
        assertThatThrownBy(() -> new SourceSettings(true, "-", 0))
                .isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    @DisplayName("AGG-11 application.yml 기본값은 비활성이며 출처별 6시간 주기를 30분 차이로 둔다")
    void applicationYml_defaultsDisabledWithStaggeredCrons() throws IOException {
        List<PropertySource<?>> sources = new YamlPropertySourceLoader()
                .load("application", new ClassPathResource("application.yml"));
        Binder binder = new Binder(ConfigurationPropertySources.from(sources),
                new PropertySourcesPlaceholdersResolver(sources));

        ConcertAggregatorProperties properties = binder.bind(PREFIX, ConcertAggregatorProperties.class).get();

        assertThat(properties.enabled()).isFalse();
        assertThat(properties.lockAtMostFor()).isEqualTo(Duration.ofMinutes(10));
        assertThat(properties.settingsFor(ConcertSource.MELON_TICKET))
                .contains(new SourceSettings(true, "0 0 */6 * * *", 3));
        assertThat(properties.settingsFor(ConcertSource.YES24))
                .contains(new SourceSettings(true, "0 30 */6 * * *", 3));
    }
}
