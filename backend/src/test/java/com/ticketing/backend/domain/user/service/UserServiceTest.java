package com.ticketing.backend.domain.user.service;

import com.ticketing.backend.domain.user.dto.UpdateMyProfileRequest;
import com.ticketing.backend.domain.user.entity.User;
import com.ticketing.backend.domain.user.entity.UserRole;
import com.ticketing.backend.domain.user.repository.UserRepository;
import com.ticketing.backend.global.exception.UnauthorizedException;
import com.ticketing.backend.global.security.AuthenticatedUser;
import jakarta.persistence.EntityNotFoundException;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.test.util.ReflectionTestUtils;

import java.util.Optional;
import java.util.UUID;

import static org.assertj.core.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class UserServiceTest {
    @Mock UserRepository users;
    @Mock PasswordEncoder encoder;
    @InjectMocks UserService service;
    User user;
    Authentication authentication;

    @BeforeEach
    void setUp() {
        user = User.builder().email("member@example.test").password(UUID.randomUUID().toString())
                .name("Member").role(UserRole.USER).build();
        ReflectionTestUtils.setField(user, "id", 7L);
        authentication = new UsernamePasswordAuthenticationToken(AuthenticatedUser.from(user), null);
    }

    @Test
    void getMeReturnsStoredProfileForAuthenticatedUser() {
        when(users.findById(7L)).thenReturn(Optional.of(user));
        var result = service.getMe(authentication);
        assertThat(result.id()).isEqualTo(7L);
        assertThat(result.email()).isEqualTo(user.getEmail());
        assertThat(result.name()).isEqualTo("Member");
        assertThat(result.role()).isEqualTo("USER");
    }

    @Test
    void updateMeTrimsNameAndEncodesNewPassword() {
        when(users.findById(7L)).thenReturn(Optional.of(user));
        String password = UUID.randomUUID().toString(), encoded = UUID.randomUUID().toString();
        when(encoder.encode(password)).thenReturn(encoded);
        var result = service.updateMe(authentication, new UpdateMyProfileRequest(" Changed ", password));
        assertThat(result.name()).isEqualTo("Changed");
        assertThat(user.getName()).isEqualTo("Changed");
        assertThat(user.getPassword()).isEqualTo(encoded);
        assertThat(user.getEmail()).isEqualTo("member@example.test");
        assertThat(user.getRole()).isEqualTo(UserRole.USER);
    }

    @Test
    void updateMeWithoutPasswordPreservesStoredHash() {
        when(users.findById(7L)).thenReturn(Optional.of(user));
        String original = user.getPassword();
        service.updateMe(authentication, new UpdateMyProfileRequest("Changed", null));
        assertThat(user.getPassword()).isEqualTo(original);
        verifyNoInteractions(encoder);
    }

    @Test
    void updateMeWithWhitespacePasswordDoesNotEncodeOrReplaceHash() {
        when(users.findById(7L)).thenReturn(Optional.of(user));
        String original = user.getPassword();
        service.updateMe(authentication, new UpdateMyProfileRequest("Changed", "        "));
        assertThat(user.getPassword()).isEqualTo(original);
        verifyNoInteractions(encoder);
    }

    @Test
    void bothOperationsRejectMissingAuthenticationWithoutQueryingDatabase() {
        assertThatThrownBy(() -> service.getMe(null)).isInstanceOf(UnauthorizedException.class);
        assertThatThrownBy(() -> service.updateMe(null, new UpdateMyProfileRequest("Changed", null)))
                .isInstanceOf(UnauthorizedException.class);
        verifyNoInteractions(users, encoder);
    }

    @Test
    void bothOperationsRejectUnexpectedPrincipalWithoutQueryingDatabase() {
        Authentication wrong = new UsernamePasswordAuthenticationToken("anonymous", null);
        assertThatThrownBy(() -> service.getMe(wrong)).isInstanceOf(UnauthorizedException.class);
        assertThatThrownBy(() -> service.updateMe(wrong, new UpdateMyProfileRequest("Changed", null)))
                .isInstanceOf(UnauthorizedException.class);
        verifyNoInteractions(users, encoder);
    }

    @Test
    void bothOperationsRejectDeletedAuthenticatedUser() {
        when(users.findById(7L)).thenReturn(Optional.empty());
        assertThatThrownBy(() -> service.getMe(authentication)).isInstanceOf(EntityNotFoundException.class);
        assertThatThrownBy(() -> service.updateMe(authentication, new UpdateMyProfileRequest("Changed", null)))
                .isInstanceOf(EntityNotFoundException.class);
        verifyNoInteractions(encoder);
    }
}
