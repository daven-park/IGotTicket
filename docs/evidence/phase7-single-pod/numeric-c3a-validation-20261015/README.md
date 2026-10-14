# S0 접근 복구·C3-A 준비/기존 VM 검증 — 2026-10-15

사용자 “다음 진행해줘”로 [C3 계획](../../../PHASE7_NUMERIC_C3_ROLLOUT_PLAN.md)의 S0+C3-A 범위를 수락했다.
이번은 제한된 관리 ACL 복구와 dev 후보/rollback·runner 배치 helper·VM 회귀·Draft PR 준비다.
실제 values 병합/GitOps rollout·운영 runner 교체·계정/idle/부하는 수행하지 않았다.

## 문제 → 변경 → 검증

| 문제 | 준비/조치 | 확인한 결과 |
| --- | --- | --- |
| 현재 Mac egress가 기존 authorized CIDR에 없어 GKE API timeout | 실행 직전 IP/config 재조회·etag fencing, 기존 CIDR3개/displayName/기타 설정 보존, 현재 IPv4 `/32`1개만 추가 | operation DONE, 정확한 요청 config 일치·기존3개 보존·4개, API 읽기 복구 |
| 게시된 새 JAR의 numeric module과 현재 profile/flag 불일치 | CI run38572890377의 정확한 image@digest/JAR/agent/entrypoint/schema2를 dev values/profile에 같이 고정 | publication 계약·금지 조합·default OFF 회귀 PASS |
| 기존 VM은12개, 필요한 set은17개이고 파일별 교체는 혼합 revision 위험 | worker0·shared/exclusive lease·17개 stage/fsync/hash·단일 directory exchange·backup/복구 | VM 소유 임시 target에서 copy/rename/hash/worker/복구/cleanup 실패와 hello gate 검증 PASS |
| 새 numeric flag만 OFF하면 이전 ON template 복구와 다름 | 기존9ea7784 profile/values의 정확한 UTF-8 bytes/SHA 보존·부분 rollback 금지 | backend runtime 기대 필드만 변경, 이전 ON 전체 렌더 일치 PASS |
| 실패 전달에 원문 exception이나 credentials가 섞일 위험 | 유한 code·UTC·phase·exception class·errno·허용 source 위치·worker actual/limit 기록 | PRIVATE-SENTINEL 거부·bootstrap JWT 전달 전 중단 회귀 PASS |

## 실행 source·VM 결과

- 최초 source `17dfbf8aa8481b88b17043998a6122c2dfd08bce`, archive SHA
  `2f473e436e9e3095dd09571329fdf78c80b95e5ab1eddca8d12abae40df84b8d`:
  [전체218개](c3a-source1-summary.json) 실패/오류/skip0·Helm lint0.
- 최종 구현 source `96b817014d9c6f60a6c724f9530b25d40d3a84c9`, archive SHA
  `c9b6a3e6dbeeacae9e06d72e57630fa8ff4868e159c1c62f12b4eb421c03c289`:
  [전체223개](c3a-source2-summary.json) 실패/오류/skip0·Helm lint0.
  후속 추가는 finite failure metadata·부분 numeric rollback 거부·성공 후 backup 복원·bootstrap 오류 전달이다.
- Python load/CI 전체 회귀는 VM에서 수행했다. Mac은 편집/Git/정적 검사/원격 제어와 기존 cloud 읽기 예외만 사용했다.
  backend/Java 소스는 변경하지 않아 C1 backend103개를 반복 실행하지 않았다. PR CI 결과는 별도 기록한다.
- 렌더의 객체 identity 전체 set은 유지되고 backend Deployment만 변경된다. image·Spring dev·JVM JFR 옵션·numeric env·
  JFR disk emptyDir32Mi/mount 이외의 diff는 실패한다. 리소스/DB/Redis/Collector/frontend/admission은 보존된다.
- default production/OFF, namespace/replica/flag/profile/digest 거부, 이전 ON 복원 렌더를 검증했다.
  VM 단위 검증은 GKE 신규 Pod의 실제 UID/GID/JFR 동작 검증을 대체하지 않는다.

## 실제 dev·기존 VM 읽기

[최종 dev 읽기](live-readonly-summary.json)는2026-10-14T22:03:21Z 기준이다.
Argo 두 앱은 develop9ea7784 Synced/Healthy, backend/Collector Ready·restart0·OOM없음,
Pod UID `759a96e8-86dd-48e0-a46f-dcf42c686fee` 유지다. 실제 image84c094ea…·JAR6c6ceb4c…·agentbbf83c15…,
Spring production·request/tracing ON·numeric OFF다. 새 후보가 이미 배포됐다고 해석하지 않는다.

[사전 queue/SQL/API](live-preflight-summary.json)는 단일 replica/HPA없음·waiting/active0·health UP·frontend/concert200,
Cloud SQL POSTGRES16/db-f1-micro/RUNNABLE·Redis BASIC1GiB/READY를 확인했다.
SQL CPU0.09469·connections8(app6/management2), 실제 표본 age약113초는180초 기준 안이다.
strict15초 freshness 성공으로 기록하지 않는다.

