package com.ticketing.backend.domain.real.dto;

import com.fasterxml.jackson.annotation.JsonCreator;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import tools.jackson.databind.JsonNode;

public record RealRoomCreateRequest(
        @NotBlank String templateId,
        @NotNull Integer seatCount,
        @NotNull Integer botCount,
        Integer waitMinutes
) {
    @JsonCreator(mode = JsonCreator.Mode.DELEGATING)
    public static RealRoomCreateRequest fromJson(JsonNode body) {
        JsonNode template = body.get("templateId");
        if (!body.isObject() || (template != null && !template.isString())) {
            throw new IllegalArgumentException("실전 방 요청 형식이 올바르지 않습니다.");
        }
        return new RealRoomCreateRequest(template == null ? null : template.stringValue(),
                readInteger(body, "seatCount"), readInteger(body, "botCount"), readInteger(body, "waitMinutes"));
    }

    private static Integer readInteger(JsonNode body, String field) {
        JsonNode value = body.get(field);
        if (value == null) {
            return null;
        }
        if (!value.isIntegralNumber() || !value.canConvertToInt()) {
            throw new IllegalArgumentException(field + " 값은 정수여야 합니다.");
        }
        return value.intValue();
    }
}
