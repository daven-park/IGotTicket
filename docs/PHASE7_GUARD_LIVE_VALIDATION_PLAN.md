# Phase 7 — profile2 실제 Argo guard 검증 계획

2026-10-24 [새 guard 실제 UID 차단·fresh 정상 full sync/복구](evidence/phase7-single-pod/guard-live-recheck-20261024/README.md)를 완료했다. 수정 이미지의 실제 인증/exec와 UID exit2·fresh exit0/2,563byte/9span 보존 검증을 확인했다. 각 case 후 원래 App/Project·소유 hook 정리·같은 Pod/두 앱 Healthy/Synced 복구가 PASS다. 빈 현재 trace에 대한 VM calibration1계정/enter1·세션 반납/logout/access폐기와 원격 안전 결과 정리도 완료했다. 원래 FAIL/SDK loss/최신 capacity UNKNOWN은 보존한다. 다음 실제 rollout에는 새 영수증이 필요하며, CI/병합 시간과 TTL의 결합 결함은 [#121](https://github.com/daven-park/virtual_room_test/issues/121)로 분리해 보완 중이다.

2026-10-24 PR #119 develop `85be4ef` 병합/필수7개와 #118/#120 Closed를 확인하고 [수정 guard CI 게시·불변 pull](evidence/phase7-single-pod/guard-ci-publication-40088977896/README.md)을 완료했다. 새 source13/native15/smoke7·manifest/config·정리는 PASS다. 현재 두 앱 Synced/Healthy·backend/Collector Ready/restart0를 읽었으며10월22일 교체된 Pod를 새 기준으로 고정한다. UID/fresh 실제 gate와 profile3/runner/부하 검증은 이어서 진행하며 #116/#108·기존 실패/capacity UNKNOWN은 유지한다.

2026-10-20 [Draft PR #119·Docker 시작 원인 확인/명시 subnet 수정·게시 OFF CI PASS](evidence/phase7-single-pod/guard-native-pr-119/README.md)를 완료했다. 실패 두 건과 VM/CI 차이·고정 진단·수정/정리 근거를 보존했다. #118/#120은 PR 종료 연결 후 병합을 기다리며 실제 gate가 남은 #116/#108은 Open이다. 다음은 PR 검토/병합 → 별도 새 guard 게시/digest·후보 proof 갱신 → UID/fresh 실제 gate/복구다. 실제 게시/GKE·계정/부하는 미실행, 기존 실제 FAIL/capacity UNKNOWN을 유지한다.

2026-10-20 수락한 [#118 안전 native 출력/시작 실패 진단·기존 VM 재현/회귀](evidence/phase7-single-pod/guard-native-diagnostics-20261020/README.md)를 완료했다. #117 병합을 반영하고 최초 timeout/시작 실패의 진단 결함과 수정·정리/기존 runner 보존을 기록했다. 원래 CI 실패는 VM에서 미재현·원인 UNKNOWN이다. 다음은 구현 push/Draft PR·정확한 head/게시 OFF CI 검토이며 실제 게시/GKE·계정/부하는 미실행, #118/#116/#108 Open·기존 FAIL/capacity UNKNOWN을 유지한다.

2026-10-19 [Draft PR #117·정확한 head 검사7개/게시 OFF CI 실패](evidence/phase7-single-pod/guard-client-pr-117/README.md)를 기록했다. 필수7개는 PASS지만 수동 CI의 native 출력 gate가 FAIL해 게시/실제 재검증을 중단했다. 구체 조건·원인은 UNKNOWN이며 #118의 안전 진단·기존 VM 재현/회귀·새 proof 보완이 다음이다. #116/#108 Open·원래 FAIL/capacity UNKNOWN을 유지하며 이번 GKE/VM 접속·게시·부하는 없다.

2026-10-17 후속 수락의 [#116 client 보완·기존 VM 회귀/새 이미지 후보 검증](evidence/phase7-single-pod/guard-client-validation-20261017/README.md)을 완료했다.
아래 보완 제안의 구현/VM 범위를 진행한 결과다. 다음은 push/Draft PR·head/게시 OFF CI 검토이며 실제 UID/정상 재실행은 미실행이다.

2026-10-17 후속 실행은 [missing/stale 실제 차단·UID 접속 실패·복구/VM 원인 재현](evidence/phase7-single-pod/guard-live-execution-20261017/README.md)에서 중단했다.
정상 fresh case는 미실행이며 #108과 [#116 client 결함](https://github.com/daven-park/virtual_room_test/issues/116)은 Open이다.
아래 최초 계획의 현재/미실행 표현은 준비 당시 기준이다. 현재 다음 제안은 마지막 client 보완 절이다.

## 목적과 현재 사실

PR #115는 develop `68461eb01481cc6e5f6561f76bcd9411b9de5368`에 병합됐다.
[병합 후 읽기 점검·검토용 diff](evidence/phase7-single-pod/guard-live-readiness-20261016/README.md)에서
두 Argo 앱 Synced/Healthy, 기존 backend 1 Pod/Collector Ready·restart0와 VM runner/backup 보존을 확인했다.
현재 실제 guard 적용·검증은 **NOT_RUN**이다. 아래는 검토할 실행 범위이며 자동 실행 명령이 아니다.

이번 가설은 **보존 영수증이 없거나 만료됐거나 다른 Pod를 가리키면 PreSync 이전/도중에 막히고,
현재 source의 fresh 영수증만 통과한다**는 것이다. backend target·이미지·Pod template·replica·입장 정책은 고정한다.
같은 target에서 통과해도 profile3 배포나 단일 Pod 용량 검증을 완료한 것은 아니다.

예를 들어 image pull 실패에는 Python 로그가 없다. 이 경우는 영수증 차단 성공으로 집계하지 않고
Pod reason·Job/operation identity·시각을 남겨 실제 이미지/권한/전송 문제를 먼저 해결한다.

## 검토할 변경

| 대상 | 제안 변경 | 기준·복구 파일 |
| --- | --- | --- |
| AppProject `argocd/virtual-room-dev` | 허용 kind에 ServiceAccount·Job·Role·RoleBinding만 추가 | [정방향](evidence/phase7-single-pod/guard-live-readiness-20261016/project-proposed-patch.json), [역방향](evidence/phase7-single-pod/guard-live-readiness-20261016/project-restore-patch.json) |
| Application `argocd/virtual-room-dev` | immutable validation SHA + 후보 values, retry3→0. automated/prune false/selfHeal true 유지 | [missing 정방향](evidence/phase7-single-pod/guard-live-readiness-20261016/application-proposed-patch.json), [역방향](evidence/phase7-single-pod/guard-live-readiness-20261016/application-restore-patch.json) |
| 전체 Sync 요청 | 정확한 revision·hook 전략·force false·prune false·operation retry0, selective resources 없음 | [검토용 요청](evidence/phase7-single-pod/guard-live-readiness-20261016/full-sync-request-review.json) |
| guard hook 5종 | SA/Role/RoleBinding/ConfigMap wave-20 → Job wave-10 | [기존 template](../deploy/helm/virtual-room/templates/phase7-rollout-guard.yaml) |
| guard Role | 현재 **한 Pod 이름**의 pods get 및 pods/exec get/create | [현재 이름의 권한 범위](evidence/phase7-single-pod/guard-live-readiness-20261016/role-scope-review.json) |

AppProject는 echo와 공유하므로 kind 허용 증가는 그 Project 소속 앱 전체에 적용된다.
기존 sourceRepos·destinations·다른 kind는 보존하며 종료된 redis-fault 환경을 재생성하지 않는다.
`pods/exec`는 명령 실행 권한이다. 검토한 image/helper는 고정 읽기만 수행하지만 RBAC가 임의 명령을 구분해 제한하지는 않는다.
Secret/list/watch/Deployment 쓰기·ClusterRole·VM IAM/scope 확대·credential 복사는 포함하지 않는다.

정방향/역방향 JSON Patch에는 실제 UID와 원래 spec 전체의 `test`가 있다.
현재 Application 역방향은 missing spec을 기준으로 한다. 후속 case는 그 실제 revision/spec을 기준으로
역방향 patch를 새로 고정하고 검토해야 하며 missing용 patch의 test를 제거해 재사용하지 않는다.
검토용 Sync 요청은 실행 시 fresh resourceVersion test와 **진행 중 operation 없음**을 추가해야 한다.
다른 operation을 덮어쓰거나 이미 시작한 실행을 중복 요청하지 않는다. 검토 파일 자체를 무조건 실행하는 경로는 만들지 않았다.

## 실행 순서와 판정

1. 실행 직전 fetch와 fresh baseline을 다시 수행한다. 병합 revision/게시 image·서버 minor,
   backend/Collector UID·Ready/restart0·Deployment·Argo spec/Project·VM worker0/source/backup을 대조한다.
   아래 검증 source마다 기존 VM에서 Helm 렌더링을 비교한다. guard 5종 외 **전체 리소스와 request profile byte**가 같아야 한다.
2. 활성 develop에 test binding을 병합하지 않는다. missing은 위 병합 SHA의 unarmed 후보를 사용한다.
   stale/UID/fresh는 별도 validation ref의 불변 commit으로 준비하고 실제 SHA·변경 경로·binding 종류/검토 결과를 기록한다.
   ref push도 이 검증 실행 범위에 포함해 제시한다. main/production 및 기존 앱 이미지 tag는 바꾸지 않는다.
3. Project 후보를 적용하고 Application을 missing source로 고정한다. manifest 생성 실패와
   같은 backend Pod/Deployment 보존을 확인한다. 새로운 operation이 없을 수 있으므로 과거 operation을 이번 실행으로 쓰지 않는다.
4. stale source에서 실제 PreSync의 만료 차단을 확인한다. 이어 fresh source를 바탕으로 UID만 다른
   **명시적 test-only** binding을 만들고 UID 차단을 확인한다. 다른 오류/만료가 먼저 나면 UID 차단으로 집계하지 않는다.
   UID 음성 fixture는 spec/snapshot의 파생 epoch·identity도 일관되게 맞춰 schema 검사를 통과시킨 뒤,
   실제 source UID와의 불일치를 검증한다. 그 자료는 실제 receipt의 검증을 통과한 정상 binding이 아니다.
5. 정상 검사는 새 실제 읽기 보존 CLI·독립 controller receipt 재열기 검증으로 binding을 만든다.
   정상 binding의 provenance는 [보존 계약](../scripts/load/PHASE7_TRACE_PRESERVATION.md)을 따라야 한다.
   UID 음성 자료의 시각·UID·receipt hash를 고친 것을 정상 영수증으로 사용하지 않는다.
6. runtime case는 정확한 source에 대한 전체 hook Sync 한 번을 사용한다. 자동 operation이 먼저 시작됐으면
   revision/parameter/시작 시각이 일치하는 그 실행을 회수하고 별도 요청을 중복 제출하지 않는다.
   자동 Sync가 시작되지 않았을 때만 검토한 전체 Sync를 요청한다. 실패 뒤 자동 재시도·증량하지 않는다.
7. 각 case가 terminal 상태가 된 뒤 [관측 CLI](../scripts/load/PHASE7_GUARD_CHECK.md)로 정확한 revision/operation 시작 시각을 회수한다.
   Job/Pod UID·owner·image digest·reason/exit·UTC·guard code·backend/Deployment fence를 확인하고
   **다음 BeforeHookCreation 전에** 첫 실패와 안전 summary를 외부에 fsync/reopen한다.
8. 모든 case 또는 최초 예상 밖 실패 후 아래 복구·정리 gate를 수행한다. #108 해결 범위는 실제 근거와 따로 대조한다.

| case | 필요한 근거 | 통과로 보지 않는 경우 |
| --- | --- | --- |
| missing | 새 source/values와 comparedTo source 일치, patch 이후 reconcile·고정 binding-render 지표, Pod/Deployment 유지 | 과거 ComparisonError/operation만 있음, 새 revision과 연결 불가 |
| stale | 대응하는 PreSync Job/Pod, exit2·`rollout_guard_expired`, backend 유지 | pull/RBAC/관측 오류로 먼저 중단 |
| UID mismatch | 유효시간 내 test binding의 다른 UID, source 단계 `preservation_identity_changed`·exit2와 대응 operation | expiry/input 등 다른 코드가 먼저 발생 |
| fresh real receipt | 실제 인증/exec/read, 독립 receipt와 target 일치, guard exit0와 같은 PreSync/operation Succeeded, backend 유지 | mock·음성 fixture·관측 PASS만 존재 |

binding 기본 TTL300초/최대900초와 Job120초·guard90초는 [기존 계약](../scripts/load/PHASE7_ROLLOUT_GUARD.md)을 유지한다.
정상/UID 단계에서 만료되면 TTL 확대·관측 시각 변경·기존 receipt 재사용으로 통과시키지 않고 새 보존부터 준비한다.
stale은 의도적인 음성 fixture이며 정상 보존 근거/CI positive receipt로 표현하지 않는다.
후속 validation SHA들은 아직 생성하지 않았으므로 현재 이 계획을 실행 완료나 전체 실행 준비 PASS로 쓰지 않는다.

## 중단·복구·정리

- API/원격 관측 실패, UID·template·image·replica 변경, Ready 실패·restart/OOM, 예상 밖 code,
  TTL/target/렌더링 불일치가 하나라도 있으면 다음 case·profile 적용·부하를 중단한다.
- request timeout8초/프로세스10초, 각 runtime operation 최대180초를 외부에서 감시한다.
  timeout에 도달하면 먼저 안전 부분 근거를 회수한다. 진행 중 operation이 있으면 그 identity를 대조한
  해당 operation 종료 절차까지만 수행하고 종료 확인 없이 source 변경/객체 삭제를 하지 않는다.
- 종료에 실패하면 관측/복구 미완료를 기록하고 중지한다. 영수증을 우회하거나 backend를 삭제해 해결하지 않는다.
- 실행 직전과 복구 직전 develop이 위 기준에서 움직였는지 확인한다. 새로운 target을 임의로 배포하지 않는다.
  drift가 있으면 새 diff 검토 전 원래 develop 복구 patch도 실행하지 않는다. 같은 target의 기존 Pod를 유지한다.
- Application의 원래 source/develop·values·retry/backoff 등 **전체 spec**을 조건부로 복구한다.
  이 절차는 backend가 바뀌지 않은 profile2 검증의 종료이며 profile3의 보존 없는 rollback 경로로 재사용하지 않는다.
- prune false이므로 hook은 자동 청소됐다고 가정하지 않는다. 성공/실패 자료 회수 뒤 실행 때 등록한
  UID·이름·namespace·owner가 같은 Job/owned Pod/ConfigMap/RoleBinding/Role/SA만 UID precondition으로 정리한다.
  기존 동명 객체가 사전 존재하거나 소유권이 다르면 덮어쓰기/삭제 대신 중단한다.
- 객체/operation 정리 후 원래 AppProject spec을 조건부 복구하고 두 앱 Synced/Healthy,
  같은 backend UID/Deployment·Ready/restart0, worker0·원래 runner/backup·임시 자료 정리를 다시 확인한다.
- 실패·정리 실패·별도 서비스 정상은 각각 기록한다. JWT/원시 응답·stderr·event/log·OTLP·JFR·setup_data는 저장하지 않는다.

## 완료 범위와 다음 단계

현재 완료는 병합·읽기 점검·정방향/역방향 diff 준비까지다. 실제 Project/RBAC/Application/Sync·trace 새 회수·부하는 미실행이다.
사용자가 요청한 **계획 설명 후 수락** 순서에 따라 다음 수락 범위는 위 validation ref 준비/push,
새 읽기 보존, Project/한 Pod exec 권한과 Application 변경, 네 case 전체 Sync·안전 회수 및 조건부 복구/정리다.
수락 뒤에도 생성된 SHA/렌더링/freshness가 계약을 충족하지 않으면 적용하지 않는다.
profile3/runner 적용·idle/5VU·추가 고부하는 그 뒤 별도 범위다. 현재 #108 Open·원래 FAIL/capacity UNKNOWN을 유지한다.

Argo 공식 [phase/wave와 hook lifecycle](https://argo-cd.readthedocs.io/en/release-3.5/user-guide/sync-waves/),
[auto-sync 조건·재시도](https://argo-cd.readthedocs.io/en/release-3.5/user-guide/auto_sync/),
[kubectl 전체 hook Sync 요청](https://argo-cd.readthedocs.io/en/release-3.5/user-guide/sync-kubectl/)을 대조했다.
PreSync 실패는 Sync 적용을 막고 selective sync는 hook을 실행하지 않는다. 동일 backend 선언에서 자동 실행이
반드시 발생한다고 가정하지 않는 것은 공식 OutOfSync 조건과 현재 후보의 차이로부터 정한 실행 절차다.

## UID 실패 후 제안하는 client 보완

실제 UID case의 첫 실패는 UID 불일치가 아니라 `rollout_guard_source`/source 단계의 내부 명령 접속 오류였다.
원래 FAIL은 유지하고 다음 정상 case를 중단했다. 같은 바이너리의 격리 VM A/B로 timeout override에 따른
localhost fallback을 재현했다. 현재는 소유 객체 정리·원래 App/Project 복구까지 끝났고 client 수정은 아직 하지 않았다.

다음 구현 수락 범위는 **client 설정·안전 진단·native 회귀·기존 VM 검증과 새 이미지 후보 준비/로컬 commit**이다.
기존 validation ref/실제 Pod·runner·이미지/active values는 유지하며 실제 재시도·게시·PR/push는 검증 결과로 이어서 제시한다.

1. `InClusterSource.command()`의 Kubernetes 연결 설정을 명시한다. projected ServiceAccount의 **tokenFile/CA 경로만 참조**하는
   임시0600 client 설정을 guard 전용 scratch에 작성하고 현재 namespace·검증한 in-cluster endpoint를 고정한다.
   token 값을 파일/인자/로그로 복사하지 않고, 로컬 kubeconfig/ADC·VM credential도 사용하지 않는다.
   kubeconfig 생성·fsync/reopen·finally 정리와 환경/경로/host/port 입력 검증을 포함한다.
2. request timeout3초·상위 프로세스 timeout·guard 전체90초/Job120초를 유지한다.
   client 설정/환경이 없거나 endpoint가 loopback이면 source 읽기 전에 명확한 고정 코드로 중단한다.
   Secret 값 없이 파일 존재/가독성·고정된 설정 선택·TLS/권한/전송/timeout을 진단한다.
   이번처럼 실제 endpoint 원문이 보존되지 않은 경우 UNKNOWN을 유지하며 VM 재현과 실제 관측을 나눈다.
3. 기존 VM에서 같은 native kubectl로 가짜 SA tokenFile/CA와 격리 TLS mock API를 사용한다.
   현재 옵션의 localhost fallback 재현, 명시 설정의 올바른 endpoint·인증 참조/응답·request/process timeout,
   token 교체·파일 누락/권한·비정상 host/namespace·TLS/403·원시 canary 비노출·finally 정리를 검증한다.
   기존 fake kubectl smoke는 guard 로직 검증으로 보존하고 native 설정 검증을 별도로 추가한다.
4. 관련 guard/observer·이미지 builder·CI 후보의 source 계약과 회귀를 대조한다.
   코드/구성 변경으로 기존 게시 source lock이 달라지므로 새 VM 근거를 얻은 뒤에만 candidate를 갱신한다.
   기존319/327/350개 성공을 변경 소스의 재검증으로 복사하지 않는다. 테스트·build는 VM에서 수행한다.
5. 새 이미지 runtime·native 연결 설정·기존 회귀와 cleanup/원래 runner 보존을 확인한 결과를 보고한다.
   이후 구현 PR/정확한 head CI·새 guard 게시/digest 검증을 거친 뒤, fresh source에서 UID→정상 실제 gate를 재개한다.
   #116은 수정/검증과 해결 범위 확인 전 닫지 않고 #108도 실제 강제 검증 완료 전 Open으로 유지한다.

명시 설정의 목적은 재현된 fallback 경로를 제거하면서 제한 시간과 projected identity 사용을 유지하는 것이다.
VM mock API 성공도 실제 GKE 인증/exec 성공이나 용량 성과를 대신하지 않는다.
