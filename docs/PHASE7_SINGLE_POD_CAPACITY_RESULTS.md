# Phase 7 — 단일 Pod 지속 부하 실행 기록

실행 기준은 [Phase 7 계획](PHASE7_SINGLE_POD_CAPACITY.md), 도구와 관측 계약은
[runner 안내](../scripts/load/PHASE7_RUNNER.md)를 따른다. 이 기록은 완료 사실과 진행 중 상태를 구분한다.

## 고정 조건과 사용자 결정

- GKE dev, backend 1 replica·HPA 없음. 이미지·자원·DB/Redis·입장 정책은 단계별 manifest/baseline으로 추적한다.
- 목표: 1,000 VU 이전에 실패해도 마지막 정상·최초 실패와 병목/회복을 기록해 확장 근거로 삼는다.
- 비용 확인 gate는 사용자의 명시적 후속 요청으로 해제했다. 임의 금액/무료 보장을 기록하지 않는다.
- 기존 자원만 사용하며 replica/HPA·IaC·DB/Redis 전체 reset·이미지·종료한 fault 환경은 변경하지 않는다.
- 예약/좌석 변경 없는 사전 인증 queue REST closed-loop. VU는 RPS·동시 READY·예매 성공량과 다르다.
- 생성기: 과거 Mac, 후속 비교는 사용자 승인 기존 GCE load VM. 계정은 run별 pool로 구분하고 7일 보존 정책을 적용한다. JWT/credential/원시 summary는 보관하지 않는다.

## 5 VU 초기 예비 검사 — 관측 gate 중단, 회복 통과

run 계정 그룹: `phase7-20261003T064218Z`, 전용 계정 5개 생성. 가입·로그인은 측정 밖에서 수행했다.

| 항목 | 실제 결과 |
| --- | --- |
| 실행 단계 | 5 VU warm-up 중 중단, 5분 측정 구간에는 진입하지 않음 |
| 중단 사유 | `observation_failed`; Pod capacity 실패로 분류하지 않음 |
| HTTP 429/5xx/transport 오류 | 0 / 0 / 0 |
| entered / READY 관측 / 삭제 확인 | 40 / 35 / 40; 중단 때 대기 중 세션도 finally 정리 |
| OOM / 재시작 | 관측된 증가 0 / 0 |
| 측정 p95 / RPS | 미측정(null) / 측정 요청 0. p95=0으로 해석하지 않음 |
| 종료 후 회복 | 통과: 잔여 세션 0·Ready/health·지표 회복·부하 종료 이후 Cloud SQL sample 확인 |
| 계정/토큰 | 계정 5개 보존, TemporaryDirectory의 JWT CSV 삭제. 계정 삭제 없음 |

근거: [summary](evidence/phase7-single-pod/phase7-20261003T064218Z/5-summary.json),
[baseline](evidence/phase7-single-pod/phase7-20261003T064218Z/5-baseline.json),
[manifest](evidence/phase7-single-pod/phase7-20261003T064218Z/5-manifest.json),
[세션·source hash 장부](evidence/phase7-single-pod/phase7-20261003T064218Z/session.json).

### 조사와 수정

처음 여러 관측에서 cAdvisor sample 시각 `1791009860.245`가 반복됐고, 다음 갱신 시각은
`1791009877.904`였다(약 17.66초 간격). 빠른 sample 15초 조건과 캐시 갱신 주기가 맞지 않는다.
이 근거를 바탕으로 관측 신선도 실패를 조사했으며, API 오류나 Pod 재시작은 관측되지 않았다.
첫 버전은 관측 실패의 세부 코드를 저장하지 않았으므로 정확한 exception 원문을 사후 재구성했다고
주장하지 않는다. 후속 runner는 fixed allowlist 세부 코드를 기록하도록 보완했다.

빠른 관측 기준을 완화하지 않고 backend cgroup CPU/stat·memory를 read-only exec로 직접 읽도록
수정했다. 현재 값의 실제 조회 시각으로 rate·throttling·메모리를 기록하며 자원을 변경하지 않는다.
Cloud SQL은 실제 sample 시각을 별도로 보존하고 240초 조건·종료 후 sample 회복 gate를 적용한다.
캐시 age가 길어지면 Cloud SQL을 다시 조회해 더 오래된 값의 무조건 재사용을 피한다.
관련 v1/v2 cgroup parser 및 관측/비용 위임/750·1,000 단계 회귀 테스트를 포함해 31개 통과했다.

## 수정 후 5 VU 재검증 — 부하·회복 통과

새 계정 그룹 `phase7-20261003T064939Z`로 동일 자원·입장 정책의 5 VU 예비 검사를 다시 진행한다.
이전 credential은 보관하지 않았으므로 이전 5개 계정은 재사용/삭제하지 않는다.
60초 warm-up·300초 측정 후 회복까지 통과했다. 측정 요청 3,474개, 11.58 RPS,
요청 p95 31.90ms, READY 관측 p95 2,098ms였다. HTTP 429/5xx/transport 오류 0,
entered 843개 모두 삭제 확인, 잔여 세션 0, OOM·재시작 증가 0이다.
회복 관측에서 waiting/active 0·Hikari pending 0, 종료 이후 Cloud SQL 표본을 확인했다.

근거: [summary](evidence/phase7-single-pod/phase7-20261003T064939Z/5-summary.json),
[baseline](evidence/phase7-single-pod/phase7-20261003T064939Z/5-baseline.json),
[manifest](evidence/phase7-single-pod/phase7-20261003T064939Z/5-manifest.json),
[source hash 장부](evidence/phase7-single-pod/phase7-20261003T064939Z/session.json).

## 100 VU — 부하·회복 통과

5 VU의 부하·회복 근거를 검토한 뒤 같은 세션의 계정 pool을 100개로 확대했다.
가입·로그인은 측정 밖에서 수행하며 자원·입장 정책을 변경하지 않는다.

측정 20,652 요청·68.84 RPS·p95 50.90ms, HTTP 429/5xx/transport 오류 0.
1,873 entered 세션 모두 삭제 확인, 잔여 0·OOM/재시작 증가 0·회복 통과.
근거: [100 VU summary](evidence/phase7-single-pod/phase7-20261003T064939Z/100-summary.json).

## 200 VU — 부하·회복 통과

100 VU 부하·회복을 검토한 뒤 같은 pool을 200개로 확장해 다음 단계를 준비한다.

