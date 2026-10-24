# Phase 7 보존 guard 이미지 검증·게시 경로

2026-10-24 [새 guard 실제 UID 차단·fresh 정상 full sync/복구](evidence/phase7-single-pod/guard-live-recheck-20261024/README.md)를 완료했다. 수정 이미지의 실제 인증/exec와 UID exit2·fresh exit0/2,563byte/9span 보존 검증을 확인했다. 각 case 후 원래 App/Project·소유 hook 정리·같은 Pod/두 앱 Healthy/Synced 복구가 PASS다. 빈 현재 trace에 대한 VM calibration1계정/enter1·세션 반납/logout/access폐기와 원격 안전 결과 정리도 완료했다. 원래 FAIL/SDK loss/최신 capacity UNKNOWN은 보존한다. 다음 실제 rollout에는 새 영수증이 필요하며, CI/병합 시간과 TTL의 결합 결함은 [#121](https://github.com/daven-park/virtual_room_test/issues/121)로 분리해 보완 중이다.

2026-10-24 PR #119 develop `85be4ef` 병합/필수7개와 #118/#120 Closed를 확인하고 [수정 guard CI 게시·불변 pull](evidence/phase7-single-pod/guard-ci-publication-40088977896/README.md)을 완료했다. 새 source13/native15/smoke7·manifest/config·정리는 PASS다. 현재 두 앱 Synced/Healthy·backend/Collector Ready/restart0를 읽었으며10월22일 교체된 Pod를 새 기준으로 고정한다. UID/fresh 실제 gate와 profile3/runner/부하 검증은 이어서 진행하며 #116/#108·기존 실패/capacity UNKNOWN은 유지한다.

2026-10-20 [Draft PR #119·Docker 시작 원인 확인/명시 subnet 수정·게시 OFF CI PASS](evidence/phase7-single-pod/guard-native-pr-119/README.md)를 완료했다. 실패 두 건과 VM/CI 차이·고정 진단·수정/정리 근거를 보존했다. #118/#120은 PR 종료 연결 후 병합을 기다리며 실제 gate가 남은 #116/#108은 Open이다. 다음은 PR 검토/병합 → 별도 새 guard 게시/digest·후보 proof 갱신 → UID/fresh 실제 gate/복구다. 실제 게시/GKE·계정/부하는 미실행, 기존 실제 FAIL/capacity UNKNOWN을 유지한다.

2026-10-20 수락한 [#118 안전 native 출력/시작 실패 진단·기존 VM 재현/회귀](evidence/phase7-single-pod/guard-native-diagnostics-20261020/README.md)를 완료했다. #117 병합을 반영하고 최초 timeout/시작 실패의 진단 결함과 수정·정리/기존 runner 보존을 기록했다. 원래 CI 실패는 VM에서 미재현·원인 UNKNOWN이다. 다음은 구현 push/Draft PR·정확한 head/게시 OFF CI 검토이며 실제 게시/GKE·계정/부하는 미실행, #118/#116/#108 Open·기존 FAIL/capacity UNKNOWN을 유지한다.

2026-10-19 [Draft PR #117·정확한 head 검사7개/게시 OFF CI 실패](evidence/phase7-single-pod/guard-client-pr-117/README.md)를 기록했다. 필수7개는 PASS지만 수동 CI의 native 출력 gate가 FAIL해 게시/실제 재검증을 중단했다. 구체 조건·원인은 UNKNOWN이며 #118의 안전 진단·기존 VM 재현/회귀·새 proof 보완이 다음이다. #116/#108 Open·원래 FAIL/capacity UNKNOWN을 유지하며 이번 GKE/VM 접속·게시·부하는 없다.

2026-10-17 [#116 client 설정·native TLS/새 이미지 후보 VM 검증](evidence/phase7-single-pod/guard-client-validation-20261017/README.md)을 완료했다.
현재 builder/publisher는 native15개·기존 smoke7개와 source13개/소유 network 정리를 인증 전에 요구한다.
다음은 구현 push/Draft PR·head/게시 OFF CI 범위 검토다. 기존 게시 tag/digest·active values·실제 Argo/runner는 유지한다.

2026-10-17 [실제 guard 차단 검증](evidence/phase7-single-pod/guard-live-execution-20261017/README.md)은 missing/stale 확인 뒤 UID source 접속 FAIL로 중단했고 원래 환경을 복구했다. [#116 client 보완/새 native VM 검증 제안](PHASE7_GUARD_LIVE_VALIDATION_PLAN.md#uid-실패-후-제안하는-client-보완)이 다음이며 기존 이미지/게시 검증을 수정된 source의 성공 근거로 재사용하지 않는다. 새 게시·정상 gate·부하는 미실행이다.

2026-10-16 [#115 병합 후 읽기 점검과 적용/복구 patch 준비](evidence/phase7-single-pod/guard-live-readiness-20261016/README.md)를 완료했다. 다음 검토 범위는 [실제 guard 실행 계획](PHASE7_GUARD_LIVE_VALIDATION_PLAN.md)이며 Project/한 Pod exec·Application/전체 Sync·fresh 보존·실패 회수/복구를 구체화했다. 아직 적용하지 않았고 #108은 Open이다.

2026-10-16 후속 진행으로 [Draft PR #115·구현 head CI/보안7개·부분 이슈 연결](evidence/phase7-single-pod/guard-check-pr-115/README.md)을 완료했다. 다음은 리뷰/병합 확인 후 별도 불변 검증 commit·권한/Argo 적용 범위 제시다. 실제 gate/부하는 미실행이고 #108은 Open이다.

## 용도와 이번 범위

2026-10-16 후속 수락으로 [현재 profile2 검증 후보·안전 관측/기존 VM 검증](evidence/phase7-single-pod/guard-check-validation-20261016/README.md)을 완료했다.
실제 읽기에서 같은 Pod/Argo 상태를 확인하고, unarmed Application/Project/values와 실패 수집기를 준비했다.
다음은 구현 push/Draft PR·정확한 head CI 검토 제안이며 실제 권한/Sync와 검증용 source 전환은 아직 실행하지 않았다.

2026-10-16 PR #114의 develop `dee1f97` 병합을 확인하고 후속 진행 지시에 따라
[guard 전용 이미지 게시·manifest/config·불변 pull/정리](evidence/phase7-single-pod/guard-ci-publication-38856163077/README.md)를 완료했다.
실제 Kubernetes 인증/exec·권한/Argo 적용과 Pod/runner 변경·부하는 미실행이다.
다음 제안은 아래 [실제 gate 전 준비](#게시-이후-실제-gate-전-준비)이며 이전 준비 시점 기록과 구분한다.

2026-10-16 후속 수락으로 [Draft PR #114·실제 게시 OFF CI·artifact/정리](evidence/phase7-single-pod/guard-ci-pr-114/README.md)를 완료했다.
구현 SHA의 필수7개와 native/smoke7개를 통과했고 CI auth/SDK/publish는 skipped다.
이는 앞선 준비 시점 결과다. 실제 게시의 후속 결과는 위 실행 근거를 따른다.

이 이미지는 **Argo PreSync에서 trace 보존 영수증을 확인하는 도구**다. backend 앱/JAR·Java agent·profile3 진단 이미지와 별개다.
Python과 kubectl, 검토한 guard 모듈9개를 독립 이미지로 묶어 실행 환경/파일 버전 차이로 검사가 누락되는 일을 막는다.
예를 들어 영수증은 있어도 Pod UID가 바뀌면 guard가 exit2로 끝나며, 실제 Argo 연결 후에는 Sync 전에 중단해야 한다.
전체 guard 계약은 [보존 영수증 guard](../scripts/load/PHASE7_ROLLOUT_GUARD.md)를 따른다.

앞선2026-10-16 준비 수락 범위는 **기존 VM build·실행 검증·CI 게시 경로 구현·문서/로컬 commit**이다.
실제 registry 게시/CI dispatch·push/PR·AppProject/RBAC/Argo/Pod·runner 적용·계정/부하는 포함하지 않는다.
기존 active profile2/values와 [profile3 후보](../deploy/candidates/phase7-profile3/)의 빈 guard image는 유지한다.

## 불변 입력과 확인 순서

1. Mac의 승인된 GKE 읽기 예외로 `currentMasterVersion`만 조회해 `1.35.8-gke.1439001`을 확인했다.
   Pod/Secret/앱 상태를 새로 조회하거나 클러스터 설정을 바꾸지 않았다.
2. 기존 VM에서 공식 public registry manifest/index의 linux/amd64 child digest·응답 SHA를 대조했다.
   [입력 lock](../scripts/load/rollout-guard-image/inputs.lock.json)은 Python3.12와 kubectl1.35의 불변 child digest를 저장한다.
   tag는 탐색에만 사용했고 실제 build는 digest만 사용한다. kubectl 바이너리는 공식 release checksum과도 대조한다.
3. [builder](../scripts/load/build-phase7-guard-image.py)는 Dockerfile·lock·builder·모듈9개 SHA를
   [게시 후보](../scripts/ci/phase7-guard-publication-candidate.json)와 먼저 대조한다. 소스가 바뀌면 새 검증 없이는 통과하지 않는다.
   private 최소 context에는 Dockerfile와 모듈9개만 복사한다. Git·credential·실제 trace·앱 JAR를 이미지에 넣지 않는다.
4. Docker 시작 전 VM worker0·기존 runner/backup, 기존 container0·자동 재시작 정책0을 확인했다.
   이번에 시작한 daemon만 종료하며 기존 runner를 교체하거나 알 수 없는 container/image를 삭제하지 않는다.
5. build 후 linux/amd64·entrypoint·사용자·candidate label·모듈 SHA·Python/kubectl 버전/바이너리 SHA를 검증한다.
   native kubectl의 `version --client`는 네트워크 없이 실제 바이너리로 실행한다.

client/server는 같은 minor다. 실제 적용 직전 버전을 다시 대조해야 하며,
[Kubernetes 공식 skew 규칙](https://kubernetes.io/releases/version-skew-policy/#kubectl)을 따른다.
digest 고정의 취지는 [Docker 공식 build 지침](https://docs.docker.com/build/building/best-practices/#pin-base-image-versions),
Python 기반은 [공식 Python image 소스](https://github.com/docker-library/python/blob/master/3.12/slim-bookworm/Dockerfile)를 참고했다.

## 실제 VM 실행 검증과 한계

실제 빌드의 Python은3.12.15, kubectl은v1.35.9였다. uid/gid65532·read-only rootfs에서 root 쓰기가 `EROFS`로 차단됐다.
network none·capability drop·no-new-privileges·pids/memory/CPU/tmpfs 제한을 사용했다.

동일 이미지에서 파생한 **폐기용 fixture 이미지**에 root 소유 ConfigMap 형태의 symlink/읽기 전용 synthetic 자료와 fake kubectl만 추가했다.
정상, 만료, UID 변경, 파일 증가, 같은 크기 변조, 권한 거부, 영수증 파일 부재의7개 진입점 검증을 수행했다.
정상 exit0, 나머지 exit2와 고정 code가 모두 예상과 같았다. 권한 거부의 원문 canary는 출력하지 않고 고정 분류만 남겼다.
실제 게시할 이미지에는 fixture/fake kubectl가 들어가지 않는다.

검증 대상은 Docker 이미지와 CLI 경계다. fake kubectl가 실제 Kubernetes 인증·WebSocket/SPDY·RBAC나 Argo hook을 대체하지 않는다.
마지막 fence 이후 writer 경쟁·SDK loss·capacity UNKNOWN도 그대로다. guard PASS는 부하/무손실/배포 성공이 아니다.
소유 fixture/guard tag·private context를 정리하고 Docker/docker.socket/containerd를 중지했다.
public base/build cache는 공유 자료라 prune하지 않았다. 이 정리는 전체 Docker 저장공간0을 뜻하지 않는다.

## 준비한 CI 경로

[기존 dispatcher](../.github/workflows/build-images.yml)의 수동 guard 입력으로 [전용 reusable workflow](../.github/workflows/phase7-guard-image.yml)를 호출한다.
기존 앱 metadata/backend/frontend job 본문은 유지한다. guard 선택 시 일반 앱 경로를 건너뛰고, diagnostic 동시 선택/guard 없는 publish 입력은 실패한다.
기본 `phase7_guard_publish=false`는 인증/게시 없이 재빌드·검증한다. 같은 guard 실행을 자동 취소하지 않아 push 중간 취소를 피한다.
이 구조는 기존 diagnostic dispatcher 패턴과 [GitHub reusable workflow 규칙](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows)을 따른다.

[전용 publisher](../scripts/ci/publish-phase7-guard-image.py)는 다음 순서를 강제한다.

1. event/repository·허용 ref(develop 또는 현재 작업 branch)·40hex expected revision=실제 checkout·Linux/amd64를 검사한다.
   main/자동 push/PR/다른 source를 거부한다. 게시 모드에서는 명시적 publish 입력과 기존 프로젝트도 인증 전에 확인한다.
2. 입력/소스 SHA와 Git에 보존한 VM build·runtime·7개 smoke 결과를 재검증한다.
3. CI에서도 동일 입력/소스로 다시 build/smoke한다. VM image ID와 CI image ID의 바이트 재현성을 가정하지 않고
   모듈/입력 SHA·runtime 계약의 일치와 실제 게시 image ID↔registry config digest를 검증한다.
4. `publish=true`인 경우에만 **기존 CI WIF identity**를 사용한다. VM scope/IAM 확대·로컬 cloud credential 복사는 없다.
   token은 메모리와 password-stdin으로만 전달하고 Docker auth는 별도 private 디렉터리에서 finally 제거한다.
5. 기존 GAR backend repository에 `phase7-preservation-guard-<source12>-ci-<run>-<attempt>` 전용 tag가404인지 확인한다.
   backend 최신 tag를 변경하지 않는다. push 뒤 tag/digest manifest와 config digest·불변 pull·native probe를 대조한다.
6. context/preparation/publication/cleanup/workflow 단계의 안전 summary만 artifact로 보관한다.
   실패 뒤 `push_attempted/pushed`를 지우지 않는다. 실제 push 후 실패하면 registry 상태를 별도로 확인하고 자동 재시도/삭제하지 않는다.

## 이후 수락할 실행 순서

아래는 준비 당시의 후속 제안이다. 현재1~3은 위 근거로 완료했고4~5는 미실행이다.

1. 구현/VM 근거를 검토한 뒤 push·구현 PR 범위를 확인한다. #108은 실제 강제 검증 전 닫기 키워드로 종료하지 않는다.
2. 실제 dispatch할 revision의 필수 CI·후보 소스 동일성을 확인한다. 수락 후 기존 dispatcher에
   `phase7_guard=true`, `phase7_guard_revision=<정확한 SHA>`, `phase7_guard_publish=false`를 전달해 검증한다.
   기존 dispatch entry의 실제 API/branch 파일 상태를 먼저 확인하며 main 실행/production 경로로 우회하지 않는다.
3. 별도 게시 수락 후 같은 소스의 전용 tag push·manifest/config·pull 검증을 한 번 수행하고 `guard_image=tag@digest`를 기록한다.
4. 별도 권한/Argo 적용 범위를 제시한다. 기존 profile2 target에서 missing/stale/UID gate가 실제 full sync를 차단하고
   기존 Pod를 유지하는지 먼저 검증한다. fresh receipt/TTL 조건이 없는 profile3 values를 병합하지 않는다.
5. 이후 fresh 보존→profile3 적용→runner/idle/VM5VU 순서를 따른다. 고부하·replica/HPA 증가로 바로 넘어가지 않는다.

## 게시 이후 실제 gate 전 준비

아래 준비 제안은 후속 수락으로 [후보/수집기 구현·기존 VM 검증](../scripts/load/PHASE7_GUARD_CHECK.md)을 완료했다.
구현 push/Draft PR·head CI 검토 후 별도 live 검증 source/권한/Argo 적용 범위를 제시한다.
실제 AppProject/Application/RBAC/Job 적용·Argo Sync·profile3/runner·부하는 그 다음 실행 범위로 제시한다.
게시된 guard image는 위 publication summary의 `tag@digest`를 사용하고 새 이미지를 임의로 재게시하지 않는다.

1. 실제 Argo 버전·Application/Project 정책, 기존 backend Deployment/Pod/Collector identity·restart와
   적용된 NetworkPolicy를 허용 필드로 읽어 기준을 고정한다. API 접근 실패 시 원인을 기록하고 적용하지 않는다.
2. 현재 profile2 backend 렌더링과 request profile byte를 유지한 **활성 경로 밖의 검증 후보**를 준비한다.
   guard만 더한 렌더링에서 backend Pod template/이미지/자원/replica와 target SHA가 같은지 VM에서 대조한다.
   기존 profile3/rollback 후보를 그대로 활성화하지 않는다.
3. 실제 full sync의 missing/stale/UID 실패를 재현할 후보·안전 수집기를 설계한다.
   missing binding의 Helm render 실패와 Job 시작 후 guard 실패는 다른 단계로 기록한다.
   음성 fixture는 활성 경로 밖에 두고, 만료/변조 자료를 CI PASS용 receipt로 사용하거나 CI를 우회해 merge하지 않는다.
   실제 Argo 검증으로 연결할 경로·적용/되돌림 diff를 먼저 검토 가능하게 만든다.
4. 수집기는 Argo operation phase/동기화 revision·고정 실패 분류, Job/Pod reason/exit·시각·이미지 SHA,
   기존 backend UID/Ready/restart를 보관한다. Python 진입 전의 image pull/스케줄링/RBAC/timeout도
   최초 실패 단계와 진단 불가 범위를 남긴다. 원시 event/describe/log·exception 메시지는 저장하지 않는다.
   fixture에서 실패별 분류·관측 실패·정리/finally를 기존 VM으로 검증한다.
5. 위 준비 완료 뒤 실제 적용 범위를 제시한다. 기존 Project의 네 kind 허용 추가와 Application retry0,
   source 한 Pod 이름에 제한한 SA/Role/RoleBinding·검증 Job의 정확한 diff와 소유 객체 정리 순서를 포함한다.
   공유 Project의 기존 destination/echo와 종료된 redis-fault 환경은 변경/재생성하지 않는다.
   `pods/exec`는 명령 실행 권한이며 단순 읽기 권한으로 설명하지 않는다.
6. 실제 단계에서는 fresh 보존/독립 receipt를 새로 확보하고 TTL 내에서 인증/exec와 full sync의
   예상 차단·정상 검사를 순서대로 수행해야 한다. 각 실패의 안전 근거를 다음 hook 생성 전에 회수한다.
   backend target과 Pod UID가 유지되지 않거나 관측이 실패하면 중단한다. selective sync는 사용하지 않는다.
   receipt가 만료되면 새 회수로 돌아가며 TTL 확대/시각 변경으로 통과시키지 않는다.

완료 기준은 후보/수집기의 VM 검증과 실제 적용할 범위·중단/되돌림 절차가 검토 가능한 상태다.
이 준비만으로 #108을 닫거나 live gate/무손실/용량 PASS를 기록하지 않는다.

최종 수치·source/입력·실패/종료 근거는 [진행 현황](PROGRESS.md)의 이번 실행 기록을 따른다.
