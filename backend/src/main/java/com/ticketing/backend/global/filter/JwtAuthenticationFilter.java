package com.ticketing.backend.global.filter;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.ticketing.backend.global.security.AuthenticatedUser;
import com.ticketing.backend.global.response.ApiResponse;
import com.ticketing.backend.global.observability.Phase7RequestDiagnostics;
import com.ticketing.backend.global.util.JwtUtil;
import com.ticketing.backend.domain.auth.service.TokenRevocationService;
import io.jsonwebtoken.Claims;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.dao.DataAccessException;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.authentication.WebAuthenticationDetailsSource;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Optional;

@Component
@RequiredArgsConstructor
@Slf4j
public class JwtAuthenticationFilter extends OncePerRequestFilter {

    private static final String AUTHORIZATION_HEADER = "Authorization";
    private static final String BEARER_PREFIX = "Bearer ";
    private static final String QUEUE_STATUS_PATH_PREFIX = "/api/queue/status/";
    private static final String SSE_TOKEN_PARAMETER = "token";

    private final JwtUtil jwtUtil;
    private final TokenRevocationService tokenRevocationService;
    private final ObjectMapper objectMapper;

    @Override
    protected boolean shouldNotFilterAsyncDispatch() {
        // SSE timeout/complete의 ASYNC dispatch는 이미 인증된 원 요청의 내부 후속 처리다.
        // Security 설정에서 이 dispatcher만 permitAll 처리하므로 JWT/Redis revoke 조회를
        // 다시 수행하지 않는다. query token이 보존되지 않아 403을 쓰려는 문제도 막는다.
        return true;
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request,
                                    HttpServletResponse response,
                                    FilterChain filterChain) throws ServletException, IOException {
        String token = resolveToken(request);
        Optional<Claims> claims = jwtUtil.parseIfValid(token);

        if (claims.isPresent()
                && jwtUtil.isAccessToken(claims.get())
                && SecurityContextHolder.getContext().getAuthentication() == null) {
            try {
                if (!tokenRevocationService.isRevoked(token)) {
                    AuthenticatedUser principal = AuthenticatedUser.fromClaims(
                            jwtUtil.getUserId(claims.get()),
                            jwtUtil.getEmail(claims.get()),
                            jwtUtil.getRole(claims.get())
                    );

                    UsernamePasswordAuthenticationToken authentication =
                            new UsernamePasswordAuthenticationToken(
                                    principal,
                                    null,
                                    principal.getAuthorities()
                            );
                    authentication.setDetails(new WebAuthenticationDetailsSource().buildDetails(request));
                    SecurityContextHolder.getContext().setAuthentication(authentication);
                }
            } catch (DataAccessException e) {
                writeRevocationUnavailable(request, response, e);
                return;
            }
        }
        filterChain.doFilter(request, response);
    }

    private void writeRevocationUnavailable(HttpServletRequest request,
                                            HttpServletResponse response,
                                            DataAccessException e) throws IOException {
        // Security filters execute before controller exception handling. Fail closed here
        // instead of allowing a Redis timeout to escape as an unclassified HTTP 500.
        var code = Phase7RequestDiagnostics.failure(Phase7RequestDiagnostics.Source.JWT_REVOCATION, e);
        log.warn("request_failure source=JWT_REVOCATION code={} status=503", code);
        response.setStatus(HttpStatus.SERVICE_UNAVAILABLE.value());
        response.setHeader(HttpHeaders.RETRY_AFTER, "1");
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        objectMapper.writeValue(
                response.getWriter(),
                ApiResponse.failure("인증 확인 시스템이 일시적으로 지연되고 있습니다. 잠시 후 다시 시도해주세요.")
        );
    }

    private String resolveToken(HttpServletRequest request) {
        String authorization = request.getHeader(AUTHORIZATION_HEADER);
        if (StringUtils.hasText(authorization) && authorization.startsWith(BEARER_PREFIX)) {
            return authorization.substring(BEARER_PREFIX.length());
        }

        // 수정: EventSource는 Authorization 헤더를 설정할 수 없다.
        // 쿼리 토큰 허용 범위를 인증이 필요한 queue 상태 SSE GET 하나로 제한한다.
        if (isQueueStatusSseRequest(request)) {
            return request.getParameter(SSE_TOKEN_PARAMETER);
        }

        return null;
    }

    private boolean isQueueStatusSseRequest(HttpServletRequest request) {
        if (!"GET".equalsIgnoreCase(request.getMethod())) {
            return false;
        }
        String path = request.getRequestURI();
        if (!path.startsWith(QUEUE_STATUS_PATH_PREFIX)) {
            return false;
        }
        String sessionPath = path.substring(QUEUE_STATUS_PATH_PREFIX.length());
        // Match the single SSE path variable, excluding snapshot and other child routes.
        return !sessionPath.isEmpty() && sessionPath.indexOf('/') < 0;
    }
}
