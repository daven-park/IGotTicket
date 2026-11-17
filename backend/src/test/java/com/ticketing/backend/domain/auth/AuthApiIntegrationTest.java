package com.ticketing.backend.domain.auth;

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

class AuthApiIntegrationTest extends IntegrationTestSupport {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;
    @Autowired UserRepository users;
    @Autowired PasswordEncoder encoder;
    @Autowired JwtUtil jwt;
    @Autowired org.springframework.core.env.Environment environment;

    @Test
    void signupPersistsEncodedPasswordAndReturnsPublicProfile() throws Exception {
        String password = password();
        mvc.perform(post("/api/auth/signup").contentType(MediaType.APPLICATION_JSON)
                        .content(mapper.writeValueAsString(Map.of("email", "Member@Example.Test", "password", password, "name", " Member "))))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.data.id").isNumber())
                .andExpect(jsonPath("$.data.email").value("member@example.test"))
                .andExpect(jsonPath("$.data.name").value("Member"))
                .andExpect(jsonPath("$.data.role").value("USER"))
                .andExpect(jsonPath("$.data.createdAt").isNotEmpty())
                .andExpect(jsonPath("$.data.password").doesNotExist());
        var stored = users.findByEmail("member@example.test").orElseThrow();
        assertThat(stored.getPassword()).isNotEqualTo(password);
        assertThat(encoder.matches(password, stored.getPassword())).isTrue();
    }

    @Test
    void duplicateEmailIsConflictAfterCaseNormalization() throws Exception {
        signup("member@example.test", password());
        mvc.perform(post("/api/auth/signup").contentType(MediaType.APPLICATION_JSON)
                        .content(mapper.writeValueAsString(Map.of("email", "MEMBER@example.test", "password", password(), "name", "Other"))))
                .andExpect(status().isConflict()).andExpect(jsonPath("$.success").value(false));
        assertThat(users.count()).isEqualTo(1);
    }

