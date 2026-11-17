# Phase 7 새 실패 진단 이미지·VM runner 적용 계획

> 2026-10-12 사용자 요청에 따라 다음 범위를 코드와 대조해 구체화했다. **1~2단계 구현·검증과 후속 수락된 3단계 PR/게시를 완료**했다.
> 계획 작성 시점에는 문서와 읽기 전용 Git 점검만 수행했다. 후속 사용자 수락으로 게시 후보 분리 구현·VM 검증을 완료했다. [실행 근거](evidence/phase7-single-pod/publication-candidate-validation-20261012/README.md)를 따른다. 후속 게시 결과는 아래 3단계 완료 기록을 따른다. dev 적용·부하는 미실행이다.
> 앞서 사용자가 요청한 “계획 설명 후 수락되면 구현” 순서를 따른다.

## 목적과 확인한 상태

[고정 실패 코드·점진 trace 회수](PHASE7_DIAGNOSTIC_IMPLEMENTATION_PLAN.md)는 구현·VM 검증을 마쳤다.
다음 목적은 같은 코드를 실제 dev 이미지와 기존 VM 발생기에 반영하고, 작은 도구 검증에서
실패 원인·회수·정리·회복 근거가 기록되는지 확인하는 것이다. capacity 결과를 새로 주장하는 단계는 아니다.

2026-10-12 `git fetch origin develop` 후 기준은 `d358a2edf0686ca18e50859dd8c947bd278cb37e`다.
계획 작성 전 HEAD `0efca5f`는 develop보다 20개 commit 앞서고 뒤처진 commit은 0이다.
활성 Helm/workflow/dev values는 develop과 동일하다. 이번 점검은 실제 Argo/Pod 상태 재조회가 아니다.
현재 live 상태를 계획 문서만으로 Synced/Healthy라고 기록하지 않는다.

