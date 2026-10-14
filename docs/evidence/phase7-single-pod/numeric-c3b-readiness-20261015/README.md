# C3-B 후속 점검·실제 follow 중단 원인 — 2026-10-15

이번 요청은 기존 trace 확인과 다음 적용 계획 정리다. 점검 중 #106 병합/실제 Pod 교체를 발견해,
새 환경의 읽기 검증과 기존 자료 손실·관측 실패 원인 조사로 전환했다. 저장소 코드·운영 runner·계정/부하는 변경하지 않았다.
이 Mac의 이전 허용 IP가 만료된 접근은 앞서 수락한 S0 범위 내에서 소유 임시 `/32`만 갱신했다.

## 현재 사실과 시각

| 시각 UTC | 확인/결과 |
| --- | --- |
| 23:05~23:07 | #106 Draft/CI7 PASS·origin develop9ea7784 확인 후 관리 API timeout. 현재 egress는 허용 CIDR4개에 미포함 |
| 23:08:17 | [PR 병합 근거](pr-merged-summary.json): #106은 develop `d34cdeb65f967d7229fb20fadb43b2b91f225aad`로 병합됨. 이 점검기가 merge/rollout한 것은 아님 |
| 23:09:26 | 새 Pod 생성 시각. API가 막혀 있던 구간이라 실제 Recreate 중단 시간은 측정하지 못함 |
| 23:14~23:16 | 소유 임시 Mac `/32` 교체 operation DONE·config 정확 일치. 기존3개/CIDR 총4개·비관련 설정 보존 |
| 23:16~23:18 | 새 numeric ON Pod·기존 Pod NotFound 확인. 기존 source의 trace 회수는 FAIL_SOURCE_REPLACED |
| 23:24 이후 | 저장소 observer로 actual 연결: baseline은 받아도 numeric_eof. source/follow deadline 비교로 원인 확정 |
| 23:28 | follow만0을 적용한 임시 RAM probe의 sample3회 통과. 코드/실제 VM runner에는 미반영 |
| 23:31 | 두 Argo 앱d34cdeb Synced/Healthy·새 UID 유지·backend/Collector Ready/restart0, VM worker0 재확인 |

[실제 dev](live-readonly-summary.json)·[queue/SQL/API](live-preflight-summary.json)를 따른다.
새 UID `3e39790e-aea6-40df-892c-357670a7de33`, imagef894979a…·JAR5fb23b47…·agentbbf83c15…·entrypoint85c3cbf5…이다.
Spring dev/numeric ON·backend750m/768Mi·replica1·HPA없음·입장5/s/READY50을 확인했다.
waiting/active0·health UP·frontend/concert200·Hikari pending/timeouts0이다.
Cloud SQL RUNNABLE·Redis READY, app6/management2 connections·SQL 표본 age약68/128초로180초 기준 안이다.
strict15초 freshness나 새 capacity PASS로 기록하지 않는다.

[VM](vm-readonly-summary.json)은 실제12개/새17개 중 일치5·불일치7·누락5, worker0·inode2049:399190이다.
Docker/socket/containerd inactive·기존 source/backup 유지다. `passed`는 worker0 읽기이며 source 동기화 성공이 아니다.
현재 worktree는 새 developd34cdeb로 fast-forward했다.

## 문제 1: numeric_eof는 Pod 장애가 아니라 관측 요청 deadline

[원래 source FAIL](new-runtime-follow-eof-summary.json)·[안전한 실패 이벤트](new-numeric-follow-eof-evidence.jsonl)를 보존한다.
현재 [source](../../../../scripts/load/phase7-numeric-source.py)의 `follow_command`가 일반 조회와 같은
`--request-timeout=3s` prefix를 그대로 상속한다. heartbeat가 발생 중이어도 logs --follow가 종료된다.

[같은 Pod의 단일 변수 비교](follow-timeout-probe-summary.json):

| follow 요청 timeout | 실제 지속 시간/종료 | 숫자 행 | stderr 고정 분류 |
| --- | --- | --- | --- |
| 3s | 3.375초·자연 EOF·exit1 | 20행·seq4652→4671 | context_deadline_exceeded/client_timeout/timeout |
| 0 | 6.009초·소유 관측기가 직접 종료 | 35행·seq4667→4701 | 원문 저장0·stderr0 |

