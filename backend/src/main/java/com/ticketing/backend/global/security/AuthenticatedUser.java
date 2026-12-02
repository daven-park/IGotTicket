package com.ticketing.backend.global.security;

import com.ticketing.backend.domain.practice.service.PracticeCaller;
import com.ticketing.backend.domain.user.entity.User;
import com.ticketing.backend.domain.user.entity.UserRole;
import lombok.Getter;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.userdetails.UserDetails;

import java.util.Collection;
import java.util.List;

@Getter
public class AuthenticatedUser implements UserDetails, PracticeCaller {

    private final Long id;
    private final String email;
    private final String password;
    private final UserRole role;
    private final List<GrantedAuthority> authorities;

    private AuthenticatedUser(Long id, String email, String password, UserRole role) {
        this.id = id;
        this.email = email;
        this.password = password;
        this.role = role;
        this.authorities = List.of(new SimpleGrantedAuthority("ROLE_" + role.name()));
    }

    public static AuthenticatedUser from(User user) {
        return new AuthenticatedUser(
                user.getId(),
                user.getEmail(),
                user.getPassword(),
                user.getRole()
        );
    }

    public static AuthenticatedUser fromClaims(Long id, String email, String role) {
        UserRole userRole = UserRole.valueOf(role);
        return new AuthenticatedUser(id, email, "", userRole);
    }

    @Override
    public String getUsername() {
        return email;
    }

    @Override
    public Collection<? extends GrantedAuthority> getAuthorities() {
        return authorities;
    }
}