| 대상 | 검토 근거와 다음 상태 |
| --- | --- |
| 새 backend | [VM 95 tests·bootJar 근거](evidence/phase7-single-pod/diagnostic-validation-20261012/a-backend-summary.json)의 source/JAR을 후보로 사용. Git object와 artifact를 다시 대조한 뒤 확정 |
| 새 runner | [최종 VM 회귀·source 대조](evidence/phase7-single-pod/diagnostic-validation-20261012/README.md)를 기준으로 다음 변경을 추가 검증 |
| 활성 request profile | [profile](../deploy/helm/virtual-room/files/phase7-request-profile.json)과 [dev values](../deploy/envs/dev/virtual-room-values.yaml)는 기존 `f587c2b3…` 이미지 기준 |
| 이미지 게시기 | [publisher](../scripts/ci/publish-phase7-diagnostic-image.py)가 활성 request profile에서 backend source/JAR SHA를 읽음 |
| 실제 발생기 | `ticketing-k6-load`의 기존 `phase7-capacity-runner`는 아직 새 source로 교체하지 않음 |
| 과거 실패 | [10-08 실패·남은 원인](PHASE7_REQUEST_DEV_ROLLOUT.md#2026-10-08-새-request-profile-1250-vu-진단-중단)을 보존 |

## VM runner와 idle의 용도

VM runner는 기존 `ticketing-k6-load`에서 입장→상태 조회→퇴장 lifecycle을 반복하는 부하 실행기다.
현재 실제 실행 디렉터리에는 이전 코드가 있어, 새 정리 policy·최초 중단 원인 기록·source handshake를
실제 실험에 쓰려면 나중에 검증한 source로 반영해야 한다. 새 VM을 만드는 작업은 아니다.
Mac은 원격 제어를 맡고 기존 예외 경로에서 읽기 관측을 수행한다. 부하 발생 위치를 VM으로 고정하면
Mac CPU/소켓 한계가 backend 용량 결과에 섞이는 것을 줄일 수 있다.

idle은 실험 부하를 걸기 전 상태를 관측하는 절차다. 앱 health·잔여 queue session·DB 연결·Redis·
Pod restart/OOM, 빠른 지표와 Cloud SQL 지표의 신선도, trace 파일 권한/읽기 시간·counter 시작값을
확인한다. 이것이 부하 전 baseline이며 종료 후 회복 actual/limit을 비교하는 근거다.
이미 비정상인 환경이나 수집 도구의 실패를 부하가 만든 장애로 오해하지 않도록 한다.
idle 통과는 capacity/trace coverage 증명이 아니며 작은 5 VU tool gate가 뒤따른다.

이번 1~2단계에서는 후보와 VM 격리 fixture를 검증한다. 실제 dev idle·5 VU와 기존 VM runner의
실행 디렉터리 교체는 4~5단계에서 수행한다.

## 먼저 해결할 연결 문제

새 JAR을 만들었더라도 현재 게시기는 기존 profile source와 대조하므로 그대로 실행하면
`publication_backend_source_mismatch`로 중단한다. profile의 JAR/source만 먼저 새 값으로 바꾸면
[환경 점검기](../scripts/load/prepare-phase7-environment.py)가 기존 dev 이미지 안의 JAR을 새 SHA와
비교하게 된다. 새 image를 먼저 profile에 넣어도 [Helm guard](../deploy/helm/virtual-room/templates/phase7-tracing.yaml)가
현재 dev image와의 불일치로 렌더링을 거부한다. 이는 실제 새 실패가 발생했다는 보고가 아니라
현재 코드의 비교 조건을 대조한 결과다. guard를 완화하지 않는다.

따라서 **이미지 게시 후보와 활성 dev profile을 분리**한다. 게시 성공 후 새 profile·dev image를
같은 values 변경 단위에서 검토한다. 기존 tools lock의 rollback image/JAR과 활성 profile을 덮어써
새 후보 게시를 준비하지 않는다.

예시 후보 계약(아직 파일 생성·채택 전):

```json
{
  "schema_version": 1,
  "status": "reviewed-local-pending-publication",
  "backend_source_revision": "<REVIEWED_BACKEND_SOURCE_SHA>",
  "backend_app_jar_sha256": "<VERIFIED_VM_JAR_SHA256>",
  "java_agent_sha256": "<PINNED_AGENT_SHA256>"
}
```

후보에는 registry digest를 만들어 넣지 않는다. 승인된 CI 게시 결과가 있어야 새 tag@digest를 확정한다.
기존 agent/Collector 버전·정제 설정·8MiB×백업2·20MiB 위험 gate는 그대로 검증한다.

## 단계별 작업과 통과 조건

### 1. 게시 후보·활성 profile 분리 구현

- `scripts/ci/phase7-publication-candidate.json`을 새 후보 위치로 준비한다.
  source/JAR은 위 검증 근거와 실제 Git object/VM artifact를 대조한다.
- publisher와 진단 reusable workflow가 검토된 고정 후보 계약을 읽도록 연결한다.
  후보 schema/source/hash 검사는 클라우드 인증 전에 끝내며 임의 경로·다른 저장소·main·자동 실행 거부를 유지한다.
- 활성 request profile/dev values/tools rollback lock은 이 단계에서 변경하지 않는다.
- 회귀는 후보 불일치·미검증 후보·실행 SHA 불일치·인증 전 거부, 정상 게시 mock,
  기존 active profile/Helm 렌더·production 기본 분기 보존을 확인한다.
- source/hash mismatch를 expected SHA 변경이나 guard 제거로 우회하지 않는다.

### 2. 기존 VM 검증·로컬 이미지 후보 확인

- 기존 VM에서 Java/Docker/디스크·다른 worker·초기 service/container/volume 목록을 확인한다.
  별도 Git snapshot·archive SHA로 CI/publisher 전체 회귀와 Phase7 전체 회귀, Helm lint/render를 수행한다.
- 새 backend source를 변경하지 않으면 기존 전체 테스트 근거를 재사용하고 bootJar/artifact 재현과
  후보의 정확한 SHA를 대조한다. backend/build 설정을 바꾸면 관련 backend 회귀를 다시 수행한다.
- pinned base·agent로 **VM 로컬 진단 이미지**를 만들고 JAR/agent SHA, revision label,
  linux/amd64와 원래 동작을 확인한다. registry writer 인증·게시를 하지 않는다.
- 필요하면 [VM tracing fixture](../scripts/load/check-phase7-tracing-local.py)를 검토·보완해
  새 FAILURE nonce/코드와 HTTP 응답, safe trace/parent/역할, 새 수집기의 budget·오류 기록을 연결 검증한다.
  지연/오류 주입은 VM 소유 임시 PostgreSQL/Redis에만 한다. 실제 Cloud SQL/Memorystore를 조작하지 않는다.
- Docker가 중지 상태면 검증용으로 시작하고, 소유 컨테이너의 mount/volume 목록을 추적하여
  `rm -fv`와 소유 volume 정리를 확인한다. raw Gradle report/출력·JWT·원시 trace는 제거하고
  초기 service 상태로 복원한다. 사용자 VM RUNNING과 다른 자원은 유지한다.
- 안전한 수치·source/artifact SHA·실패/skip·정리를 기록하고 작은 로컬 commit으로 남긴다.
  이 단계는 실제 부하 VM의 실행 디렉터리를 교체하지 않는다.

### 3. 구현 PR과 CI 이미지 게시 — 다음 경계

- 수락한 최종 diff·source·검증을 확인한 뒤 develop 기준 구현 PR/push 범위를 정한다.
  기존 브랜치에는 구현·회귀·과거 실험 근거가 함께 있으므로 최신 diff를 검토하고 force push하지 않는다.
- 승인된 exact revision에서 기존 CI WIF 진단 모드를 수동 실행한다.
  JAR 재현 불일치는 고정 코드와 expected/actual hash로 중단한다.
- 새 태그의 404 확인→게시→registry manifest/digest→immutable pull→내부 JAR/agent/label 대조 후
  후보 게시 결과를 확정한다. 실제 게시 성공 전 digest·profile PASS를 작성하지 않는다.
- [기존 게시 계약](PHASE7_IMAGE_PUBLICATION.md)의 인증 실패·강제 취소·checkpoint와 finally 정리를 유지한다.
  VM scope/IAM 확대, Mac credentials 복사, 기존 태그 덮어쓰기를 하지 않는다.

### 4. 별도 values 적용과 VM runner 반영 — 다음 경계

- 게시된 digest를 사용해 활성 request profile의 image/source/JAR과 dev backend image를 같은 변경 단위로 준비한다.
  현재 image/request ON profile은 rollback 근거로 별도 보존한다. 이번 rollback은 과거 OFF 전환과 구분한다.
- VM Helm 렌더에서 image 외 Pod template·replica/resources·Collector/probe·frontend/Ingress의 예상치 못한
  변경이 없는지 확인하고 기존 profile/image로 복원한 결과도 대조한다.
- 구현 PR 반영 후 values PR diff/CI를 별도 검토한다. develop values merge가 실제 Argo rollout 경계이며
  Recreate는 Pod UID 교체와 잠시 서비스 중단을 유발할 수 있다.
- 기존 VM worker가 0인지 확인하고 이전 실행 source SHA/복구본을 보존한 뒤 새 runner를 배치한다.
  remote handshake의 12개 source SHA와 session source 기록을 대조한다. mismatch면 계정 전달·부하 전에 중단한다.
- 실제 image digest/JAR/agent·request ON·backend 1·HPA 없음·Ready/restart/OOM·Argo revision과 공개 API를 확인한다.
  값이 다르면 실행 준비를 중단하고 원인·복구 결과를 기록한다.

### 5. idle → VM 5 VU 도구 gate — 다음 경계

- idle에서 실제 file 명명/stat/dd 권한·Pod UID·counter 시작값·시계·관측 시간·Cloud SQL freshness·Redis INFO를 확인한다.
  Mac은 VM 원격 제어와 기존 읽기 전용 관측 bridge 예외만 사용하며 빌드/부하를 실행하지 않는다.
- 실행 조건을 다시 고정한 뒤 별도 승인된 5 VU manifest/run ID·새 전용 계정으로 지속 lifecycle을 실행한다.
  세션 목표는 5에서 끝내고 자동 증량하지 않는다. 기존 warmup/measurement/recovery 기준을 따른다.
- BEGIN/END와 trace의 nonce coverage·parent·필수 역할, Collector delta·읽기 budget, cleanup/회복 actual/limit,
  JWT/worker 정리·Pod UID/restart/OOM·종료 후 health를 대조한다.
- 실제 오류가 없으면 FAILURE/stop 원인의 live 관측은 **미관측**으로 기록한다. VM failure fixture 통과를
  실제 GKE 503 재현으로 표현하거나 관측을 위해 실제 Redis fault/reset을 수행하지 않는다.
- 오류·지연·OOM/restart·관측/저장/정리/회복 실패 시 증량 없이 중단하고 최초 reason/trigger,
  후속 corroboration, 모든 수집 실패와 UNKNOWN을 구분해 기록한다. 점진 읽기는 저장 공간을 비우지 않는다.
- 테스트 계정은 [보존 정책](PHASE6_TEST_DATA_POLICY.md)에 따라 최소 7일 보존하고 이번에 과거 계정을 자동 삭제하지 않는다.

## 이번에 수락할 구체 범위

**우선 1~2단계**: 후보/publisher/workflow 연결 구현, 기존 VM 회귀·로컬 이미지/필요한 격리 fixture,
소유 테스트 자원·service 정리, 문서와 작은 로컬 commit이다. 클라우드 writer 인증·registry 게시,
PR/push·values merge·실제 VM runner 교체·계정 생성·idle/5 VU 실험은 다음 결과 검토 경계다.

3~5단계는 절차 설명이며 이번 1~2단계 수락에 포함하지 않는다. replica/HPA 증량·IaC apply·VM 사양/
IAM/scope 변경·Cloud SQL/Redis 전체 reset·production 변경·redis-fault 재생성은 모두 범위 밖이다.
금액 상한을 다시 묻지 않는다. GC/Lettuce 직접 관측과 저장 공간 운영의 남은 공백은 고부하 재진입 전 별도 선행 gate로 검토한다.
1,000→1,500 VU 재시험·확장 판단은 이번 도구 gate PASS만으로 승인된 것으로 해석하지 않는다.

## 기록·완료 기준

실패마다 시각·단계·고정 code·안전한 예외형/source 위치·actual/limit·SHA·복구·남은 UNKNOWN을 남긴다.
JWT·CSV·raw setup_data·stderr·backend 로그·OTLP·SQL/Redis 키·Gradle report·credentials·JAR/agent를 Git에 넣지 않는다.
[runner 계약](../scripts/load/PHASE7_RUNNER.md)과 [SECURITY.md](../SECURITY.md)를 따른다.

1~2단계 완료는 코드/VM 검증/로컬 이미지/정리의 결과다. 새 CI 게시·dev 적용·capacity 성공을 의미하지 않는다.
완료 후 구체 diff·후보 hash·VM 결과와 다음 PR/게시 범위를 다시 제시한다.


## 이번 계획 문서 검증

문서 상대 파일 링크 658개·staged Gitleaks·whitespace 검사를 통과했다. 새 테스트/build/mock는
실행하지 않았다. 기존 VM backend source의 main/build/wrapper Git object가 현재 HEAD와 동일하고,
remote handshake 12개 source 파일이 모두 존재함을 정적 확인했다. 이는 새 이미지/VM 실행 성공을 뜻하지 않는다.

## 1~2단계 완료

[검증·로그 분류 보완·정리 근거](evidence/phase7-single-pod/publication-candidate-validation-20261012/README.md)를 기록했다. 새 후보/CI 연결과 VM 로컬 이미지·격리 timeout fixture까지 완료했으며 실제 게시·dev 적용·idle/5VU는 미실행이다. 다음은 3단계 최종 diff/PR·CI 게시 범위 검토다.


## 2026-10-13 3단계 착수와 최종 목표

사용자의 후속 “다음 진행”을 앞서 제시한 3단계 구현 PR 검토·CI 게시 진행 지시로 받아 착수한다.
현재 브랜치의 구현·회귀·안전한 과거 실험 근거를 develop 대상 Draft PR로 준비하고, 최종 push revision의
진단 모드만 수동 실행한다. PR merge·dev profile/values/Pod 변경·VM runner 교체·idle/5VU와 고부하는
이번 3단계에 포함하지 않는다.

사전 점검에서 develop `d358a2e`와 충돌이 없고, 활성 Helm/dev values·기존 build dispatcher·production
배포 선언은 동일했다. backend는95개 테스트 source와 동일하고 현재 Python39개 source SHA는
VM167개 회귀 snapshot과 일치한다. 새 테스트를 반복하지 않고 근거를 재사용한다.
실제 CI 실행 SHA·run/PR·게시 digest·실패/정리는 완료 또는 실패 시 결과를 별도로 기록한다.

프로젝트의 이번 용량 목표는 REST 대기열 lifecycle의1,000 VU 지속 부하·정합성·정리/회복을
근거로 확인하는 것이다.1,500 VU는 단계별 탐색 상한이며 첫 오류/지연/관측/자원 문제에서 중단한다.
단일 Pod가1,000 VU를 못 견디면 원인과 병목을 조사하고 scheduler leadership·SSE fan-out·전역
login limiter의 다중 Pod 안전성 gate 후2 Pod/필요한 HPA 비교로 개선 효과를 확인한다.
원인·기술 선택·조건·실패·복구·한계를 포트폴리오용 근거로 남긴다. VU를 RPS/예매 성공량으로
표현하지 않으며, 기존 profile의1,000 VU 성공을 새 profile의 보증으로 이월하지 않는다.

## 2026-10-13 3단계 완료

[Draft 구현 PR #102](https://github.com/daven-park/virtual_room_test/pull/102)을 develop 대상으로 push/생성하고
실행 SHA `6af8a77`의 PR 검사7개를 통과했다. 같은 exact SHA의 진단 모드 CI 게시도 성공했다.
[게시·digest/pull·정리 근거](evidence/phase7-single-pod/ci-publication-38269001485/README.md)를 따른다.
이미지 후보 게시만 완료했으며 PR은 미병합, 활성 dev values/profile·VM 실행 source는 그대로다.
다음 4단계의 구체 범위는 구현 PR 검토/병합 후 기존 ON profile/rollback 보존→새 image/profile/dev values
같은 단위 준비→VM Helm/rollback 렌더 검증→별도 values PR 검토다. merge/실제 rollout·VM runner 반영·
idle/5VU는 적용 조건과 실행 범위를 확인한 뒤 진행한다. GC/Lettuce 관측과 저장 공간 운영 공백의
선행 gate를 해결하기 전 새 고부하를 자동 실행하지 않는다.

## 2026-10-14 4단계 values 준비 착수

사용자의 후속 진행 지시로 #102 develop 병합 `9259063`을 확인하고 현재 워크트리를 fast-forward했다.
게시된 새 digest와 backend source/JAR/image revision을 활성 profile·dev image에 같은 단위로 준비한다.
[기존 ON profile·복구 revision/SHA](evidence/phase7-single-pod/diagnostic-values-preparation-20261014/README.md)를 보존하고
기존 VM에서 commit/archive SHA를 고정해 Helm·환경/profile·publisher 회귀와 최소 diff/rollback을 검증한다.
이번 수락은 준비·검증·별도 Draft values PR/push다. values merge/실제 Pod 교체·VM 실제 runner 교체·
계정 생성·idle/5VU·고부하는 결과 검토 이후이며 이번에 자동 실행하지 않는다.

## 2026-10-14 4단계 values 준비·VM 검증 완료

새 image/profile의 두 선언 변경과 기존 ON rollback 보존을 commit `2340a71`로 고정하여
VM33개 회귀·Helm9개 객체의 image1경로 diff·5개 금지 조합·rollback 정확 일치를 통과했다.
[검증·live 복구 기준·runner 공백](evidence/phase7-single-pod/diagnostic-values-preparation-20261014/README.md)을 따른다.
Argo develop `9259063` Synced/Healthy와 기존 image/JAR·1 Pod·Ready/restart0/HPA0을 읽기 확인했다.
실제 runner는12개 중3개 SHA만 일치하고3개 파일이 없어 다음 반영/handshake gate가 필요하다.
이번에는 준비와 별도 Draft values PR만 진행하며 merge/Pod 교체·실제 runner 교체·idle/5VU·부하는 미실행이다.

[Draft values PR #103](https://github.com/daven-park/virtual_room_test/pull/103)을 develop 대상으로 push/생성했다. 미병합이며 최신 CI 검토 후 적용 승인/merge 경계를 따른다.

## 2026-10-14 실제 적용·runner·idle 완료

후속 진행 지시로 #103을 exact head/7개 검사·현재 기존 dev gate 확인 후 병합했다. develop `53fe06a`의 실제 새 image/JAR/agent,
Pod UID 교체·Ready/restart0·Argo/API와 VM12개 source 반영/backup·hello gate를 확인했다. 초기 trace 파일 미생성의 idle미완료와
sampled 공연GET1건의7span/파일 생성·재idle통과를 [실행·진단 근거](evidence/phase7-single-pod/request-dev-rollout-20261014/README.md)에 기록했다.
이제 설명된5VU 한 단계의 새 전용계정/VM 도구 gate를 준비한다. 자동 증량·고부하·확장·실제 fault/reset은 실행하지 않는다.

## 2026-10-14 새 profile5VU 도구 gate 완료

설명된 후속 순서의 기존VM·새5계정·5VU 한 단계가 warmup60초/측정300초·오류0·정리846/846·회복을 통과했다.
입장846개/span7283개 대조·점진74회 읽기·final coverage/필수 역할/잔여0과 worker/JWT 정리를 확인했다.
[실행·수치·모든 안전한 로그·한계](evidence/phase7-single-pod/phase7-20261014T020200Z-newdiag-probe/README.md)를 따른다.
실제 오류가 없어 FAILURE/stop code는 미관측이고 SDK loss는UNKNOWN이다. 다음은 GC/Lettuce 직접 관측과
trace 저장 운영 공백을 고부하 전에 구체화하고 별도 조건을 고정하는 단계다. 새 고부하·증량/확장은 미실행이다.

## 2026-10-14 고부하 전 관측·보관 후속 계획

[GC·Lettuce·trace 보관 보완 계획](PHASE7_HIGH_LOAD_OBSERVABILITY_PLAN.md)을 현재 코드와 공식 API에 대조해 작성했다.
다음 수락 범위는 A→B 코드·기존VM의 선택 JFR/수치 관측·durable ACK/소유closed-file 리허설·회귀/정리다.
JFR streaming의 repository 디스크 사용·원시정보와 현재 writer의 fsync 부재를 명시했다.
실제 dev JFR/파일 정리·게시/적용·계정/고부하는 별도 결과 검토 경계이고 이번에는 문서만 작성했다.