측정 35,357 요청·117.86 RPS·p95 34.30ms, HTTP 429/5xx/transport 오류 0.
1,970 entered 세션 모두 삭제 확인, 잔여 0·OOM/재시작 증가 0·회복 통과.
근거: [200 VU summary](evidence/phase7-single-pod/phase7-20261003T064939Z/200-summary.json).

## 300 VU — 관측 gate 중단·회복 통과

200 VU 근거 검토 후 동일 조건으로 준비한다.

약 220초 시점에 `observer_call_or_contract_failed` 1회로 중단했다.
HTTP 5xx/429 0, transport 오류 8. 중단 전 측정 p95 47.04ms이나 300초 측정을 완료하지 못해 통과로 기록하지 않는다.
1,349 entered 모두 삭제 확인, 회복 통과, OOM·재시작 증가 0.
CPU 표본 최대 0.661코어·throttled period 비율 최대 42.9%, 메모리 최대 약471.3MiB,
Hikari pending 0·SQL CPU 최대 약8.9%였다. 관측 실패와 동시 transport 오류의 원인은 추가 조사 대상이며 capacity 실패로 단정하지 않는다.
근거: [300 VU summary](evidence/phase7-single-pod/phase7-20261003T064939Z/300-summary.json).

## 300 VU 재검증 — 부하·회복 통과

관측 component/category 안전 진단을 보완하고 32개 회귀 테스트를 통과했다.
새 그룹 `phase7-20261003T072847Z`로 마지막 정상 200 VU summary를 연결해 300 VU를 재검증한다.
관측·오류·지연 기준은 유지하며 실패 실행을 정상 capacity로 취급하지 않는다.

측정 50,080 요청·166.93 RPS·p95 49.15ms, 오류 0·관측 실패 0.
2,070 entered 모두 삭제 확인, OOM/재시작 증가 0, 회복 통과.
근거: [300 VU 재검증 summary](evidence/phase7-single-pod/phase7-20261003T072847Z/300-summary.json).
동일 조건 재검증에서 이전 중단이 재현되지 않았으며 최초 관측 실패의 정확한 외부 원인은 미확정이다.

## 500 VU — 관측 중단·회복 gate 실패

300 VU 정상 부하·회복을 검토한 뒤 동일 pool로 진행한다.

약 76초 시점에 `observer_pod_command_failed` 1회로 중단했다. 원본 stderr/명령 오류 본문은
보관하지 않아 네트워크/API 원인을 사후 확정하지 않는다. transport 오류 19건도 발생했다.
측정 구간은 약 16초만 수행했으므로 p95 54.65ms·약169.63 RPS를 정상 5분 capacity로 해석하지 않는다.
HTTP 5xx/429는 0. 831 entered 모두 삭제 확인, 마지막 관측 residual/waiting/active 0,
Ready/health true·OOM/재시작 0·Hikari pending/timeouts 0이었다.

최종 회복 관측에서 SQL 총 연결 12개가 baseline 9+2=11 제한을 넘었다.
부하 종료 이후 SQL 표본은 확인됐으나 `metrics_recovered=false`라 300초 회복 gate는 실패했다.
SQL CPU는 약7.85%, Pod CPU 약0.010코어·메모리 약469.8MiB였다. 이는 앱 다운이나 DB 연결 누수의
증명이 아니다. 총 연결 지표는 관리 DB 등 4개 database series를 합산하므로 Hikari idle/total,
애플리케이션 DB 연결과 관리 연결을 분리해 원인을 확인해야 한다. 기준을 사후 완화해 통과 처리하지 않는다.

부하 중 표본 최대 CPU 0.811코어·throttled period 비율 55.6%, 메모리 약487.8MiB,
Redis interval 평균 지연 최대58.43ms. CPU 제한이 실제 병목 후보이나 완전한 측정·관측을
완료하지 못했으므로 이것만으로 단일 Pod capacity 한계를 확정하지 않는다.
근거: [500 VU summary](evidence/phase7-single-pod/phase7-20261003T072847Z/500-summary.json),
[baseline](evidence/phase7-single-pod/phase7-20261003T072847Z/500-baseline.json),
[manifest](evidence/phase7-single-pod/phase7-20261003T072847Z/500-manifest.json),
[세션 장부](evidence/phase7-single-pod/phase7-20261003T072847Z/session.json).

## 당시 판정과 다음 순서 — Mac 발생기 초기 실행

아래는 초기 실패 시점의 기록이다. 최신 VM 비교 결과는 후반부를 따른다.

| VU | 완전한 5분 측정 | 회복 | 판정 |
| --- | --- | --- | --- |
| 5 | 통과 | 통과 | 최초 관측 실패 수정 후 통과 |
| 100 | 통과 | 통과 | p95 50.90ms, 68.84 RPS |
| 200 | 통과 | 통과 | p95 34.30ms, 117.86 RPS |
| 300 | 통과 | 통과 | 최초 관측 중단 후 재검증 p95 49.15ms, 166.93 RPS |
| 500 | 미완료 | 실패 | Pod 조회 명령 실패·SQL 총 연결 회복 제한 초과 |
| 750/1,000 | 미실행 | 미검증 | 선행 gate 실패로 차단 |

마지막 정상 300 VU, 최초 증가 단계의 gate 실패 500 VU. 서비스 다운 수준은 아직 미확정이다.
1000 VU 목표는 유지한다. 다음은 Pod 조회/동시 transport 오류 원인과 SQL 연결 구성을 조사하고,
정상 회복을 새 근거로 확인한 뒤 동일 500 VU 재검증이다. 이후 750/1000을 순서대로 진행한다.
다중 Pod 증설 판단이나 replica/HPA 변경은 아직 하지 않는다.

계정은 그룹별 5·300·500개(총805개)를 생성했고 7일 보존한다. JWT 임시 파일 삭제 및 세션 종료를
각 장부에서 확인했다. 토큰/비밀번호/원시 응답은 저장하지 않았다. 커밋·push·PR은 미실행이다.

### 종료 후 추가 읽기 전용 점검

회복 제한 종료 이후 추가 baseline에서 SQL 총 연결 11, Hikari active 1/pending 0,
waiting/active 0·Ready/health UP·Pod UID 유지/restart 0·CPU 약0.010코어를 확인했다.
더 늦은 DB별 표본에서는 ticketing 8·cloudsqladmin 2·postgres/template1 0(합계10)이었다.
Hikari 순간 조회는 active1·idle6·pending0·max10·min5였다. 서로 sample 시각이 달라 단순 합계 일치를
주장하지 않는다. 총 연결은 관리 연결과 유휴 pool을 포함하며 이 결과만으로 연결 누수를 입증하지 않는다.
회복 시간 내 실패를 소급해서 통과 처리하지 않는다.

