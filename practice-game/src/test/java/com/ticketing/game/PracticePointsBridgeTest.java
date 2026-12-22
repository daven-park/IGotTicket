package com.ticketing.game;

import com.ticketing.backend.domain.practice.controller.PracticeController;
import com.ticketing.backend.domain.practice.dto.PracticeResultResponse;
import com.ticketing.backend.domain.practice.entity.PracticeResult;
import com.ticketing.backend.domain.practice.repository.PracticeBestRepository;
import com.ticketing.backend.domain.practice.repository.PracticeResultRepository;
import com.ticketing.backend.domain.practice.service.PracticePointsHook;
import com.ticketing.backend.domain.practice.service.PracticeQueryService;
import com.ticketing.backend.domain.practice.service.PracticeService;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.jdbc.support.JdbcTransactionManager;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.transaction.annotation.EnableTransactionManagement;
import org.springframework.transaction.support.TransactionSynchronizationManager;

import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyBoolean;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoMoreInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.springframework.test.web.servlet.setup.MockMvcBuilders.standaloneSetup;

@DisplayName("UIR-PT-04")
class PracticePointsBridgeTest {

    private final AnnotationConfigApplicationContext context = new AnnotationConfigApplicationContext();
    private final CorePracticeClient core = mock(CorePracticeClient.class);
    private final PracticePointsHook rewards = mock(PracticePointsHook.class);
    private final PracticeResultRepository results = mock(PracticeResultRepository.class);
    private final PracticeBestRepository bests = mock(PracticeBestRepository.class);
    private final Connection connection = mock(Connection.class);
    private MockMvc mvc;

    @BeforeEach
    void configure() throws Exception {
        var dataSource = mock(DataSource.class);
        when(dataSource.getConnection()).thenReturn(connection);
        when(connection.getAutoCommit()).thenReturn(true);
        var saved = mock(PracticeResult.class);
        when(saved.getId()).thenReturn(71L);
        when(results.save(any())).thenReturn(saved);
        when(core.identify("Bearer fixture")).thenReturn(42L);

        context.register(TransactionConfig.class, PracticeService.class);
        context.registerBean(PracticeResultRepository.class, () -> results);
        context.registerBean(PracticeBestRepository.class, () -> bests);
        context.registerBean(PracticePointsHook.class, () -> rewards);
        context.registerBean(JdbcTransactionManager.class, () -> new JdbcTransactionManager(dataSource));
        context.refresh();
        mvc = standaloneSetup(new PracticeController(context.getBean(PracticeService.class), mock(PracticeQueryService.class)))
                .setControllerAdvice(new GameErrors())
                .setCustomArgumentResolvers(new GameWebConfig(core, "http://localhost:5173"))
                .build();
    }

    @AfterEach
    void closeContext() {
        context.close();
    }

    @Test
    @DisplayName("GCTX-01 doesNotCallCoreWhenGameCommitFails")
    void doesNotCallCoreWhenGameCommitFails() throws Exception {
        when(rewards.recordChallenge(any(), any(), any(), anyBoolean()))
                .thenReturn(new PracticeResultResponse(71L, true, null, "PENDING"));
        doThrow(new SQLException()).when(connection).commit();

        submit().andExpect(status().isInternalServerError()).andExpect(jsonPath("$.success").value(false));

        var order = inOrder(connection, results, bests, rewards);
        order.verify(connection).setAutoCommit(false);
        order.verify(results).save(any());
        order.verify(bests).save(any());
        order.verify(rewards).recordChallenge(any(), any(), any(), anyBoolean());
        order.verify(connection).commit();
        verify(core).identify("Bearer fixture");
        verifyNoMoreInteractions(core);
    }

    @Test
    @DisplayName("GCTX-01 commitsResultBestAndGrantRequestTogether")
    void commitsResultBestAndGrantRequestTogether() throws Exception {
        String key = UUID.randomUUID().toString();
        when(rewards.recordChallenge(any(), any(), any(), anyBoolean())).thenAnswer(call -> {
            assertThat(TransactionSynchronizationManager.isActualTransactionActive()).isTrue();
            return new PracticeResultResponse(71L, true, null, "PENDING");
        });

        submitWithId(key).andExpect(status().isCreated())
                .andExpect(jsonPath("$.data.id").value(71))
                .andExpect(jsonPath("$.data.pointsStatus").value("PENDING"))
                .andExpect(jsonPath("$.data.pointsGranted").doesNotExist());

        var order = inOrder(results, bests, rewards, connection);
        order.verify(results).save(any());
        order.verify(bests).save(any());
        order.verify(rewards).recordChallenge(any(), any(), any(), anyBoolean());
        order.verify(connection).commit();
    }

    @Test
    @DisplayName("rejects malformed submission ids before saving the result")
    void rejectsMalformedSubmissionIds() throws Exception {
        for (String submissionId : new String[] {"invalid", "", "1-1-1-1-1"}) {
            submitWithId(submissionId).andExpect(status().isBadRequest())
                    .andExpect(jsonPath("$.success").value(false));
        }
        verify(results, never()).save(any());
    }

    private ResultActions submitWithId(String submissionId) throws Exception {
        return mvc.perform(post("/api/practice/results").header("Authorization", "Bearer fixture")
                .contentType("application/json")
                .content("""
                        {"mode":"challenge","siteId":"basic","reachedRound":4,"totalMs":1000,"submissionId":"%s"}
                        """.formatted(submissionId)));
    }

    private ResultActions submit() throws Exception {
        return mvc.perform(post("/api/practice/results").header("Authorization", "Bearer fixture")
                .contentType("application/json")
                .content("""
                        {"mode":"challenge","siteId":"basic","reachedRound":4,"totalMs":1000}
                        """));
    }

    @EnableTransactionManagement
    static class TransactionConfig {}
}
