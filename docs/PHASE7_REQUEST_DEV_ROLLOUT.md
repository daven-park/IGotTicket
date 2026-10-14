> 2026-10-14 후속 [고부하 전 GC/Lettuce·trace 보관 보완 계획](PHASE7_HIGH_LOAD_OBSERVABILITY_PLAN.md)을 작성했다. 다음은 수락한 A→B VM 구현/검증이며, 이번 작성에서 새 코드·dev 변경·부하는 수행하지 않았다.

> 2026-10-14 후속 새profile VM5VU tool gate·정리/회복·trace 회수를 통과했다. [실제 실행·모든 안전한 진단 로그·한계](evidence/phase7-single-pod/phase7-20261014T020200Z-newdiag-probe/README.md)를 따른다. 다음은 고부하 전 직접 관측/저장 공백 검토이며 고부하·증량/확장은 미실행이다.

> 2026-10-14 후속 실제 적용: #103 merge·develop53fe06a 새 artifact·VM runner/idle을 확인했다. [새 반영·idle 진단·5VU 준비 근거](evidence/phase7-single-pod/request-dev-rollout-20261014/README.md)를 따른다. 아래 과거 미배포/실패 기록은 당시 상태다.

> 2026-10-14 후속: #102 구현 병합 확인 후 새 image/profile·기존 request ON 복구 기준과 별도 values 변경을 준비하고 VM33개·최소 diff/rollback을 검증했다. [현재 준비·다음 적용 경계](evidence/phase7-single-pod/diagnostic-values-preparation-20261014/README.md)를 따른다. 실제 새 dev 배포·runner 교체·부하는 미실행이다.

# Phase 7 요청 진단 dev values — 검토·적용 순서

