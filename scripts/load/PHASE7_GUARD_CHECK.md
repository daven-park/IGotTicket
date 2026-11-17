# 현재 profile2를 유지하는 guard 검증 준비

2026-10-24 [새 이미지의 실제 UID 차단·fresh full sync·복구](../../docs/evidence/phase7-single-pod/guard-live-recheck-20261024/README.md)를 통과했다. 아래 이전 준비/미실행 표현은 당시 기록이며 현재 성공 범위는 실제 근거를 따른다. profile 변경/용량 PASS를 뜻하지 않는다.

2026-10-24 관측기/후보는 [수정 guard 게시40088977896](../../docs/evidence/phase7-single-pod/guard-ci-publication-40088977896/README.md)의 새 digest/proof를 참조한다. 기존 runtime client 수정 source와 연결하며 실제 gate 결과는 별도로 기록한다.

2026-10-17 #116 client 보완에 맞춰 `rollout_guard_client_config`와 값 없는 `client` 상태 allowlist를 추가했다.
[구현 계약](PHASE7_ROLLOUT_GUARD.md#명시적-in-cluster-client-계약--116)과
[기존 VM/새 이미지 후보 검증](../../docs/evidence/phase7-single-pod/guard-client-validation-20261017/README.md)을 따른다.
기존 게시 이미지의 이전 로그도 읽지만, 이 관측기 변경만으로 새 이미지가 배포되거나 실제 gate가 PASS가 되지는 않는다.

2026-10-17 [실제 missing/stale 차단·UID source 접속 FAIL/복구](../../docs/evidence/phase7-single-pod/guard-live-execution-20261017/README.md)를 관측했다.
정상 fresh gate는 미실행이며 [#116 보완 범위](../../docs/PHASE7_GUARD_LIVE_VALIDATION_PLAN.md#uid-실패-후-제안하는-client-보완)를 따른다.
이하의 미실행/준비 상태는 #115 병합 직후 기록이며 현재 실행 결과는 위 근거를 따른다.

후속 #115 병합 뒤 [읽기 점검·정방향/역방향 patch](../../docs/evidence/phase7-single-pod/guard-live-readiness-20261016/README.md)와
[실제 실행 계획](../../docs/PHASE7_GUARD_LIVE_VALIDATION_PLAN.md)을 준비했다. 실제 권한/Argo gate는 여전히 미실행이다.

## 목적과 이번 상태

guard Python이 실행되기 전의 이미지 pull·스케줄링·권한 실패도 설명할 수 있도록
[읽기 전용 수집기](phase7-guard-observer.py)와 [unarmed 후보](../../deploy/candidates/phase7-guard-check/)를 준비했다.
실제 Argo Sync·Project/RBAC/Job 적용·trace 내용 회수·profile3/runner 교체·부하는 실행하지 않았다.
VM 검증과 실제 읽기 결과는 [진행 현황](../../docs/PROGRESS.md)을 따른다. #108은 Open이다.

예를 들어 Job에 `ImagePullBackOff`가 발생하면 Python 로그는 없다. 수집기는 해당 Pod의 고정 reason과
Job UID·시각·image를 보관하고, guard 실행 오류와 구분한다. 알 수 없는 reason/message는 원문 대신 UNKNOWN/고정 지표로 남긴다.

## 사용 예와 의미

Mac 제어기의 GKE 읽기 예외 경로를 사용한다. 테스트/mock은 기존 VM에서 실행한다.
아래는 읽기·안전 summary 저장 명령이며 apply·sync 기능이 없다. 새 private 경로를 사용하고 기존 파일을 덮어쓰지 않는다.

```sh
python3 scripts/load/phase7-guard-observer.py baseline \
  --output /outside-repo/new-baseline.json

# 별도 승인한 실제 검증 작업이 시작된 뒤에만, 정확한 revision/operation 시작 시각으로 회수한다.
python3 scripts/load/phase7-guard-observer.py observe \
  --baseline /outside-repo/new-baseline.json \
  --expected-revision <REVIEWED_40_HEX_REVISION> \
  --operation-started-at <EXACT_ARGO_OPERATION_START_UTC> \
  --output /outside-repo/new-operation-observation.json
```

| 필드 | 해석 |
| --- | --- |
| 최상위 `passed` | 관측 자료·실행 identity·마지막 fence의 일관성. 배포 gate의 성공이 아님 |
| `observed_outcome=blocked` | 대응하는 실패를 관측했음. `first_failure`·`failures`를 함께 읽음 |
| `pending` | 정상/실패의 최종 판정이 아직 없음 |
| `guard_and_sync_succeeded` | 일치하는 guard exit0/JSON/target과 Argo hook·operation 성공을 관측함 |
| `rollout_ready=false` | 모든 결과에서 유지. 별도 profile 변경/무손실/용량 허가가 아님 |
| `passed=false`, `partial` | API/JSON/identity/마지막 fence 오류. 일부 안전 자료만 보존했으며 관측 성공으로 집계하지 않음 |

missing binding이 manifest 생성부터 막으면 새 operation이 시작되지 않을 수 있다. 이때 오래된 operation을
새 실행으로 사용하지 않고 `operation_matched=false`와 조건의 고정 render 지표를 남긴다.
이 자료만으로 예상 revision의 PreSync가 실제 실행됐다고 판정하지 않는다.

## 수집 계약

1. context·namespace·Application·Job 이름을 코드에 고정한다. `get`과 검토한 guard Pod의 JSON 마지막 줄 `logs`만 사용한다.
   backend/Collector 로그·Secret·exec·apply·patch·delete·port-forward는 호출하지 않는다.
2. baseline은 단일 backend·Collector Ready/restart0/OOM 없음과 두 Argo 앱 Healthy/Synced,
   Argo image·Project 네 kind 허용 여부·namespace NetworkPolicy를 읽는다.
   Deployment/Pod template·Project/source/policy는 hash로 보관하고 env·원본 spec은 저장하지 않는다.
3. observe는 정확한 Argo operation revision/시작 시각·PreSync resource 연결,
   Job 생성 시각/UID·고정 SA/command/args·backoff0/deadline120·게시 image를 대조한다.
   Pod owner Job UID/선언 image와 실행 시 imageID digest, exit·시각을 확인한다.
4. guard JSON은 크기4KiB·중복 key/비정상 숫자 검사를 거쳐 known code/phase/diagnostic/수치만 추출한다.
   정상 로그의 target SHA도 baseline과 같아야 한다. 원문·알 수 없는 필드·예외 메시지는 저장하지 않는다.
5. 종료 시 Argo operation·Job/Pod UID와 backend Pod/Deployment template을 다시 대조한다.
   Pod가 같더라도 Deployment의 다음 template이 바뀌면 실패한다. 첫 구체 실패와 이후 분류를 모두 남긴다.
6. 각 명령은 request8초/프로세스 최대10초, 전체90초다. 응답은4MiB를 넘으면 거부하고
   목록의 continuation을 거부한다. `--chunk-size`는 전체 응답 크기 제한이 아니므로 별도 크기/개수 검사도 유지한다.
   `subprocess.run`의 timeout 정리와 fsync·O_EXCL/O_NOFOLLOW 저장을 사용한다. 소유 클라우드 객체를 삭제하는 기능은 없다.

CLI 결과는 성공/실패 모두 UTC `observed_at`을 기록한다. Job/Pod 시각이 없는 경우 null로 남기고
다른 시각을 대입하지 않는다. 초기 준비 실패의 누락된 UTC는 나중에 만들어 채우지 않는다.

한 번의 일관된 읽기 구간을 관측한다. source writer를 잠그지 않으며 마지막 읽기 이후 변경이나
SDK 전송 중 데이터 손실을 방지하지 않는다. 수집기에는 자동 retry/poll/sync 기능이 없다.
관측 실패 시 새 실행이나 다음 부하로 자동 진행하지 않고, 별도 output에 최초 실패를 보존한다.

## 후보와 이후 실제 절차

[values](../../deploy/candidates/phase7-guard-check/values.yaml)는 활성 profile2 values를 유지하고
게시된 immutable guard image와 guard ON만 더한다. fresh binding이 없어 렌더링이 실패해야 한다.
[contract](../../deploy/candidates/phase7-guard-check/contract.json)는 baseline 두 파일 SHA·target·게시 근거와
`validation_revision=null`, `live_gate_ready=false`를 기록한다.
[Application](../../deploy/candidates/phase7-guard-check/application.json)은 실제 대상이 아닌
`REQUIRED_REVIEWED_VALIDATION_SHA`를 요구하고 retry0·prune false를 준비한다.
[Project](../../deploy/candidates/phase7-guard-check/project-dev.yaml)는 앞선 후보와 동일하며 네 kind만 추가한다.
이 파일들은 Argo의 활성 chart/values 경로 밖에 있고 이번에 적용하지 않았다.

실제 적용 전 제시할 구체 범위는 다음과 같다.

1. 구현/VM 근거의 PR 검토와 merge를 먼저 진행한다. 종료된 redis-fault namespace/앱을 만들거나 복원하지 않는다.
2. 현재 profile2 target이 같은 **별도로 검토한 불변 검증 commit**을 준비한다. test-only binding은
   실제 develop 자동 배포 경로에 merge하지 않는다. Application의 revision과 추가 valueFiles를 후보처럼
   그 commit에 고정하는 변경을 명시적으로 검토한다. production/main·echo는 바꾸지 않는다.
3. missing은 binding 없는 commit의 render 차단, stale/UID mismatch는 명시한 음성 fixture의 runtime 차단을 검증한다.
   음성 fixture는 실제 보존 receipt/CI의 positive gate를 통과한 자료로 취급하지 않는다.
   각 commit의 기존 backend/profile·다른 리소스 렌더링은 baseline과 같아야 한다.
4. Project 네 kind 허용·Application retry0/검증 source·named-Pod SA/Role/RoleBinding/Job 적용과
   full sync의 정확한 diff를 제시한다. `pods/exec get/create`는 명령 실행 권한이며 단순 읽기 권한이 아니다.
   missing/stale/UID 구간에서 기존 Pod가 바뀌거나 관측이 실패하면 즉시 중단한다.
5. 실제 인증/exec와 정상 검사는 **새 읽기 보존·독립 controller receipt**로 준비한 binding을 사용한다.
   기존 영수증의 시각을 바꾸거나 TTL을 늘려 통과시키지 않는다. 실제 full sync는 별도 실행 범위다.
6. 다음 `BeforeHookCreation` 전에 안전 결과를 회수한다. 검증 후 원래 Application source와 동일 profile2 target을
   복구하고 같은 Pod·앱 health를 확인한다. 검증 소유 객체는 UID/범위 검토 후 정리한다.
   이 profile2 검증 종료 절차를 profile3의 보존 없는 rollback/guard 우회에 재사용하지 않는다.

현재는 live 검증 commit/실제 binding/권한 변경을 아직 만들거나 적용하지 않은 **준비 상태**다.
진짜 Argo 차단과 in-cluster exec는 VM mock으로 대체하지 않으며 #108 해결 완료로 기록하지 않는다.

## 검증 기준

- 기존 VM에서 새 수집기 fixture와 전체 Phase7/CI 회귀: stale operation, Job/Pod 교체·다른 owner,
  target/exit 모순, pull/scheduling/RBAC/deadline/OOM, 관측 timeout, JSON canary 비노출, 출력 덮어쓰기 거부.
- Helm에서 unarmed 후보는 실패하고, VM synthetic binding을 넣은 sandbox에서는 guard를 제외한
  전체 렌더링과 request profile byte가 기존과 같음. fixture는 VM finally에서 제거하고 Git에 저장하지 않음.
- 실제 사전/종료 읽기의 Pod·Deployment/Argo/Project/정책 동일성과 VM runner/backup·worker0 보존 확인.

실제 Argo v3.5 계열의 PreSync 실패·단계 순서와 selective sync의 hook 미실행 규칙은
[공식 sync waves](https://argo-cd.readthedocs.io/en/release-3.5/user-guide/sync-waves/)와
[selective sync](https://argo-cd.readthedocs.io/en/release-3.5/user-guide/selective_sync/)를 대조했다.
이 절차는 full sync만 사용하며 현재 live 실행 성공을 뜻하지 않는다.
