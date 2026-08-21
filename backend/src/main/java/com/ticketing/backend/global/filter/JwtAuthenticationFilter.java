package com.ticketing.backend.global.filter;

import com.ticketing.backend.global.security.AuthenticatedUser;
import com.ticketing.backend.global.util.JwtUtil;
import com.ticketing.backend.domain.auth.service.TokenRevocationService;
import io.jsonwebtoken.Claims;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import lombok.RequiredArgsConstructor;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.authentication.WebAuthenticationDetailsSource;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.util.Optional;

@Component
@RequiredArgsConstructor
public class JwtAuthenticationFilter extends OncePerRequestFilter {

    private static final String AUTHORIZATION_HEADER = "Authorization";
    private static final String BEARER_PREFIX = "Bearer ";
    private static final String QUEUE_STATUS_PATH_PREFIX = "/api/queue/status/";
    private static final String SSE_TOKEN_PARAMETER = "token";

    private final JwtUtil jwtUtil;
    private final TokenRevocationService tokenRevocationService;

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
                && !tokenRevocationService.isRevoked(token)
                && SecurityContextHolder.getContext().getAuthentication() == null) {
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

        filterChain.doFilter(request, response);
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
        return "GET".equalsIgnoreCase(request.getMethod())
                && request.getRequestURI().startsWith(QUEUE_STATUS_PATH_PREFIX);
    }
}