근거: [후속 환경 snapshot](evidence/phase7-single-pod/phase7-20261003T072847Z/post-500-environment.json),
[DB별 연결·Hikari](evidence/phase7-single-pod/phase7-20261003T072847Z/post-500-connections.json).
Mac 로컬 socket 범위 49152–65535·TCP MSL15초·nofile soft1048575를 읽었지만,
실패 순간의 socket/errno 증거가 없어 포트 고갈이나 로컬 한계로 단정하지 않는다.

## 로컬 검증과 반영 상태

최종 runner/환경/관측/세션 회귀 테스트 32개, 문서 검사 회귀 테스트4개 통과.
스테이징된 문서 상대 링크213개 실패0, Gitleaks staged 및197 commit history 탐지0,
`git diff --cached --check` 통과. 이는 실제 GitHub CI 실행이나 무유출 인증이 아니다.
변경은 이 워크트리의 index에 준비했으며 커밋·push·PR은 하지 않았다.

## 실패 증거 부족에 대한 후속 개선

사용자 요청에 따라 후속 runner에 단계별 즉시 flush JSONL 진단을 추가했다.
명령 returncode·timeout·stderr 고정 indicator, transport errno, 중단 직전 window/관측,
회복 조건별 actual/limit/passed를 기록한다. 계약은 [runner 안내](../scripts/load/PHASE7_RUNNER.md)를 따른다.
기존500 VU에서는 `observer_pod_command_failed`만 남았고 원본 stderr/errno가 없으므로 정확한 원인은
여전히 미확정이다. 이번 구현으로 과거 원인을 확정하거나 실제 재검증을 수행했다고 기록하지 않는다.

후속 진단 구현의 로컬/mock 회귀 테스트38개 통과. 명령 오류 분류·errno·즉시 flush·보안 sentinel 비노출·로그 저장 실패 중단·회복 조건 기록을 검증했다. 실제 추가 클라우드 부하는 미실행이다.

## 진단 계측500 VU 조사 — `phase7-20261003T081752Z`

기존 판정기준 유지한 재검증에서 fast_metric_stale1회, HTTP5초 timeout47건(enter3/snapshot44),
5xx/4290,884 entered 모두삭제 확인. 측정26.46초만 수행했고 p9558.26ms는 완전한단계 결과가 아니다.
회복은 SQLtotal12 > baseline8+2=10으로 실패했다. appDB10·관리DB2, Hikari active1/idle9/total10/pending0/timeouts0을 확인했다.
과거 부족했던 실패시각·오류유형·회복 actual/limit을 [JSONL](evidence/phase7-single-pod/phase7-20261003T081752Z/500-diagnostics.jsonl)에 보존했다.
[summary](evidence/phase7-single-pod/phase7-20261003T081752Z/500-summary.json),
[source hash 장부](evidence/phase7-single-pod/phase7-20261003T081752Z/session.json),
[서버로그 수집범위](evidence/phase7-single-pod/phase7-20261003T081752Z/server-signals.json),
[Pod로그 수집범위](evidence/phase7-single-pod/phase7-20261003T081752Z/pod-signals.json).
상세 원인·기술 선택·한계는 [트러블슈팅](PHASE7_TROUBLESHOOTING.md)을 따른다.

후속run`phase7-20261003T083032Z`는 관측명령 실패로 중단했으나 pool-aware-v2 회복은 통과했다.
회복 정책변경은 manifest/source hash로 추적하며 이전 실패를 덮어쓰지 않는다.

## pool-aware-v2 실제 검증 — `phase7-20261003T083032Z`

cgroup exec종료1(약4.066초), 회복중PodGET종료1(약10.068초)로 관측실패2건.
HTTP5xx/4290, HTTP5초timeout15건. measurement40.93초만수행하여stage fail·단일Pod500 VU capacity 미확정이다.
최종잔여0·Ready/health·OOM/재시작0, Hikari active1/idle9/total10/pending0/timeouts0,
SQLapp10+관리2, 종료후SQL표본을확인해수정된회복정책은통과했다.
[summary](evidence/phase7-single-pod/phase7-20261003T083032Z/500-summary.json),
[manifest](evidence/phase7-single-pod/phase7-20261003T083032Z/500-manifest.json),
[sourcehash/정리장부](evidence/phase7-single-pod/phase7-20261003T083032Z/session.json).

새전용계정은각500개(총1000개추가), 이전805개와합쳐1805개를7일보존한다.
두세션의임시JWT삭제·종료를장부에서확인했다. 새부하증량/replica/HPA/IaC/이미지/DBreset은하지않았다.
현재마지막완전한정상단계300 VU, 750/1000미실행. 과거회복실패를새정책으로소급해서통과시키지않는다.
자세한오류/원인/한계/다음발생기비교조건은[트러블슈팅](PHASE7_TROUBLESHOOTING.md)을따른다.


## 기존 VM 비교 — 500·750·1,000 VU 부하·회복 통과

계정 그룹 `phase7-20261003T090502Z`. 기존 `ticketing-k6-load`를 사용자 승인으로 일시 시작했다.
e2-standard-2/서울 zone·별도 ticketing-vm-baseline-vpc에서 같은 공개 ingress를 사용한다.
backend·이미지·자원·DB/Redis·admission 정책은 유지했다. VM 서비스 계정 scope 부족으로
GKE 관측은 기존 Mac에 두고 IAP SSH bridge로 VM의 실제 부하와 CPU/RSS를 전달한다.
새 IAM 권한·scope·클러스터 자원을 추가하지 않았다.

500 VU warm-up 60초 + 측정 300초를 완료했다. p95 **36.326ms**, **266.877 req/s**,
READY 관측 p95 **102.706초**. 429/5xx/transport 오류·관측 실패·OOM/restart **모두0**.
entered/cleanup_verified **2,265/2,265**, 회복 **통과**(잔여0·Ready/health·종료후SQL sample).
관측 최고 backend CPU0.655core·memory551,669,760bytes, VM 프로세스CPU ratio0.1665였다.
회복 시 앱DB8/관리DB2·Hikari active1/idle7/total8/pending0/timeouts0.
VM CPU는 ps 프로세스 생존기간 평균이며 시스템 전체/순간 peak라고 해석하지 않는다.
이는 대기열 REST 시나리오의500 VU 검증이며 SSE·로그인 burst·예매처리량은 측정하지 않았다.
750 VU는500 summary와 회복을 검토한 뒤 시작했고, 후속 결과는 아래에 보존한다.