[VM 전](vm-readonly-before-summary.json)과 [후](vm-readonly-summary.json)의 실제12개 SHA와 inode2049:399190은 동일하다.
worker0·예상 밖 파일0·Docker/socket/containerd inactive를 확인했다. 여기서 `passed`는 worker0 읽기이며
**source 동기화 gate PASS가 아니다**: 후보17개와 일치5/불일치7/누락5다.
[임시 정리](vm-validation-cleanup-summary.json)와 각 검증 summary는 소유 source/archive 제거·기존 runner 미수정·서비스 상태 보존을 확인한다.
shared tools/cache와 기존 backup은 유지했다. VM은 RUNNING으로 유지한다.

## 최초 실패·한계·실제 적용 차단 조건

1. [최초 읽기 요약 FAIL](live-readonly-initial-failure.json): 실제 statuses를 `restarts`로 정제한 뒤
   PASS 집계에서 기존 `restartCount`를 다시 찾은 KeyError였다. 앱/DB 실패가 아니라 요약 도구의 필드명 결함이다.
   원래 FAIL/UTC/구성요소를 보존하고 같은 UID 재조회로 수정 결과를 확인했다. 원문 stderr는 저장하지 않았다.
2. [trace 검토](trace-review-summary.json): 이전5VU known nonce846개와 complete/unrecovered0/partial0 근거의 SHA를 확인했다.
   현재 Pod epoch의 accepted/sent7290, 저장량1864KiB·파일1,904,394bytes를 확인했으나 live 파일 contents는 읽지 않았다.
   현재 전체 coverage/미회수/partial은 UNKNOWN이다. 이전846개 성공 또는 EOF skip을 현재 회수 완료로 이월하지 않는다.
   **actual rollout gate는 BLOCKED**이며 Draft PR을 병합하지 않는다.
3. transaction은 Linux renameat2와 협조하는 bootstrap lease를 전제로 한다. SIGKILL/VM 장애에서 자동 rollback 완료를
   보증하지 않으며 보존한 manifest/inode/backup을 조사한다. 복구 실패는 두 set을 보존하고 다음 부하를 진행하지 않는다.
4. 관리 ACL에 수동 임시 항목 `phase7-c3a-current-mac-20261015`이 추가되어 Terraform 관리 값과 drift가 있다.
   실제 IP/이전 config는 Git 밖 private 상태에만 보관했다. 향후 최신 config를 재조회해 이번 항목만 제거한다.
   과거 전체 snapshot으로 ACL을 덮어쓰거나 IaC apply하지 않는다.

## 보안·다음 단계

Git 근거는 고정 summary11개와 이 README다. raw Pod/env/Secret/서버 로그/OTLP/JFR/stdout/stderr,
JWT/CSV/setup_data/OAuth token/실제 CIDR backup은 포함하지 않는다. 스테이징과 reachable history Gitleaks,
상대 링크·diff 검사를 적용한다. 원시 응답은 RAM에서 허용 field만 추출했다.
[공식 GKE update 계약](https://docs.cloud.google.com/kubernetes-engine/docs/reference/rest/v1/projects.locations.clusters/update)과
[단일 ACL 변경 field 계약](https://docs.cloud.google.com/kubernetes-engine/docs/reference/rest/v1/ClusterUpdate)을 대조했다.

다음은 C3-B의 별도 범위다: 적용 직전 기존 trace safe 회수/미완성·counter 대조를 완료하고,
검토된 values 병합→Argo Recreate→새 Pod runtime/numeric readiness→실제 VM set 교체/hello를 수행한다.
emptyDir 자료/Pod UID는 rollback으로 복구되지 않는다. C4 idle/5VU·C5 live retention·C6 capacity는 후속 gate다.
새 capacity 성과 또는 과거1250VU의 단독 원인 확정으로 쓰지 않는다.

## Draft PR / CI 실행 경계

[Draft values PR #106](https://github.com/daven-park/virtual_room_test/pull/106)은 develop 대상이며
[구현 준비 이슈 #105](https://github.com/daven-park/virtual_room_test/issues/105)를 연결한다. #96 사건은 미확정으로 유지한다.
PR의 실제 최신 checks는 PR에서 확인한다. VM223개를 GitHub CI223개로 바꿔 기록하지 않는다.
새 `test_phase7_numeric_values.py`의 Helm 비교/금지 조합은 Helm이 설치되는 infrastructure job에도 연결했다.
runner job의 Helm 미설치 skip으로 이 gate를 생략하지 않는다. 이 연결은 VM에서 통과한 동일 테스트를 사용하며
새 backend build/클라우드 부하를 로컬에서 반복하지 않는다.

## 독립 baseline archive 대조

[기준9ea7784와 후보655696f의 VM archive 렌더](baseline-render-summary.json)를 직접 대조했다.
객체9개 identity는 같고 backend Deployment1개만 변경된다. 후보 chart에 보존한 이전 ON bytes를 복원한
전체 렌더 SHA와 실제9ea7784 렌더 SHA는 모두
`c53df04885849662f8a30049e04c444cd995f4a09223358847319fc77e5df641`로 일치했다.
같은 후보 chart를 재렌더한 결과만으로 이전 template 일치를 선언하지 않았다. 두 소유 source/archive도 제거했다.
이 추가 검증은 정적 기대 diff와 VM223개를 보완하며 actual Pod rollout/자료 회수를 대신하지 않는다.
