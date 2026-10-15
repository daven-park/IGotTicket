# C3 숫자 관측 이미지·dev values·VM runner 적용 계획

> 2026-10-14 사용자 후속 요청에 따라 작성했다. 이전에 요청한 “계획 확인 후 수락” 순서를 따른다.
> 계획 작성 당시에는 병합/사전 read-only 조사와 계획·문서/로컬 commit까지만 수행했다. 후속 현재 상태는 날짜별 완료/점검 기록을 따른다.
> 다음 제안 범위는 S0 접근 복구와 C3-A 준비/VM 검증/Draft values PR이며 실제 적용은 C3-B 별도 경계다.

## 목적과 2026-10-14 계획 당시 기준

새 image의 숫자 관측을 실제 dev 단일 backend와 VM 발생기에 일관되게 반영한다.
GC/loop/native latency와 실패 요청 구간을 대조하기 위한 준비이며 새1,000VU capacity나 과거1,250VU의
단독 root cause 해결을 선언하는 단계가 아니다. 전체 순서는 [C 단계 기준](PHASE7_NUMERIC_DEV_ROLLOUT_PLAN.md)을 따른다.

[PR #104](https://github.com/daven-park/virtual_room_test/pull/104)는2026-10-14T13:58:22Z에 develop
`9ea77847b502a4839c5fb75a0b9bf9f1ed8a7743`로 병합됐다. 현재 worktree도 fast-forward했다.
[사전 점검/접근 실패·원인·VM source 근거](evidence/phase7-single-pod/numeric-c3-plan-20261014/README.md)를 따른다.

| 대상 | 현재 확인·적용 후보 |
| --- | --- |
| 기존 Git dev image/profile | `84c094ea…`, JAR `6c6ceb4c…`, request/tracing ON·Spring production·numeric OFF |
| 게시된 새 image | [run38572890377](evidence/phase7-single-pod/numeric-ci-publication-38572890377/publication-summary.json)의 tag@digest `f894979a…` |
| 새 artifact 계약 | backend source `45ad522`·image source `b53f388`·JAR `5fb23b47…`·agent `bbf83c15…`·script `85c3cbf5…`·numeric schema2 |
| 실제 dev 현재 상태 | GKE 읽기 timeout으로 health/UID/trace UNKNOWN. Git 상태를 실제 배포 상태로 대체하지 않는다 |
| 관리 API 접근 | 실제 endpoint/kubeconfig 일치·authorized networks ON/CIDR3개·현재 egress 미포함·TCP5초 timeout |
| 기존 VM runner | RUNNING·worker0·실제12개, 새17개 중 SHA일치5/불일치7/누락5. 실제 교체 미수행 |

## 개념·제안 설정

image/profile/flag가 따로 바뀌면 guard가 거부하거나 관측기가 실행되지 않는다. 같은 values PR에서 아래를 묶는다.

```yaml
# 다음 C3-A에 준비할 dev 값의 형태. 이 문서는 실제 설정을 바꾸지 않는다.
phase7Tracing:
  enabled: true
  requestDiagnosticsEnabled: true
  numericEnabled: true
```

| 변경 파일 | 구체 준비 내용 |
| --- | --- |
| [dev values](../deploy/envs/dev/virtual-room-values.yaml) | 게시 summary의 정확한 tag@digest와 numericEnabled true. frontend·DB/Redis·replicas/resources는 보존 |
| [request profile](../deploy/helm/virtual-room/files/phase7-request-profile.json) | 새 image/JAR/backend/image revision·기존 request ON과 게시 summary의 numeric block을 동일 값으로 반영 |
| 새 `deploy/helm/virtual-room/files/phase7-numeric-rollback.json` (아직 없음) | 기준 revision과 기존 ON profile/values의 SHA·artifact·복구 경로를 보존. legacy tools lock은 유지 |
| runner 배치 helper/검증 (다음 구현) | 실제 import/handshake17개를 source revision/archive/SHA로 고정하고 worker0·소유 stage·backup·교체·rollback을 검증 |
| 기존 계획·runner 계약·PROGRESS/ROADMAP | source/artifact/실패/회복·정리·현재/예정을 연결하고 작업별 commit |

렌더되는 runtime은 dev profile·정확한 agent+JFR 옵션·backend 전용 disk emptyDir32Mi/private0700 repository다.
stream/물리 budget·clock/seq/readiness/관측 중단 조건은 [기존 숫자 계약](../scripts/load/PHASE7_NUMERIC_RETENTION.md)을 유지한다.
backend750m/768Mi·replica1·HPA 없음·Collector/trace volume64Mi·trace 위험20MiB·admission·Cloud SQL/Redis는 변경하지 않는다.
main/default production 경로와 ended redis-fault 환경도 유지한다.

## S0. 관리 API 접근 복구 — 당시 별도 쓰기 수락 필요

현재 IP가 허용 CIDR에 없으므로 GKE 최신 상태 gate를 완료하지 못했다. 확인한 접근 차단 조건과 timeout은
[근거](evidence/phase7-single-pod/numeric-c3-plan-20261014/access-diagnosis-summary.json)를 따른다.
[Google authorized networks 계약](https://docs.cloud.google.com/kubernetes-engine/docs/how-to/latest/network-isolation)은
IP endpoint 접근을 승인한 범위로 제한한다. 앱 health/DB 권한 실패로 바꿔 기록하지 않는다.

제안하는 복구는 **기존 CIDR3개를 보존하고 이 Mac의 실행 시점 현재 공인IP만 /32로 추가**하는 것이다.
적용 직전 IP/config를 재조회해 값이 바뀌면 재검토한다. 실제 update 후 기존3개 보존·추가1개·read API 응답을 대조하고
임시 접근 규칙과 Terraform 관리 값의 drift/복구 경계를 문서에 기록한다. rollback은 이번 추가 항목만 정확히 제거하며
기존 승인 CIDR과 비관련 설정을 유지한다. IAM/RBAC/VM scope 확대·credentials 복사는 없다.
이 네트워크 변경은 현재 계획 요청에 포함되지 않아 실행하지 않았다. 기존 승인 네트워크에서 사용자 직접 연결하는 방법도 가능하다.

## C3-A. values·복구본·배치 helper 준비 → 기존 VM 검증 → Draft PR

1. 접근 복구 후 Argo `virtual-room-dev`/`echo-dev`의 develop revision/Synced/Healthy와 단일 backend·Ready/restart/OOM·HPA0을 재확인한다.
   기존 image/JAR/agent·runtime profile/옵션·queue 잔여·SQL 표본을 실제 read-only 근거로 고정한다.
   기존 Pod trace inventory/counter epoch와 마지막 known nonce/evidence SHA·미회수/partial 범위를 검토한다.
   metadata/EOF baseline skip을 회수 완료로 보지 않는다. UNKNOWN/미회수 자료는 actual rollout gate를 보류한다.
2. 기존 ON profile/values·Pod template을 복구 기준으로 보존하고 새 values/profile/numeric block을 같은 단위로 준비한다.
   rollback은 기존 `84c094ea…` request/tracing ON·Spring production·agent-only 옵션과 전용 JFR 없는 template을 함께 복원한다.
   새 image의 numeric flag만 OFF하거나 legacy OFF image로 임의 전환하지 않는다.
3. 기존 VM runner를 읽기 재확인하고 배치 helper를 준비한다. 과거 helper는 파일별 `os.replace`라 전체17개가
   한 순간의 동일 set이라고 보장하지 않는다. worker0/동시 시작 방지·소유 stage/backup·완전한 set 검증과
   directory 교체/실패 복구를 구현하고, JWT stdin 전에 hello의17개 SHA가 일치해야 한다.
   운영 runner를 쓰기 전 VM 소유 임시 폴더에서 partial copy/rename/hash mismatch·새 worker·복구 실패를 주입한다.
4. Mac은 편집/Git/원격 제어·가벼운 정적 검사와 현재 read-only 관측 예외만 사용한다. 기존 VM에서 고정 commit/archive SHA로
   Helm·profile/env/remote/배치 helper 회귀를 수행하고 ON/OFF/rollback을 렌더한다.
   기대 변경은 backend image·dev profile·정확한 numeric env/JVM 옵션·JFR volume/mount다. 리소스/DB/Redis/Collector/기타 객체의
   뜻밖의 변경은 실패다. namespace/replica/flag/profile/digest 불일치 등 금지 조합은 거부돼야 한다.
   rollback의 이전 template 정확 일치·production/default OFF 보존·기존 runner 미수정·소유 임시 자료/서비스 복원을 확인한다.
5. 실패 code·phase·UTC·허용 source 위치·actual/limit·정리/복구를 보안 계약대로 기록하고 관련 문서/작은 commit을 작성한다.
   최신 develop/충돌/보안 확인 후 구현과 설정을 함께 포함하는 **별도 Draft values PR/push**를 준비하고 CI를 확인한다.
   독립 문서 PR·실제 values merge·GKE/VM 운영 쓰기·계정/idle/부하는 이 준비 수락에 포함하지 않는다.

접근 복구가 보류돼도 VM 임시 validation과 후보 준비는 독립 진행 가능하다. 실제 Pod/trace gate가 UNKNOWN인 상태에서는
적용 가능한 상태로 선언하거나 values PR을 병합하지 않는다. C1 backend103/runner201 PASS를 새 C3 변경의 PASS로 재사용하지 않는다.

## C3-B. 실제 GitOps rollout·운영 runner 교체 — C3-A 검증/PR 검토 뒤 별도 수락

- 적용 직전 worker0·기존 source/backup·Pod UID/trace/health를 재조회하고 gate 결과를 검토한다.
- 검토된 values를 병합해 Argo로 적용한다. single-Pod Recreate로 기존 Pod/emptyDir가 제거되고 서비스 중단 가능성이 있다.
  확인/보존하지 못한 자료를 강제 Pod 삭제로 해결하지 않는다. 이전123초와 VM145초 fixture 수치를 실제 downtime 예측으로 쓰지 않는다.
- 새 Pod의 image/JAR/agent/script SHA·entrypoint·Ready/restart/OOM·UID/GID/JFR0700·정확한 옵션/module·numeric heartbeat/clock/seq와
  frontend·concert·health API를 확인한다. app UP만으로 numeric ready를 대체하지 않는다.
- worker0와 복구본/manifest를 재검증한 뒤 운영 runner17개를 교체하고 hello/SHA gate를 검증한다. worker/계정/실제 부하는 시작하지 않는다.
- 실패하면 해당 변경의 fixed code/자료 손실·정리 결과를 보존하고 검토된 Git values/profile 복원과 VM backup 복구를 수행한다.
  Pod UID·ephemeral 자료 손실은 rollback으로 되돌아오지 않는다. 직접 helm upgrade/IaC apply·replica/HPA/DB/Redis reset은 하지 않는다.

## 계획 작성 당시 완료 기준·다음 수락

이번 완료는 병합/source 대조·VM 읽기·GKE 접근 원인 조사·계획·정적/보안 검사·로컬 문서 commit이다.
새 values/profile/rollback 파일/helper·VM 검증·PR/push·관리 ACL/GKE/실제 runner 쓰기·계정/부하는 미실행이다.
다음 추천 수락은 **S0 현재IP/32 관리 API 복구(기존3개 CIDR 보존) + C3-A 후보/helper 구현·기존 VM 검증·Draft values PR/push**다.
C3-B 실제 rollout/운영 runner 교체와 C4 idle/5VU·C5 live retention·C6 용량 재시험은 별도다. 비용 상한을 다시 묻지 않는다.

## 2026-10-15 후속 수락·C3-A 준비 시작

사용자 “다음 진행해줘”로 앞서 제안한 S0+C3-A 구현·기존 VM 검증·Draft PR/push를 수락했다.
S0 update는 기존3개 CIDR/displayName·기타 ACL 설정을 정확히 보존하고 현재 Mac IPv4 `/32`1개만 추가했다.
operation DONE·실제 config 일치와 관리 API 응답을 확인했다. 임시 추가 항목 이름은
`phase7-c3a-current-mac-20261015`이며 실제 IP/이전 config는 Git 밖 private 상태 폴더에만 보존한다.
Terraform apply/관리 값 수정은 하지 않았다. 향후 제거는 최신 config에서 **이번 항목만** 제거하는
별도 작업이며 기존 CIDR을 과거 snapshot 전체로 덮어쓰지 않는다.

C3-A 후보 values/profile·기존 ON 복구본과 디렉터리 transaction helper를 구현했다.
[runner 계약](../scripts/load/PHASE7_RUNNER.md#c3-a-runner-배치-준비-2026-10-15)을 따른다.
현재 VM 검증 전이며 PASS로 기록하지 않는다. 실제 dev는 기존 production/request/tracing ON·numeric OFF,
단일 Pod/UID 유지·restart0·Argo9ea7784 Synced/Healthy다. trace inventory 약1.9MB의 coverage는 UNKNOWN으로
actual rollout gate를 보류한다. 최초 읽기 도구의 필드명 KeyError는 보존하고 수정 재조회했다.
새 values 병합·실제 runner 교체·계정/부하는 아직 수행하지 않는다.

## C3-A 완료 — 2026-10-15

[S0·C3-A 실행·최초 FAIL·VM223개·정리/한계](evidence/phase7-single-pod/numeric-c3a-validation-20261015/README.md)를 따른다.
후속 최종 source96b8170의 전체223개 실패/오류/skip0·Helm lint0, 기존 ON 정확 복원·default production/OFF·금지 조합을 통과했다.
S0 ACL update DONE·두 앱9ea7784 Synced/Healthy·기존 Pod UID/Ready/restart0·queue0·SQL180초 내 표본을 확인했다.
실제 runner12개 SHA/inode 유지·worker0·소유 source/archive 제거·Docker/socket/containerd inactive를 확인했다.
새 numeric dev 설정과 atomic source helper는 후보로 준비됐고 Draft PR에서 검토한다.

현재 trace 전체 미회수/partial/coverage는 UNKNOWN이므로 **C3-B actual rollout gate BLOCKED**다.
다음 C3-B를 수락하더라도 처음에는 기존 trace의 안전한 회수·자료 손실 범위와 최신 worker/UID/health를 확인한다.
그 gate 뒤에만 values 병합/Argo Recreate·새 runtime/numeric·실제 VM 교체/hello를 수행한다.
C3-A 완료를 C3-B 적용·C4 계정/idle/5VU·C5 live reclaim·C6 고부하 승인으로 확장하지 않는다.

[Draft values PR #106](https://github.com/daven-park/virtual_room_test/pull/106)에서 후보/복구본/helper·VM 근거를 함께 검토한다. 새 Helm diff/rollback 회귀는 infrastructure CI에 연결했다. 최신 checks는 PR 기준이며 Draft/actual trace gate 보류를 유지한다.

## 2026-10-15 #106 반영 발견·C3-B 관측 FAIL

#106이23:08:17Z에 developd34cdeb로 병합되고23:09:26Z에 새 numeric ON Pod가 생성됐다.
[실제 runtime·기존 trace 미회수·follow 원인](evidence/phase7-single-pod/numeric-c3b-readiness-20261015/README.md)을 따른다.
기존 Pod는NotFound이고 이전5VU7283span은 보존됐으나probe7span 상세는 회수하지 못했다. 후속 추가 span 손실 수는UNKNOWN이다.
현재source의3초 deadline이follow를 종료한다는 점을 같은Pod A/B로 확정했다. follow만0인 RAM probe는 통과했지만 저장소/실제 runner에는 미반영이다.
C3-B 전체 완료로 기록하지 않으며 [잔여 수정/VM 반영 계획](PHASE7_NUMERIC_C3B_EXECUTION_PLAN.md)을 다음 기준으로 따른다.

## 2026-10-15 후속 source/운영 runner 수정 완료

사용자 후속 수락으로 [C3-B 잔여 실행](PHASE7_NUMERIC_C3B_EXECUTION_PLAN.md)의 follow 결함/고정 실패 진단,
VM 전체 회귀·짧은 live source 대조·Draft fix PR #109·실제17개 runner/hello/worker0·backup/정리를 완료했다.
[검증/실제 반영 근거](evidence/phase7-single-pod/numeric-c3b-fix-validation-20261015/README.md)를 따른다.
앞 절의 저장소/runner 미반영은 조사 당시 상태이며 현재와 구분한다. 기존 trace 미회수 FAIL과
#108·UNKNOWN은 보존한다. C4/C5/C6 완료나 새 부하/확장 승인으로 이월하지 않는다.