> 2026-10-12 후속 구현: 승인된 정리 재시도 제한·기존 VM 회귀/mock 검증을 완료했다.
> [현재 로컬 구현·검증과 다음 범위](#2026-10-12-정리-재시도-제한-vm-검증-완료)를 따른다.
> 실제 새 dev 부하·배포·확장은 미실행이며 아래 2026-10-08 실패 판정/원인 한계는 유지한다.

> 2026-10-08 현재: #98/#101 적용·5 VU 도구 gate 후 승인된 1,250 VU 진단을 실행했다.
> 워밍업 10.068초에 첫 enter의 JWT Redis 조회 timeout→503으로 중단했고 본 측정은 미진입이다.
> 세션 삭제 확인은 완료됐지만 저장량·회복 gate FAIL을 보존한다. 종료 후 서비스 health는 정상이다.
> [최신 실행·원인·다음 구현 후보](#2026-10-08-새-request-profile-1250-vu-진단-중단)를 따른다.

## 두 PR의 용도

PR은 변경 내용·검증 결과·배포 영향을 검토하여 기준 브랜치에 반영하기 위한 요청이다.
Draft는 검토용 변경을 보여주되 아직 병합하지 않는 상태다.

- [병합된 구현 PR #98](https://github.com/daven-park/virtual_room_test/pull/98): 입장 경합 재시도,
  요청 event·Redis 숫자 관측·runner·진단 이미지 게시·artifact guard를 포함한다.
  활성 dev image·request ON을 변경하지 않는다. 다만 chart가 request 환경변수 기본 false를
  Pod template에 추가하여 이번 반영에서는 기존 이미지로 Pod가 교체됐다. 새 JAR의 앱 수정은
  values 이미지 교체 전까지 실제 dev에 포함되지 않는다.
- [후속 values PR #101](https://github.com/daven-park/virtual_room_test/pull/101): 아래 두 선언을 바꾼다.
  #98의 chart/profile이 선행 조건이므로 처음에는 #98 브랜치를 base로 검토했다.
  #98 병합 후 develop을 충돌 없이 통합하고 base를 develop으로 옮겼다. 최종 diff·CI를
  확인하고 별도 적용 승인 후 병합한다.

values 변경은 [이슈 #100](https://github.com/daven-park/virtual_room_test/issues/100)으로 추적한다.
구현·준비 완료를 원래 1,250 VU timeout의 원인 해결로 표현하지 않는다.

## 변경과 유지 조건

| 항목 | 적용 후보 |
| --- | --- |
| backend.image | [registry 검증된 request profile](../deploy/helm/virtual-room/files/phase7-request-profile.json)의 정확한 tag@digest |
| phase7Tracing.requestDiagnosticsEnabled | true, dev에서만 명시적 활성화 |
| chart 기본 request flag | false 유지 |
| backend replica·자원·Hikari·DB/Redis·입장 정책 | 기존 조건 유지 |
| 기존 tracing·Collector·frontend·Ingress·관측 interval | 기존 선언 유지 |
| 배포 전략 | 기존 tracing의 Recreate 유지; 교체 시 일시적 서비스 중단 가능 |
| production·IAM/scope·IaC | 변경하지 않음 |

실제 dev 점검에서는 기존 image digest·backend 1/1·CPU limit 750m/768Mi와 Collector를 확인했다.
이 점검은 읽기 전용이며 실제 image/flag 교체를 수행하지 않았다.

## VM 검증

코드 revision `5ddbf6c`을 archive SHA로 고정하여 기존 load VM에서 검증했다.

- Phase7 전체 111개, CI 13개 PASS, 실패·오류·skip 0. 실제 pinned Collector privacy와 Helm 포함.
- Helm lint PASS. 기존 values와 후보의 렌더링 차이는 backend container image와 request flag value
  두 경로뿐이다. replicas·resources·Collector·probe·frontend 등 나머지 객체 선언은 일치한다.
- 정확한 profile image·flag ON·replica 1·Recreate를 확인했다.
- production, replica 2, tag-only image, tracing OFF/request ON 조합은 렌더링 거부를 확인했다.
- 기존 image·request flag false로 되돌린 렌더링은 기존 values 결과와 정확히 일치했다.
- Java/Collector 프로세스 0, Docker/socket/containerd inactive. VM은 사용자가 시작한 RUNNING 유지.

[안전한 VM summary](evidence/phase7-single-pod/dev-values-preparation-20261007/validation-summary.json)는
revision·archive/파일 SHA·suite 결과·변경 경로·거부/rollback gate만 보관한다.
raw 테스트 출력·렌더 YAML·credentials는 Git 근거에 넣지 않는다.

기존 테스트의 dev OFF 가정은 chart 기본 OFF와 dev 명시적 ON 검증으로 분리했다.
rollback tracing fixture는 request OFF를 명시한다. 이 변경은 새 적용 조건의 회귀 계약이며
실제 클라우드 성능 개선이나 당시 원인 확정의 근거가 아니다.

## 적용 전후 gate

아래는 적용 전 준비 당시의 순서이며, 완료 상태는 후속 기록을 따른다.

현재 #98 반영·실제 dev 회복과 #101 base 전환·VM Helm 재검증을 완료했다.
[retarget 근거](evidence/phase7-single-pod/dev-values-retarget-20261007/validation-summary.json)는
Helm 6개·lint·두 경로 diff·rollback 일치·기존 검증 파일 SHA 보존을 확인한다.
최종 GitHub 검사 상태는 현재 PR의 checks를 따른다. 아래 values 적용·idle·부하는 아직 미실행이다.

1. #98 최신 head 검토·검사와 chart 변경 영향을 확인하고 별도 승인 후 develop에 반영한다.
2. Argo 동기화·실제 Pod image/flag·Ready/restart를 확인한다. #98의 template 변경에 따른 Pod
   교체 가능성을 포함하며, 이전 UID 유지 여부를 추정하지 않는다.
3. values PR base를 develop으로 바꾸고 실제 후속 diff·CI·rollback을 다시 확인한다.
4. 별도 적용 승인을 받은 뒤 values PR을 develop에 반영한다. Argo는 develop을 자동 추적하므로
   이 merge가 실제 rollout 경계다. feature branch push만으로 dev를 바꾸지 않는다.
5. 실제 Pod의 image digest·JAR/agent SHA·request flag·collector·단일 replica를 읽기 확인한다.
6. idle에서 INFO 권한, sample freshness·clock, event/trace 수집과 관측 오버헤드를 확인한다.
7. 별도 부하 승인 후 VM 5 VU 도구 gate에서 요청 event·trace coverage·Redis 숫자 관측,
   cleanup·회복을 검증한다. 실패·관측 누락은 중단·기록하고 고부하로 넘어가지 않는다.

세부 기준·실행 인터페이스는 [서버 tracing](PHASE7_SERVER_TRACING.md),
[runner](../scripts/load/PHASE7_RUNNER.md), [Phase 7 gate](PHASE7_SINGLE_POD_CAPACITY.md)를 따른다.
초기 준비에서는 merge·rollout을 수행하지 않았다. 이후 사용자가 #98을 병합했고 그 자동 반영을
확인했다. #101의 실제 merge·새 image/flag 적용·계정 생성·부하·replica/HPA 변경은 수행하지 않았다.

## 복구

values 적용 후 실패하면 승인된 GitOps 경로에서 values 변경을 되돌린다. 기존 image와 request OFF,
기존 tracing/Collector가 복구 후보이며 VM에서는 기존 선언과의 렌더 일치를 확인했다.
이전 tracing까지 문제가 있으면 [기존 tracing rollback](PHASE7_SERVER_TRACING.md)을 별도 적용한다.
원인 근거·trace 안전 회수를 먼저 확인하고 정리 결과·회복 actual/limit을 기록한다.
실제 rollback 성공은 발생 시 실제 환경에서 검증하며 준비 결과로 대체하지 않는다.

다음 고부하·1,500 VU·다중 Pod는 원인 조사와 분산 안전성 gate 이후다.

## 2026-10-07 실제 dev 적용과 idle 준비 완료

사용자 #101 병합 시각은 03:23:12 UTC, develop merge SHA는
`d358a2edf0686ca18e50859dd8c947bd278cb37e`다. Argo CD의 echo-dev·virtual-room-dev는
동일 revision의 Synced/Healthy다. Recreate 후 backend UID는
`79c6e9c7-53a7-4f5e-97d5-c62ba26528c3`이며 backend·Collector Ready, restart/OOM 0이다.
frontend UID는 유지됐다. 실제 backend image는 request profile의 `f587c2b3…` digest와 일치하며
Pod 내부 JAR·agent SHA도 profile과 일치했다. request ON, replica 1·HPA 없음·기존 자원을 확인했다.
공개 frontend·health·concert API는 HTTP 200, health UP이다.

idle 관측은 내부 Pod port-forward로 수행하고 종료 시 회수했다. Hikari pending/timeout 증가 0,
queue waiting/active 0, SQL 앱/관리 연결과 frozen pool 조건을 확인했다. 빠른 표본과 Cloud SQL 표본은
각각 기존 freshness 기준을 통과했다. 과거 strict15 Cloud SQL 보조 필드의 false를 현재 gate 실패로
표현하지 않는다. backend·VM 시계는 측정 구간 내 허용 범위였고 Redis INFO 수집·숫자 변환·interval
대조를 통과했다. Redis 누적 WRONGPASS/NOAUTH/NOSCRIPT는 시작 이래 합계이며 이번 구간의 증가가
모두 0이다. 이를 현재 인증 장애나 과거 timeout의 원인으로 단정하지 않는다.

Collector Ready·uptime·저장소 관측과 bounded request 로그 조회는 통과했다. idle span counter는
아직 생성되지 않아 UNKNOWN이다. 실제 요청 BEGIN/END 및 역할별 trace coverage는 5 VU gate에서
검증해야 하며 idle을 coverage PASS로 바꾸지 않는다. Collector RSS 관측도 근거에 보존했다.

첫 임시 idle 검사는 Hikari active=0을 요구해 active=1에서 false였다. 기존 문서는 baseline+1을
허용하므로 이 검사가 과도했다. 최초 표본/판정은 보존하고 별도 세 표본(각 active 1, 기준 2)에서
문서 기준의 재확인을 통과했다. 원격 준비의 최초 subprocess 실패도 기록했다. 임시 substring
프로세스 검사가 `python -c`의 검사 코드 자체를 worker로 세는 오탐을 재현했고 실제 argv 기준으로
고쳐 worker 0을 확인했다. 앱 실패나 capacity 한계로 분류하지 않는다.

기존 load VM의 runner는 이전 6개 소스였으므로 병합된 develop의 9개 소스로 준비했다.
기존 소스는 VM 전용 backup에 보존하고 Python 문법·실제 bootstrap SHA 일치를 확인했다.
worker 시작·token 전송·계정 생성·부하는 0, 전송 archive는 회수했고 사용자 VM은 RUNNING 유지다.
Mac에서는 무거운 테스트/빌드/부하를 실행하지 않았다. 코드 변경이 없으므로 앞선 VM 회귀를
새 실행으로 합산하지 않는다. 이 소유 워크트리에도 develop을 통합했고 문서 충돌은 양쪽 기록을 보존했다.

[통합 준비 판정](evidence/phase7-single-pod/request-dev-idle-20261007/preparation-summary.json),
[최초 idle 판정](evidence/phase7-single-pod/request-dev-idle-20261007/idle-summary.json),
[기준 대조·재확인](evidence/phase7-single-pod/request-dev-idle-20261007/idle-recheck.json),
[VM 소스·실패·정리](evidence/phase7-single-pod/request-dev-idle-20261007/remote-source-summary.json)를 보관한다.
원시 응답·로그·Redis INFO·OTLP·credentials는 보관하지 않는다.

### 다음 실제 실행 범위

1. 사용자가 5 VU 실행 범위를 수락하면 새 run ID·전용 계정 5개와 fresh preflight를 준비한다.
   비용 정책은 기존 사용자 지시를 유지한다. 아직 준비 manifest의 승인/계정 참조는 비워 두었다.
2. 기존 VM 발생기로 `--target-vus 5`만 실행하고 tracing·request event·Redis numeric 관측을 함께
   활성화한다. GKE/SQL/Redis 읽기 제어는 검증된 Mac 예외 경로를 유지한다.
3. 필수 coverage·안전한 trace 회수·finally cleanup·부하 종료 후 회복을 확인한다. 실패 시
   단계·코드·actual/limit·정리/회복·미확정 사항을 기록하고 원인 확인 전 다음 VU로 진행하지 않는다.

이 단계는 새 profile의 도구 검증이다. 과거 1,000 VU 결과를 새 profile 성능으로 이월하거나,
1,250 timeout/500의 원인 해결·1,500 VU 실행·확장 효과로 표현하지 않는다.


## 2026-10-07 새 request profile VM 5 VU 도구 gate PASS

사용자가 준비된 전용 계정 5개·기존 VM 5 VU 실행·진단·정리/회복 범위를 수락했다.
새 run `phase7-20261007T131746Z-request-probe-5vu`은 develop `d358a2e`·동일 backend UID·
request image/flag와 기존 자원·입장 정책을 고정했다. runner workspace는 `bb6d780`이며
VM source handshake SHA를 확인했다. 부하 발생은 기존 `ticketing-k6-load`, GKE/SQL/Redis 읽기와
인증 준비는 기존 권한의 Mac 제어 경로다. 5 VU 상한만 실행했고 자동 증량은 없었다.

| 검증 | 실제 결과 |
| --- | --- |
| 워밍업 / 측정 | 60초 / 300초 |
| 측정 queue API p95 / 처리량 | 25.91ms / 11.90 RPS |
| 60초 window 감시 | 300개, 최대 window p95 108.43ms, 오류율 0 |
| 전체 queue HTTP / 측정 HTTP | 4,224 / 3,569건 |
| 429 / 5xx / 통신 오류 | 0 / 0 / 0 |
| 입장 / 삭제 확인 | 848 / 848건 |
| 측정 종료 전 완료 lifecycle | 844건, 측정 구간 완료 716건 |
| server event 진입·완료 / pending | 848·848 / 0 |
| server trace / parent orphan | 848 / 0 |
| 필수 역할 | 모든 요청에서 HTTP·DB acquire·SQL·Redis 확인 |
| Collector accepted / sent | 7,218 / 7,218 spans, 저장량 1,844 KiB |
| Collector refused / failed / filter | 측정 가능한 각 counter 0 |
| Redis 오류 interval 증가 | total·ERR·NOAUTH·NOSCRIPT·WRONGPASS 모두 0 |
| 종료 후 | 부하·회복 PASS, 잔여 session·waiting·active 0 |

`entered`와 `completed_lifecycles`는 같은 수치가 아니다. stop 이후 finally 정리는 완료 lifecycle에
합산하지 않으므로 종료 경계의 정리도 포함한 848건 deletion 확인을 별도로 보존한다.
전체 JSONL의 서버 event는 CREATED·attempt 1이며 이번 낮은 부하에서 경합 재시도/실패를 재현하지 않았다.
성능 개선이나 과거 timeout/500의 원인 해결을 주장하지 않는다.

회복 초기에는 앱·pool·queue·CPU/메모리 조건이 통과했지만 SQL 표본 시각이 부하 종료 이전이라
`post_load_db_sample=false`였다. 부하 종료 epoch `1791379488.0271587` 이후의 SQL 표본
`1791379500`을 받은 뒤 모든 actual/limit을 통과했다. 이 대기는 정상 지표 공개 지연이며 실패 판정을
소급 변경한 것이 아니다. 종료 후 재점검도 동일 Pod UID·backend/Collector Ready/restart0·OOM0,
두 Argo 앱 Synced/Healthy·공개 frontend/health/concert API200을 확인했다.

collector exporter-send-failed counter는 lazy 미생성이므로 관측된 0으로 대체하지 않는다.
accepted/sent 일치와 전체 nonce coverage·필수 역할/parent 검증으로 이번 도구 gate를 통과했다.
SDK 즉시 loss counter의 직접 관측 한계는 유지한다. Collector process RSS `201560064` bytes와
보조 Kubernetes container usage `47508Ki`는 별도 지표로 보존하고 같은 값으로 해석하지 않는다.

summary는 마지막 1,000 event만 담아 1,197개 선두 event가 제외됐다. 전체
[진단 JSONL](evidence/phase7-single-pod/phase7-20261007T131746Z-request-probe/5-diagnostics.jsonl)은
모든 요청 event·burst·회복을 보존하며 원인 조사에서는 이를 정본으로 사용한다.
stdout 고정 안내는 원시 출력으로 보관하지 않았고 supervisor의 non-JSON 1줄 집계도 남겼다.
원시 exception/응답/로그/INFO/OTLP와 JWT는 근거에 저장하지 않았다.

[통합 판정](evidence/phase7-single-pod/phase7-20261007T131746Z-request-probe/completion-summary.json),
[측정·회복 summary](evidence/phase7-single-pod/phase7-20261007T131746Z-request-probe/5-summary.json),
[trace gate](evidence/phase7-single-pod/phase7-20261007T131746Z-request-probe/trace-gate.json),
[요청별 정제 trace](evidence/phase7-single-pod/phase7-20261007T131746Z-request-probe/trace-coverage.json),
[종료 후 환경](evidence/phase7-single-pod/phase7-20261007T131746Z-request-probe/post-run-check.json),
[VM worker 정리](evidence/phase7-single-pod/phase7-20261007T131746Z-request-probe/remote-cleanup.json),
[JWT·port-forward 정리](evidence/phase7-single-pod/phase7-20261007T131746Z-request-probe/process-status.json)를 보존한다.
VM worker 0·source SHA 유지·JWT 임시 디렉터리 잔여0·소유 port-forward 회수를 확인했다.
사용자가 시작한 VM은 RUNNING 유지다. 계정 5개는 보존하며 최초 정리 검토는
2026-10-14 13:26:49 UTC 이후다. 계정/DB/Redis 전체 reset이나 replica/HPA 변경은 없었다.

### 다음 진단 재시험 계획

기존 [서버 tracing 절차](PHASE7_SERVER_TRACING.md#다음-실행-순서와-중단-기준)에 따라 후속 후보는
동일 새 profile의 1,250 VU 원인 재현 진단이다. 실행 전 사용자에게 고정 조건·전용 계정 범위·
원격 source/선행 1,000 VU 회복 근거·660초 상한·중단/정리·증거 회수 계획을 제시하고 수락을 받는다.
과거 1,000 VU 성능을 새 profile의 capacity 보증으로 이월하지 않는다. 비교 목적과 조건 변경을
manifest에 명시하고 transport/LB/server event/trace/JVM·pool/Redis interval을 같은 nonce/시각으로 대조한다.
실패하면 최초 중단 근거·actual/limit·최종 정리/회복을 보존하고 원인 미확정 시 UNKNOWN으로 유지한다.
원래 #96은 OPEN이며 1,500 VU·확장 비교는 원인 확인과 다중 Pod 안전성 gate 이후다.
후속 고부하는 이번 5 VU 수락 범위에 포함되지 않는다.

## 2026-10-08 새 request profile 1250 VU 진단 중단

사용자가 앞서 제시한 동일 profile·기존 VM·전용 계정1,250개·첫 문제 중단과 정리/증거 회수
범위를 수락했다. run `phase7-20261008T025130Z-request-1250-1250vu`은 develop `d358a2e`,
backend UID `79c6e9c7-53a7-4f5e-97d5-c62ba26528c3`, CPU750m/768Mi·replica1·HPA0·
입장5명/초·최대READY50과 request/tracing ON을 고정했다. runner workspace `01c91b4`와
VM9개 source SHA를 검증했다. 인증 준비와 GKE/SQL/Redis 관측은 기존 Mac 제어 예외,
동시 lifecycle은 기존 `ticketing-k6-load` VM에서 실행했다. 순차 signup/login 준비 시간은
부하660초 상한에 포함되지 않는다. 기존1,000 VU 회복은 재시험 진입 근거이며 새 profile의
capacity 보증으로 이월하지 않는다. 1,500 VU·replica/HPA·IaC·reset은 실행하지 않았다.

| 결과 | 실제 값 |
| --- | --- |
| 최초 중단 | warmup10.068초, enter503, `cleanup_failed` |
| 본 측정 / 60초 window | 미진입 / 완성 window0개 |
| 측정 p95 / RPS | 미측정 / 유효 측정값 없음 |
| 전체 queue 요청 / warmup 비정리 요청 | 14,870 / 1,278건 |
| client429 / 5xx / transport | 0 / 91 / 9,431건; 정리 구간도 포함 |
| 최초 lifecycle 입장 응답 수신 / 최종 삭제 확인 | 33 / 1,250건 |
| 정리 종료 pending / uncertain | 0 / 0 |
| server enter201 / 200 / 503 | 1,241 / 5,747 / 140건 |
| enter event / trace / LB 매칭 | 각각7,128/7,128, parent orphan0 |
| 서버503 경로 | JWT revocation Redis timeout86, controller Redis timeout54 |
| Collector accepted / sent / 정제 reader spans | 98,288 / 98,288 / 98,288; 이전5 VU7,218 포함 |
| Collector 저장량 / gate | 23,884KiB / 상한 초과FAIL |
| 원래 부하·회복 판정 | FAIL·FAIL 유지 |
| 종료 후 서비스 점검 | queue0, Pod UID유지·restart/OOM0, 공개API200, ArgoSynced/Healthy |

### 최초 요청의 직접 원인 확정

nonce `c5fff0480e23479085a336bf5a66bb56`은 client4,056.435ms 후503을 받았다.
LB는 `response_sent_by_backend`,503·4.048888초다. 서버BEGIN/END는503 RETURNED,
filter elapsed3,295.697ms이며 HTTP span3,342.483243ms와 Redis span3,099.368975ms를
확인했다. 이 요청에는 DB acquire/SQL span이 없다. 같은 thread의 BEGIN~END 사이 warning을
2MiB 이하 첫 시간 구간 stream에서 고정 코드만 추출해 `jwt_revocation_lookup_unavailable`
및 `redis_command_timeout`을 연결했다. 원시 warning·thread·cause 문자열은 보관하지 않는다.

실제 [인증 필터](../backend/src/main/java/com/ticketing/backend/global/filter/JwtAuthenticationFilter.java)는
revocation 조회의 DataAccessException에서 fail-closed503을 반환한다. 이미지의 Redis timeout은3초다.
runner는 enter>=500을 세션 생성 여부 불확실로 보고 `cleanup_failed`로 멈춘다. **이 최초 중단 코드는
첫 실패가 exit였다는 뜻이 아니다.** [최초 요청 근거](evidence/phase7-single-pod/phase7-20261008T025130Z-request-1250/first-failure.json)를 보존한다.
서버 입장503 전체140건도 같은 첫 구간에서 JWT86·controller54의 Redis timeout 고정 코드와 매칭됐다.
DB span이 없는86건은 인증에서 종료된 요청이며 DB instrumentation 누락으로 분류하지 않는다.

### 원인 확정 범위와 미확정 범위

Tomcat busy/current200/200, process CPU usage최대0.9773, GC pause최대2.201초를 관측했다.
성공한 후속 회복 표본의 CPU throttled ratio최대0.7713과 Lettuce interval mean약199~231ms도
있다. 이는 앱 측 압력 가설을 지지하지만 최초 GC의 시작/끝·Lettuce event-loop 대기·Redis 서버의
같은 순간 지연은 직접 측정하지 않았다. **Redis timeout이 Redis 서버 용량 부족이라는 뜻은 아니다.**
exclusive한 JVM/Redis/네트워크 원인은 UNKNOWN이다. Redis INFO 전체 구간 error reply/prefix 증가0,
Hikari pending/timeout 증가0, LB backend 선택 실패0이며 실제 request event는 CREATED/REUSED·attempt1이다.
따라서 이전 atomic-create500/#96 원인을 확정하거나 이슈를 종료하지 않는다.
Redis span의 error=false와 호출자 timeout이 함께 관측됐으며 span 상태만으로 앱 timeout을 부정하지 않는다.

정리 중 uncertain-enter를 최대VU수의 worker로 재조회하는 기존 코드가 추가enter5,878건을 만들었다.
transport9,431건의 상당수와 trace 증가가 이 구간에 발생했다. 정리404는 session 삭제를 확인하는
후속 snapshot404와 구분한다. 전체 `http_failure`에는 exit404도 포함되며 모든 항목을 5xx나
본 측정 오류로 합산하지 않는다. 동시성 제한 방식의 개선 효과는 아직 비교하지 않았다.
이번에는 초기 동시 진입에서 중단됐으므로 안정된1,250 VU 지속 capacity·Pod다운 임계치로 표현하지 않는다.

### 관측·회복·정리와 수집 한계

앱 관측10초timeout, fast sample18.092초 stale, recovery중 Collector저장량 gate10회를 기록했다.
회복300초 종료에서 pending/uncertain0이지만 관측 gate 실패 때문에 원래 recoveryFAIL이다.
별도 종료 후 service health는 통과했다. 다만 메모리630,861,824bytes가 frozen 회복상한
624,405,708.8bytes를 초과해 [별도 metric 판정](evidence/phase7-single-pod/phase7-20261008T025130Z-request-1250/post-run-recovery-metrics.json)도 FAIL이다.
이 값을 Healthy나 OOM0으로 덮어쓰거나 기준을 완화하지 않았다.

저장량20MiB를 넘어 rotation **위험** gate가 발동했지만 최종98,288spans를 reader로 확인했고
이번 요청7,128건의 coverage/parent도 모두 일치했다. 실제 trace 유실로 단정하지 않는다.
whole trace 회수의 contract_error2회는 구체 원인UNKNOWN으로 보존하며 후속 bounded reader 검사는
통과했다. 전체 backend로그 회수는2,097,153bytes에서 거부됐고 원시 입력을 버렸다. 첫 요청 구간
551,297bytes의 시간 제한 stream으로 실패 고정 코드를 회수했다. lazy exporter 실패 counter는
미생성이므로 UNKNOWN을 유지한다. summary의 선두 event13,952개 제외와 별개로 전체JSONL22,097줄을
보존했다. 원시 로그/INFO/OTLP·credentials·JWT는 Git에 넣지 않았다.

최종 삭제 확인1,250건은 uncertain 계정 해소도 포함하므로 최초 성공 입장33건과 다르다.
JWT 임시 디렉터리0·소유forward회수·VMworker0·sourceSHA유지를 확인하고 사용자 시작 VM은
RUNNING 유지했다. 계정1,250개는 보존하며 최초 정리 검토는2026-10-15 03:16:36.891385 UTC 이후다.
[통합 판정](evidence/phase7-single-pod/phase7-20261008T025130Z-request-1250/completion-summary.json),
[원인/한계](evidence/phase7-single-pod/phase7-20261008T025130Z-request-1250/incident-summary.json),
[근거 목록](evidence/phase7-single-pod/phase7-20261008T025130Z-request-1250/README.md)을 따른다.

### 다음 구현 후보 — 사용자 수락 전

1. uncertain-enter recovery의 동시성·재시도 속도를 제한하고 부하 실패와 정리 재부하를 분리한다.
   최초 stop에 실제 operation·status·고정 cause 코드를 연결하고 일반 `cleanup_failed`의 해석 공백을 줄인다.
2. 진단 event의 고정 실패 코드와 trace의 점진 회수·coverage 확인을 보강한다. 저장 상한을 조용히
   늘리거나 삭제로 gate를 우회하지 않는다. 최초 증거와 Collector counter 일치를 확인한다.
3. GC pause 시간 구간·CPU throttling·Lettuce event-loop 지연과 Redis 서버 지표를 같은 시각으로
   대조할 관측을 준비하고 VM mock/회귀·소규모 도구 gate를 검증한다. 원시 JFR/SQL/키/JWT는 저장하지 않는다.
4. 준비 결과와 재시험 조건을 제시해 수락받은 뒤 새 profile의1,000 VU부터 용량을 재검증한다.
   다중 Pod 안전성 gate 이후에 replica/HPA 확장 효과를 비교한다. 고부하·배포·확장은 아직 미실행이다.

## 2026-10-12 정리 재시도 제한 VM 검증 완료

사용자가 우선 정리 제한 구현·관련 VM 회귀·문서/작은 커밋 범위를 수락했다.
`bounded-cleanup-v1`은 중단 후 finally와 retry의 HTTP 동시성/속도·계정별 시도·deadline을
공유하고 정리 중 관측을 계속한다. [정책·로그·실패 기준](../scripts/load/PHASE7_RUNNER.md#bounded-cleanup-v1--2026-10-12)을 따른다.
기존 미정리 계정을 버리거나 original stop/recoveryFAIL·관측/메모리 threshold를 변경하지 않는다.

실행 소스 `44aeb3b`의 VM120개 회귀 PASS 후 finally 공통 제한 회귀를 추가했고, `19d09e1`의
전체121개가 실패/오류/skip0이다. 두 suite의 런타임 SHA는 같다. 기본 policy의1,250개 정상
fake-transport 정리는155.033초·삭제확인1,250·총3,750HTTP·관측32회·잔여0으로 PASS다.
이 mock을 원래 Redis 장애의 개선 효과나 실제 capacity 증명으로 쓰지 않는다.
[안전한 소스/검증/정리 근거](evidence/phase7-single-pod/cleanup-policy-validation-20261012/README.md)를 보존했다.

기존 VM은 사용자 RUNNING 상태를 유지했고 소유 테스트 프로세스/부하 worker0을 확인했다.
별도 새 VM검증 폴더를 사용했으며 기존 실제 부하 runner의 source 동기화는 아직 미실행이다.
새 부하·계정 생성·이미지/JAR build·push/PR·dev values/rollout·replica/HPA/IaC/reset은 없었다.
기존 실제 실패와 #96의 미확정 원인은 유지한다.

다음은 직접 고정 failure code와 trace 점진 회수의 구체 구현 범위를 제시·수락받는 단계다.
이후 GC/Lettuce 시간 구간·Redis 지표 관측과 VM/도구 gate를 확인한 뒤 별도 용량 재시험을
검토한다. 이번 구현만으로 Collector 저장 상한·최초 Redis timeout의 근본 원인은 해결되지 않는다.

## 2026-10-12 다음 진단 구현 계획 준비

[고정 실패 코드·trace 점진 회수 계획](PHASE7_DIAGNOSTIC_IMPLEMENTATION_PLAN.md)을 실제 코드와
대조했다. A의 source/code/nonce 연결·첫 stop 보존 후 B의 bounded 회수/중복·completeness를
구현하는 순서다. 기존 요청의 계획 설명 후 수락 원칙에 따라 아직 코드/새 테스트/배포는 미실행이다.
