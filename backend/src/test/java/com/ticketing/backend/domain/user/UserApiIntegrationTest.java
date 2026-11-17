package com.ticketing.backend.domain.user;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.ticketing.backend.domain.user.repository.UserRepository;
import com.ticketing.backend.global.util.JwtUtil;
import com.ticketing.backend.support.IntegrationTestSupport;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.test.web.servlet.MockMvc;

import java.util.Map;
import java.util.UUID;

import static org.assertj.core.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class UserApiIntegrationTest extends IntegrationTestSupport {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;
    @Autowired UserRepository users;
    @Autowired PasswordEncoder encoder;
    @Autowired JwtUtil jwt;

    @Test
    void getMeReturnsOnlyAuthenticatedUsersPublicProfile() throws Exception {
        Account first = account("first@example.test");
        account("second@example.test");
        mvc.perform(get("/api/users/me").header(HttpHeaders.AUTHORIZATION, first.bearer()))
                .andExpect(status().isOk()).andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.data.id").value(first.id()))
                .andExpect(jsonPath("$.data.email").value(first.email()))
                .andExpect(jsonPath("$.data.name").value("Member"))
                .andExpect(jsonPath("$.data.role").value("USER"))
                .andExpect(jsonPath("$.data.createdAt").isNotEmpty())
                .andExpect(jsonPath("$.data.password").doesNotExist());
    }

    @Test
    void updateNameCommitsOnlyOwnProfileAndPreservesPassword() throws Exception {
        Account first = account("first@example.test"), second = account("second@example.test");
        String previousHash = users.findById(first.id()).orElseThrow().getPassword();
        mvc.perform(put("/api/users/me").header(HttpHeaders.AUTHORIZATION, first.bearer())
                        .contentType(MediaType.APPLICATION_JSON).content(mapper.writeValueAsString(Map.of("name", " Changed "))))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data.name").value("Changed"))
                .andExpect(jsonPath("$.data.email").value(first.email()))
                .andExpect(jsonPath("$.data.role").value("USER"))
                .andExpect(jsonPath("$.data.password").doesNotExist());
        var changed = users.findById(first.id()).orElseThrow();
        assertThat(changed.getName()).isEqualTo("Changed");
        assertThat(changed.getPassword()).isEqualTo(previousHash);
        assertThat(users.findById(second.id()).orElseThrow().getName()).isEqualTo("Member");
        mvc.perform(get("/api/users/me").header(HttpHeaders.AUTHORIZATION, first.bearer()))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data.name").value("Changed"));
    }

    @Test
    void changingPasswordPersistsHashAndOnlyNewPasswordCanLogIn() throws Exception {
        Account first = account("first@example.test");
        String replacement = UUID.randomUUID().toString();
        mvc.perform(put("/api/users/me").header(HttpHeaders.AUTHORIZATION, first.bearer())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(mapper.writeValueAsString(Map.of("name", "Changed", "password", replacement))))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data.password").doesNotExist());
        String stored = users.findById(first.id()).orElseThrow().getPassword();
        assertThat(stored).isNotEqualTo(replacement);
        assertThat(encoder.matches(replacement, stored)).isTrue();
        assertThat(encoder.matches(first.password(), stored)).isFalse();
        mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                        .content(mapper.writeValueAsString(Map.of("email", first.email(), "password", first.password()))))
                .andExpect(status().isUnauthorized());
        mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                        .content(mapper.writeValueAsString(Map.of("email", first.email(), "password", replacement))))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data.accessToken").isNotEmpty());
    }

    @Test
    void whitespacePasswordLeavesHashUnchanged() throws Exception {
        Account first = account("first@example.test");
        String original = users.findById(first.id()).orElseThrow().getPassword();
        mvc.perform(put("/api/users/me").header(HttpHeaders.AUTHORIZATION, first.bearer())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(mapper.writeValueAsString(Map.of("name", "Changed", "password", "        "))))
                .andExpect(status().isOk());
        assertThat(users.findById(first.id()).orElseThrow().getPassword()).isEqualTo(original);
    }

    @Test
    void bothProfileEndpointsRejectAnonymousAndRefreshTokenAuthentication() throws Exception {
        for (String bearer : new String[]{"", "Bearer " + jwt.createRefreshToken(1L)}) {
            mvc.perform(get("/api/users/me").header(HttpHeaders.AUTHORIZATION, bearer))
                    .andExpect(status().isUnauthorized());
            mvc.perform(put("/api/users/me").header(HttpHeaders.AUTHORIZATION, bearer)
                            .contentType(MediaType.APPLICATION_JSON).content(mapper.writeValueAsString(Map.of("name", "Changed"))))
                    .andExpect(status().isUnauthorized());
        }
    }

    @Test
    void bothProfileEndpointsReturnNotFoundForDeletedUser() throws Exception {
        String bearer = "Bearer " + jwt.createAccessToken(999_999L, "deleted@example.test", "USER");
        mvc.perform(get("/api/users/me").header(HttpHeaders.AUTHORIZATION, bearer))
                .andExpect(status().isNotFound()).andExpect(jsonPath("$.success").value(false));
        mvc.perform(put("/api/users/me").header(HttpHeaders.AUTHORIZATION, bearer)
                        .contentType(MediaType.APPLICATION_JSON).content(mapper.writeValueAsString(Map.of("name", "Changed"))))
                .andExpect(status().isNotFound()).andExpect(jsonPath("$.success").value(false));
    }

    @Test
    void invalidProfilePayloadsAreRejectedWithoutChangingDatabase() throws Exception {
        Account first = account("first@example.test");
        String original = users.findById(first.id()).orElseThrow().getPassword();
        for (Map<String, String> invalid : java.util.List.of(
                Map.of("name", " "), Map.of("name", "x".repeat(51)), Map.of("password", UUID.randomUUID().toString()),
                Map.of("name", "Changed", "password", UUID.randomUUID().toString().substring(0, 7)),
                Map.of("name", "Changed", "password", UUID.randomUUID().toString().repeat(3)))) {
            mvc.perform(put("/api/users/me").header(HttpHeaders.AUTHORIZATION, first.bearer())
                            .contentType(MediaType.APPLICATION_JSON).content(mapper.writeValueAsString(invalid)))
                    .andExpect(status().isBadRequest()).andExpect(jsonPath("$.success").value(false));
        }
        var unchanged = users.findById(first.id()).orElseThrow();
        assertThat(unchanged.getName()).isEqualTo("Member");
        assertThat(unchanged.getPassword()).isEqualTo(original);
    }

    private Account account(String email) throws Exception {
        String password = UUID.randomUUID().toString();
        String body = mvc.perform(post("/api/auth/signup").contentType(MediaType.APPLICATION_JSON)
                        .content(mapper.writeValueAsString(Map.of("email", email, "password", password, "name", "Member"))))
                .andExpect(status().isCreated()).andReturn().getResponse().getContentAsString();
        JsonNode data = mapper.readTree(body).path("data");
        long id = data.path("id").asLong();
        return new Account(id, email, password, "Bearer " + jwt.createAccessToken(id, email, "USER"));
    }

    private record Account(long id, String email, String password, String bearer) { }
}
