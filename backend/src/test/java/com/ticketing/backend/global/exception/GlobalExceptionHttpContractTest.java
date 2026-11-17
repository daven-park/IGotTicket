package com.ticketing.backend.global.exception;

import jakarta.persistence.EntityNotFoundException;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

import java.util.stream.Stream;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class GlobalExceptionHttpContractTest {
    static Stream<Arguments> domainFailures() {
        return Stream.of(
                Arguments.of(new DuplicateEmailException("duplicate"), 409),
                Arguments.of(new BookingConflictException("conflict"), 409),
                Arguments.of(new ConcertUpdateNotAllowedException("locked"), 409),
                Arguments.of(new ForbiddenException("forbidden"), 403),
                Arguments.of(new UnauthorizedException("unauthorized"), 401),
                Arguments.of(new EntityNotFoundException("missing"), 404),
                Arguments.of(new IllegalArgumentException("invalid"), 400),
                Arguments.of(new QueueAdmissionNotReadyException("waiting"), 409),
                Arguments.of(new QueueSessionExpiredException("expired"), 410),
                Arguments.of(new QueueAdmissionDeniedException("denied"), 403)
        );
    }

    @ParameterizedTest
    @MethodSource("domainFailures")
    void mapsDomainFailuresThroughControllerAdvice(RuntimeException failure, int status) throws Exception {
        mvc(failure).perform(get("/failure"))
                .andExpect(status().is(status))
                .andExpect(content().contentTypeCompatibleWith("application/json"))
                .andExpect(jsonPath("$.success").value(false))
                .andExpect(jsonPath("$.message").value(failure.getMessage()))
                .andExpect(jsonPath("$.data").doesNotExist());
    }

    @Test
    void overloadedLoginIncludesConfiguredRetryDelay() throws Exception {
        mvc(new LoginOverloadedException(7)).perform(get("/failure"))
                .andExpect(status().isTooManyRequests())
                .andExpect(header().string("Retry-After", "7"))
                .andExpect(jsonPath("$.success").value(false));
    }

    @Test
    void unexpectedFailureDoesNotExposeExceptionMessage() throws Exception {
        mvc(new IllegalStateException("internal-detail-sentinel")).perform(get("/failure"))
                .andExpect(status().isInternalServerError())
                .andExpect(jsonPath("$.success").value(false))
                .andExpect(jsonPath("$.message").value("서버 내부 오류가 발생했습니다."));
    }

    @Test
    void validationFailureIncludesFieldNameWithoutRejectedValue() throws Exception {
        String rejected = "rejected-value-sentinel";
        mvc(new IllegalStateException()).perform(post("/validation")
                        .contentType("application/json").content("{\"name\":\"" + rejected + "\"}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.success").value(false))
                .andExpect(jsonPath("$.message").value(org.hamcrest.Matchers.containsString("name:")))
                .andExpect(content().string(org.hamcrest.Matchers.not(org.hamcrest.Matchers.containsString(rejected))));
    }

    private MockMvc mvc(RuntimeException failure) {
        return MockMvcBuilders.standaloneSetup(new FailureController(failure))
                .setControllerAdvice(new GlobalExceptionHandler()).build();
    }

    record ValidatedName(@NotBlank @Size(max = 8) String name) { }

    @RestController
    static class FailureController {
        private final RuntimeException failure;

        FailureController(RuntimeException failure) { this.failure = failure; }

        @GetMapping("/failure")
        public void fail() { throw failure; }

        @PostMapping("/validation")
        public void validate(@Valid @RequestBody ValidatedName body) { }
    }
}
