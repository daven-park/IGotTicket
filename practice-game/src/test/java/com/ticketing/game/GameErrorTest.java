package com.ticketing.game;

import com.ticketing.backend.domain.practice.controller.PracticeController;
import com.ticketing.backend.domain.practice.dto.PracticeRankingQuery;
import com.ticketing.backend.domain.practice.service.*;
import org.junit.jupiter.api.Test;
import org.springframework.dao.QueryTimeoutException;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class GameErrorTest {
    @Test void GAME06_sanitizesDatabaseFailureResponses() throws Exception {
        PracticeQueryService queries = mock(PracticeQueryService.class);
        when(queries.getRanking(any(PracticeRankingQuery.class))).thenThrow(new QueryTimeoutException("fixture"))
                .thenThrow(new IllegalStateException("fixture"));
        var mvc = MockMvcBuilders.standaloneSetup(new PracticeController(mock(PracticeService.class), queries))
                .setCustomArgumentResolvers(new GameWebConfig(mock(CorePracticeClient.class), "http://localhost:5173"))
                .setControllerAdvice(new GameErrors()).build();
        var ranking = get("/api/practice/ranking").param("mode", "challenge").param("siteId", "basic");
        mvc.perform(ranking).andExpect(status().isServiceUnavailable()).andExpect(header().string("Retry-After", "1"))
                .andExpect(jsonPath("$.success").value(false)).andExpect(jsonPath("$.message").value("요청 처리 시스템이 일시적으로 지연되고 있습니다. 잠시 후 다시 시도해주세요."));
        mvc.perform(ranking).andExpect(status().isInternalServerError()).andExpect(jsonPath("$.success").value(false))
                .andExpect(jsonPath("$.message").value("서버 내부 오류가 발생했습니다."));
    }
}
