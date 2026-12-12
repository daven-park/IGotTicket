package com.ticketing.backend.domain.real.service;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@DisplayName("UIR-ROUND-04")
class RealRoundServiceTest extends RoundBookingSupport {

    @Test
    @DisplayName("rejects an extra booking after securing a seat with 409 REAL_ALREADY_SECURED")
    void rejectsExtraBooking() throws Exception {
        book(first, firstSeat).andExpect(status().isCreated());
        book(first, firstSeat + 1).andExpect(status().isConflict())
                .andExpect(jsonPath("$.code").value("REAL_ALREADY_SECURED"));
        assertThat(db.queryForObject("SELECT count(*) FROM bookings WHERE concert_id = ?", Long.class, concert))
                .isEqualTo(1);
    }

    @Test
    @DisplayName("keeps the round open after one participant secures a seat")
    void staysOpen() throws Exception {
        book(first, firstSeat).andExpect(status().isCreated());
        assertOpen();
    }
}
