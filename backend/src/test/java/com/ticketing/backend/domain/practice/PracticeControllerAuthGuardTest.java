package com.ticketing.backend.domain.practice;

import com.ticketing.backend.domain.practice.controller.PracticeController;
import com.ticketing.backend.domain.practice.dto.PracticeResultRequest;
import com.ticketing.backend.domain.practice.service.PracticeQueryService;
import com.ticketing.backend.domain.practice.service.PracticeService;
import com.ticketing.backend.global.exception.UnauthorizedException;
import com.ticketing.backend.global.security.AuthenticatedUser;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

// 보안 필터가 익명 요청을 먼저 막으므로 컨트롤러의 방어적 인증 가드는 HTTP로 도달하지 않는다.
// principal이 없거나 id가 비어 있어도 서비스 호출 없이 401로 끝나는지 메서드 단위로 고정한다.
@DisplayName("연습 게임 컨트롤러 인증 가드")
class PracticeControllerAuthGuardTest {
    private final PracticeService service = mock(PracticeService.class);
    private final PracticeQueryService queries = mock(PracticeQueryService.class);
    private final PracticeController controller = new PracticeController(service, queries);
    private final PracticeResultRequest request =
            new PracticeResultRequest("practice", "basic", "kspo-dome", 1, 1000L);
    private final AuthenticatedUser idless = AuthenticatedUser.fromClaims(null, "practice@example.test", "USER");

    @Test
    @DisplayName("내 기록은 principal이 없으면 인증 예외다")
    void myRecordsRejectsNullPrincipal() {
        assertThatThrownBy(() -> controller.myRecords(null)).isInstanceOf(UnauthorizedException.class);
        verifyNoInteractions(queries);
    }

    @Test
    @DisplayName("내 기록은 principal id가 없으면 인증 예외다")
    void myRecordsRejectsNullId() {
        assertThatThrownBy(() -> controller.myRecords(idless)).isInstanceOf(UnauthorizedException.class);
        verifyNoInteractions(queries);
    }

    @Test
    @DisplayName("제출은 principal이 없으면 인증 예외다")
    void submitRejectsNullPrincipal() {
        assertThatThrownBy(() -> controller.submit(null, request)).isInstanceOf(UnauthorizedException.class);
        verifyNoInteractions(service);
    }

    @Test
    @DisplayName("제출은 principal id가 없으면 인증 예외다")
    void submitRejectsNullId() {
        assertThatThrownBy(() -> controller.submit(idless, request)).isInstanceOf(UnauthorizedException.class);
        verifyNoInteractions(service);
    }

    @Test
    @DisplayName("GCTX-05 pointsStatusRejectsMissingCaller")
    void pointsStatusRejectsMissingCaller() {
        assertThatThrownBy(() -> controller.challengePoints(null, 72)).isInstanceOf(UnauthorizedException.class);
        assertThatThrownBy(() -> controller.challengePoints(idless, 72)).isInstanceOf(UnauthorizedException.class);
        verifyNoInteractions(service);
    }

}
