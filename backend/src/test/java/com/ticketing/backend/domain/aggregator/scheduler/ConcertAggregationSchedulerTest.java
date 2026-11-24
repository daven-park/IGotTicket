package com.ticketing.backend.domain.aggregator.scheduler;

import com.ticketing.backend.domain.aggregator.entity.ConcertSource;
import com.ticketing.backend.domain.aggregator.service.ConcertAggregationService;
import net.javacrumbs.shedlock.spring.annotation.SchedulerLock;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.scheduling.annotation.Scheduled;

import java.lang.reflect.Method;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoMoreInteractions;

class ConcertAggregationSchedulerTest {

    private final ConcertAggregationService service = mock(ConcertAggregationService.class);
    private final ConcertAggregationScheduler scheduler = new ConcertAggregationScheduler(service);

    private final ApplicationContextRunner contextRunner = new ApplicationContextRunner()
            .withUserConfiguration(ConcertAggregationScheduler.class)
            .withBean(ConcertAggregationService.class, () -> service);

    @Test
    @DisplayName("AGG-11 멜론 스케줄 메서드는 멜론만 실행한다")
    void collectMelonTicket_runsOnlyMelon() {
        scheduler.collectMelonTicket();

        verify(service).run(ConcertSource.MELON_TICKET);
        verifyNoMoreInteractions(service);
    }

    @Test
    @DisplayName("AGG-11 YES24 스케줄 메서드는 YES24만 실행한다")
    void collectYes24_runsOnlyYes24() {
        scheduler.collectYes24();

        verify(service).run(ConcertSource.YES24);
        verifyNoMoreInteractions(service);
    }

    @ParameterizedTest
    @CsvSource({
            "collectMelonTicket, MELON_TICKET, melon-ticket",
            "collectYes24, YES24, yes24"
    })
    @DisplayName("AGG-12 락 이름은 출처 이름을 따르고 cron은 출처 설정을 읽는다")
    void lockNames_matchSourceNames(String methodName, ConcertSource source, String propertyKey)
            throws NoSuchMethodException {
        Method method = ConcertAggregationScheduler.class.getMethod(methodName);

        SchedulerLock lock = method.getAnnotation(SchedulerLock.class);
        assertThat(lock.name()).isEqualTo("concert-aggregation-" + source.name());
        assertThat(lock.lockAtLeastFor()).isEqualTo("PT5M");

        Scheduled scheduled = method.getAnnotation(Scheduled.class);
        assertThat(scheduled.cron()).isEqualTo("${concert-aggregator.sources." + propertyKey + ".cron}");
        assertThat(scheduled.zone()).isEqualTo("Asia/Seoul");
    }

    @Test
    @DisplayName("AGG-11 concert-aggregator.enabled가 없거나 false면 스케줄러 bean이 없다")
    void scheduler_absentUnlessEnabled() {
        contextRunner.run(context -> assertThat(context).doesNotHaveBean(ConcertAggregationScheduler.class));
        contextRunner.withPropertyValues("concert-aggregator.enabled=false")
                .run(context -> assertThat(context).doesNotHaveBean(ConcertAggregationScheduler.class));
    }

    @Test
    @DisplayName("AGG-11 concert-aggregator.enabled=true면 스케줄러 bean을 만든다")
    void scheduler_presentWhenEnabled() {
        contextRunner.withPropertyValues("concert-aggregator.enabled=true")
                .run(context -> assertThat(context).hasSingleBean(ConcertAggregationScheduler.class));
    }
}
