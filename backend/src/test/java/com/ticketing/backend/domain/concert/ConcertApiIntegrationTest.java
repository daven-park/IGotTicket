package com.ticketing.backend.domain.concert;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.ticketing.backend.domain.booking.dto.BookingCreateRequest;
import com.ticketing.backend.domain.booking.service.BookingPersistenceService;
import com.ticketing.backend.domain.concert.dto.ConcertCreateRequest;
import com.ticketing.backend.domain.concert.dto.ConcertResponse;
import com.ticketing.backend.domain.concert.dto.SeatPlanRequest;
import com.ticketing.backend.domain.concert.entity.ConcertStatus;
import com.ticketing.backend.domain.concert.entity.SeatGrade;
import com.ticketing.backend.domain.concert.entity.SeatStatus;
import com.ticketing.backend.domain.concert.repository.ConcertRepository;
import com.ticketing.backend.domain.concert.repository.SeatRepository;
import com.ticketing.backend.domain.concert.service.ConcertService;
import com.ticketing.backend.domain.user.entity.User;
import com.ticketing.backend.domain.user.repository.UserRepository;
import com.ticketing.backend.global.util.JwtUtil;
import com.ticketing.backend.support.IntegrationTestSupport;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

import java.time.LocalDateTime;
import java.util.List;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class ConcertApiIntegrationTest extends IntegrationTestSupport {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;
    @Autowired JwtUtil jwt;
    @Autowired ConcertService concerts;
    @Autowired ConcertRepository concertRepository;
    @Autowired SeatRepository seats;
    @Autowired UserRepository users;
    @Autowired BookingPersistenceService bookings;

    @Test
    void publicListSearchAndPagingUseCaseInsensitiveTitleOrArtistAndDateOrder() throws Exception {
        ConcertResponse late = concerts.createConcert(request("Later", "Mixed Artist", 3));
        ConcertResponse early = concerts.createConcert(request("Earlier", "Another", 1));
        mvc.perform(get("/api/concerts").param("size", "1"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.totalElements").value(2))
                .andExpect(jsonPath("$.data.totalPages").value(2))
                .andExpect(jsonPath("$.data.content[0].id").value(early.id()));
        mvc.perform(get("/api/concerts").param("page", "1").param("size", "1"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.page").value(1))
                .andExpect(jsonPath("$.data.content[0].id").value(late.id()));
        for (String search : List.of(" mixed ", " LATER ")) {
            mvc.perform(get("/api/concerts").param("search", search))
                    .andExpect(status().isOk())
                    .andExpect(jsonPath("$.data.totalElements").value(1))
                    .andExpect(jsonPath("$.data.content[0].id").value(late.id()));
        }
        mvc.perform(get("/api/concerts").param("search", "no-match"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.content").isEmpty());
        mvc.perform(get("/api/concerts").param("search", " "))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data.totalElements").value(2));
    }

    @Test
    void publicDetailAndSeatListExposePersistedValuesInSeatOrder() throws Exception {
        ConcertResponse created = concerts.createConcert(request(" Details ", " Artist ", 1));
        mvc.perform(get("/api/concerts/{id}", created.id()))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.title").value("Details"))
                .andExpect(jsonPath("$.data.artist").value("Artist"))
                .andExpect(jsonPath("$.data.totalSeats").value(3))
                .andExpect(jsonPath("$.data.availableSeats").value(3))
                .andExpect(jsonPath("$.data.status").value("AVAILABLE"));
        mvc.perform(get("/api/concerts/{id}/seats", created.id()))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.length()").value(3))
                .andExpect(jsonPath("$.data[0].section").value("A"))
                .andExpect(jsonPath("$.data[0].row").value("1"))
                .andExpect(jsonPath("$.data[1].number").value(2))
                .andExpect(jsonPath("$.data[2].row").value("2"))
                .andExpect(jsonPath("$.data[2].price").value(15000))
                .andExpect(jsonPath("$.data[2].grade").value("VIP"));
        assertThat(concertRepository.findById(created.id()).orElseThrow().getCreatedAt()).isNotNull();
    }

    @Test
    void missingConcertDetailSeatsUpdateAndDeleteReturn404() throws Exception {
        mvc.perform(get("/api/concerts/{id}", Long.MAX_VALUE)).andExpect(status().isNotFound());
        mvc.perform(get("/api/concerts/{id}/seats", Long.MAX_VALUE)).andExpect(status().isNotFound());
        mvc.perform(admin(put("/api/concerts/{id}", Long.MAX_VALUE)).contentType(MediaType.APPLICATION_JSON)
                .content(json(request("Missing", "Artist", 1))))
                .andExpect(status().isNotFound());
        mvc.perform(admin(delete("/api/concerts/{id}", Long.MAX_VALUE))).andExpect(status().isNotFound());
    }

    @Test
    void adminCreatesUpdatesAndDeletesConcertIncludingReplacementSeats() throws Exception {
        String response = mvc.perform(admin(post("/api/concerts")).contentType(MediaType.APPLICATION_JSON)
                        .content(json(request("Original", "Artist", 1))))
                .andExpect(status().isCreated()).andExpect(jsonPath("$.success").value(true))
                .andReturn().getResponse().getContentAsString();
        long id = mapper.readTree(response).path("data").path("id").asLong();
        List<Long> oldSeatIds = seats.findByConcertIdOrderBySectionAscSeatRowAscSeatNumberAsc(id)
                .stream().map(seat -> seat.getId()).toList();
        ConcertCreateRequest update = new ConcertCreateRequest(" Updated ", " New Artist ", " New Venue ",
                LocalDateTime.now().plusDays(5), 22000, "https://example.test/poster", ConcertStatus.ENDED,
                List.of(new SeatPlanRequest("b", SeatGrade.R, 20000, 2, 1)));
        mvc.perform(admin(put("/api/concerts/{id}", id)).contentType(MediaType.APPLICATION_JSON)
                        .content(json(update)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.title").value("Updated"))
                .andExpect(jsonPath("$.data.venue").value("New Venue"))
                .andExpect(jsonPath("$.data.status").value("ENDED"))
                .andExpect(jsonPath("$.data.totalSeats").value(2))
                .andExpect(jsonPath("$.data.availableSeats").value(2));
        assertThat(seats.findAllById(oldSeatIds)).isEmpty();
        assertThat(seats.findByConcertIdOrderBySectionAscSeatRowAscSeatNumberAsc(id))
                .hasSize(2).allSatisfy(seat -> assertThat(seat.getSection()).isEqualTo("B"));
        mvc.perform(admin(delete("/api/concerts/{id}", id)))
                .andExpect(status().isNoContent()).andExpect(content().string(""));
        assertThat(concertRepository.existsById(id)).isFalse();
        assertThat(seats.findByConcertIdOrderBySectionAscSeatRowAscSeatNumberAsc(id)).isEmpty();
    }

    @ParameterizedTest(name = "CONCERT-01 replaces seats at {0} existing positions")
    @ValueSource(ints = {3, 2})
    void concert01UpdatesSeatsAtOverlappingPositions(int seatCount) throws Exception {
        long id = concerts.createConcert(request("Original", "Artist", 1)).id();
        List<Long> oldSeatIds = seats.findByConcertIdOrderBySectionAscSeatRowAscSeatNumberAsc(id)
                .stream().map(seat -> seat.getId()).toList();
        ConcertCreateRequest update = new ConcertCreateRequest("Revised", "Artist", "Venue",
                LocalDateTime.now().plusDays(5), 20000, null, ConcertStatus.AVAILABLE,
                List.of(new SeatPlanRequest(" a ", SeatGrade.R, 20000, seatCount, 2)));

        mvc.perform(admin(put("/api/concerts/{id}", id)).contentType(MediaType.APPLICATION_JSON)
                        .content(json(update)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.title").value("Revised"))
                .andExpect(jsonPath("$.data.totalSeats").value(seatCount))
                .andExpect(jsonPath("$.data.availableSeats").value(seatCount));

        mvc.perform(get("/api/concerts/{id}", id))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.title").value("Revised"))
                .andExpect(jsonPath("$.data.totalSeats").value(seatCount))
                .andExpect(jsonPath("$.data.availableSeats").value(seatCount));
        mvc.perform(get("/api/concerts/{id}/seats", id))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.length()").value(seatCount))
                .andExpect(jsonPath("$.data[0].row").value("1"))
                .andExpect(jsonPath("$.data[0].number").value(1))
                .andExpect(jsonPath("$.data[1].number").value(2));

        assertThat(seats.findAllById(oldSeatIds)).isEmpty();
        assertThat(seats.findByConcertIdOrderBySectionAscSeatRowAscSeatNumberAsc(id))
                .hasSize(seatCount)
                .allSatisfy(seat -> {
                    assertThat(seat.getSection()).isEqualTo("A");
                    assertThat(seat.getGrade()).isEqualTo(SeatGrade.R);
                    assertThat(seat.getPrice()).isEqualTo(20000);
                    assertThat(seat.getStatus()).isEqualTo(SeatStatus.AVAILABLE);
                });
    }

    @Test
    void concertMutationsRequireAdminForEveryHttpMethod() throws Exception {
        ConcertResponse created = concerts.createConcert(request("Secured", "Artist", 1));
        for (String role : List.of("anonymous", "USER")) {
            for (MockHttpServletRequestBuilder mutation : List.of(post("/api/concerts"),
                    put("/api/concerts/{id}", created.id()), delete("/api/concerts/{id}", created.id()))) {
                if (!role.equals("anonymous")) {
                    mutation.header(HttpHeaders.AUTHORIZATION, bearer(role));
                }
                mvc.perform(mutation.contentType(MediaType.APPLICATION_JSON)
                                .content(json(request("Rejected", "Artist", 1))))
                        .andExpect(role.equals("anonymous") ? status().isUnauthorized() : status().isForbidden());
            }
        }
        assertThat(concertRepository.findById(created.id()).orElseThrow().getTitle()).isEqualTo("Secured");
        assertThat(concertRepository.count()).isEqualTo(1);
    }

    @Test
    void createAndUpdateValidateNestedSeatPlansAndConcertFields() throws Exception {
        ConcertResponse created = concerts.createConcert(request("Valid", "Artist", 1));
        for (String field : List.of("title", "artist", "venue", "concertDate", "price", "imageUrl", "seatPlans")) {
            var body = body(request("Valid", "Artist", 1));
            var object = (com.fasterxml.jackson.databind.node.ObjectNode) body;
            switch (field) {
                case "title", "artist", "venue" -> object.put(field, " ");
                case "concertDate" -> object.put(field, LocalDateTime.now().minusDays(1).toString());
                case "price" -> object.put(field, -1);
                case "imageUrl" -> object.put(field, "x".repeat(501));
                case "seatPlans" -> object.putArray(field);
                default -> throw new AssertionError(field);
            }
            assertInvalidCreateAndUpdate(created.id(), object.toString(), field);
        }
        for (String field : List.of("section", "grade", "price", "seatCount", "seatsPerRow")) {
            var body = (com.fasterxml.jackson.databind.node.ObjectNode) body(request("Valid", "Artist", 1));
            var plan = (com.fasterxml.jackson.databind.node.ObjectNode) body.path("seatPlans").get(0);
            switch (field) {
                case "section" -> plan.put(field, " ");
                case "grade" -> plan.putNull(field);
                case "price" -> plan.put(field, -1);
                default -> plan.put(field, 0);
            }
            assertInvalidCreateAndUpdate(created.id(), body.toString(), "seatPlans");
        }
        assertThat(concertRepository.findById(created.id()).orElseThrow().getTitle()).isEqualTo("Valid");
        assertThat(concertRepository.count()).isEqualTo(1);
    }

    @Test
    void manualSoldOutAndDuplicateSectionsAreRejectedByBothMutations() throws Exception {
        ConcertResponse created = concerts.createConcert(request("Valid", "Artist", 1));
        var body = (com.fasterxml.jackson.databind.node.ObjectNode) body(request("Valid", "Artist", 1));
        body.put("status", "SOLD_OUT");
        assertInvalidCreateAndUpdate(created.id(), body.toString(), "SOLD_OUT");
        body.put("status", "AVAILABLE");
        ((com.fasterxml.jackson.databind.node.ArrayNode) body.path("seatPlans"))
                .add(mapper.valueToTree(new SeatPlanRequest(" A ", SeatGrade.R, 10000, 1, 1)));
        assertInvalidCreateAndUpdate(created.id(), body.toString(), "section");
    }

    @Test
    void bookedConcertCannotReplaceSeatConfiguration() throws Exception {
        ConcertResponse created = concerts.createConcert(request("Booked", "Artist", 1));
        User user = users.save(User.builder().email(UUID.randomUUID() + "@example.test")
                .password(UUID.randomUUID().toString()).name("Owner").build());
        long seatId = seats.findByConcertIdOrderBySectionAscSeatRowAscSeatNumberAsc(created.id()).get(0).getId();
        bookings.createBooking(user.getId(), new BookingCreateRequest(created.id(), seatId));
        mvc.perform(admin(put("/api/concerts/{id}", created.id())).contentType(MediaType.APPLICATION_JSON)
                        .content(json(request("Replacement", "Artist", 1))))
                .andExpect(status().isConflict());
        assertThat(seats.existsById(seatId)).isTrue();
        assertThat(concertRepository.findById(created.id()).orElseThrow().getTitle()).isEqualTo("Booked");
    }

    private void assertInvalidCreateAndUpdate(long id, String body, String field) throws Exception {
        for (MockHttpServletRequestBuilder mutation : List.of(post("/api/concerts"), put("/api/concerts/{id}", id))) {
            mvc.perform(admin(mutation).contentType(MediaType.APPLICATION_JSON).content(body))
                    .andExpect(status().isBadRequest())
                    .andExpect(jsonPath("$.success").value(false))
                    .andExpect(jsonPath("$.message", containsString(field)));
        }
    }

    private String json(ConcertCreateRequest request) {
        return body(request).toString();
    }

    private com.fasterxml.jackson.databind.node.ObjectNode body(ConcertCreateRequest request) {
        var body = mapper.createObjectNode();
        body.put("title", request.title());
        body.put("artist", request.artist());
        body.put("venue", request.venue());
        body.put("concertDate", request.concertDate().toString());
        body.put("price", request.price());
        if (request.imageUrl() == null) body.putNull("imageUrl");
        else body.put("imageUrl", request.imageUrl());
        if (request.status() == null) body.putNull("status");
        else body.put("status", request.status().name());
        body.set("seatPlans", mapper.valueToTree(request.seatPlans()));
        return body;
    }

    private ConcertCreateRequest request(String title, String artist, int days) {
        return new ConcertCreateRequest(title, artist, " Venue ", LocalDateTime.now().plusDays(days),
                15000, null, null, List.of(new SeatPlanRequest("a", SeatGrade.VIP, 15000, 3, 2)));
    }

    private MockHttpServletRequestBuilder admin(MockHttpServletRequestBuilder request) {
        return request.header(HttpHeaders.AUTHORIZATION, bearer("ADMIN"));
    }

    private String bearer(String role) {
        return "Bearer " + jwt.createAccessToken(1L, "admin@example.test", role);
    }
}
