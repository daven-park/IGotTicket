package com.ticketing.backend.domain.auth.service;

import com.ticketing.backend.domain.auth.dto.LoginRequest;
import com.ticketing.backend.domain.auth.dto.RefreshTokenRequest;
import com.ticketing.backend.domain.auth.dto.SignupRequest;
import com.ticketing.backend.domain.user.entity.User;
import com.ticketing.backend.domain.user.entity.UserRole;
import com.ticketing.backend.domain.user.repository.UserRepository;
import com.ticketing.backend.global.exception.DuplicateEmailException;
import com.ticketing.backend.global.exception.UnauthorizedException;
import com.ticketing.backend.global.util.JwtUtil;
import jakarta.persistence.EntityNotFoundException;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.test.util.ReflectionTestUtils;

import java.util.Optional;
import java.util.UUID;

import static org.assertj.core.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class AuthServiceTest {
    @Mock UserRepository users;
    @Mock PasswordEncoder encoder;
    @Mock TokenRevocationService revocations;
    JwtUtil jwt;
    AuthService service;
    String password;

    @BeforeEach
    void setUp() {
        password = UUID.randomUUID().toString();
        jwt = new JwtUtil(UUID.randomUUID().toString(), 60_000, 120_000);
        service = new AuthService(users, encoder, jwt, revocations);
    }

    @Nested
    @DisplayName("UIR-REAL-01")
    class BotLogin {

        @Test
        @DisplayName("UIR-REAL-01 BOT 계정의 로그인을 거부한다")
        void login_rejectsBotBeforePasswordVerification() {
            User bot = bot();
            when(users.findByEmail(bot.getEmail())).thenReturn(Optional.of(bot));

            assertThatThrownBy(() -> service.login(new LoginRequest(bot.getEmail(), password)))
                    .isInstanceOf(UnauthorizedException.class);
            verifyNoInteractions(encoder);
        }

        @Test
        @DisplayName("UIR-REAL-01 BOT 로그인과 잘못된 자격 증명은 같은 응답을 반환한다")
        void login_botMatchesIncorrectCredentials() {
            User bot = bot();
            User regular = user(7L);
            when(users.findByEmail(bot.getEmail())).thenReturn(Optional.of(bot));
            when(users.findByEmail(regular.getEmail())).thenReturn(Optional.of(regular));
            when(encoder.matches(password, regular.getPassword())).thenReturn(false);

            Throwable wrongPassword = catchThrowable(() -> service.login(new LoginRequest(regular.getEmail(), password)));
            assertThatThrownBy(() -> service.login(new LoginRequest(bot.getEmail(), password)))
                    .isExactlyInstanceOf(wrongPassword.getClass()).hasMessage(wrongPassword.getMessage());
        }

        private User bot() {
            return User.builder().email("bot@example.test").name("Bot").password("!")
                    .role(UserRole.BOT).build();
        }
    }

    @Test
    void signupNormalizesEmailAndNameAndStoresEncodedPasswordWithUserRole() {
        String encoded = UUID.randomUUID().toString();
        when(encoder.encode(password)).thenReturn(encoded);
        when(users.save(any(User.class))).thenAnswer(call -> {
            User saved = call.getArgument(0);
            assertThat(saved.getEmail()).isEqualTo("member@example.test");
            assertThat(saved.getName()).isEqualTo("Member");
            assertThat(saved.getPassword()).isEqualTo(encoded).isNotEqualTo(password);
            assertThat(saved.getRole()).isEqualTo(UserRole.USER);
            ReflectionTestUtils.setField(saved, "id", 7L);
            return saved;
        });

        var result = service.signup(new SignupRequest(" Member@Example.Test ", password, " Member "));

        assertThat(result.id()).isEqualTo(7L);
        assertThat(result.email()).isEqualTo("member@example.test");
        assertThat(result.name()).isEqualTo("Member");
        verify(users).existsByEmail("member@example.test");
    }

    @Test
    void signupRejectsDuplicateNormalizedEmailWithoutEncodingOrSaving() {
        when(users.existsByEmail("member@example.test")).thenReturn(true);
        assertThatThrownBy(() -> service.signup(new SignupRequest(" MEMBER@example.test ", password, "Member")))
                .isInstanceOf(DuplicateEmailException.class);
        verifyNoInteractions(encoder);
        verify(users, never()).save(any());
    }

    @Test
    void loginNormalizesEmailAndReturnsTokensForStoredIdentity() {
        User user = user(7L);
        when(users.findByEmail(user.getEmail())).thenReturn(Optional.of(user));
        when(encoder.matches(password, user.getPassword())).thenReturn(true);

        var result = service.login(new LoginRequest(" MEMBER@example.test ", password));

        assertThat(jwt.isAccessToken(result.accessToken())).isTrue();
        assertThat(jwt.isRefreshToken(result.refreshToken())).isTrue();
        assertThat(jwt.getUserId(result.accessToken())).isEqualTo(7L);
        assertThat(jwt.getUserId(result.refreshToken())).isEqualTo(7L);
        assertThat(jwt.getEmail(result.accessToken())).isEqualTo(user.getEmail());
        assertThat(jwt.getRole(result.accessToken())).isEqualTo("USER");
        assertThat(result.user().id()).isEqualTo(7L);
        assertThat(result.user().name()).isEqualTo("Member");
    }

    @Test
    void loginRejectsUnknownEmailWithoutCheckingPassword() {
        when(users.findByEmail("missing@example.test")).thenReturn(Optional.empty());
        assertThatThrownBy(() -> service.login(new LoginRequest("missing@example.test", password)))
                .isInstanceOf(UnauthorizedException.class);
        verifyNoInteractions(encoder);
    }

    @Test
    void loginRejectsIncorrectPassword() {
        User user = user(7L);
        when(users.findByEmail(user.getEmail())).thenReturn(Optional.of(user));
        when(encoder.matches(password, user.getPassword())).thenReturn(false);
        assertThatThrownBy(() -> service.login(new LoginRequest(user.getEmail(), password)))
                .isInstanceOf(UnauthorizedException.class);
    }

    @Test
    void refreshIssuesAccessTokenUsingCurrentStoredProfile() {
        User user = user(7L);
        String refresh = jwt.createRefreshToken(7L);
        when(users.findById(7L)).thenReturn(Optional.of(user));
        var result = service.refresh(new RefreshTokenRequest(refresh));
        assertThat(jwt.isAccessToken(result.accessToken())).isTrue();
        assertThat(jwt.getUserId(result.accessToken())).isEqualTo(7L);
        assertThat(jwt.getEmail(result.accessToken())).isEqualTo(user.getEmail());
        verify(revocations).isRevoked(refresh);
    }

    @Test
    void refreshRejectsMalformedTokenBeforeReadingRedisOrDatabase() {
        assertThatThrownBy(() -> service.refresh(new RefreshTokenRequest(UUID.randomUUID().toString())))
                .isInstanceOf(UnauthorizedException.class);
        verifyNoInteractions(revocations, users);
    }

    @Test
    void refreshRejectsAccessTokenBeforeReadingRedisOrDatabase() {
        assertThatThrownBy(() -> service.refresh(new RefreshTokenRequest(access(7L))))
                .isInstanceOf(UnauthorizedException.class);
        verifyNoInteractions(revocations, users);
    }

    @Test
    void refreshRejectsRevokedTokenWithoutLookingUpUser() {
        String refresh = jwt.createRefreshToken(7L);
        when(revocations.isRevoked(refresh)).thenReturn(true);
        assertThatThrownBy(() -> service.refresh(new RefreshTokenRequest(refresh)))
                .isInstanceOf(UnauthorizedException.class);
        verifyNoInteractions(users);
    }

    @Test
    void refreshRejectsTokenWhoseUserWasDeleted() {
        String refresh = jwt.createRefreshToken(7L);
        when(users.findById(7L)).thenReturn(Optional.empty());
        assertThatThrownBy(() -> service.refresh(new RefreshTokenRequest(refresh)))
                .isInstanceOf(EntityNotFoundException.class);
    }

    @Test
    void logoutRevokesBothTokensForSameUser() {
        String access = access(7L), refresh = jwt.createRefreshToken(7L);
        service.logout(access, refresh);
        verify(revocations).revoke(access);
        verify(revocations).revoke(refresh);
    }

    @Test
    void logoutRejectsTokensForDifferentUsersWithoutRevokingEither() {
        assertThatThrownBy(() -> service.logout(access(7L), jwt.createRefreshToken(8L)))
                .isInstanceOf(UnauthorizedException.class);
        verifyNoInteractions(revocations);
    }

    @Test
    void logoutRejectsWrongTokenKindsWithoutRevokingEither() {
        assertThatThrownBy(() -> service.logout(jwt.createRefreshToken(7L), jwt.createRefreshToken(7L)))
                .isInstanceOf(UnauthorizedException.class);
        assertThatThrownBy(() -> service.logout(access(7L), access(7L)))
                .isInstanceOf(UnauthorizedException.class);
        verifyNoInteractions(revocations);
    }

    private String access(Long id) {
        return jwt.createAccessToken(id, "member@example.test", "USER");
    }

    private User user(Long id) {
        User user = User.builder().email("member@example.test").password(UUID.randomUUID().toString())
                .name("Member").role(UserRole.USER).build();
        ReflectionTestUtils.setField(user, "id", id);
        return user;
    }
}
