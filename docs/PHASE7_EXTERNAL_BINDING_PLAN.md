# Phase 7 외부 보존 영수증과 GitOps 적용 계획

## 해결할 문제와 구현 상태

tracked binding은 원래 보존 시작부터 유효기간300초 안에 PR 검사·검토·병합과 실제 guard 검사를 모두 끝내야 한다.
검사가 약4분인 상황에서는 남은 시간이 보장되지 않으며, profile3 적용 뒤 문서만 바꾼 PR도 이전 binding 만료로 실패한다.
[기존 guard](../scripts/load/PHASE7_ROLLOUT_GUARD.md)의 시간·source 검사를 완화하지 않고 배포 의도와 실행 영수증을 분리한다.

이번 후보는 **Helm/CI의 명시적 `externalConfigMap` opt-in**이다. 기존 `tracked` 기본값과 profile2 grandfather 검사를 유지한다.
현재 활성 values/profile·Application/AppProject·backend/VM runner를 바꾸는 선언은 이 문서에 포함하지 않는다.
코드 작성과 실제 VM/CI 검증·운영 적용 결과는 [PROGRESS](PROGRESS.md)의 후속 근거를 따른다.
이 문서나 정적 CI PASS만으로 외부 ConfigMap 생성·실제 배포·부하가 완료됐다고 기록하지 않는다.

## 신뢰 경계

- Git 검토/CI는 정확한 backend/profile target과 source Pod 이름·전체 UID, 승인된 guard image/digest와 선언을 확인한다.
- 실행 영수증의 provenance는 **승인된 메인 operator/controller**가 맡는다. 실제 보존 CLI의 외부 receipt와 정제 evidence를
  독립 재열기 검증한 뒤 binding만 담은 ConfigMap을 생성한다. 임의 JSON을 receipt로 승격하지 않는다.
- guard ServiceAccount에는 ConfigMap API 읽기/생성/쓰기·Secret 권한을 주지 않는다. kubelet이 고정된 ConfigMap을 read-only로 mount한다.
  기존 한 source Pod의 `pods get` 및 `pods/exec get/create`만 허용하며 namespace/list/watch/ClusterRole을 늘리지 않는다.
- 기존 runtime9개/source13개와 실제 guard의 TTL300초·guard90초·Job120초/backoff0, UID/epoch·nonce·inventory/counter/hash fence를 유지한다.
  새 이미지 게시가 필요한 runtime 수정이 아니다. `check-phase7-rollout.py`는 게시 PASS/pushed/manifest/pull/정리,
  같은 image config와 candidate SHA·source13 현재 byte·VM/CI native proof를 대조해 임의 exit0 image를 거부한다.
  게시 정리 summary와 workflow 다섯 stage 성공도 요구한다.
- 외부 ConfigMap을 생성/교체할 수 있는 operator의 악의적 입력까지 방어하는 서명 검증은 없다.
  기존의 Git receipt 신뢰와 다른 권한 경계임을 명시하며, provenance/실행 감사를 operator의 검증 결과에 연결한다.

## 선언과 CI 의미

아래는 형태 예시다. 실제 image·target·Pod UID는 실행 직전 검토한 값이며 예시를 그대로 적용하지 않는다.

```yaml
phase7RolloutGuard:
  enabled: true
  bindingMode: externalConfigMap
  image: <APPROVED_GUARD_TAG_AT_DIGEST>
  externalBindingConfigMap: phase7-preservation-approved-<TARGET_FIRST_12_HEX>-<SOURCE_UID_FIRST_12_HEX_WITHOUT_DASHES>
  sourcePodName: <REVIEWED_BACKEND_POD_NAME>
  sourcePodUid: <REVIEWED_FULL_POD_UID>
```

Helm은 이름을 target와 source 전체 UID에서 다시 계산하며 source는 이 release의 backend Pod 이름이어야 한다.
다른 target/UID·mutable image·혼합 모드·tracked receipt 파일이 남은 external mode를 거부한다.
외부 ConfigMap은 Helm/Argo hook으로 생성하지 않는다. guard의 네 hook(SA/Role/RoleBinding/Job)과 필수 read-only mount만 렌더한다.
ConfigMap이 없으면 필수 mount를 충족하지 못해 Job이 정상 실행될 수 없다. 만료/다른 UID/파일 증가/권한·관측 실패도 기존 guard가 차단한다.