[후속 임시 RAM probe](new-runtime-unbounded-follow-probe-summary.json)·[정제 숫자 이벤트](new-numeric-unbounded-follow-probe-evidence.jsonl)는
follow만0으로 바꾸고 snapshot/fence3초·sample4초를 유지했다. baseline5223→final5249·sample3회,
clock consistency2.000224ms·failure0·finally follow 종료를 확인했다.
이는 **수정 후보의 읽기 검증**이며 저장소 source/운영 runner의 수정 완료가 아니다.
[Kubernetes kubectl 계약](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/)의 request-timeout0 의미와 대조했다.
producer/Pod가 정상이라는 근거와 consumer FAIL을 구분한다. 과거1250VU의 Redis timeout/단독 원인은 여전히 UNKNOWN이다.
[수정 이슈 #107](https://github.com/daven-park/virtual_room_test/issues/107)에 등록했다.

## 문제 2: old emptyDir 회수 전에 Recreate 진행

[이전 Pod 조회](previous-pod-summary.json)와 [자료 보존 범위](previous-trace-preservation-summary.json)를 따른다.
기존 UID759a96e8…는 NotFound이며 새 Pod trace inventory는빈 상태다.
마지막 기존 snapshot7290span 중 **5VU7283개/nonce846개**는 이전 Git 진단 행/SHA에 보존돼 있다.
추가7개는 과거 sampled concert GET1개와 독립 request ID가 일치하지만 상세span은 검토한 JSON 자료에서 회수하지 못했다.
마지막 snapshot 이후 새 span의 발생/손실 수는 UNKNOWN이다. 전체 손실이 정확히7개라는 주장이 아니다.

[기존 UID를 고정한 재확인](trace-recovery-summary.json)은 `trace_stream_identity_changed`로 중단했다.
새 Pod의빈 파일이나 EOF baseline을 기존 자료 회수 성공으로 해석하지 않는다.
rollback은 이전 Pod UID/emptyDir를 복원하지 못하며 앱 정상과 자료 회수 FAIL은 별개다.
[후속 보존 gate 이슈 #108](https://github.com/daven-park/virtual_room_test/issues/108)로 기록했다.
원시 로그/OTLP를 보관하거나 새 recording을 생성해 이전 trace를 대체하지 않았다.

## 접근 복구·사설 경로 한계

[접근 진단](access-diagnosis-summary.json)·[갱신 결과](access-refresh-summary.json)를 따른다.
앞서 수락한 “현재 Mac /32·기존3개 보존” 범위에서 소유 항목 `phase7-c3a-current-mac-20261015`만
현재 IP로 교체했다. CIDR4→4·private endpoint enforcement 등 나머지 config는 그대로다.
실제 IP/ACL backup·operation 원문은 Git 밖 private 상태에만 있다. rollback은 이 항목만 최신 config에서 다룬다.

[기존 VM 사설 연결 검사](private-route-summary.json)는 VPC 불일치·private endpoint ACL 적용으로 후보 준비=false다.
터널/peering/IAM/scope 확대·credentials 복사는 하지 않았다. Mac의 GKE/SQL 읽기는 기존 관측 예외다.
GKE [공식 접근 정책](https://docs.cloud.google.com/kubernetes-engine/docs/how-to/latest/network-isolation)을 대조했다.

## 점검 도구의 최초 실패도 보존

- [초기 live 읽기](live-readonly-initial-failure.json)·[초기 preflight](live-preflight-initial-failure.json): API timeout/접속 실패.
- [사설 경로 초기 조회](private-route-initial-failure.json): SDK의 반복 필드 projection으로 networkInterfaces가 빠졌다.
  전체 networkInterfaces를 RAM에서 읽고 필요한 network 비교만 정제했다. 이후 실제 경로=false는 별도 사실이다.
- [ACL 백업 준비 오류](access-refresh-initial-failure.json): displayName 없는 기존 CIDR을 직접 인덱싱한 KeyError.
  optional field 접근을 수정했다. 해당 최초 오류에서는 network update를 시도하지 않았다.
- [기존 trace 최초 시도](trace-recovery-initial-failure.json): 교체된 Pod의 lazy counter를 직접 찾은 KeyError.
  새 source를 이전 run으로 판정할 수 없으므로 이전 UID fence를 추가하고 identity_changed로 재확인했다. archive 생성0이다.
- [JFR 권한 첫 판정](new-runtime-initial-failure.json): 문자열700만 요구해2700을 실패로 취급했다.
  owner-only 접근 비트0700·setgid·fsGroup10001·process UID0/owner UID0을 각각 검증했다. 실제 권한은 바꾸지 않았다.
  [Kubernetes fsGroup 설명](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/)과 대조했다.
- [JRE module 조회 timeout](new-runtime-module-timeout.json): 앱 JAVA_TOOL_OPTIONS를 상속한 별도 조회가12초를 초과했다.
  그것이 agent 초기화 때문인지는 이 기록만으로 단정하지 않는다. [남은 조회 프로세스0](module-probe-cleanup-summary.json)를 확인한 뒤
  조회 프로세스에서만 JAVA_TOOL_OPTIONS를 제외해 module을 읽었다. 앱 environment는 변경하지 않았다.

실제 repository는 UID0/GID10001·mode2700(접근 비트0700)·약1.2MiB/stop16MiB,
jdk.jfr present·PID1 exec java -jar 계약을 확인했다. raw JFR 내용은 읽거나 저장하지 않았다.
GC coverage/단독 원인과 baseline 이전 숫자 coverage는 UNKNOWN이다.

## 검증·보안·다음

[파일 SHA/보안 검토](evidence-review-summary.json)는 정제 summary/JSONL24개를 고정한다.
raw stdout/stderr·OTLP/JFR·Secret/env·JWT/CSV/setup_data·IP/ACL backup을 Git에 넣지 않는다.
소유 follow는 모두 종료했고 VM worker0·서비스 상태를 보존했다. 테스트/빌드/mock/실제 부하는 반복하지 않았다.
C3-A VM223·CI7 PASS를 이번 발견한 수정의 PASS로 이월하지 않는다.

[다음 수정·VM runner 반영 계획](../../../PHASE7_NUMERIC_C3B_EXECUTION_PLAN.md)을 준비했다.
현재 실제 C3-B는 부분 적용이며 지속 관측/기존 자료 회수는 FAIL이다. 새 부하/증량은 보류한다.
문서·근거의 로컬 commit까지만 수행하고 독립 문서 PR은 만들지 않는다.
