# UX 재설계 회귀 검증 — 2026-11-18

## 계약과 실행 경계

[Frontend UX-01~04](../../FRONTEND_SPEC.md), [테스트 정책](../../TEST_POLICY.md), [측정 도구](../../TEST_TOOLING_SPEC.md)를 따른다.
로컬에서는 편집/Git/정적 검사만 수행했고 단위 테스트, Playwright mock HTTP, 빌드와 이미지 빌드는 원격 Ubuntu PR CI에서 실행했다. 기존 AWS 앱에 부하나 배포를 실행하지 않았다.

PR #151을 Git 규칙에 따라 main에서 develop 대상으로 수정하고 최신 develop을 병합했다. 이전 main 비교에서 기존 backend 변경까지 포함되던 범위를 구분하며 gate 수치와 baseline을 낮추지 않았다.

## Red 이력

- `0a6bc16`, PR CI `44250996170`: 62개 중 59 PASS/3 FAIL. 팝업 메시지 수신 경계, 차단된 팝업 안내, 최초 READY 응답 회귀를 실행했다.
- `b64c365`, PR CI `44251537039`: 브라우저 4개 중 3 PASS/1 FAIL. 로그인 label 연결이 빠진 상태의 실패를 보존한다. Pages 테스트의 session 갱신은 React act로 수정했다.
- `0755fd2`, PR CI `44252077310`: 86개 중 84 PASS/2 FAIL. 다른 탭 owner flag 복사와 takeover WAITING 회귀를 재현했다. 실패 경로는 QueueWait.test.tsx다.

스펙 커밋 → 테스트 커밋/원격 red → 구현 순서로 보완했다. 이전 Claude UI 구현의 선행 테스트가 있었다고 소급해 주장하지 않는다.

## Green 근거

코드 `2757526`, [PR CI 44252262266](https://github.com/daven-park/virtual_room_test/actions/runs/44252262266)의 frontend job에서:

- 단위 테스트 87/87 PASS, skip/todo 0.
- 변경 branch arm 235/245 (95.92%) PASS.
- diff-cover 변경 줄 1495/1505 (99.34%) PASS (도구 표시 99%).
- 모듈 전체 줄 2633/3612, 분기 517/553. 전체 모듈 95% 달성을 뜻하지 않으며 두 baseline 비하락 검사 PASS.
- TypeScript/Vite 빌드와 frontend Docker 이미지 빌드 PASS.

이후 테스트 assertion과 문서만 보완한 최종 head의 전체 CI는 PR checks를 기준으로 별도 확인한다. 원래 실패와 취소된 중간 실행을 PASS로 바꾸지 않는다.

## 검증 범위와 남은 경계

팝업 sender/origin/공연, 차단 안내, 입장 여유/대기/READY/만료, 비소유 탭, 권한 이전/교체 실패, 예매 5단계의 동의/좌석/가격/토큰/요청 실패와 재시도, API 목록/프로필/인증 검증, 헤더 역할/flag/테마/메뉴를 assertion으로 확인한다.

Playwright는 대기열 팝업 → 본창 날짜 선택 → 좌석 → 주문 → 모의 결제 → 완료와 토큰 헤더, 다중 탭과 로그인 429를 검증한다. 실제 서비스 부하·실결제·유효 입장 QR과 전 화면 시각 검수는 이 자동 회귀의 성과로 기록하지 않는다.

수정 이슈: #156, #157, #158, #159, #160. develop 병합/서비스 배포와 이슈 종료는 이번 검증 작업에서 수행하지 않는다.