외부 모드의 CI 결과는 `mode=external_binding_intent_verified`, `binding_provenance=operator_receipt_required`,
`runtime_binding=NOT_VERIFIED`, `enforced_live=false`, `rollout_ready=false`다.
이는 미래 실행의 영수증 PASS가 아니다. 현재 시각/과거 receipt body 없이 정적 선언을 검증하므로 변경 없는 문서 PR이 만료로 실패하지 않는다.
실제 Sync는 여전히 fresh runtime guard를 통과해야 한다. 기존 tracked mode의 receipt 재열기·만료 검사는 유지한다.

CI는 [PyYAML SafeLoader](https://pyyaml.org/wiki/PyYAMLDocumentation) 기반 구조 파싱으로 실제 Job의 command/args/image,
한 container·SA/RBAC·security context·volume/mount를 검사한다. 주석에 정상 문자열이 있다는 이유로 PASS하지 않는다.
중복 key/alias,4MiB 초과·64단계 depth·100,000node·64document 초과를 거부하고 정확한 네 hook만 허용한다.
[의존성](../scripts/ci/requirements-rollout.txt)은 PyYAML6.0.3을 고정하며 CI의 임시 venv에 설치한다.
기존 VM의 PyYAML6.0 가용성은 별도 확인 사항이며 exact pinned-version 검증과 혼동하지 않는다.
Mac/VM의 전역 Python 패키지를 변경하지 않는다.

## PR 검토부터 실제 적용까지

1. 기존 VM에서 opt-in/기존 tracked·production/OFF 렌더, target/UID/이름/이미지 거부, approved source13 및 native proof,
   full 회귀와 정리를 검증한다. 원래 VM worker0/runner·backup·서비스 상태와 active dev target을 보존한다.
2. 구현·profile3 의도/정확한 target·구체 rollout controller를 PR에서 검토한다. 실제 준비/활성화 변경은 검토 가능한 diff로 남긴다.
   backend replica/HPA/리소스·Cloud SQL/Redis·입장 정책·main/production은 바꾸지 않는다.
3. 병합 전에 Application을 **동일 backend target인 원래 immutable develop SHA**에 조건부 pin한다.
   원래 전체 spec/UID/resourceVersion·진행 중 operation 부재·Pod/template를 대조하고 기록한다.
   CI 중 새로운 target의 자동 Sync가 먼저 시작되지 않도록 한다. Project의 네 kind 허용은 별도 GitOps diff로 검토하며
   공유 echo/기존 destination/sourceRepos를 보존하고 종료된 redis-fault 환경을 재생성하지 않는다.
4. PR head 검사/사용자 병합 결과와 develop SHA·정확한 backend/profile target을 확인한다.
   배포 의도가 달라지면 영수증을 새 target에 임의로 사용하지 않는다.
5. worker0·현재 source Pod/Collector lifecycle·전체 known nonce와 trace 파일/counter를 다시 검토하고
   새 private0700 evidence에 읽기 보존 CLI를 한 번 실행한다. 외부 controller receipt를 fsync/reopen하고 독립 재검증한다.
   empty/partial·unknown nonce/counter/coverage/role 또는 source 변화는 FAIL이며 빈 receipt/시각 갱신/TTL 확대를 하지 않는다.
6. 검증한 새 target용 binding만 가진 `immutable: true` ConfigMap을 **operator**가 create한다.
   실제 namespace/name/UID·full source UID/target·binding byte SHA·immutable/data key를 재조회해 등록한다.
   Git에는 raw trace/JFR/토큰이 없으며 ConfigMap에도 binding 외 payload/credential을 넣지 않는다.
   Argo tracking label·hook-delete-policy를 붙이지 않고 이 실행의 외부 소유 객체로 관리한다.
7. exact develop/desired target을 다시 확인한 뒤 Application을 develop/new revision으로 전환하고 full hook Sync를 한 번 요청한다.
   retry0/prune false/force false를 유지하며 맞는 자동 operation이 이미 있으면 그 operation을 회수한다.
   CM 생성부터 runtime 최종 fence까지 남은 TTL 안에서 끝나야 한다. API/UID/image/관측·예상 밖 실패에서는 중단한다.
8. source가 교체되기 전 대응 PreSync Job UID/이미지 digest/exit0/target·operation을 안전하게 회수하고,
   Sync 후 새 backend image/profile·Ready/restart/OOM/replica1·JFR 실제 설정/heartbeat와 앱 API를 확인한다.
   이전 Pod 자료 소실/guard 이후 writer 변경·SDK loss 한계는 별도로 기록한다.

기존 [profile2 guard 관측기](../scripts/load/phase7-guard-observer.py)는 같은 backend 유지 검증용이다.
그 baseline은 legacy target을 요구하고 terminal Sync 이후에도 이전 UID를 fence하므로 실제 Recreate rollout의 완료 관측기로 재사용하지 않는다.
rollout controller는 PreSync의 old-source 근거와 Sync 이후 new-Pod 근거를 구분해야 한다.

## 재시도·정리·복구

- TTL 실패는 source를 유지한 실패다. 첫 operation/Job/Pod·구체 code·시각·안전 diagnostic을 회수하고 다음 실행을 자동 시작하지 않는다.
  소유 operation 종료/Job terminal 및 owned Pod 부재를 확인한 뒤에만 등록한 외부 CM을 UID precondition으로 삭제할 수 있다.
  재개에는 **새 실제 보존/독립 receipt**가 필요하며 같은 immutable 이름의 CM을 새로 create·UID 등록한다.
  기존 CM patch·시간 변경·임의 snapshot 재사용은 없다. 소유 UID/owner가 다르면 삭제하지 않는다.
- 성공하면 desired profile3를 유지한다. 기존 profile2 검증 controller의 `finally: original develop85be 복구`를 사용하지 않는다.
  source/template가 이미 달라졌다면 원래 revision 복원은 새로운 Recreate이며 새 Pod trace를 먼저 보존해야 한다.
- rollback은 새 Pod 이름/UID·새 보존 receipt·검토된 이전 target과 새 외부 CM 선언을 사용하는 별도 guarded full Sync다.
  현재 실패 자료를 확보하지 못한 채 guard OFF·직접 apply/delete·selective sync·전체 DB/Redis 초기화로 우회하지 않는다.
- 외부 CM·hook은 operation이 terminal이고 근거를 fsync/reopen한 뒤 등록한 UID만 정리한다.
  profile3 guard ON을 유지한 상태에서는 네 kind를 막는 과거 Project spec으로 무조건 원복하지 않는다.
  이후 rollout/rollback은 현재 source Pod를 가리키는 새 선언과 receipt로 진행한다. 기존 source Pod가 없어져도
  CI static PASS는 가능하지만 과거 CM으로 새로운 full Sync가 성공한다는 의미는 아니다.
- 실패 code/복구 실패/서비스 정상 여부/UNKNOWN을 분리해 기록한다. 원시 stderr·Pod 로그/event·OTLP/JFR·setup_data는 저장하지 않는다.

## 후속 적용 범위와 완료 기준

사용자의 남은 Phase 작업 진행 요청 아래 구현·VM/CI 검증부터 reviewable 결과를 만든다.
실제 적용 diff에는 Application pin/복귀, 공유 Project 네 kind, operator의 정확한 CM create/UID 삭제,
guarded profile3 Recreate 및 성공 시 target 유지/실패 복구 분기를 구체화한다. 검토되지 않은 새 권한 확대는 하지 않는다.
현재 replica/HPA 안전 gate와 C5 live trace 보관 gate를 이 모드로 통과한 것으로 대체하지 않는다.
실제 profile3 gate 이후 VM runner 적용·idle/5VU·회복/보관·용량 단계는 [Phase 7](PHASE7_SINGLE_POD_CAPACITY.md)을 순서대로 따른다.
