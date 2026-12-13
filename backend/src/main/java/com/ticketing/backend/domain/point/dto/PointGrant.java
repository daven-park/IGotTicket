package com.ticketing.backend.domain.point.dto;

import com.ticketing.backend.domain.point.entity.PointSourceType;

public record PointGrant(int amount, PointSourceType sourceType, String createdAt) {}