    @Test
    void loginAndRefreshIssueUsableTokensForPersistedUser() throws Exception {
        String password = password();
        JsonNode created = signup("member@example.test", password);
        String content = mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                        .content(mapper.writeValueAsString(Map.of("email", "MEMBER@example.test", "password", password))))
                .andExpect(status().isOk()).andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.data.user.id").value(created.at("/data/id").asLong()))
                .andExpect(jsonPath("$.data.user.email").value("member@example.test"))
                .andExpect(jsonPath("$.data.user.password").doesNotExist())
                .andReturn().getResponse().getContentAsString();
        JsonNode login = mapper.readTree(content).path("data");
        String access = login.path("accessToken").asText(), refresh = login.path("refreshToken").asText();
        assertThat(jwt.isAccessToken(access)).isTrue();
        assertThat(jwt.isRefreshToken(refresh)).isTrue();
        String renewedBody = mvc.perform(post("/api/auth/refresh").contentType(MediaType.APPLICATION_JSON)
                        .content(mapper.writeValueAsString(Map.of("refreshToken", refresh))))
                .andExpect(status().isOk()).andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.data.accessToken").isNotEmpty())
                .andReturn().getResponse().getContentAsString();
        String renewed = mapper.readTree(renewedBody).at("/data/accessToken").asText();
        assertThat(jwt.isAccessToken(renewed)).isTrue();
        assertThat(jwt.getUserId(renewed)).isEqualTo(created.at("/data/id").asLong());
        mvc.perform(get("/api/users/me").header(HttpHeaders.AUTHORIZATION, "Bearer " + renewed))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data.email").value("member@example.test"));
    }

    @Test
    void loginRejectsUnknownEmailAndWrongPasswordWithSamePublicMessage() throws Exception {
        signup("member@example.test", password());
        String firstMessage = null;
        for (String email : new String[]{"missing@example.test", "member@example.test"}) {
            String body = mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                            .content(mapper.writeValueAsString(Map.of("email", email, "password", password()))))
                    .andExpect(status().isUnauthorized()).andExpect(jsonPath("$.success").value(false))
                    .andExpect(jsonPath("$.data").isEmpty())
                    .andReturn().getResponse().getContentAsString();
            String message = mapper.readTree(body).path("message").asText();
            assertThat(message).isNotBlank();
            if (firstMessage != null) assertThat(message).isEqualTo(firstMessage);
            firstMessage = message;
        }
    }

    @Test
    void signupValidatesEmailPasswordAndNameBeforePersistence() throws Exception {
        for (Map<String, String> invalid : java.util.List.of(
                Map.of("email", "invalid", "password", password(), "name", "Member"),
                Map.of("email", "member@example.test", "password", UUID.randomUUID().toString().substring(0, 7), "name", "Member"),
                Map.of("email", "member@example.test", "password", password(), "name", " "),
                Map.of("email", "member@example.test", "password", password(), "name", "x".repeat(51)),
                Map.of("email", "member@example.test", "password", UUID.randomUUID().toString().repeat(3), "name", "Member"))) {
            mvc.perform(post("/api/auth/signup").contentType(MediaType.APPLICATION_JSON)
                            .content(mapper.writeValueAsString(invalid)))
                    .andExpect(status().isBadRequest()).andExpect(jsonPath("$.success").value(false));
        }
        assertThat(users.count()).isZero();
    }

    @Test
    void loginAndRefreshRejectBlankOrInvalidPayloads() throws Exception {
        for (Map<String, String> invalid : java.util.List.of(
                Map.of("email", "invalid", "password", password()),
                Map.of("email", "member@example.test", "password", " "))) {
            mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                            .content(mapper.writeValueAsString(invalid)))
                    .andExpect(status().isBadRequest()).andExpect(jsonPath("$.success").value(false));
        }
        mvc.perform(post("/api/auth/refresh").contentType(MediaType.APPLICATION_JSON)
                        .content(mapper.writeValueAsString(Map.of("refreshToken", " "))))
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.success").value(false));
    }

    @Test
    void refreshRejectsMalformedAccessExpiredAndDeletedUserTokens() throws Exception {
        JwtUtil expiredIssuer = new JwtUtil(environment.getRequiredProperty("jwt.secret"), -60_000, -60_000);
        for (String invalid : new String[]{UUID.randomUUID().toString(),
                jwt.createAccessToken(1L, "member@example.test", "USER"),
                expiredIssuer.createRefreshToken(1L)}) {
            mvc.perform(post("/api/auth/refresh").contentType(MediaType.APPLICATION_JSON)
                            .content(mapper.writeValueAsString(Map.of("refreshToken", invalid))))
                    .andExpect(status().isUnauthorized()).andExpect(jsonPath("$.success").value(false));
        }
        mvc.perform(post("/api/auth/refresh").contentType(MediaType.APPLICATION_JSON)
                        .content(mapper.writeValueAsString(Map.of("refreshToken", jwt.createRefreshToken(999_999L)))))
                .andExpect(status().isNotFound()).andExpect(jsonPath("$.success").value(false));
    }

    @Test
    void logoutRejectsMissingAuthenticationBlankRefreshAndDifferentOwner() throws Exception {
        mvc.perform(post("/api/auth/logout").contentType(MediaType.APPLICATION_JSON)
                        .content(mapper.writeValueAsString(Map.of("refreshToken", jwt.createRefreshToken(1L)))))
                .andExpect(status().isUnauthorized());
        String access = jwt.createAccessToken(1L, "member@example.test", "USER");
        mvc.perform(post("/api/auth/logout").header(HttpHeaders.AUTHORIZATION, "Bearer " + access)
                        .contentType(MediaType.APPLICATION_JSON).content(mapper.writeValueAsString(Map.of("refreshToken", " "))))
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.success").value(false));
        mvc.perform(post("/api/auth/logout").header(HttpHeaders.AUTHORIZATION, "Bearer " + access)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(mapper.writeValueAsString(Map.of("refreshToken", jwt.createRefreshToken(2L)))))
                .andExpect(status().isUnauthorized()).andExpect(jsonPath("$.success").value(false));
        // A rejected mixed-owner logout must leave the caller's token usable.
        assertThat(jwt.isValidToken(access)).isTrue();
        mvc.perform(post("/api/auth/logout").header(HttpHeaders.AUTHORIZATION, "Bearer " + access)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(mapper.writeValueAsString(Map.of("refreshToken", jwt.createRefreshToken(1L)))))
                .andExpect(status().isOk());
    }

    private JsonNode signup(String email, String password) throws Exception {
        String body = mvc.perform(post("/api/auth/signup").contentType(MediaType.APPLICATION_JSON)
                        .content(mapper.writeValueAsString(Map.of("email", email, "password", password, "name", "Member"))))
                .andExpect(status().isCreated()).andReturn().getResponse().getContentAsString();
        return mapper.readTree(body);
    }

    private String password() { return UUID.randomUUID().toString(); }
}