근거: [summary](evidence/phase7-single-pod/phase7-20261003T090502Z/500-summary.json),
[baseline](evidence/phase7-single-pod/phase7-20261003T090502Z/500-baseline.json),
[manifest](evidence/phase7-single-pod/phase7-20261003T090502Z/500-manifest.json),
[JSONL](evidence/phase7-single-pod/phase7-20261003T090502Z/500-diagnostics.jsonl),
[VM 준비 오류·source hash](evidence/phase7-single-pod/phase7-20261003T090502Z/vm-preparation.json).


### 동일 VM 750 VU — 부하·회복 통과

500 VU summary와 회복을 검토한 뒤 동일 계정 pool을750개로 확장하고 토큰을 갱신했다.
측정300초·p95 **29.313ms**·**392.093 req/s**·READY p95 **153.059초**.
429/5xx/transport·관측 실패·OOM/restart0, entered/cleanup_verified **2,510/2,510**.
Hikari pending은 최대4가 관측됐지만 timeout0이며 회복 pending0.
최고 backend CPU0.596core·memory555,249,664bytes, VM 프로세스CPU ratio0.165.
회복 시 앱DB10/관리DB2·Hikari active1/idle7/total8·잔여0·종료후SQL sample으로 회복 통과했다.
SQL과 Hikari 조회 시각이 다르므로 연결 수가 순간 일치한다고 주장하지 않는다.
1,000 VU는750 부하·회복 결과를 검토한 뒤 착수했다.
근거: [summary](evidence/phase7-single-pod/phase7-20261003T090502Z/750-summary.json),
[baseline](evidence/phase7-single-pod/phase7-20261003T090502Z/750-baseline.json),
[manifest](evidence/phase7-single-pod/phase7-20261003T090502Z/750-manifest.json),
[JSONL](evidence/phase7-single-pod/phase7-20261003T090502Z/750-diagnostics.jsonl).


### 동일 VM 1,000 VU — 목표 부하·회복 통과

750 VU 결과와 회복을 검토한 뒤 같은 pool을1,000개로 확장하고 JWT를 갱신했다.
측정 **300초**·p95 **41.479ms**·**515.587 req/s**·READY 관측 p95 **203.838초**.
429/5xx/transport·관측 실패·OOM/restart **모두0**. entered/cleanup_verified **2,755/2,755**.
측정 중 완료 lifecycle1,470건. 종료 시 진행 중 세션도 finally 정리해 잔여0을 확인했다.
회복 시 CPU0.0118core·waiting/active0·Hikari active1/idle7/total8/pending0/timeouts0,
SQL 앱DB8/관리DB2·CPU0.0835·실제 종료후sample으로 **회복 통과**했다.
최고 CPU0.672core·memory555,929,600bytes(약530.2MiB), VM 프로세스CPU ratio0.218.
최고 CPU throttled-period ratio0.8824가 관측됐다. 이는 throttling된 기간 비율이며 CPU시간88.24% 손실이 아니다.
API 지연 기준은 통과했지만750m quota 대비 CPU headroom을 충분하다고 단정하지 않는다.
Lettuce 명령 interval 평균 지연 최고45.118ms도 보존한다. 실제 Redis 서버 단독 실행 지연이나
모든 요청의p95로 해석하지 않으며 해당 값만으로 Redis bottleneck/증설 필요를 판정하지 않는다.

근거: [summary](evidence/phase7-single-pod/phase7-20261003T090502Z/1000-summary.json),
[baseline](evidence/phase7-single-pod/phase7-20261003T090502Z/1000-baseline.json),
[manifest](evidence/phase7-single-pod/phase7-20261003T090502Z/1000-manifest.json),
[JSONL](evidence/phase7-single-pod/phase7-20261003T090502Z/1000-diagnostics.jsonl).

### 최신 판정·정리와 다음 근거

| 기존 VM 단계 | 측정 시간 | API p95 | req/s | 부하/회복 |
| --- | --- | --- | --- | --- |
| 500 VU | 300초 | 36.326ms | 266.877 | 통과/통과 |
| 750 VU | 300초 | 29.313ms | 392.093 | 통과/통과 |
| 1,000 VU | 300초 | 41.479ms | 515.587 | 통과/통과 |

이번 시나리오의 최대 **검증 단계**는1,000 VU다. 1,000 VU 안에서 다운/용량 실패는 관측되지 않았으며
그 이상의 최대 capacity나 다운 임계치는 측정하지 않았다. CPU·메모리·DB/Redis·입장 정책은 그대로다.
예약/좌석변경·SSE·동시 로그인 burst를 포함하지 않은 사전 인증 REST 대기열 결과다.
입장5명/초·동시READY50명 정책 아래 대기가 약204초로 늘어도 API 응답은 빠르게 유지됐다.
1,000 VU를1,000건/초 예매 성공으로 표현하지 않는다. 각 단계1회 측정이며 반복실험 통계는 아니다.
현재 결과만으로1,000 VU를 위해 replica/HPA를 늘릴 필요가 입증되지 않았다.
다음은 실제 목표 시나리오의SSE/로그인/예매 부하와 운영 SLO를 분리해 검증하는 범위다.
다중 Pod가 필요해지면 scheduler leadership·SSE fan-out·전역 login limiter 및2 Pod 안전 gate부터 적용한다.

세션은 exit0으로 종료됐고 임시JWT는 삭제했다. 이번 pool1,000개는7일 보존하며 전체 reset/계정삭제는 하지 않았다.
기존 `ticketing-k6-load`는 다시 **TERMINATED**로 확인했다.
backend UID `c4e85a25-688c-4127-9692-09381b6d965f`·restart0·Ready/health UP·queue0 유지,
Argo 두앱 develop6505959 Synced/Healthy. backend1·HPA없음·이미지/자원 유지다.
근거: [세션/source hash](evidence/phase7-single-pod/phase7-20261003T090502Z/session.json),
[종료 후 환경](evidence/phase7-single-pod/phase7-20261003T090502Z/postload-environment.json),
[VM 중지·JWT 정리](evidence/phase7-single-pod/phase7-20261003T090502Z/vm-cleanup.json).
종료 후 로컬에서 SSH 실패 분류와 원격 source hash gate를 추가했다. 이는 위 부하 결과의 실제 실행
source와 구분하며 새 버전은 로컬/mock 검증만 했다. GitHub CI·commit/push/PR은 미실행이다.

