# C2 숫자 관측 후보 CI 게시 완료 — 2026-10-14

사용자 “다음 진행해줘”로 [C2 게시/구현 PR 검토](../../../PHASE7_NUMERIC_DEV_ROLLOUT_PLAN.md)를 수락했다.
[구현 PR #104](https://github.com/daven-park/virtual_room_test/pull/104)은 develop 대상이며 미병합이다.
[CI run 38572890377](https://github.com/daven-park/virtual_room_test/actions/runs/38572890377)은
`b53f3888c0dec9d2a6557b946710bcfb56ae4ecd`의 수동 진단 이미지 전용 실행이다.
후속 문서 commit·최종 PR head는 실행 SHA와 구분한다.

## 문제·변경·검증

과거1,250VU의 JWT Redis timeout→503과 GC/loop/클라이언트 처리 대기 구간을 대조하기 위해
[기본 OFF 숫자 관측·연속 로그 C1 후보](../numeric-dev-c1-validation-20261014/README.md)를 마련했다.
C2는 이 후보를 실제 배포 가능한 immutable image로 게시하는 단계이며 성능 개선/단독 원인 확정이 아니다.

[Git source 대조](source-verification.json)로 C1 VM 검증 코드/Helm/workflow tree 동일성과
활성 dev values/profile/tools lock·게시 workflow 보존을 확인했다. Mac에서 빌드/테스트/서버/부하를 실행하지 않았다.
[실행 source head의 PR 검사](pr-checks-summary.json)7개가 모두 통과한 뒤 게시를 시작했다.
VM backend103/최종 runner·CI201과 실제 JRE750m/768Mi ON/OFF 근거는 C1 기록을 따른다.

인증 전 고정 후보/근거 검사→backend source Git object 일치→CI bootJar SHA 재현→script/agent SHA→
기존 WIF 인증→고유 tag404 확인→게시→tag/digest manifest/hash/config 대조→immutable pull→
linux/amd64·revision label·JAR/agent/script SHA·entrypoint 대조를 통과했다.
일반 backend/frontend 게시·metadata/deploy change jobs4개는 skipped이며 진단 job만 success다.

## 확정 artifact

- registry digest: `sha256:f894979a83538b8a34ec25fa165f928998e55599b6e46644dc35705776e770dd`
- image: `asia-northeast3-docker.pkg.dev/virtual-room-504602/virtual-room/backend:phase7-observe-b53f3888c0de-request-ci-38572890377-1@sha256:f894979a83538b8a34ec25fa165f928998e55599b6e46644dc35705776e770dd`
- 검증 backend source: `45ad52284aa00866adcd132918994db818511dfb`
- 정확한 JAR/agent/candidate/script SHA와 numeric schema2는 [게시 summary](publication-summary.json)를 따른다.
  local image ID를 registry digest로 표현하지 않는다.
- `passed/pushed=true`, `stage=complete`, manifest/pulled artifact 검증·임시 Docker 인증 경로 제거 true.
- [workflow 정리 단계](workflow-summary.json)의 agent 제거와 auth action post cleanup도 success다.
  CI 종료 단계 결과이며 별도 runner filesystem 재조회는 아니다.

## 근거·보안·한계

[인증 전 계약](context-summary.json), [동일 JAR 재현](preparation-summary.json),
[artifact allowlist/ZIP SHA](artifact-review-summary.json)를 함께 보존한다.
메모리에서 summary3개만 추출해 exact field/type·source/hash·numeric block·성공 gate와 위험 패턴을 검토했다.
raw ZIP·stdout/stderr·manifest/inspect 원문·credential·JAR/agent·JFR은 Git에 저장하지 않았다.
CI artifact 보존7일과 Git의 정제 근거 보관은 구분한다. Gitleaks와 실제 PR GitGuardian 결과를 확인했다.
이번 C2 게시 실패는 없으며 C1의 최초 FAIL/정리·과거1250VU FAIL/UNKNOWN은 삭제하지 않았다.

활성 dev profile/Helm values/tools rollback lock·production 선언은 기준 develop과 같다.
실제 GKE 쓰기/Pod rollout·fresh live health 재조회·VM 실제 runner 교체·계정/부하는 수행하지 않았다.
새 image를 만들었다는 사실을 새 profile1,000VU capacity PASS로 쓰지 않는다.
원래 trace20MiB 위험 gate와 multi-Pod 안전성 조건을 유지한다.

다음은 구현 PR 검토/병합 후 C3의 별도 values/runner 적용이다. rollback profile/자료와 이전 Pod의
trace 미회수 범위를 먼저 대조하고 image@digest/profile/numeric flag/JFR mount를 같은 PR에 준비한다.
VM source 교체와 실제 rollout은 C3 수락 범위로 구체화하며 그 뒤 idle/5VU→live retention gate→
단계별 용량 재검증이다. C2가 C3의 실제 쓰기·계정/부하를 승인하지 않는다.

## PR 본문 갱신 CLI 실패·REST 복구

게시 후 `gh pr edit`가 exit1로 실패했고 동일 호출에서 GraphQL/Projects(classic) deprecated indicator를
확인했다. stderr206bytes이며 forbidden/network indicator는 false다. [고정 실패·복구 근거](pr-body-update-summary.json)를 따른다.
기존 CLI의 Projects(classic) API 호환 경로 문제로 분류했고 같은 본문을 GitHub REST PATCH로 반영하여
exit0·본문 exact match를 확인했다. 원문 stderr·API 응답 전체는 저장하지 않았다.
이 오류는 PR 본문 수정 단계이며 이미지 게시·digest/pull 성공을 취소하는 실패가 아니다.
