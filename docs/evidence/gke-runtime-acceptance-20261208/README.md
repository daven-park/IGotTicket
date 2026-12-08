# GKE 예약 누락 보완과 실제 runtime 검증

2026-12-08 [전날의 야간 pending](../gke-cicd-20261207/README.md)을 실제로 전개했다. 현재 성공한 develop
`dae57c4`의 core/game/frontend digest가 실행 중인 imageID까지 일치하고 release state는 **verified**, pending은 없다.
[상태 요약](summary.json), [실제 전개](rollout.json), [release state](release-state.json)를 대조했다.

## 원인과 수정, 관측 경계

GCP start 예약은09:00에 API 성공(code0)했고 worker가1대였다. 그러나 active workflow, default main,
Actions enabled·non-fork·private repository를 확인해도 GitHub09:15 schedule run 자체가 생성되지 않았다.
GitHub 내부 이벤트 미생성 사유는 공개 run API로 확정할 수 없다. [공식 문서](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)는
예약 지연·drop 가능성을 명시한다. 코드에서 확인한 결함은 단일 best-effort 이벤트가 빠지면 종일 재시도가 없는 것이었다.

[PR181](https://github.com/daven-park/virtual_room_test/pull/181)에서 평일 KST09:17·09:47·10:17·12:17·15:17·17:17
재확인으로 바꿨다. main 앱은 승격하지 않고 CI-only commit7464708로 병합했다. worker09–18과17:30 rollout
cutoff, current-head artifact 검증·동일 image no-op·CI resize 금지는 유지한다. 변경 후 자연 schedule 실행은
별도 관측 항목이며 수동 workflow 성공을 자연 예약 성공으로 기록하지 않는다. 17:24:35 KST에 enable API로
등록 상태도 다시 활성화했고 active/updated timestamp를 확인했다. 외부 예약의 무누락을 보장하지 않는다.

최초 실제 [run48015868577](https://github.com/daven-park/virtual_room_test/actions/runs/48015868577)는 정상 app을
적용한 후 잘못된 smoke URL 때문에 이전 이미지로 복귀했다. 존재하지 않는 `/internal/catalog`는 frontend
SPA200이므로404를 요구한 판정이 잘못됐다. 같은 판정으로 rollback도 미검증(`failed`)으로 남았지만,
기존 image 복귀·앱 가용성과 공개 HTTPS를 별도 확인했다. 실제 차단 경로 `/internal/practice/identity`로 고친 뒤
동일 source를 명시적 수동 검증으로 재시도했다. Caddy, IAM, 앱 source나 data를 바꾸지 않았다.

main-only SDD commit1a2e96e → red fe9cdb8b(38개 중 schedule/HTTP path2 failures,0 errors) → green d95c24f9(38 green),
workflow lint와 exact-head PR/backend/frontend/security 검사를 통과했다. PR179는 동일 변경의 대체 PR181로 닫았고
기존 이력은 보존했다. issue178·180은 수정·검증·main merge 후 Closed다.

## 실제 실행 결과

| 대상 | 관측 |
| --- | --- |
| 실제 전개 | [run48017715144](https://github.com/daven-park/virtual_room_test/actions/runs/48017715144) SUCCESS / VERIFIED |
| main 검증 | [run48017709246](https://github.com/daven-park/virtual_room_test/actions/runs/48017709246) SUCCESS. 앱 source tree는 최초 main473f09d와 동일 |
| 실행 이미지 | core/game/frontend3개 desired digest와 running imageID가 게시 manifest와 일치 |
| 가용성 | core/game available replica각1, release pending 없음 |
| 보존 | image/소스 annotation을 제외한 두 Deployment spec, data StatefulSet spec과 PVC UID2개가 전후 동일 |
| 실제 HTTPS | 신뢰하는 인증서와 GKE peer IP를 확인한 후 core/game/API200, 관리·private bridge404·CORS 거부 |
| 인증·game | 새 임시 계정2개 가입/로그인, game 기록 저장·사용자 격리·미인증 거부, 별도 game DB writer, core legacy writer 미사용 |
| 예매·대기열 | 임시 공연에서 대기열 snapshot/SSE, 예매, 다른 사용자 취소 거부, 정상 취소와 좌석 복구 |
| 로그아웃 | core/game 모두 폐기된 access token 거부 |
| 정리 | 새로 만든 정확한 ID만 정리. 임시 계정·게임 기록·공연/좌석/예매 제거, 기존 데이터 유지 |
| 브라우저 | Orca에서 공연 목록, 연습 콘텐츠와 랭킹, 익명 시작 버튼, 실제 첫 라운드·timer 화면 확인 후 홈 복귀 |

[HTTP·기능 결과](acceptance.json)와 [브라우저 결과](browser.json)를 보존했다. 실제 계정/JWT/비밀번호·세션 ID·
SQL 행·원시 app log/HTTP body는 기록하지 않았다. fixture 검사는 전체 DB row 수를 가정하지 않고 새 사용자 ID에만
범위를 제한했다. operator 검증의 scoped SQL/exec 권한을 CI deployer에 추가하지 않았다.

[예약 관측](schedule-observation.json)은 조회 시점의 GCP lastAttempt/status code와 worker 수만 포함한다.
평일 가동 중에는 worker1을 유지하고18시 기존 stop 예약을 변경하지 않는다. 종료 시점의 미래 stop 성공과
GitHub 자연 재확인 성공은 실제 관측 없이 완료로 간주하지 않는다.

현재 워크트리의 범위는 [GKE CI/CD 계약](../../GKE_CICD_SPEC.md)의 테스트 경로 구현·실제 전개·검증·기록까지다.
main 운영 환경, AWS 데이터 이전, 추가 cluster/namespace와 replica/HPA 확대는 포함하지 않는다.
