# 새 진단 이미지 CI 게시 — 2026-10-13 KST

사용자의 후속 진행 지시에 따라 적용 계획 3단계인 구현 PR/push와 exact revision 진단 이미지 게시를 수행했다.
[Draft 구현 PR #102](https://github.com/daven-park/virtual_room_test/pull/102)은 develop 대상이며 미병합이다.
[CI run 38269001485](https://github.com/daven-park/virtual_room_test/actions/runs/38269001485)의
실행 SHA는 `6af8a77d80d7fdcb63e189a3313e685e96c13c7b`다. 이후 문서 전용 commit은 이 실행 SHA와 구분한다.

## 문제와 검증 방법

1,250 VU 실패 때 정리 재시도와 trace 종료 후 전체 회수가 추가 압력을 만들었고 최초 실패의 코드/nonce를
수동으로 대조했다. bounded cleanup, 고정 실패 코드/최초 stop 연결, 실행 중 제한된 trace 회수를 구현했다.
현재 active profile의 이전 JAR을 새 게시 후보로 덮어쓰면 artifact gate가 어긋나므로 후보를 분리했다.
구현과 VM 검증은 [선행 근거](../publication-candidate-validation-20261012/README.md)를 따른다.

사전 Git object/39개 Python source SHA를 기존 VM 검증 snapshot과 대조했다. backend95개/VM167개 회귀
근거를 재사용하고 Mac에서 테스트·빌드·mock·부하를 실행하지 않았다. 새 PR CI의 backend 테스트와
backend/frontend 이미지 빌드·문서·runner·인프라·비밀값·GitGuardian 총7개 검사를 통과했다.
인증 전 후보/VM 근거 검사→CI bootJar SHA 재현→기존 WIF 인증→새 태그404→게시→registry manifest
SHA와 config 확인→immutable pull→내부 JAR/agent·source label/linux-amd64 대조를 통과했다.

## 확정 결과

- registry digest: `sha256:84c094ea722344cb8b40fd2779f9626720fae6d46639957792a151f35404eb12`
- 새 후보 image: `asia-northeast3-docker.pkg.dev/virtual-room-504602/virtual-room/backend:phase7-observe-6af8a77d80d7-request-ci-38269001485-1@sha256:84c094ea722344cb8b40fd2779f9626720fae6d46639957792a151f35404eb12`
- 검증 backend source: `0545460602b231faebfdcb73500c627b36174337`
- 정확한 JAR/agent/candidate SHA는 [게시 summary](publication-summary.json)를 따른다. local image ID를 registry digest로 표현하지 않는다.
- 게시 단계 `complete`, `passed/pushed=true`, manifest/pull 검사와 임시 Docker 인증 경로 제거 `true`다.
- workflow의 agent 정리·인증 action post cleanup도 success다. 정리 단계 결과이며 별도 runner filesystem 재조회는 아니다.

## 파일과 보안 검토

- [인증 전 계약](context-summary.json), [동일 JAR 재현](preparation-summary.json), [게시·digest](publication-summary.json)
- [workflow 단계·정리](workflow-summary.json), [해당 실행 SHA PR 검사](pr-checks-summary.json)
- [source·검증 재사용](source-verification.json), [artifact allowlist/ZIP SHA](artifact-review-summary.json)

artifact의 고정 JSON summary3개만 메모리에서 추출해 허용 필드·schema·source/hash·성공 gate와 위험 패턴을
검토했다. ZIP·stdout/stderr·manifest/inspect 원문·credential·JAR/agent·Gradle 보고서는 Git에 보관하지 않았다.
CI artifact 보존7일과 Git의 정제 근거 보관은 구분한다. 검사 범위와 결과는 Git 기록/CI로 남긴다.

## 적용 상태·남은 경계

활성 dev profile·Helm/dev values·tools rollback lock·production 선언은 develop baseline과 같다.
실제 dev image/Pod rollout·live health 재조회·VM 실제 runner 교체·계정 생성·idle/5 VU·용량 부하는 미실행이다.
이 게시 성공은 과거1,250 VU 실패의 exclusive 원인 해결이나 새 profile1,000 VU capacity PASS가 아니다.
과거 FAIL·#96 UNKNOWN과20MiB 위험 gate를 보존한다.

다음은 구현 PR 검토/병합 후 별도 values 변경을 준비하는 적용 계획4단계다. 현재 request ON image/profile을
rollback 근거로 먼저 보존하고 새 digest/profile/dev image를 같은 단위로 준비한다. VM Helm 렌더·rollback
비교, worker0·runner source/복구본 보존과 handshake가 필요하다. values merge/실제 rollout은 별도 승인 경계다.
그 다음 idle→5 VU tool gate와 GC/Lettuce·저장 공간 관측 공백 확인 후 단계별 고부하를 검토한다.
목표1,000 VU, 탐색 상한1,500 VU 및 확장 안전성 조건은 [적용 계획](../../../PHASE7_DIAGNOSTIC_ROLLOUT_PLAN.md)을 따른다.
