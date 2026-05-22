package com.ticketing.backend.domain.user.controller;

import com.ticketing.backend.domain.user.dto.UpdateMyProfileRequest;
import com.ticketing.backend.domain.user.dto.UserResponse;
import com.ticketing.backend.domain.user.service.UserService;
import com.ticketing.backend.global.response.ApiResponse;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/users")
@RequiredArgsConstructor
public class UserController {

    private final UserService userService;

    @GetMapping("/me")
    public ResponseEntity<ApiResponse<UserResponse>> me(Authentication authentication) {
        return ResponseEntity.ok(ApiResponse.success(userService.getMe(authentication)));
    }

    @PutMapping("/me")
    public ResponseEntity<ApiResponse<UserResponse>> updateMe(
            Authentication authentication,
            @RequestBody @Valid UpdateMyProfileRequest request
    ) {
        return ResponseEntity.ok(ApiResponse.success(userService.updateMe(authentication, request)));
    }
}