종료 후 읽기전용 collector의`execution_ready=false`와 remaining_gates는 실행 승인을 부여하지 않는
준비 템플릿 필드다. `strict_15_second_cloud_gate_passed=false`는 과거 모든지표15초 계약의 비교값이다.
실제 runner는 빠른 지표15초·SQL 실제sample240초와 종료후SQLsample gate로 판단했고 회복을 통과했다.
현재 비용/실행 승인을 취소하거나 위 부하 결과를 실패로 판정하는 필드로 해석하지 않는다.
최종 로컬/mock 회귀47개·문서 검사 회귀4개 통과. 문서 링크270개 실패0, staged Gitleaks 탐지0(약5.93MB), whitespace 검사 통과. GitGuardian/GitHub CI는 미실행이며 전체 무유출을 보증하지 않는다.


## 승인된1,250→1,500 VU 후속 — 1,250에서 중단, 회복 통과

run 계정 그룹 `phase7-20261003T100725Z`. 사용자 후속 요청으로 최대1,500 VU를 승인했다.
이전1,000 VU 성공/회복 summary를 검토해1,250부터 시작하며 모든 기존 중단/회복 gate를 유지한다.
기존 load VM을 다시 시작하고 새run 계정1,250개를 순차 생성·사전 인증했다. 아래에 실제 중단 결과를 기록한다.
지원단계/명시적 target과 스레드 자원 부족 summary 처리·프로세스FDbudget을 추가했고
로컬/mock 회귀50개가 통과했다. FDsoft1024/hard1048576을 확인했으며
이번 프로세스만 `max(existing_soft,2*VU+64)`로 준비한다. backend·DB/Redis·VM사양은 유지한다.
실제 source hash는 session 장부와 SSH source_verified 이벤트로 추적한다.
원격 source hash/FD 준비가 확인된 뒤 부하를 시작했고 첫 문제에서 중단했다.1,500은 실행하지 않았다.


### 1,250 VU 실제 중단 — 초기 enter timeout

시작UTC **2026-10-03T10:19:45.779Z**(한국19:19:45.779). warm-up 시작 후
**5.874초**에POST enter timeout **5,007.374ms**, **5.876초**에`cleanup_failed` 즉시 중단.
이후 이미 진행 중이던enter timeout **5,004.836ms**가6.341초에 완료됐다.
HTTP status0은 클라이언트가 HTTP 응답을 얻지 못한 표기이며 실제서버status0이 아니다.
enter 응답 유실이면 서버 세션 생성 여부가 불명확해 즉시 멈추는 기존 gate가 작동했다.
60초 오류/p95 window는 완성되지 않았으며1% window 실패라고 표현하지 않는다.

| 항목 | 결과 |
| --- | --- |
| 1,250 VU 단계 | 실패; warm-up 중 중단 |
| 본 측정 | **0초**, p95 null/RPS0(미측정) |
| 짧은 warm-up API p95 | 1,991.244ms; 정상5분 측정 지연으로 사용하지 않음 |
| 429 / 5xx / transport timeout | 0 / 0 / **2** |
| entered / cleanup_verified | **1,258 / 1,260**; 응답 유실2건도 계정별 세션 해소·exit/404 확인 |
| 관측 실패 / OOM / restart | 0 / 0 / 0 |
| 회복 | **통과**, run 잔여0·health/Ready·종료후SQLsample |
| 1,500 VU | **미실행**, 실패 gate에서증량 중단 |

최고 관측CPU **0.679core**(750m quota 약90.6%)·throttled period ratio **0.8846**,
memory **555,913,216bytes**. Hikari active 최고1/pending0/timeouts0.
Lettuce 명령 interval 평균 지연 최고 **51.362ms**, 부하 중 app 관측 호출 **2.9497초**가 기록됐다.
VM 프로세스 평균CPU ratio 최고0.248·메모리52,084,736bytes·포화flag0.
FDsoft1024→2564/hard1048576과 원격5개source hash 일치를 확인했고 EMFILE/EAGAIN은 없었다.
초기 압력 증거지만 snapshot/기간 평균이므로 순간 CPU·pool·발생기 포화를 완전히 배제하지 않는다.
Cloud SQL 실제sample은60초 단위/수집지연이 있어6초 burst와 동시인 DBpeak를 판정할 수 없다.

### 서버·LB 로그와 원인 해석

