package com.ticketing.backend.domain.aggregator.scheduler;

import com.ticketing.backend.domain.aggregator.config.ConcertAggregatorConfig;
import com.ticketing.backend.domain.aggregator.config.ConcertAggregatorProperties;
import com.ticketing.backend.domain.aggregator.config.ConcertAggregatorProperties.SourceSettings;
import com.ticketing.backend.domain.aggregator.entity.ConcertSource;
import com.ticketing.backend.domain.aggregator.service.ConcertAggregationService;
import net.javacrumbs.shedlock.core.LockConfiguration;
import net.javacrumbs.shedlock.core.LockingTaskExecutor;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.scheduling.TaskScheduler;
import org.springframework.scheduling.Trigger;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;
import org.springframework.scheduling.support.CronTrigger;
import org.springframework.scheduling.support.SimpleTriggerContext;

import java.lang.reflect.Method;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Arrays;
import java.util.Map;
import java.util.concurrent.ScheduledExecutorService;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

class ConcertAggregationSchedulerTest {

    private static final Instant NOW = Instant.parse("2026-11-24T03:00:00Z");
    private static final Clock CLOCK = Clock.fixed(NOW, ZoneOffset.UTC);

    private final ConcertAggregationService service = mock(ConcertAggregationService.class);
    private final LockingTaskExecutor lockingExecutor = mock(LockingTaskExecutor.class);
    private final ThreadPoolTaskScheduler taskScheduler = mock(ThreadPoolTaskScheduler.class);

    @Test
    @DisplayName("AGG-12 출처 실행은 출처 이름의 락과 설정한 최대·고정 최소 보유 시간으로 감싼다")
    void collect_runsSourceInsideLock() {
        ConcertAggregationScheduler scheduler = scheduler(Map.of());

        scheduler.collect(ConcertSource.YES24);

        ArgumentCaptor<Runnable> task = ArgumentCaptor.forClass(Runnable.class);
        ArgumentCaptor<LockConfiguration> lock = ArgumentCaptor.forClass(LockConfiguration.class);
        verify(lockingExecutor).executeWithLock(task.capture(), lock.capture());
        assertThat(lock.getValue().getName()).isEqualTo("concert-aggregation-YES24");
        assertThat(lock.getValue().getLockAtMostFor()).isEqualTo(Duration.ofMinutes(7));
        assertThat(lock.getValue().getLockAtLeastFor()).isEqualTo(Duration.ofMinutes(5));
        verifyNoInteractions(service);

        task.getValue().run();

        verify(service).run(ConcertSource.YES24);
    }

    @Test
    @DisplayName("AGG-11 start는 전용 풀을 초기화하고 cron이 있는 출처만 Asia/Seoul cron으로 등록한다")
    void start_schedulesOnlySourcesWithCron() {
        ConcertAggregationScheduler scheduler = scheduler(Map.of(
                ConcertSource.MELON_TICKET, new SourceSettings(true, "0 0 9 * * *", 3),
                ConcertSource.YES24, new SourceSettings(true, "-", 3),
                ConcertSource.NOL_TICKET, new SourceSettings(true, null, 3)));

        scheduler.start();

        verify(taskScheduler).initialize();
        ArgumentCaptor<Runnable> task = ArgumentCaptor.forClass(Runnable.class);
        ArgumentCaptor<Trigger> trigger = ArgumentCaptor.forClass(Trigger.class);
        verify(taskScheduler, times(1)).schedule(task.capture(), trigger.capture());
        // 03:00Z is 12:00 in Seoul, so the next 09:00 Seoul run is the following day at 00:00Z (UTC would give 09:00Z).
        assertThat(trigger.getValue()).isInstanceOf(CronTrigger.class);
        assertThat(trigger.getValue().nextExecution(new SimpleTriggerContext(CLOCK)))
                .isEqualTo(Instant.parse("2026-11-25T00:00:00Z"));
        assertThat(scheduler.isRunning()).isTrue();

        task.getValue().run();
        verify(lockingExecutor).executeWithLock(any(Runnable.class), any(LockConfiguration.class));
    }

    @Test
    @DisplayName("AGG-11 stop은 전용 풀을 종료한다")
    void stop_shutsDownDedicatedPool() {
        ConcertAggregationScheduler scheduler = scheduler(Map.of());
        scheduler.start();

        scheduler.stop();

        verify(taskScheduler).shutdown();
        assertThat(scheduler.isRunning()).isFalse();
    }

