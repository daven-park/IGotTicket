package com.ticketing.backend.domain.pet.controller;

import com.ticketing.backend.domain.pet.dto.PetCollectResponse;
import com.ticketing.backend.domain.pet.dto.PetFeedResponse;
import com.ticketing.backend.domain.pet.dto.PetState;
import com.ticketing.backend.domain.pet.entity.PetItem;
import com.ticketing.backend.domain.pet.entity.PetSpecies;
import com.ticketing.backend.domain.pet.service.PetException;
import com.ticketing.backend.domain.pet.service.PetService;
import com.ticketing.backend.domain.user.entity.UserRole;
import com.ticketing.backend.global.response.ApiResponse;
import com.ticketing.backend.global.security.AuthenticatedUser;
import jakarta.servlet.http.HttpServletRequest;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import tools.jackson.databind.JsonNode;

import java.util.UUID;

@RestController
@RequestMapping("/api/pet")
@RequiredArgsConstructor
public class PetController {

    private final PetService pets;

    @GetMapping
    public ResponseEntity<ApiResponse<PetState>> get(@AuthenticationPrincipal AuthenticatedUser user) {
        return ResponseEntity.ok(ApiResponse.success(pets.get(memberId(user))));
    }

    @PostMapping("/adopt")
    public ResponseEntity<ApiResponse<PetState>> adopt(@AuthenticationPrincipal AuthenticatedUser user,
                                                       @RequestBody JsonNode body) {
        long userId = memberId(user);
        requireObject(body, 1);
        PetSpecies species = readEnum(PetSpecies.class, readText(body, "species"));
        var result = pets.adopt(userId, species);
        return ResponseEntity.status(result.created() ? HttpStatus.CREATED : HttpStatus.OK)
                .body(ApiResponse.success(result.state()));
    }

    @PostMapping("/feed")
    public ResponseEntity<ApiResponse<PetFeedResponse>> feed(@AuthenticationPrincipal AuthenticatedUser user,
                                                            @RequestBody JsonNode body) {
        long userId = memberId(user);
        requireObject(body, 2);
        PetItem item = readEnum(PetItem.class, readText(body, "itemId"));
        UUID requestId = readUuid(readText(body, "requestId"));
        return ResponseEntity.ok(ApiResponse.success(pets.feed(userId, item, requestId)));
    }

    @PostMapping("/collect")
    public ResponseEntity<ApiResponse<PetCollectResponse>> collect(@AuthenticationPrincipal AuthenticatedUser user,
                                                                  @RequestBody JsonNode body) {
        long userId = memberId(user);
        requireObject(body, 0);
        return ResponseEntity.ok(ApiResponse.success(pets.collect(userId)));
    }

    @ExceptionHandler(PetException.class)
    ResponseEntity<ApiResponse<Void>> handlePetError(PetException exception) {
        return ResponseEntity.status(exception.getStatus())
                .body(ApiResponse.failure(exception.getMessage(), exception.getCode()));
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    ResponseEntity<ApiResponse<Void>> handleMalformedBody(HttpServletRequest request) {
        return handlePetError(request.isUserInRole(UserRole.BOT.name()) ? forbidden() : invalidRequest());
    }

    private static long memberId(AuthenticatedUser user) {
        if (user.getRole() == UserRole.BOT) {
            throw forbidden();
        }
        return user.getId();
    }

    private static void requireObject(JsonNode body, int size) {
        if (!body.isObject() || body.size() != size) {
            throw invalidRequest();
        }
    }

    private static String readText(JsonNode body, String field) {
        JsonNode value = body.path(field);
        if (!value.isString()) {
            throw invalidRequest();
        }
        return value.stringValue();
    }

    private static <E extends Enum<E>> E readEnum(Class<E> type, String text) {
        try {
            return Enum.valueOf(type, text);
        } catch (IllegalArgumentException e) {
            throw invalidRequest();
        }
    }

    private static UUID readUuid(String text) {
        UUID id;
        try {
            id = UUID.fromString(text);
        } catch (IllegalArgumentException e) {
            throw invalidRequest();
        }
        if (!id.toString().equalsIgnoreCase(text)) {
            throw invalidRequest();
        }
        return id;
    }

    private static PetException forbidden() {
        return new PetException(HttpStatus.FORBIDDEN, null, "봇 계정은 펫 기능을 사용할 수 없습니다.");
    }

    private static PetException invalidRequest() {
        return new PetException(HttpStatus.BAD_REQUEST, "INVALID_PET_REQUEST", "펫 요청 형식이 올바르지 않습니다.");
    }
}
