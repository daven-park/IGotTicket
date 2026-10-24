# Phase 7 배포 전 보존 영수증 guard 후보

2026-10-24 추가한 [externalConfigMap opt-in 후보](../../docs/PHASE7_EXTERNAL_BINDING_PLAN.md)는 기존 tracked 기본 경로와 별도로 선언한다. CI는 고정 target/권한·승인 이미지 의도를 검증하고 runtime 영수증은 operator의 독립 보존 검증 뒤 기존 guard가 fresh/UID/hash를 확인한다. 검증 상태·신뢰 경계·구체 적용/복구는 연결 문서를 따른다.

2026-10-17 #116의 명시 client 설정·안전 진단/native 회귀와 새 이미지 후보를 구현했다.
[기존 VM 검증·초기 build 실패·종료 근거](../../docs/evidence/phase7-single-pod/guard-client-validation-20261017/README.md)를 따른다.
실제 CI 게시·새 guard 적용·UID/정상 case 재실행은 아직 수행하지 않았다. 아래 최초 계획/실패 기록과 구분한다.

2026-10-17 [실제 guard 검증](../../docs/evidence/phase7-single-pod/guard-live-execution-20261017/README.md)은 missing/stale 예상 차단 후
UID source 접속 오류로 중단했다. 권한/App/소유 객체는 복구했고 정상 fresh case는 미실행이다.
현재 다음은 [#116 client 보완·native VM 회귀 제안](../../docs/PHASE7_GUARD_LIVE_VALIDATION_PLAN.md#uid-실패-후-제안하는-client-보완)이며
아래 초기 준비/미실행 기록과 구분한다. #108과 기존 FAIL/capacity UNKNOWN은 유지한다.

2026-10-16 초기 구현 준비 당시에는 dev 활성화·RBAC/Argo 변경·guard 이미지 빌드/게시·부하를 하지 않았다.
후속 수락으로 [guard 실행 이미지 VM build/smoke·CI 게시 경로 준비](../../docs/PHASE7_GUARD_IMAGE_PUBLICATION_PLAN.md)를 진행했다.
그 준비 단계에서 실제 게시/권한/Argo/Pod 적용·부하는 별도 gate로 남겼다.
이후 [전용 CI 게시·불변 pull 검증](../../docs/evidence/phase7-single-pod/guard-ci-publication-38856163077/README.md)을 완료했다.
현재 실제 Kubernetes transport·권한/Argo/Pod 적용·부하는 미검증이며 다음 준비는 위 게시 계획을 따른다.
활성 profile2/values와 기존 VM runner는 유지한다. VM 검증 근거는 [진행 현황](../../docs/PROGRESS.md)을 따른다.
#108은 실제 강제 경로의 적용·실패 차단 확인 전까지 Open이다.

후속 [profile2 검증 후보·읽기 전용 실패 관측](PHASE7_GUARD_CHECK.md)을 구현했다.
실제 Argo/Pod 사전·종료 읽기와 기존 VM 검증을 구분하며, 실제 권한/Sync·binding 적용은 아직 실행하지 않았다.

## 목적과 동작

이전 Recreate가 소실시킨 emptyDir 자료를 반복해서 잃지 않도록, **보존한 자료와 지금 교체할 source가 같은지** 확인한다.
예를 들어 2MiB 보존 후 파일이 1byte 늘면 이전 영수증은 새 tail을 보장하지 못하므로 중단한다.
과거 PASS를 복사하거나 새 시각을 붙여 갱신하지 않는다. 기존 보존 CLI/독립 controller receipt가 신뢰의 출발점이다.

```python
binding = guard.prepare(private_evidence, trusted_controller_receipt,
                        reviewed_spec, old_source_profile, collector_digest,
                        old_pod_name, new_target_sha256, ttl=300)
result = guard.guard(binding, new_target_sha256)  # in-cluster, 고정 읽기 명령만
```

[구현](phase7-rollout-guard.py)의 `prepare`는 안전 payload/manifest·외부 receipt를 재열어 전체 schema/coverage/counter/hash를 검증한다.
binding에는 source/spec·known nonce·파일 identity/size/내용 SHA·counter/provenance와 세 receipt hash,
새 backend 렌더링+정확한 request profile의 target SHA만 남긴다. span 전체/원시 trace·credentials는 넣지 않는다.
외부 evidence의 private/no-symlink reader와 달리, runtime binding은 root 소유 ConfigMap atomic-writer symlink를 허용하는 별도256KiB reader를 사용한다.
단일 fd의 정규 파일/소유자/쓰기 권한·읽기 전후 metadata/길이와 중복 JSON key를 검사한다.
신뢰한 controller receipt를 임의로 만들어 서명 대용으로 사용하는 기능은 없다. Git 검토/CI가 binding의 신뢰 경계다.

기본 유효기간300초, 최대900초이며 시작점은 **원래 보존 CLI의 시작 시각**이다. 준비·CI·스케줄링 시간이 포함된다.
미래 시각/만료/과도한 TTL·누락/중복 key·target mismatch를 거부한다. 실행 중에도 만료를 재검사한다.
과거 보존 PASS는 영구 배포 허가가 아니며 현재 실제 receipt도 새 실행 없이 자동 연장할 수 없다.

`check`는 같은 Pod UID/Collector epoch·이미지/Ready/restart/OOM·config·inventory/counter를 매 chunk 전후 대조하고,
0-offset에서 최대16MiB/3파일을 다시 읽어 **기존 내구성 보존 파일의 내용 SHA**와 비교한다.
source 증분·회전·동일 크기 변조·counter/미노출 provenance 변화·관측 실패는 모두 FAIL이다.
상세 schema/conditional counter 판정은 [보존 계약](PHASE7_TRACE_PRESERVATION.md)을 재사용한다.
읽기는 최대512KiB/chunk·협력 deadline90초이며 Job 전체 deadline120초·backoff0이다.

## 실제 강제 경로 후보

현재 Argo Application은 develop을 자동 Sync한다. 외부 CLI PASS/문서 경고만으로 자동 Recreate를 막을 수 없다.
[PreSync template](../../deploy/helm/virtual-room/templates/phase7-rollout-guard.yaml)은 SA/최소 RBAC/compact ConfigMap을 wave-20,
Job을 wave-10으로 준비한다. Argo는 PreSync 성공 후 Sync로 진행하며 hook 실패 시 Sync를 실패 처리한다.
**selective sync는 hook을 실행하지 않으므로 이 절차에서 사용하지 않는다.**
[Argo 공식 phase/wave·selective-sync 규칙](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/)을 따른다.

- 기본 OFF. dev 단일 backend release에만 ON을 허용하고 immutable guard image·고정 binding 경로·target SHA를 요구한다.
- 기존 backend Pod의 `automountServiceAccountToken:false`는 유지한다. guard Job에만 projected in-cluster identity를 사용한다.
  local kubeconfig/ADC 복사·VM IAM/scope 확대는 없다.
- Role은 **binding의 한 Pod 이름**의 `pods get`, `pods/exec get/create`만 허용한다. list/watch·Secret·Deployment 쓰기·ClusterRole은 없다.
  exec는 임의 명령 실행이 가능한 권한이므로 read-only API 권한과 같다고 주장하지 않는다. 검토한 고정 helper만 실행하도록 image/source를 고정한다.
  WebSocket/SPDY 경로의 get/create 호환성은 [Kubernetes streaming 설명](https://kubernetes.io/blog/2024/08/20/websockets-transition/)과
  [RBAC 규칙](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)을 참고하며 실제 GKE 인증/전송 확인은 후속 gate다.
- 현재 AppProject는 새 네 kind를 허용하지 않는다. [Project 후보](../../deploy/candidates/phase7-profile3/project-dev.yaml)는 SA/Job/Role/RoleBinding만 추가한다.
  [Application 후보](../../deploy/candidates/phase7-profile3/application.yaml)는 기존 자동 Sync를 유지하고 retry limit0으로 자동 재실행을 차단한다.
  실제 AppProject/Role 적용은 권한 변경이므로 별도 실행 범위로 제시한다.
- 성공/실패 hook 객체와 안전 Job 로그는 다음 `BeforeHookCreation` 전까지 남는다. TTL 자동 삭제로 첫 실패를 지우지 않는다.
  다음 실행 전 안전 요약 회수·원인 확인이 필요하다. named RBAC/SA는 성공 후 자동 제거되지 않으므로 정리 대상도 기록한다.

[CI 검사](../ci/check-phase7-rollout.py)는 Helm의 동일 target SHA를 사용한다. 변경 없는 profile2 baseline만 grandfather한다.
다른 target은 PreSync·fresh binding과 Git의 controller receipt·payload/manifest 재열기를 모두 요구한다.
PR base의 정확한 baseline values/profile byte SHA도 요구한다. frontend 등 다른 values 변경만 있어도 이 보수적 예외를 자동 확장하지 않고 검토해야 한다.
PR base가 profile3 등으로 바뀌면 과거 profile2로 돌아가더라도 grandfather 예외를 재사용하지 못한다.
실제 branch protection을 새로 설정한 것은 아니며 관리자 bypass/CI 파일 변경을 방어하는 보안 경계가 아니다.

## 후보 파일과 이후 실행 순서

[profile3 후보 폴더](../../deploy/candidates/phase7-profile3/)는 활성 Argo chart/values 경로 밖에 있다.
`request-profile.json`은 게시 run38704132391의 정확한 JAR·agent·source·image digest·schema3 계약이다.
`values.yaml`은 그 이미지와 guard ON을 준비하지만 image 빈값/새 binding 부재로 의도적으로 렌더링을 차단한다.
`rollback.json`은 현재 profile2/values 원문·SHA·baseline commit을 보존한 **복구 재료**다.
복구용 `rollback-values.yaml`도 guard ON·unarmed다. raw rollback 원문을 곧바로 apply하거나 guard OFF로 우회하지 않는다.
rollback에도 교체될 새 Pod의 **새** 보존 receipt/binding이 필요하다.

1. [Dockerfile 후보](rollout-guard-image/Dockerfile)의 Python/kubectl linux/amd64 불변 입력을 검토한다.
   기본 mutable base는 없으며 build args 두 개가 필수다. 실제 GKE와 kubectl version skew를 먼저 확인한다.
   기존 VM 격리 build/비root·read-only FS smoke·모듈 SHA 및 kubectl 진입점을 검증한 뒤 CI 게시 경로/불변 digest를 준비한다.
   앞선 VM unit/mock/Helm 검증은 이미지 build를 포함하지 않았고, 후속 실제 이미지 검증은 위 게시 계획을 따른다.
   실제 Kubernetes transport는 여전히 미검증이다.
2. 구현 PR/필수 CI 검토·병합을 진행한다. 이번 작업에서는 push/PR을 만들지 않았다.
   #108은 미완료 부분을 설명하고 실제 검증 전 닫기 키워드를 사용하지 않는다.
3. 별도 수락 범위에서 AppProject/Application/최소 RBAC와 관측용 guard를 준비한다.
   **현재 profile2 target을 유지한 full sync의 실패/성공 차단 검증**을 먼저 계획한다.
   missing/stale/UID 변경에서 기존 Pod가 유지되는지 실제 설치 Argo 버전에서 확인한다. mock 결과로 이를 대체하지 않는다.
4. fresh 읽기 보존·외부 receipt/독립 reopen 후 immutable guard image와 새 target용 binding을 준비한다.
   `inspectTarget=true`는 SHA 주석만 출력하며 gate를 끄지 않는다. chart의 backend/profile이 달라지면 binding도 무효다.
   이후 별도 values 적용 PR/검토·만료 이내 merge/full sync·새 Pod/이미지/JFR 확인을 진행한다.
   CI 시간이 TTL을 초과하면 중단하고 새 회수를 제시한다. TTL 확대/시각 조작으로 통과시키지 않는다.
5. VM runner 적용·idle→5VU·회복/정리 gate는 별도 순서다. 기존 C4/C4R1 FAIL·과거7span 소실/SDK loss UNKNOWN·capacity UNKNOWN을 유지한다.

## 실패 기록과 남은 한계

`rollout_guard_input/receipt/expired/target/source/changed/budget/client_config` 또는 재사용한 `preservation_*` 고정 code,
phase·elapsed·안전 diagnostic만 출력한다. 원시 stderr/명령 인자/HTTP body/환경변수는 출력하지 않는다.

## 명시적 in-cluster client 계약 — #116

`--request-timeout`이 client-go의 기본 설정 판정을 바꿔 localhost로 향한 문제를 막기 위해,
[InClusterSource](phase7-rollout-guard.py)는 매 명령에 private 임시 kubeconfig를 명시한다.
내용에는 검증한 service IP/port와 고정 namespace, projected tokenFile/CA **파일 경로 참조만** 넣는다.
토큰 내용·local kubeconfig/ADC를 읽어 복사하거나 인자·설정·로그에 넣지 않는다.

```python
# 실제 구현은 file metadata·환경 검사, private fsync/reopen, finally 정리를 포함한다.
with projected_client(safe_state) as config:
    subprocess.run(["kubectl", "--kubeconfig", str(config), "--request-timeout=3s",
                    "-n", "virtual-room-dev", *fixed_read_args],
                   capture_output=True, check=True, timeout=min(10, remaining_budget))
```

1. service host는 IP로 검사하고 loopback/unspecified/multicast/link-local을 거부한다. port·namespace도 검증한다.
2. 고정 ServiceAccount token/CA/namespace 파일은 atomic-writer symlink를 허용한다.
   비차단 open 뒤 정규 파일·owner·쓰기 권한·크기/가독성을 검사하며 token 값은 읽거나 저장하지 않는다.
   namespace만 고정 값과 비교한다. FIFO·파일 없음·권한/metadata 오류는 API 호출 전 중단한다.
3. 전용0700 임시 디렉터리의0600 config를 exclusive/no-follow로 작성·fsync하고 재열어 byte/owner/mode/link를 검사한다.
   CLI의 명시 `--kubeconfig`가 외부 KUBECONFIG/current-context 기본값을 대신한다. 파일에는 tokenFile 참조만 있다.
4. request3초·프로세스 최대10초와 호출자의 남은 budget을 함께 적용한다. 설정 준비 시간도 그 budget에 포함한다.
   전체 guard90초/Job120초는 유지한다. 정상·명령 오류·timeout 모두 finally에서 소유 config를 제거한다.
   정리 오류가 뒤따라도 첫 명령 오류를 바꾸지 않고 `cleanup_failed`를 추가한다.
5. `client`에는 고정 mode와 endpoint/token/CA/namespace/config 검사·정리 bool, fixed reason/file_error·errno만 남긴다.
   token·host·port·파일 내용·실제 경로/argv·원시 stderr는 저장하지 않는다. 생성 전 실패에서는 config 관련 bool이 false여도
   남은 파일이 있다는 뜻은 아니다. unknown 필드는 버리고 unknown reason은 UNKNOWN으로 남긴다.
6. 환경/파일/설정 단계 실패는 `rollout_guard_client_config`다. 명령 실패는 기존 source code와 TLS/권한/timeout 등의
   고정 diagnostic을 보존하며 localhost:8080 지표는 `api_loopback_fallback`으로 값 없이 분류한다.
   [관측기](PHASE7_GUARD_CHECK.md)도 새 code/client allowlist만 회수한다.

검증 순서는 기존 VM의 focused/전체 회귀 → 이미지 runtime/native TLS mock/기존 smoke → 종료 상태 대조다.
native mock 성공은 실제 GKE 인증/RBAC·WebSocket/SPDY exec의 성공을 증명하지 않는다.
이미지 pull·스케줄링·RBAC·deadline 실패처럼 Python이 시작 못한 경우에는 Argo operation phase와 Job/Pod의
허용한 reason/exit·시각·Ready/restart·image SHA를 별도 안전 요약으로 회수한다. raw describe/event/log dump를 저장하지 않는다.
첫 실패/원인 미확정을 남기며 자동 retry/다음 부하로 넘어가지 않는다.

검증은 **관측한 읽기 구간**의 동일성을 증명한다. 마지막 fence와 Recreate 사이의 writer 변경을 원자적으로 잠그지 않는다.
컨트롤러 crash/노드 손실·수동 kubectl apply/delete·selective sync·권한 있는 설정 우회까지 방어하지 않는다.
`atomic_source_snapshot=false`, `sdk_loss=UNKNOWN`, `durable_ack=false`, `rollout_ready=false`, deletion0을 유지한다.
SDK 전송 중/마지막 fence 이후 손실까지 보장해야 한다면 별도 quiesce/외부 durable sink 설계가 필요하다.
guard 관측 PASS를 무손실 보장·실제 배포 성공·부하 처리량으로 표현하지 않는다.