    @Test
    @DisplayName("AGG-11 전용 풀은 출처 수만큼(최소 1) 스레드를 쓰고 이름이 concert-aggregation-으로 시작한다")
    void createTaskScheduler_dedicatedPool() {
        ThreadPoolTaskScheduler twoSources = ConcertAggregationScheduler.createTaskScheduler(2);
        ThreadPoolTaskScheduler noSources = ConcertAggregationScheduler.createTaskScheduler(0);

        assertThat(twoSources.getPoolSize()).isEqualTo(2);
        assertThat(noSources.getPoolSize()).isEqualTo(1);
        assertThat(twoSources.getThreadNamePrefix()).isEqualTo("concert-aggregation-");
    }

    @Test
    @DisplayName("AGG-11 Spring 공용 스케줄러(@Scheduled)를 쓰지 않아 대기열 입장 스케줄러와 스레드를 나누지 않는다")
    void scheduler_doesNotUseSharedSpringScheduler() {
        Method[] methods = ConcertAggregationScheduler.class.getDeclaredMethods();

        assertThat(Arrays.stream(methods).filter(method -> method.isAnnotationPresent(Scheduled.class))).isEmpty();
    }

    @Test
    @DisplayName("AGG-11 concert-aggregator.enabled가 없거나 false면 스케줄러 bean이 없다")
    void scheduler_absentUnlessEnabled() {
        contextRunner().run(context -> assertThat(context).doesNotHaveBean(ConcertAggregationScheduler.class));
        contextRunner().withPropertyValues("concert-aggregator.enabled=false")
                .run(context -> assertThat(context).doesNotHaveBean(ConcertAggregationScheduler.class));
    }

    @Test
    @DisplayName("AGG-11 concert-aggregator.enabled=true면 스케줄러 bean을 만들고 시작한다")
    void scheduler_presentAndRunningWhenEnabled() {
        contextRunner().withPropertyValues("concert-aggregator.enabled=true")
                .run(context -> {
                    assertThat(context).hasSingleBean(ConcertAggregationScheduler.class);
                    assertThat(context.getBean(ConcertAggregationScheduler.class).isRunning()).isTrue();
                });
    }

    @Test
    @DisplayName("AGG-11 수집을 켜도 공용 TaskScheduler·ScheduledExecutorService bean을 등록하지 않는다(Spring 기본 스케줄러 대체 방지)")
    void enabled_registersNoSharedSchedulerBean() {
        new ApplicationContextRunner()
                .withUserConfiguration(ConcertAggregatorConfig.class, ConcertAggregationScheduler.class)
                .withBean(ConcertAggregationService.class, () -> service)
                .withBean(LockingTaskExecutor.class, () -> lockingExecutor)
                .withBean(ConcertAggregatorProperties.class, () -> properties(Map.of(
                        ConcertSource.MELON_TICKET, new SourceSettings(true, "0 0 */6 * * *", 3))))
                .withPropertyValues("concert-aggregator.enabled=true")
                .run(context -> {
                    assertThat(context).hasNotFailed();
                    assertThat(context).hasSingleBean(ConcertAggregationScheduler.class);
                    assertThat(context.getBean(ConcertAggregationScheduler.class).isRunning()).isTrue();
                    assertThat(context).doesNotHaveBean(TaskScheduler.class);
                    assertThat(context).doesNotHaveBean(ScheduledExecutorService.class);
                });
    }

    private ApplicationContextRunner contextRunner() {
        return new ApplicationContextRunner()
                .withUserConfiguration(ConcertAggregationScheduler.class)
                .withBean(ConcertAggregationService.class, () -> service)
                .withBean(LockingTaskExecutor.class, () -> lockingExecutor)
                .withBean(ConcertAggregatorProperties.class, () -> properties(Map.of()))
                .withBean("aggregatorClock", Clock.class, () -> CLOCK);
    }

    private ConcertAggregationScheduler scheduler(Map<ConcertSource, SourceSettings> sources) {
        return new ConcertAggregationScheduler(service, lockingExecutor, properties(sources), CLOCK, taskScheduler);
    }

    private static ConcertAggregatorProperties properties(Map<ConcertSource, SourceSettings> sources) {
        return new ConcertAggregatorProperties(true, "agent", Duration.ofSeconds(10), Duration.ofSeconds(3),
                Duration.ofMinutes(7), sources);
    }
}
