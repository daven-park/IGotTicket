package com.ticketing.backend.global.filter;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.ticketing.backend.domain.queue.model.QueueAdmission;
import com.ticketing.backend.domain.queue.service.QueueAdmissionService;
import com.ticketing.backend.global.exception.QueueAdmissionDeniedException;
import com.ticketing.backend.global.response.ApiResponse;
import com.ticketing.backend.global.security.AuthenticatedUser;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import lombok.RequiredArgsConstructor;

import org.springframework.http.MediaType;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;


import java.io.IOException;
import java.nio.charset.StandardCharsets;

@RequiredArgsConstructor
@Component
public class QueueAdmissionFilter extends OncePerRequestFilter {

    private final QueueAdmissionService queueAdmissionService;
    private final ObjectMapper objectMapper;

    public static final String QUEUE_ADMISSION_ATTRIBUTE = "queueAdmission";

    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        return !("POST".equals(request.getMethod())
                && "/api/bookings".equals(request.getRequestURI()));
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain filterChain) throws ServletException, IOException {
        Authentication authentication = SecurityContextHolder.getContext().getAuthentication();

        if (authentication == null
                || !(authentication.getPrincipal() instanceof AuthenticatedUser user)) {
            filterChain.doFilter(request, response);
            return;
        }

        String token = request.getHeader("X-Queue-Token");
        if (token == null || token.isBlank()) {
            // 대기열이 필요한지 여부는 request body의 concertId를 기준으로 controller에서 판단한다.
            // Filter에서 body를 읽으면 controller가 다시 읽을 수 없으므로 여기서는 정상 흐름을 넘긴다.
            filterChain.doFilter(request, response);
            return;
        }
        try {
            QueueAdmission admission = queueAdmissionService.validate(
                    token,
                    user.getId()
            );
            // 수정: 검증된 입장 권한을 controller에 전달한다. 이 값이 없으면 예매 생성은 진행되지 않는다.
            request.setAttribute(QUEUE_ADMISSION_ATTRIBUTE, admission);
            filterChain.doFilter(request, response);
        } catch (QueueAdmissionDeniedException e) {
            writeForbidden(response, e.getMessage());
            // 수정: 응답을 작성한 뒤 chain을 진행하지 않아 BookingController 호출을 차단한다.
            return;
        }
    }

    private void writeForbidden(HttpServletResponse response, String message) throws IOException {
        response.setStatus(HttpServletResponse.SC_FORBIDDEN);
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());

        objectMapper.writeValue(
                response.getWriter(),
                ApiResponse.failure(message)
        );
    }
}
