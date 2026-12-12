package com.ticketing.backend.domain.concert.controller;

import com.ticketing.backend.domain.real.RealModeTestSupport;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class ConcertControllerTest extends RealModeTestSupport {

    @Nested
    @DisplayName("UIR-REAL-01")
    class Creation {

        @Test
        @DisplayName("UIR-REAL-01 관리자 HTTP 등록은 과거 공연 날짜를 거절한다")
        void adminCreate_rejectsPastDate() throws Exception {
            long admin = createUser("admin@example.test");
            mvc.perform(authenticatedAs(post("/api/concerts"), admin, "ADMIN")
                    .contentType("application/json").content("""
                            {"title":"Past","artist":"Artist","venue":"Venue","concertDate":"2000-01-01T19:00:00",
                             "price":1000,"seatPlans":[{"section":"A","grade":"R","price":1000,
                                                        "seatCount":1,"seatsPerRow":1}]}
                            """)).andExpect(status().isBadRequest())
                    .andExpect(jsonPath("$.message").value(org.hamcrest.Matchers.containsString("concertDate")));
        }
    }

    @Nested
    @DisplayName("UIR-REAL-02")
    class Visibility {

        @Test
        @DisplayName("UIR-REAL-02 방 소유자는 실전 공연 상세와 좌석을 조회한다")
        void realConcert_isVisibleToOwner() throws Exception {
            long owner = createUser("owner@example.test");
            int concert = createRoom(owner).get("concertId").asInt();
            mvc.perform(as(get("/api/concerts/{id}", concert), owner))
                    .andExpect(status().isOk()).andExpect(jsonPath("$.data.id").value(concert))
                    .andExpect(jsonPath("$.data.status").value("AVAILABLE"));
            mvc.perform(as(get("/api/concerts/{id}/seats", concert), owner))
                    .andExpect(status().isOk()).andExpect(jsonPath("$.data.length()").value(300));
        }

        @Test
        @DisplayName("UIR-REAL-02 실전 공연 상세와 좌석은 타인과 비로그인에 404를 반환한다")
        void realConcert_isHiddenFromOthers() throws Exception {
            long owner = createUser("owner@example.test");
            long other = createUser("other@example.test");
            long concert = createRoom(owner).get("concertId").asLong();
            for (String path : List.of("/api/concerts/{id}", "/api/concerts/{id}/seats")) {
                mvc.perform(get(path, concert)).andExpect(status().isNotFound());
                mvc.perform(as(get(path, concert), other)).andExpect(status().isNotFound());
            }
        }
    }
}
