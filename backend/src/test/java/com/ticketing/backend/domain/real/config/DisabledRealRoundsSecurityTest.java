package com.ticketing.backend.domain.real.config;

import com.ticketing.backend.domain.real.controller.RealRoundController;
import com.ticketing.backend.domain.real.service.RealRoundLifecycle;
import com.ticketing.backend.domain.real.service.RealRoundScheduler;
import com.ticketing.backend.domain.real.service.RealRoundService;
import com.ticketing.backend.global.exception.GlobalExceptionHandler;
import jakarta.persistence.EntityNotFoundException;
import net.javacrumbs.shedlock.core.LockingTaskExecutor;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.NullAndEmptySource;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.boot.test.context.runner.WebApplicationContextRunner;

import java.util.List;

import static com.ticketing.backend.domain.real.config.DisabledRealBetsSecurityTest.withFlag;
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;
import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.springframework.test.web.servlet.setup.MockMvcBuilders.webAppContextSetup;

@DisplayName("UIR-ROUND-01")
class DisabledRealRoundsSecurityTest {

    @ParameterizedTest
    @NullAndEmptySource
    @ValueSource(strings = {"off", "0", "false", "typo", "TRUE", " true ", "yes", "1"})
    @DisplayName("keeps public rounds disabled for any value other than true")
    void keepsPublicRoundsDisabled(String value) {
        withFlag(new WebApplicationContextRunner()
                        .withUserConfiguration(DisabledRealBetsSecurityTest.WebSecurityTestConfig.class,
                                DisabledRealRoundsSecurity.class, RealPublicProperties.class, RealModeTimeConfig.class,
                                RealRoundController.class, RealRoundScheduler.class,
                                GlobalExceptionHandler.class)
                        .withBean(RealRoundService.class, () -> mock(RealRoundService.class))
                        .withBean(LockingTaskExecutor.class, () -> mock(LockingTaskExecutor.class))
                        .withBean(RealRoundLifecycle.class, () -> mock(RealRoundLifecycle.class))
                        .withPropertyValues("spring.task.scheduling.enabled=false"), "real.public.enabled", value)
                .run(context -> {
                    assertThat(context).hasNotFailed().doesNotHaveBean(RealRoundScheduler.class);
                    assertThat(context.getBean(RealPublicProperties.class).enabled()).isFalse();
                    doThrow(new EntityNotFoundException()).when(context.getBean(RealRoundService.class)).requireEnabled();
                    var mvc = webAppContextSetup(context).apply(springSecurity()).build();
                    for (var request : List.of(get("/api/real/rounds/next"), post("/api/real/rounds/1/join"),
                            get("/api/real/rounds/1/ranking"), get("/api/real/rounds/last/ranking"))) {
                        mvc.perform(request).andExpect(status().isNotFound());
                        mvc.perform(request.header("Authorization", "Bearer invalid")).andExpect(status().isNotFound());
                    }
                });
    }
}