10:19:30Z 이후 Pod stdout0줄, Pod events0, 같은분Cloud backend log0건이었다.
빈 로그는 서버/의존성 문제가 없었다는 증명이 아니다. 원시 로그/개인IP/UUID/요청 본문은 저장하지 않았다.
첫LB 넓은조회는500개 상한에 걸려 잘림을 표시했다. 해당404 대부분은 정상 정리용snapshot이다.
후속enter 전용25초 구간 조회는 **1,262건**으로 상한2,000보다 작아 잘리지 않았다.
**201 1,260건·200 2건**, 모두`response_sent_by_backend`; LB 로그 최대latency **2.712517초**.
enter 성공1,258+client timeout2+recovery enter2와 로그 개수는 일치하지만
개별 request correlation이 없으므로 timeout2건과 특정LB entry의1:1 연결을 주장하지 않는다.
LB latency는 서버가 요청을 받아 응답을 보낼 때까지 기록한 처리 시간이다.
클라이언트 전체 경과시간과 다른 구간이다. [Google HttpRequest 계약](https://docs.cloud.google.com/logging/docs/reference/v2/rest/v2/LogEntry#HttpRequest).
따라서 backend가5초 이상 처리했다/Pod가 다운됐다/Redis가 단독 원인이라고 확정하지 않는다.
공개Ingress 전후의 연결/전송·발생기 scheduling·backendCPU/Tomcat·Redis 압력은 추가분리할 가설이다.

근거: [summary](evidence/phase7-single-pod/phase7-20261003T100725Z/1250-summary.json),
[전체 JSONL](evidence/phase7-single-pod/phase7-20261003T100725Z/1250-diagnostics.jsonl),
[baseline](evidence/phase7-single-pod/phase7-20261003T100725Z/1250-baseline.json),
[manifest](evidence/phase7-single-pod/phase7-20261003T100725Z/1250-manifest.json),
[실패 분석/한계](evidence/phase7-single-pod/phase7-20261003T100725Z/failure-analysis.json),
[Pod 신호](evidence/phase7-single-pod/phase7-20261003T100725Z/server-signals.json),
[Cloud 로그/잘림](evidence/phase7-single-pod/phase7-20261003T100725Z/cloud-log-signals.json),
[enter LB 신호](evidence/phase7-single-pod/phase7-20261003T100725Z/ingress-enter-signals.json).
summary는최근1,000개 이벤트만 유지해287개가 제외됐지만 **전체JSONL에는 최초timeout·stop까지 모두 보존**했다.
실패 원인 조사에는summary 마지막 이벤트만 읽지 않고 전체JSONL을 반드시 함께 검토한다.

### 정리와 현재 판정

프로세스 exit1·임시JWT 제거·일치하는private temp디렉터리0, 새계정1,250개는7일 보존한다.
기존 load VM **TERMINATED**. backendUID·restart0·Ready/healthUP·queue0와
Argo develop6505959 Synced/Healthy, backend1·자원/이미지/DB/Redis 사양 유지다.
근거: [실행 장부/source](evidence/phase7-single-pod/phase7-20261003T100725Z/session.json),
[발생기 준비](evidence/phase7-single-pod/phase7-20261003T100725Z/extension-preparation.json),
[종료 후 환경](evidence/phase7-single-pod/phase7-20261003T100725Z/postload-environment.json),
[VM/JWT 정리](evidence/phase7-single-pod/phase7-20261003T100725Z/vm-cleanup.json).

마지막 정상단계 **1,000 VU**, 첫실패 **1,250 VU 초기enter**다.
1,250 지속 용량이나 다운 임계치·Pod/Redis 증설 효과는 미검증이며1,500으로증량/자동재시도하지 않았다.
다음 진단은 클라이언트 connect/read 단계와 안전한request correlation·LB/server 시간을
구분해 지연 경로를 좁히는 작업이다. 현재 결과만으로 replica/HPA나Redis를 늘리지 않는다.
실제부하 조건 변경·재실행은 별도 범위이며 다중Pod는 기존분산안전gate 이후다.
로컬/mock 회귀50개 통과. GitHub CI·commit/push/PR은 미실행이다.

후속 완료 검사: 로컬/mock 회귀50개·문서 링크288개 실패0·staged Gitleaks 탐지0(약6.69MB)·whitespace 검사 통과. GitGuardian/GitHub CI는 미실행이며 검사 통과가 전체 비밀정보 무유출을 보증하지 않는다.

## 원인 조사용 관측 준비·5 VU 검증 — 2026-10-03 후속

사용자의 관측 준비·진행 요청에 따라 backend/image/replica를 유지하는 외부 진단을 먼저 적용했다.
[관측 준비 근거](evidence/phase7-single-pod/phase7-20261003T111855Z-diag/tool-readiness.json)를 따른다.
실제 Pod에서 JVM/GC/Lettuce metric은 노출되지만 기존 Managed Prometheus allowlist는 제외하며,
Tomcat thread metric은 없고 JFR reader만 있다(jcmd 없음). OpenTelemetry/JFR recording은 미적용이다.

[5 VU summary](evidence/phase7-single-pod/phase7-20261003T111855Z-diag/probe5/5-summary.json):
측정 300초·API p95 11.855ms·12.05RPS, 5xx/timeout/429=0, enter/삭제 확인 871/871,
최종 잔여 0 및 부하 종료 이후 SQL sample 회복 PASS. 계정 5개는 7일 보존한다.
[LB 요청 대조](evidence/phase7-single-pod/phase7-20261003T111855Z-diag/probe5-ingress-final.json)는
진단 번호 871건 모두 일치했다. 진행 중 조회의 최근 10건 미일치는 종료 후 해소돼 수집 지연이었다.
이로써 진단 query가 실제 LB 로그에 남고 정상 lifecycle·정리가 가능함을 검증했다.

직접 server sample 461개는 collection 평균 0.0482초/최대 0.1516초,
VM process sample 482개는 평균 0.000575초/최대 0.0015초다.
이 수치는 수집 요청 시간이며 계측 CPU 오버헤드의 A/B 검증이나 무영향 증명이 아니다.
서버 metric labels/명령 인자/토큰을 저장하지 않고 숫자 allowlist만 수집했다.
VM host TCP 누적값·main-thread context switch·약 1초 sample의 한계는 runner 계약을 따른다.

같은 환경의 1250 VU 원인 조사 준비를 이어간다. 자동 1500 VU 진행은 하지 않는다.


### 1,250 VU 진단 재시험 — PASS, 과거 timeout 원인 미확정

사용자 승인 범위에서 5 VU 도구 검증 후 1,250 VU만 재시험했다.
[실제 summary](evidence/phase7-single-pod/phase7-20261003T111855Z-diag/diagnostic1250/1250-summary.json),
[전체 진단 JSONL](evidence/phase7-single-pod/phase7-20261003T111855Z-diag/diagnostic1250/1250-diagnostics.jsonl),
[원인 조사 판정](evidence/phase7-single-pod/phase7-20261003T111855Z-diag/reproduction-analysis.json)을 보존한다.

| 항목 | 실제 결과 |
| --- | --- |
| 측정 | 300초, API p95 63.069ms, 637.203RPS |
| warmup | p95 1,050.293ms; 과거 초기 timeout 미재현 |
| READY 관측 p95 | 256.996초; 5명/초 입장 정책 유지, API 지연과 구분 |
| 오류 | 429/5xx/transport timeout/관측 실패/OOM/restart 모두 0 |
| lifecycle | enter 2,988·삭제 확인 2,988·측정 완료 lifecycle 1,465 |
| Pod 자원 | CPU 관측 최대 0.704337core(750m limit의 약94%), throttled period 최대0.823529; 메모리 최대570,773,504 bytes |
| 1초 server 관측 | Hikari pending 최대20, Hikari timeout0, GC pause max0.318초, Lettuce max0.408500초 |
| VM 관측 | 순간 CPU ratio 최대0.616057(2core로 정규화), FD 최대1,063, 대상 SYN_SENT 최대6; host retrans 누적 증가29 |
| 회복 | Ready/health·잔여0·Hikari/CPU/메모리·실제 post-load SQL sample PASS |

[LB 대조](evidence/phase7-single-pod/phase7-20261003T111855Z-diag/1250-ingress-final.json)는
진단 번호 2,988건 전부 일치, 모두201이며 최대 logged latency2.70269초다.
처음1,250개 enter 완료 이벤트의 클라이언트 최대2.711826초, connect 최대0.315613초,
response_headers 최대2.704050초다. 이 집합은 개별 계정 최초 요청의 정확한 집합으로 주장하지 않는다.
이번에는 실패 요청이 없으므로 과거2건과 같은 요청의 지연 구간을 대조한 결과가 아니다.

같은 이미지·Pod UID·750m/768Mi·DB/Redis·입장 정책을 유지했지만 진단 query/로그와 약1초 외부 수집을
추가한 소스 조건이다. 단순 재시험 성공을 과거 원인 해결 또는 로깅의 성능 개선으로 해석하지 않는다.
JFR recording/OpenTelemetry/Tomcat 내부 대기 trace는 미적용이다.
1초 pending 최대20과 기존5초 observer 최대7의 차이는 짧은 burst 관측 필요를 보여주지만 원인 확정은 아니다.
현재 코드의 enter는 DB 공연 조회 후 Redis session 생성이며 JWT filter에도 Redis revoke 조회가 있다.
DB acquire/query·Redis·JVM 실행 구간을 분리할 근거가 필요한 이유다.

[정리](evidence/phase7-single-pod/phase7-20261003T111855Z-diag/cleanup.json): VM TERMINATED 확인,
임시 JWT 제거·세션0·PodReady/restart0·기존 UID 유지. 새 계정5+1,250개는7일 보존하고
Phase7 누적5,310개를 유지한다. 계정 삭제·전체 reset·IaC apply·replica/HPA·새 backend 배포는 하지 않았다.
1,500 VU는 사용자 원인 확정 선행 조건 때문에 실행하지 않았다.
과거 초기 실패는 보존하며 현재 검증 하한은 진단 조건의1,250 VU다. 다운 임계치·과거 root cause·증설 효과는 미확정이다.

후속 로컬 검증: Phase7 회귀60개·문서 검사 회귀4개 PASS, index 상대 링크305개 실패0,
staged Gitleaks 탐지0 및 whitespace PASS. GitGuardian/GitHub CI는 미실행이다.
문서·증거·코드는 이 워크트리에 보관했으며 커밋/push/PR은 하지 않았다.


## 2026-10-04 dev tracing 적용과 첫 5 VU 준비 중단

[PR #91](https://github.com/daven-park/virtual_room_test/pull/91)은 CI/보안 검사 통과 후
`3805a2c4b139fa12dbad11862fe0ee62e7ae7f3c`에 병합됐다. dev backend 한 Pod를 Recreate로
교체해 새 UID `c2aeddd4-0fde-4e4a-8cef-503b1f6db500`, backend/Collector Ready·restart 0,
두 dev Argo 앱 Synced/Healthy를 확인했다. frontend UID와 DB/Redis 사양·입장 정책은 유지했다.
Collector localhost 자체 지표/정제 저장소 관측은 통과했다. probe 전 span counter는 lazy 생성으로 미관측이다.

첫 5 VU 세션은 계정 생성 전 `session_exception/contract_error`로 중단했다.
계정 0개·부하 미실행·JWT 임시 파일 정리·VM 재중지를 확인했다.
읽기 전용 고정 조건 재검사와 signup을 차단한 dry preflight는 통과했다.
**최초 준비 실패의 세부 원인은 UNKNOWN**이다. 기존 로그에 단계/위치가 없어 port-forward 실패 등으로 단정하지 않는다.
이는 과거 1250 VU timeout이나 Pod capacity 실패와 별개다.

[실행·복구 근거](evidence/phase7-single-pod/phase7-20261004T045506Z-trace/recovery-and-scope.json),
[첫 중단 로그](evidence/phase7-single-pod/phase7-20261004T045506Z-trace/5-diagnostics.jsonl),
[rollout 근거](evidence/phase7-single-pod/phase7-20261004T045506Z-trace/rollout-state.json)을 보존한다.
[이슈 #92](https://github.com/daven-park/virtual_room_test/issues/92)로 준비 단계·고정 오류 코드·
검토한 스크립트의 소스 위치를 추가했다. 원시 exception 메시지/명령/응답은 기록하지 않는다.
회귀 테스트 78개 PASS다. 도구 검증은 새 run ID의 5 VU부터 진행하고 실패 시 다시 중단한다.


## 2026-10-04 dev 서버 tracing 5 VU 도구 gate PASS

새 run `phase7-20261004T050007Z-trace-reprobe`은 부하·cleanup·회복과 tracing 검증을 모두 통과했다.
300초 측정 p95 16.54ms, 12.01 RPS, 429/5xx/transport 오류 0이다.
입장 862건 cleanup 확인, 잔여 세션/대기/활성 0, Pod UID 유지·restart/OOM 0,
부하 종료 이후 Cloud SQL 표본과 DB/Redis 회복을 확인했다.
Collector 수신/저장 span 7,501/7,501, 실패/거부/필터 폐기 0, 저장량 1,916 KiB다.
입장 nonce 862/862의 server trace·parent 연결과 HTTP/acquire/SQL/Redis 역할을 확인했다.
JWT 임시 파일 정리·기존 부하 VM 재중지도 완료했다. 계정 5개는 7일 보존 정책을 따른다.

[도구 gate](evidence/phase7-single-pod/phase7-20261004T050007Z-trace-reprobe/trace-gate.json),
[측정·회복](evidence/phase7-single-pod/phase7-20261004T050007Z-trace-reprobe/5-summary.json),
[정제 trace coverage](evidence/phase7-single-pod/phase7-20261004T050007Z-trace-reprobe/all5-trace-coverage.json),
[VM 종료 근거](evidence/phase7-single-pod/phase7-20261004T050007Z-trace-reprobe/5-reprobe-completion.json)를 보존한다.
첫 준비 실패와 과거 1250 VU timeout은 미재현·원인 미확정이다. PASS로 원인 해결을 주장하지 않는다.
이 결과는 관측 도구 gate이며 1000/1250 capacity 판정이 아니다. agent/Collector 오버헤드를 조건에 명시하여
1250 VU 진단 재시험만 다음에 진행한다. 1500 VU와 replica/HPA 증가는 보류한다.


## 2026-10-04 서버 tracing 1250 진단 중단

5 VU 도구 gate 통과 후 동일 Pod/진단 profile의 1250 재시험은 warmup timeout/cleanup gate에서 중단됐다.
300초 측정에는 진입하지 않았으며 원래 부하·회복 FAIL을 보존한다. LB backend 선택 실패,
Tomcat 포화, 입장 atomic-create 500, 관측기 RSS gauge 오판을 구별했다. 관측기/안전한 LB 로그는 수정했고
VM 재중지·JWT 정리 후 별도 읽기 전용 회복 점검을 완료했다.
[사건 수치·요청별 근거·미확정 원인·다음 gate](PHASE7_TROUBLESHOOTING.md)를 따른다.
입장 500의 #96 원인 조사와 관측 보완 전 추가 부하/1500/replica/HPA 증가는 하지 않는다.


## 2026-10-07 새 request profile 적용·idle 준비

사용자 #101 병합 후 develop `d358a2e`의 실제 image/request ON·Pod JAR/agent SHA·단일 replica와
두 Argo 앱 Synced/Healthy를 확인했다. DB/Redis/Collector·freshness·clock 읽기 관측과 기존 VM의
최신 runner bootstrap SHA 준비를 통과했다. 첫 idle 조건 과잉과 임시 worker 검사 오탐도 최초
판정과 재확인을 따로 보존했다. [근거·다음 범위](PHASE7_REQUEST_DEV_ROLLOUT.md#2026-10-07-실제-dev-적용과-idle-준비-완료)를 따른다.
이번 계정 생성·부하는 0이며 새 profile의 실제 요청 coverage/종료 후 회복은 아직 미검증이다.
과거 capacity 결과·실패 원인을 소급 변경하지 않는다.


## 2026-10-07 새 request profile VM 5 VU 도구 gate PASS

run `phase7-20261007T131746Z-request-probe-5vu`, develop `d358a2e`·backend1·동일 UID·새 profile 조건에서
300초 측정 p95 25.91ms·11.90 RPS·429/5xx/통신오류0을 확인했다. 입장848·삭제확인848,
측정 종료 전 lifecycle 완료844와 측정 구간716을 구분한다. server event/trace848/848,
모든 요청의 HTTP/acquire/SQL/Redis·parent 연결과 Collector7218/7218을 확인했다.
부하 종료 이후 SQL sample로 회복 PASS, 잔여session/waiting/active0·restart/OOM0이다.
JWT 임시파일/소유 port-forward·VM worker 정리 완료, 계정5개는7일 보존·VM은 사용자 RUNNING 유지다.
[전체 근거·한계·다음 계획](PHASE7_REQUEST_DEV_ROLLOUT.md#2026-10-07-새-request-profile-vm-5-vu-도구-gate-pass)을 따른다.
기존 timeout/500 원인과 확장 효과는 미확정이며 후속 고부하/확장을 실행하지 않았다.

## 2026-10-08 새 request profile 1250 VU 진단 중단

사용자 수락 후 기존 VM·backend1·develop `d358a2e`의 새 profile에서 진단을 실행했다.
첫 enter의 JWT revocation Redis timeout→503으로 워밍업에서 중단했으며 본 측정은 미진입이다.
최초 stop의 `cleanup_failed`는 enter 응답의 불확실성을 뜻하며 첫 exit 실패로 오해하지 않는다.
서버 입장503은 JWT Redis timeout과 controller Redis timeout으로 구분했고 event/trace/LB를
같은 nonce로 연결했다. 이전 LB 선택 실패·atomic-create500은 이번에 재현되지 않았다.
exclusive한 Redis/JVM/네트워크 원인과 과거 #96 원인은 남아 있다.

세션1,250개 삭제확인·JWT/worker/forward 정리는 완료됐지만 Collector 저장량·관측 gate 때문에
원래 recoveryFAIL을 보존한다. 별도 종료 후 service health는 정상, frozen 메모리 회복 criterion은
초과FAIL이다. [수치·조건·전체 근거·다음 구현 후보](PHASE7_REQUEST_DEV_ROLLOUT.md#2026-10-08-새-request-profile-1250-vu-진단-중단)를 따른다.
초기 동시 진입 결과이며 안정된 지속 capacity나 물리적 Pod다운으로 표현하지 않는다.
사용자VM RUNNING·계정7일 보존이며 추가 고부하/배포/확장은 미실행이다.

## 2026-10-15 C4 numeric profile 관측 gate — idle PASS / VM5VU FAIL

[실제 실행·원래 중단·Cloud Logging 사후 회수·정리 근거](evidence/phase7-single-pod/phase7-20261015T012230Z-numeric-c4/README.md)를 보존한다.
같은 backend1에서 idle을 통과하고 VM5VU를 한 번 실행했다. request snapshot 노출 범위 단절로
BEGIN/END10건이 누락돼128.135초에 관측 중단했다. 전체300초 측정은 완료하지 않았다.
사후10건의201/서버 로그·trace를 회수했지만 원래 부하·회복 FAIL은 유지한다.
296enter/296정리·pending/uncertain0, 종료 후 서비스 정상/worker0를 별도로 확인했다.
이 결과는 기존 profile1000VU PASS를 삭제하지 않으며 새 numeric profile의 capacity·down 임계치·
Pod 증설 필요를 확정하지 않는다. 다음은 [#110 수집 보완](PHASE7_REQUEST_EVENT_STREAM_PLAN.md)이며 재부하/증량은 미실행이다.

## 2026-10-15 C4R1 — request 수집 개선 확인 / JFR 저장량 gate 중단

[고정 조건·idle/VM5VU·안전한 원인/정리·회복 근거](evidence/phase7-single-pod/phase7-20261015T044738Z-request-c4r1/README.md)를 따른다.
idle121.9초PASS 뒤 VM5VU는 측정213.875/300초에서 끝났다. 부분11.7966req/s·API p95 33.0946ms, HTTP3,180건 중429/5xx/전송 오류0이었다.
입장639건의 BEGIN/END639/639·trace5,522span coverage를 확인했다. 직접 중단 원인은 JFR 물리 repository16,799,855bytes가16MiB를 초과한 numeric producer 실패다.
원래 부하/회복/최종evidence FAIL과 종료 후 같은Pod·healthUP/API200·queue0·worker0를 구분한다. 최대capacity 수치로 사용하지 않는다.
[#112 보완 제안](PHASE7_JFR_REPOSITORY_REMEDIATION_PLAN.md)과 #108 보존 gate 전 새 부하·확장은 보류한다.
