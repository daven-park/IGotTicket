# Phase 7 — 문제로 설명하는 단일 Pod 용량과 확장

## 2026-10-25 — numeric 준비 판정의 진단 누락

[full5 중단/정리·보존 근거](evidence/phase7-single-pod/full5-numeric-stop-20261025/README.md)에서 Pod/JFR 한도 초과와 구분되는 관측 준비 실패를 확인했다. 당시 계산 upper/왕복시간/세부 조건이 없어 단독 원인은 UNKNOWN이다. 실패 숫자와 고정 조건 로깅을 보완하고 기존 기준을 유지한다. 종료 후 서비스 정상·trace 독립 보존은 원래 run/회복 FAIL과 별도로 기록한다.


2026-10-24 guard client 접속 결함은 [새 immutable 이미지의 실제 UID/fresh 재검증·복구](evidence/phase7-single-pod/guard-live-recheck-20261024/README.md)로 보완을 확인했다. 원래1250 VU 장애와 별개다. 후속 배포 준비에서 찾은 CI/receipt TTL 결합은 [#121](https://github.com/daven-park/virtual_room_test/issues/121)의 별도 구현 대상으로 기록한다.

## 2026-10-20 — CI Docker static IP/subnet 계약 차이와 복구

[PR #119 실행 근거](evidence/phase7-single-pod/guard-native-pr-119/README.md)에서 새 출력 진단으로 Docker run exit125를 확인하고, 고정 분류/Engine/network metadata를 더해 CI28.0.4의 명시 subnet 없는 static IP 거부를 직접 확인했다. VM29.8.2 통과만으로 CI 환경을 동일시하지 않고 두 실패와 원래 미확정 범위를 보존했다.
Docker allocator가 선택한 범위를 소유한 빈 internal bridge network의 --subnet으로 명시하고 같은 범위/주소·소유/격리와 정리를 검증했다. VM 전체 회귀와 CI28.0.4 native TLS/smoke·게시 OFF 경로를 통과했다. #118/#120을 PR 종료 범위로 연결하고 실제 GKE 검증이 남은 #116/#108은 Open을 유지한다. 실제 게시/Argo·부하·용량 성공을 주장하지 않는다.


## 2026-10-20 — native CI 진단 보강·VM 시작 실패 검증

[#118 VM 검증 근거](evidence/phase7-single-pod/guard-native-diagnostics-20261020/README.md)에 기존 source의 CI 실패 미재현, 출력/단계/부분 case 진단 보강과 최초 실패들을 기록했다. timeout의 종료 코드 부재와 첫 command 이전 client state 부재가 새 진단을 다시 실패시키는 경계를 발견해 수정했다. 단위 성공만으로 놓친 시작 경계를 실제 격리 주입으로 검증하고 기존 검사·실패 판정을 유지했다.
최종 정상/음성 검증과 전체 회귀·소스 고정/정리를 통과했지만 원래 CI 원인은 UNKNOWN이다. 다음은 구현 PR·게시 OFF CI에서 새 근거를 회수하는 것이며 실제 게시/GKE·부하로 넘어간 결과가 아니다.

## 2026-10-19 — guard native 게시 OFF CI 출력 gate 실패

[Draft PR #117/실행 근거](evidence/phase7-single-pod/guard-client-pr-117/README.md)에서 필수 CI7개는 PASS였지만 수동 build의 native_client는 `guard_image_native_output`으로 FAIL했다. source13개/runtime9개는 VM과 같고 native case 결과/기존 smoke7개는 CI에서 미기록/미실행이다.
기존 검사가 stderr·stdout 크기·canary를 같은 코드로 합쳐 구체 조건과 원인은 UNKNOWN이다. [#118](https://github.com/daven-park/virtual_room_test/issues/118)의 후속은 판정 완화 없이 안전한 분기/byte count/returncode·부분 case 진단을 추가하고 기존 VM에서 재현/회귀·새 proof를 검증하는 것이다. auth/SDK/publish는 skipped, 실패 image/network/context 정리 PASS를 확인했으며 무변경 재시도/실제 GKE·부하는 중단했다. 원래 #116 실제 UID FAIL과 capacity UNKNOWN을 보존한다.

목표는 1,000 VU를 감당하는 구조를 만들고, 필요한 기술을 실제 문제와 비교 근거로 설명하는 것이다.
시나리오·자원·수집 경로가 다른 결과를 섞거나 장애를 만들어 기술 선택을 정당화하지 않는다.
실행 수치는 [실행 기록](PHASE7_SINGLE_POD_CAPACITY_RESULTS.md), 순서·중단·확장 gate는
[Phase 7](PHASE7_SINGLE_POD_CAPACITY.md), 증거 수집은 [진단 계약](../scripts/load/PHASE7_RUNNER.md)을 따른다.

## 사례 작성 기준

각 문제는 아래 순서로 누적한다. 실패한 시도도 보존하며 검증 전에는 Open으로 남긴다.

1. 문제·사용자 영향·재현 조건: run ID·revision/source hash·환경·시나리오·VU·시간·직전 정상 단계.
2. 관측 사실: 안전한 로그 코드·타임라인·지표·실패한 gate와 실제값/기준값을 연결한다.
3. 원인: 확인된 원인과 가설·반증·증거 부족을 구분한다. 빈 로그를 추측으로 채우지 않는다.
4. 대안과 선택 이유: 기술/설정이 해결하는 문제, 적용 비용·복잡도·부작용, 보류한 대안을 설명한다.
5. 변경: 실제 코드/설정·source hash/commit/PR·고정 조건 중 달라진 항목.
6. 검증: mock/회귀와 실제 동일 조건 재검증을 구분하고 전후 결과·정리·회복을 연결한다.
7. 결론·남은 한계·다음 단계: 아직 증명하지 못한 처리량과 확장 효과를 명시한다.

## P7-01 — cAdvisor 캐시 때문에 빠른 관측 gate 실패

상태: 수집 경로 수정 후 5 VU 실제 지속 부하·회복 통과. 과거 정확한 exception 원문은 미보관.

문제: 5 VU 준비 구간에서 `observation_failed`로 중단했지만 API 오류·OOM·재시작은 없었다.
cAdvisor sample 시각이 반복되고 다음 sample까지 약17.66초가 걸려 빠른 지표15초 조건과 충돌했다.

선택: 신선도 기준을 느슨하게 만드는 대신 Pod cgroup CPU/stat·memory를 read-only로 직접 읽었다.
Cloud SQL은 수집 주기가 달라 실제 sample 시각을 따로 보존한다. 수집 시각을 현재로 덮어쓰지 않는다.
대안인 관측 실패 무시는 성능 실험의 신뢰성을 잃으므로 채택하지 않았다.

검증: 수정 후 5 VU 5분 측정 p95 31.90ms·11.58 RPS·오류0·잔여0·회복 통과.
개선은 Pod capacity가 아니라 측정 도구의 타당성이다.
근거: [초기 실패와 수정](PHASE7_SINGLE_POD_CAPACITY_RESULTS.md).

## P7-02 — 500 VU에서 Pod 조회 실패와 transport 오류

상태: Open. 원본 stderr/errno가 없어 최초 실행의 정확한 연결/API 원인은 미확정.

재현 조건: 단일 backend 제한750m/768Mi, queue 동시50·초당5, Mac → dev public ingress,
사전 인증 REST enter/snapshot/exit 반복. 정상300 VU 이후500 VU를 실행했다.
약 76초에 `observer_pod_command_failed`로 중단했고 transport 오류19건이 발생했다.
HTTP5xx/429는0,831 entered 세션 모두 정리, Pod UID 유지·Ready·restart/OOM0.
완전한5분 측정이 아니므로 약54.65ms p95를500 VU 정상 용량으로 주장하지 않는다.

가설: 관측 API/네트워크 또는 생성기 경로 문제, 혹은 제한CPU의 포화.
CPU 표본 최고0.811코어·throttled period 비율55.6%는 병목 후보이나,
직전 요청p95가약55ms이고 관측 명령 자체가 실패했으므로 Pod 한계로 확정할 수 없다.
생성기 평균CPU만으로 socket/연결 문제가 없었다고 단정하지 않는다.

선택: replica를 즉시 늘리는 대신 구조화된 즉시flush JSONL 진단을 추가하고 같은500 VU를 재검증한다.
HTTP errno·명령 returncode·stderr 고정indicator·직전window/관측을 기록한다.
원문을 무조건 저장하는 대안은 JWT/접속정보 노출 위험 때문에 채택하지 않았다.
기존 단계별 오류·지연·회복 기준은 유지한다.

진단 재검증 `phase7-20261003T081752Z`: 약 81초에 `fast_metric_stale`로 중단했다.
transport 오류47건은 모두5초 timeout(약5000.7–5064.9ms)이었고 snapshot44·enter3이었다.
오류가 발생한 상대시각66.262–86.415초와 stop 이벤트를 JSONL로 보존했다.
5xx/429·OOM·재시작0,884 entered 모두 정리. 관측된 준비/측정은 약86초, 측정만약26.46초였다.
서버 Cloud Logging·Pod stdout의08:22:30–08:23:50 UTC 조회는0건이라 서버 측 원인 증명에 사용할 로그가 없다.
"로그0건"을 서버에 문제가 없었다는 증거로 해석하지 않는다.
실패 sample 자체의 경로별 시간은 이 버전에 없어 지연 원인은 여전히 Open이다.
후속은 component별 elapsed와 실패 sample age를 보존하는 추가 계측 검증이다.
근거: [진단 JSONL](evidence/phase7-single-pod/phase7-20261003T081752Z/500-diagnostics.jsonl),
[summary](evidence/phase7-single-pod/phase7-20261003T081752Z/500-summary.json).
근거: [최초500 VU summary](evidence/phase7-single-pod/phase7-20261003T072847Z/500-summary.json).

### P7-02 추가 결과와 다음 비교 실험

pool-aware-v2 실행 직전 window p9555.79ms·오류율0, 마지막CPU0.349코어·throttled ratio0.08이었다.
관측실패 이후완료된 HTTP5초 timeout15건(약5001.3–5030.4ms, 상대96.888–100.885초)도 기록했다.
measurement는40.93초뿐이라 전체p9561.21ms·231.46 RPS를500 VU 정상capacity로 쓰지 않는다.
enter 응답953개·cleanup verified954개(불확실enter의 회복정리 포함), 최종잔여0이다.
이전JSONL의404는정리확인용 예상상태였으며 실패카운트로 해석하지 않는다. 후속로그는`http_expected`로 분리한다.

부하중MacTCP5초snapshot에서 dev ingress SYN_SENT최대15·TIME_WAIT최대631을 관측했다.
이는연결설정 대기 단서이나 Mac/router/GCP 중 어느구간인지 증명하지 않는다.
관측sample상16,384 ephemeral 포트범위에 근접하지 않아 로컬포트고갈 증거는없다. NAT 한계/패킷손실은 미확정이다.
부하종료후0 VU읽기전용20회씩 점검에서 PodAPI/cgroup/publichealth 전부성공,
최대 0.233/0.3668/0.0391초였다. 부하중4/10초 관측명령실패와 다르지만 API/server포화와
발생기/접속경로 영향을 확정하려면 부하경로 한가지만 바꾼 비교가 필요하다.

근거: [수정후summary](evidence/phase7-single-pod/phase7-20261003T083032Z/500-summary.json),
[JSONL](evidence/phase7-single-pod/phase7-20261003T083032Z/500-diagnostics.jsonl),
[MacTCP상태](evidence/phase7-single-pod/phase7-20261003T083032Z/generator-network.jsonl),
[0 VU경로probe](evidence/phase7-single-pod/phase7-20261003T083032Z/postload-path-probes.jsonl),
[timeout분류제어probe](evidence/phase7-single-pod/phase7-20261003T083032Z/timeout-classifier-probe.json),
[Hikari설정근거](evidence/phase7-single-pod/phase7-20261003T081752Z/hikari-runtime-facts.json).

다음제안은기존중지VM`ticketing-k6-load`(e2-standard-2/서울zone)을 부하발생기로만 재사용하는500 VU 비교다.
같은 backend 1 Pod·이미지·resource·DB/Redis·admission·5분 측정은유지한다. 기존 VM의VPC는
`ticketing-vm-baseline-vpc`여서GKEdev전용VPC와 같은망이라고 주장하지 않는다. 공개ingress조건을 유지해
Mac접속경로영향을 먼저분리한다. VMstartup script가없음을 확인했고 이후 사용자 승인으로 VM을 시작했다.
생성기이동에대한사용자범위확인후 원격실행조건/권한과관측연결을 검증하고 실행한다.
500정상/회복 →750 →1000순서이며관측gate를우회하거나backendPod를먼저늘리지 않는다.

## P7-03 — 총 DB 연결 수만으로 회복을 판단하는 한계

상태: recovery 오탐 원인 확인·pool-aware-v2 실제 회복 통과. 관측 경로 문제는 Open이며 연결 누수는 입증되지 않았다.

문제: 최초500 VU 종료 후 health/Ready·queue 잔여0·Hikari pending/timeouts0인데
Cloud SQL 총 연결12 > baseline9+2=11 때문에300초 회복 gate가 실패했다.
더 늦은 표본에서 총연결10(ticketing8·cloudsqladmin2), Hikari active1·idle6·pending0을 확인했다.

원인 범위: 총연결은 관리DB와 유휴pool까지 포함한다. "연결이 남음"과 "요청이 연결을 기다림"은 다르다.
Hikari max10/minidle5 설정에서 정상 유휴 연결을 즉시 baseline으로 되돌리는 것이
연결 풀의 동작과 맞는지 확인해야 한다. 그렇다고 원래 실패를 소급해서 통과 처리하지 않는다.

선택: 기존 recovery 기준을 유지한 조사 실행에서 DB별 연결과 Hikari active/idle/total/max/min을
함께 수집한다. DB 전체 reset·pool 설정 변경으로 지표를 낮추지 않는다.
DB 분리는 신규Cloud SQL 생성이 아니라 기존 인스턴스의 metric label을 분리하는 것이다.
근거: [종료 후 DB별 연결](evidence/phase7-single-pod/phase7-20261003T072847Z/post-500-connections.json).

### P7-03 조사·수정 근거

계측 재검증 종료 sample에서 SQL total12 = ticketing10 + cloudsqladmin2,
Hikari active1 + idle9 = total10, pending/timeouts0·health/Ready·잔여0을 확인했다.
기존 baseline8+2=10 조건 하나가 실패했다. 배포 jar의HikariCP 버전7.0.2와 idle timeout 환경 override 없음을 확인했다.
[HikariCP 7.0.2 소스](https://raw.githubusercontent.com/brettwooldridge/HikariCP/HikariCP-7.0.2/src/main/java/com/zaxxer/hikari/HikariConfig.java)는
기본idleTimeout10분이며 [공식 설정](https://github.com/brettwooldridge/HikariCP#frequently-used)은
minimumIdle 아래로 유휴 연결을 줄이지 않는다. 따라서 정상 유휴pool을5분 내 초기 연결수로
되돌리라는 기존조건은 오류 원인/포화를 측정하지 못하는 오탐 기준이었다.

선택: pool 설정·DB tier를 바꾸지 않고 후속판정만`pool-aware-v2`로 버전관리한다.
앱DB 연결은 frozen Hikari max + baseline에서 관측된 비pool 앱연결 한도,
Hikari total/idle은 frozen max 이하, 관리DB는 별도 baseline+2로 확인한다.
기존 active/pending/timeout·CPU/메모리·Ready/health·잔여0·종료후SQL sample·신선도 gate는 유지한다.
전체SQL 연결값도 계속 보관한다. 유휴 연결을 허용하되 앱/관리 연결 이상증가를 숨기지 않는다.
과거 실패를 이 기준으로 재판정하지 않으며 조건 변경 전후의 회복값을 같은 기준인 것처럼 비교하지 않는다.

로컬/mock 회귀 41개 통과 후 새 run`phase7-20261003T083032Z`를500 VU로 실행했다.
약 95.812초에 cgroup exec 명령 종료1·4.0662초로 중단했고 회복 중 Pod GET 명령도 종료1·10.0675초로 실패했다.
각각 실제 request-timeout4초/10초 부근이라 관측API deadline/연결 문제와 부합하지만 당시stderr indicator가
미일치였으므로 원문을 특정했다고 주장하지 않는다. 이후Client.Timeout/EOF/exec streaming 고정패턴을 보완했다.
1ms로 의도적으로 제한한 읽기 전용CLI 제어probe에서는 종료1·timeout indicator를 확인했으나,
이 제어probe를 실험 당시 원문이나capacity 실패 증거로 대체하지 않는다.

이 실행은 5분 측정을 완료하지 못해 stage fail이다. 그러나 최종관측에서 SQL12=app10+관리2,
Hikari active1/idle9/total10/pending0/timeouts0·Ready/health·잔여0과 종료후SQLsample을 확인해
pool-aware-v2 회복은 통과했다. 회복 오탐 수정의 실제검증이며500 VU 용량 통과가 아니다.


## 1,000 VU와 다중 Pod 기술 선택의 증거 순서

1. 관측/생성기 문제를 확인하고 동일조건500 →750 →1,000 VU를 단계별 부하·회복 검증한다.
2. 단일 Pod가 기준을 못 맞추면 최초 실패·마지막 정상과CPU/메모리/DB/Redis 병목 증거를 남긴다.
   관측 문제나DB/Redis 병목은 backend Pod 증가만으로 해결된다고 가정하지 않는다.
3. backend 확장이 필요하면 scheduler leadership·SSE fan-out·전역 login limiter를 구현/검증한다.
   중복 admission·Pod간 이벤트 누락·제한 우회를 막는 문제가 각 분산 기술의 선택 근거다.
4. 문서의2 Pod 기능/장애 gate 이후 동일시나리오로 비교해 실제 처리량·지연·회복 개선을 확인한다.
5. 그 다음 HPA/노드 확장 비교를 진행한다. 수동2 Pod 효과와 자동확장의 반응 시간은 별도 결과다.

현재 replica/HPA·DB tier·Pod resource·이미지·admission 정책은 바꾸지 않았다.


## VM 비교 이전 조사 검증 범위

runner·환경·관측·진단·세션 로컬/mock 회귀 43개, 문서 검사 회귀 4개 통과.
index 문서 상대 링크 252개 실패0·Gitleaks staged 탐지0·whitespace 검사 통과.
GitHub CI·push·PR은 미실행이며 이는 비밀정보 무유출 인증이 아니다.


## P7-04 — 기존 VM의 GKE 관측 권한 부족과 발생기 분리 비교

준비 문제: IAP SSH·Python은 사용 가능했지만 VM의 기존 서비스 계정으로 GKE credentials 조회는
403 `insufficient_authentication_scopes`로 실패했다. 원시 오류·OAuth 토큰은 저장하지 않았다.
VM 권한/scope를 늘리거나 로컬 credentials를 복사하는 대안은 선택하지 않았다.
VM에서 부하 lifecycle·finally cleanup을 실행하고 Mac에서 기존 읽기 관측을 유지하는 SSH bridge를 구현했다.
JWT는 SSH stdin/메모리로만 전달하며 VM 파일·argv·env에 기록하지 않는다.
실제 프로세스 mock·회귀45개 통과 후 동일500 VU·300초 측정을 완료했다.
p95 36.326ms·266.877 req/s, HTTP 오류/관측실패/OOM/restart0, 모든 세션 정리와 회복 통과.
과거 Mac500 VU는 전체 측정을 완료하지 못했으므로 두 실행의 평균 RPS를 동등 성능비로 제시하지 않는다.
VM 위치와 로컬 부하/관측 분리는 문제가 재현되지 않게 했지만 Mac 네트워크의 어느 hop이
원인인지까지 확정하지 못했다. Pod 증가 없이500 VU를 통과한 것은 기존 관측 실패를
backend capacity 한계로 분류할 수 없다는 실제 반증이다.
세부 지표·고정 조건·오류 근거는 [VM 비교 결과](PHASE7_SINGLE_POD_CAPACITY_RESULTS.md)를 따른다.
750·1,000 VU도 각각300초 부하/회복을 통과했고 실험 후 VM은 TERMINATED로 확인했다.
1,000 VU p95 41.479ms·515.587 req/s·오류0·세션2,755건 정리 완료다.
따라서 이번 REST 대기열 목표를 위해 Pod 증가가 필요하다는 근거는 없다.
CPU throttled period 비율 최고0.8824와 CPU0.672core를 기록했으며 더 큰 부하의 여유/다운 임계치는 미측정이다.
SSE/로그인 burst/예매 처리량과 다중 Pod 안전성은 별도 검증 대상이다.
종료 후 SSH 실패의 returncode·고정 stderr 분류와 프로토콜 오류를 안전하게 기록하도록 보완했다.
원격 source hash 일치를 JWT 전달 전에 검증해 오래된 VM 실행기를 재사용하는 실수도 차단한다.
위 부하 실행에는 수동 source hash 확인 버전을 사용했고 후속 보완은 로컬/mock 검증만 했다.


## P7-05 — 1,250 VU 초기 enter에서 클라이언트 5초 timeout

상태: 첫 실패에서 중단·회복·VM 중지 완료. 지연의 정확한 구간과 Pod·Redis 증설 효과는 Open이다.

문제: 정상 1,000 VU 다음에 같은 Pod·750m/768Mi·입장 5명/초로 1,250 VU를 시작했다.
약 5.876초에 `cleanup_failed` gate로 멈췄다. enter 응답이 유실되면 서버의 세션 생성 여부가
불명확하므로, 오류율 1%/60초 window를 기다리지 않고 즉시 중단하는 기존 동작이다.
확인된 오류는 POST enter 클라이언트 timeout 2건(5,007.374/5,004.836ms)이다. HTTP 5xx/429는 0건이다.
Pod Ready/UID 유지·restart/OOM 0·관측 실패 0이며, 본 측정은 0초라 1,250 VU 지속 capacity는 미측정이다.

원인 후보: 관측 최고 CPU 0.679core·throttled period 비율 0.8846, Redis 명령 interval 평균
최고 51.362ms·app 관측 2.9497초가 초기 압력을 보여준다. 이것만으로 CPU/Redis 원인을 확정할 수 없다.
발생기 soft FD 1,024는 프로세스에서 2,564로 준비했고 hard 한도와 VM 사양은 유지했다.
EMFILE/EAGAIN이나 포화 flag는 없었다. 그러나 CPU 생존기간 평균과 5초 snapshot으로
순간 발생기·네트워크 포화를 완전히 배제할 수 없다. SQL sample도 6초 burst와 동시가 아니다.
Pod stdout·이벤트·Cloud backend 오류 로그가 없어 내부 처리 경로의 상세 근거는 부족하다.

추가 반증: LB enter 전용 로그 1,262건 모두 200/201·`response_sent_by_backend`이며,
최대 latency는 2.712517초다. 클라이언트 5초 timeout과 로그 시간 구간이 다르고
개별 요청을 연결할 correlation이 없어 backend가 5초 이상 처리하다 실패했다고 확정할 수 없다.
다음 진단에 connect/read 단계와 비밀값 없는 요청 correlation, LB/app/Redis 처리시간 분리가
필요한 이유가 이 관측 차이다. 원인 확인 전에 연결 재사용·램프업·Pod/Redis 증설을 동시에
바꿔서 개선 효과를 주장하지 않는다.

검증·정리: 불확실한 2개 세션도 idempotent enter로 해소해 삭제 확인 1,260건·잔여 0·
종료 후 SQL sample 회복을 통과했다. 임시 JWT 삭제·새 계정 1,250개 7일 보존·VM TERMINATED를 확인했다.
1,500 VU는 선행 실패로 실행하지 않았다. source hash·FD 전후·전체 JSONL·summary와 LB/Pod 근거는
[실행 결과](PHASE7_SINGLE_POD_CAPACITY_RESULTS.md#1250-vu-실제-중단--초기-enter-timeout)를 따른다.

summary의 최근 1,000개 버퍼에서 최초 이벤트 287개가 제외됐지만 전체 JSONL은 보존했다.
최초 오류와 중단 맥락은 반드시 전체 JSONL로 조사하며 원시 stderr·헤더·JWT를 추가하지 않는다.
마지막 정상 1,000 VU·첫 실패 1,250 VU 초기 burst라는 결론을 단일 Pod 다운·지속 최대 용량과 구분한다.


## P7-05 후속 — 원인 확정을 위한 관측 준비

사용자는 원인 확정 전 증량을 금지하고, 다음 부하 전에 구체 원인을 구분하는 도구 준비를 요청했다.
과거 1250 VU의 정확한 지연 위치는 아직 미확정이다. 기존 기록으로 없는 연결/응답 구간을 복원하지 않는다.
진단 재시험 준비 중 기존 VM을 시작했으나 관측 도구 준비 요청에 따라 부하는 실행하지 않고 다시 중지한다.
신규 계정 생성·Pod 변경·1500 VU 실행은 하지 않았다.

| 우선순위 | 도구·준비 | 확인하려는 원인 | 적용 상태 |
| --- | --- | --- | --- |
| 1 | 발생기 요청 구간 타이밍 + Cloud Logging LB 요청 대조 | 연결 실패인지, 응답 헤더/본문 대기인지 | 로컬 구현·검증, 클라우드 재시험 미실행 |
| 1 | 기존 Managed Prometheus + Cloud Monitoring | CPU quota/throttling, JVM GC, Tomcat threads, Hikari 대기, Redis 오류·지연 | 기존 수집 재사용; JVM/Tomcat 항목·histogram·초기 burst 해상도 보완 필요 |
| 2 | OpenTelemetry Java agent → Collector → Cloud Trace | HTTP 요청 내부의 Redis/Lettuce·JDBC 호출 지연 | 제안, 미설치·미배포; 라이브러리 버전·속성 제거·sampling 확인 필요 |
| 2 | JFR + JDK Mission Control, 필요 시 jcmd thread dump | CPU hotspot, GC pause, lock/thread blocking | 제안; 실제 이미지 도구·attach 권한·기록 부하 확인 필요 |
| 2 | Redis INFO/commandstats + SLOWLOG/LATENCY | Redis 서버 실행 지연과 클라이언트 대기를 구분 | 지원 명령·Memorystore 설정 확인 후 안전 allowlist 수집; 원시 명령 인자 저장 금지 |
| 2 | VM pidstat/vmstat/ss, 필요 시 TCP 재전송 카운터 | 순간 CPU·thread/FD·socket·네트워크 병목 | 제안; 현재 lifetime CPU 평균을 보완해야 함 |
| 3 | k6 동일 lifecycle 비교 | Python 발생기 구현 영향 | 별도 조건 비교; 기존 burst script 재사용 금지, 동일 결과로 합치지 않음 |

현재 발생기에 connect(DNS/TCP, HTTPS이면 TLS 포함), send, response_headers, response_body 구간의
수치 타이밍과 실패 당시 phase를 추가했다. send는 여러 호출 중 마지막 호출의 시간이며 전체 송신 합계가 아니다.
HTTP timeout은 기존 소켓 timeout 의미를 유지하며 전체 요청의 엄격한 5초 deadline으로 바꾸지 않았다.
enter URL에 `phase7Request` 임의 진단 번호를 붙여 LB 로그와 대조할 준비를 했다.
이 번호는 사용자·JWT·queue session ID와 무관하고 metric label로 사용하지 않는다.
성공 enter도 안전한 `http_trace` 이벤트를 남긴다. 로그 저장량/관측 오버헤드를 변경 조건으로 기록한다.
쿼리 번호의 실제 LB 로깅·backend 무영향은 예비 검사에서 확인하기 전 검증 완료로 표현하지 않는다.

재시험 전 gate: 5 VU에서 요청 대조·trace 전달·안전 로그·계측 오버헤드·자동 증거 수집·회복을 검증한다.
실패가 수초 burst에서 발생했으므로 30초 scrape/관리형 지연 metric만으로 원인을 확정하지 않는다.
원인 후보에 맞는 짧은 구간 관측과 profiler/trace를 준비하고, 기록 시작을 부하 시작 전에 완료한다.
에러 발생 후 수동으로 도구를 켜는 방식에 의존하지 않는다. 실패 요청이 sampling에서 누락될 수 있으므로
sampling 정책과 Collector 손실도 확인한다. JWT/header/body, SQL 인자, Redis key/명령 인자는 수집·보관하지 않는다.
JFR/원시 trace/packet 자료도 repo 밖 제한 권한에서 검토하고 Git에는 허용한 요약만 남긴다.

원인 확정 기준은 실패 요청의 동일 진단 번호·시각에서 지연 구간과 해당 자원/호출의 증거가 일치하고,
다른 후보를 구분한 뒤 한 변수 변경으로 재현/해소를 비교하는 것이다. 단순 CPU 상승·빈 로그·재시험 성공만으로
원인을 확정하지 않는다. 원인 확정 또는 증거 부족 판정을 먼저 기록하고 이후 단계 진입 여부를 결정한다.

공식 근거: [GKE metric 수집](https://docs.cloud.google.com/kubernetes-engine/docs/how-to/configure-metrics),
[OpenTelemetry Java 지원 목록](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/docs/supported-libraries.md),
[Redis SLOWLOG](https://redis.io/docs/latest/commands/slowlog/),
[Redis latency monitor](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency-monitor/),
[k6 구간 타이밍](https://grafana.com/docs/k6/latest/using-k6/metrics/reference/).

### 실제 관측 준비 확인

후속 진행에서 같은 Pod의 JVM/GC/Lettuce 노출과 Managed Prometheus 제외 조건을 실제 확인했다.
외부 직접 sampler + Linux /proc sampler + 임의 요청 번호 LB 대조를 구현했다.
[5 VU 검증 결과](PHASE7_SINGLE_POD_CAPACITY_RESULTS.md#원인-조사용-관측-준비5-vu-검증--2026-10-03-후속)는
부하·회복 PASS, 871개 요청 LB 대조 PASS다. 1250 VU 원인 조사 전 도구 경로 검증 근거다.
현재 server JVM thread/GC/Redis client 집계는 수집하지만 request 내부 span·Tomcat queue 대기는 없다.
OpenTelemetry와 JFR 기록을 설치/실행했다고 표현하지 않는다. 연결/응답 구간 대조로 범위를 좁힌 후
내부 호출이나 JVM hotspot이 남는 경우 해당 계측을 추가한다. 여러 도구를 넣고 원인이 확정됐다고 단정하지 않는다.


### 진단 재시험 판정과 남은 원인 gate

5 VU 관측 검증 후1,250 VU 측정300초·회복을 통과했다. 과거 enter timeout2건은 재현되지 않았다.
[재시험·정리 근거](PHASE7_SINGLE_POD_CAPACITY_RESULTS.md#1250-vu-진단-재시험--pass-과거-timeout-원인-미확정)를 따른다.
1초 수집으로 pending20/GC318ms/Lettuce max408.5ms를 발견했지만 실패가 없어 과거 원인으로 확정하지 않는다.
Redis server 실행시간과 Lettuce client 시간, host TCP 누적값과 개별 요청 문제를 구분한다.
원인 미확정인 상태로1,500 VU 또는 replica 증가를 진행하지 않았다.

다음 준비는 요청별 서버 내부 trace다. DB pool acquire/query와 Redis revoke/session 명령,
JVM thread/GC 대기를 같은 요청 ID·시각에서 연결하고, 필요 시 발생기 profiler나 제한된 TCP 헤더 진단을
준비한다. OpenTelemetry agent/Collector 적용은 새 계측 배포와 sampling·속성 allowlist·버전/오버헤드 검증이
필요하다. 현재 배포 완료로 기록하지 않으며 PR/push 범위 확인과 기존 GitOps 경로를 따른다.
과거 실패에 없던 trace를 재구성하지 않는다. 실패가 재현되지 않으면 원인 미확정 기록을 유지한다.


서버 내부 추적 후속 준비는 [Phase 7 서버 내부 추적](PHASE7_SERVER_TRACING.md)을 따른다.
agent/Collector·안전한 trace reader·Helm guard는 로컬 구현이며 실제 배포는 미실행이다.
Collector 지표 중단을 runner에 연결하고 dev Pod trace 안전 회수를 구현했다.
필수 span의 로컬 연동 검증과 실제 5 VU 도구 gate를 통과하기 전 부하 증량하지 않는다.


## 내부 tracing 준비 중 발견한 관측 공백

증상: 실제 agent/Collector 로컬 연동에서 HTTP/SQL은 보였지만 필수 acquire/Redis 구간이 없었다.
필수 역할 검증을 실패로 처리해 GKE 적용이나 고부하 실행으로 넘어가지 않았다.

확인한 내용과 수정:

- JDBC 연결 획득은 datasource 전용 scope가 아니라 `io.opentelemetry.jdbc`로 나타났다.
  scope만으로 구간을 분류하면 실제 획득 지연을 SQL로 오분류한다. 고정 getConnection 메서드 형태와
  DB system을 정제 전에 확인해 acquire로 분류하고 원래 이름은 버린다.
- 기본 Lettuce SPI 계측에서 Redis span은 없었다. agent 공식 소스가 제공하는 v3-preview
  직접 advice 경로로 변경한 뒤 Redis pause 지연이 나타났다. SPI 누락의 세부 원인은 미확정이다.
  preview이므로 성능·호환성 검증을 진단 적용 gate에 포함한다.
- 로컬 DB fixture의 준비 신호가 실제 DB 생성보다 먼저 통과했다. SELECT 준비 검사로 수정했다.
  Hikari 1의 기동 연결 대기는 fixture 풀 2와 동시 enter 3으로 교정했다. GKE 풀 설정은 변경하지 않았다.

검증: [로컬 근거](evidence/phase7-single-pod/20261003-server-tracing-local.json)에서
연결 획득/SQL/Redis의 주입 지연을 구분하고 요청 4개 coverage를 통과했다.
애플리케이션 JAR은 기존 이미지와 동일하고 synthetic 민감값 제거·linked span 폐기를 검증했다.
로컬 프로세스·소유한 컨테이너·증명 가능한 잔여 volume을 정리했고 기존 kind는 유지했다.

기술 선택 근거: CPU 평균이나 총 HTTP 지연만으로는 대기 구간을 구별할 수 없어 요청별 span 관계를 추가했다.
도구가 지원 라이브러리 목록에 있다고 실제 계측을 보장하지 않으므로 지연 주입·coverage gate가 필요하다.
이 검증은 도구 준비 근거이며 과거 1,250 VU timeout의 원인이나 단일 Pod 한계를 확정하지 않는다.
실제 dev 적용·5 VU 검증·1,250 VU 원인 조사 순서는 [서버 추적 계획](PHASE7_SERVER_TRACING.md)을 따른다.


## 2026-10-04 PR 검토: 승인한 agent도 preflight가 거부한 문제

관련 [이슈 #89](https://github.com/daven-park/virtual_room_test/issues/89), [PR #88](https://github.com/daven-park/virtual_room_test/pull/88).
진단 Helm env를 기존 `pod_state` → `image_admission`에 전달하면 `JAVA_TOOL_OPTIONS` 때문에
미확인 외부 설정 오류로 중단됐다. 배포 후 5 VU 준비에 진입할 수 없는 코드 경로 문제이며 실제 GKE 부하 실패는 아니다.

검증한 immutable 진단 이미지 reference와 정확한 agent 옵션/config 경로를 모두 만족할 때만
승인된 tracing 설정으로 분류하도록 수정했다. 임의 JVM 옵션, 다른 이미지·설정 파일,
추가 OTel override, Spring 외부 설정, 중복 agent env는 계속 거부한다.
회귀 테스트는 승인 설정의 이미지 입장 정책 확인 성공과 각 변조 설정의 거부 및 민감값 비노출을 검증한다.
GKE rollout·새 계정 생성·부하 재실행 없이 로컬/mock 검증으로 확인했다.


## 2026-10-04 dev tracing 적용 전 관리 API 접속 중단

PR #88은 develop `1acebcb1a68b97ff2d0e5a4fb56ce2ed655450a4`에 병합됐다.
진단 이미지 활성화 전에 GKE 관리 API TCP 연결이 timeout으로 실패해 적용·계정 생성·부하를 중단했다.
원인은 현재 Mac 공인 IP가 master authorized networks의 기존 허용 범위에 포함되지 않는 것으로 확인했다.
클러스터는 RUNNING이고 public endpoint는 활성화됐으나 DNS 외부 접근과 GCP public CIDR 접근은 비활성이다.
앱의 frontend·health·concert API는 200이고 health UP이다. 이 증거로 Pod UID/restart나 Argo 동기화 상태는 확정할 수 없다.

[관리 API 진단](evidence/phase7-single-pod/20261004-control-plane-access/control-plane-access.json),
[공개 앱 점검](evidence/phase7-single-pod/20261004-control-plane-access/public-health.json)을 보존한다.
현재 IP와 기존 CIDR은 Git에 기록하지 않는다. 기존 항목을 유지하고 현재 Mac `/32` 한 개를 추가하는
명령을 비공개 로컬 파일로 준비했으며 실행하지 않았다. 클러스터 네트워크 변경은 별도 실행 범위 확인 후 진행한다.
tracing OFF를 유지했고 VM 시작·새 부하·replica/HPA·DB/Redis 변경은 하지 않았다.

동시에 발견한 runner 관측 공백도 수정했다. 세션에서 승인된 tracing profile을 확인한 뒤
`--tracing-enabled`를 GKE observer에 전달하고 원격 발생기 실패 응답의 고정 tracing 오류 코드와
허용된 숫자 지표를 보존한다. 알 수 없는 문자열은 제외한다. 로컬 회귀 테스트 77개 PASS이며 실제 GKE 검증은 미실행이다.
복구 gate는 관리 API 접속 → 실제 Pod/Argo 상태 확인 → dev tracing 적용 → 5 VU trace/중단/정리/회복 검증이다.
과거 1250 VU timeout 원인과 이번 관리 접속 실패 원인은 별개이며 1500 VU는 계속 보류한다.

사용자가 현재 Mac /32 추가를 승인하여 기존 항목을 유지하고 추가했다.
[변경 근거](evidence/phase7-single-pod/20261004-control-plane-access/access-restored.json)를 보존한다.
이후 Pod/Argo 상태 확인과 tracing rollout/5 VU gate를 별도로 검증한다.
runner 관측 전달 수정은 [이슈 #90](https://github.com/daven-park/virtual_room_test/issues/90)으로 추적한다.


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


## 2026-10-04 서버 tracing 1,250 VU: warmup 중단·원인 구간 대조

run `phase7-20261004T051147Z-trace-1250` / develop `3805a2c4b139fa12dbad11862fe0ee62e7ae7f3c`.
5 VU와 같은 backend UID·진단 이미지·750m/768Mi·입장 정책을 유지했다.
계정 1,250개 생성/사전 인증은 측정에서 제외했다. agent/Collector 오버헤드가 추가된 조건이므로
과거 무계측 1,250 VU PASS와 직접 같은 capacity 결과로 합치지 않는다.

### 실제 중단과 확인한 근거

- warmup 7.274초에 첫 입장 응답 헤더 5초 timeout과 `cleanup_failed`로 중단했다.
  불확실한 입장의 세션 정리 보장을 충족하지 못해 중단한 것이며 300초 측정에는 진입하지 않았다.
- 전체 warmup/복구 요청 7,034건 중 502 903건, transport 오류 2,611건이다.
  이 수치를 300초 측정 오류율/RPS나 1,250 VU 지속 capacity로 표현하지 않는다.
- LB 502 903건은 모두 `failed_to_pick_backend`다. 이는
  [공식 LB 상태 정의](https://docs.cloud.google.com/load-balancing/docs/https/https-logging-monitoring)에 따른
  정상 backend 선택 실패이며 애플리케이션의 502 반환으로 설명하지 않는다.
- Tomcat busy/current 200/200을 확인했다. 첫 timeout nonce는 connect 0.870ms·send 0.051ms·
  헤더 대기 5,005.246ms다. 같은 요청의 LB 기록은 201/8,372.336ms, HTTP root는 1,206.730ms다.
  첫 요청의 LB 상세는 `client_disconnected_after_partial_response`다. LB의 201 기록은
  클라이언트가 정상 응답을 받았다는 뜻이 아니다. 공식 상태 allowlist로 이 상세도 보존한다.
  acquire 0.02178ms·SQL 8.98998ms, Redis 두 왕복은 618.558/506.509ms다.
  이 요청에서 DB 풀 획득이 5초 지연을 만들었다고 볼 수 없다. Servlet 처리 바깥의 지연과
  Tomcat 포화가 확인됐지만 LB/연결/Servlet 진입 대기 각각의 비중은 추가 관측이 필요하다.
  Redis span은 클라이언트 큐·네트워크·서버·콜백 처리를 포함해 Redis 서버 단독 병목으로 확정하지 않는다.
- backend/Collector UID 유지·Ready·restart/OOM 0이다. Pod 사망/재시작과 서비스 응답 실패를 구별한다.
  현재 backend LB 상태는 HEALTHY다. 실제 health check는 readiness 경로·10초 interval·1초 timeout·
  unhealthy threshold 2이며 probe logging은 OFF다. 과거 실패 probe의 구체 이유는 확보하지 못했다.

[사건 요약](evidence/phase7-single-pod/phase7-20261004T051147Z-trace-1250/1250-incident-summary.json),
[최초 요청 대조](evidence/phase7-single-pod/phase7-20261004T051147Z-trace-1250/1250-first-timeout-correlations.json),
[전체 중단·복구 로그](evidence/phase7-single-pod/phase7-20261004T051147Z-trace-1250/1250-diagnostics.jsonl),
[LB 대조](evidence/phase7-single-pod/phase7-20261004T051147Z-trace-1250/1250-ingress-correlation.json)를 보존한다.

### 관측 실패를 서비스 장애와 분리

알려진 enter nonce 3,663건을 LB에서 모두 대조했다. 서버 trace 2,890건이며
trace가 없는 773건은 모두 LB backend 선택 실패다. backend 응답이 있는 2,890건에서
서버 trace 누락/부모 연결 누락은 0이다. 이 수에는 부분 응답 후 연결 종료와 500 요청도 포함한다.
따라서 전체 nonce coverage FAIL만으로 agent/Collector 유실이라고 주장하지 않는다.
Collector 수신/저장 span 40,430/40,430, 실패/거부/필터 폐기 0, 저장량 9,876 KiB를 확인했다.
[coverage 해석](evidence/phase7-single-pod/phase7-20261004T051147Z-trace-1250/1250-coverage-assessment.json)을 따른다.

회복 195.612초부터 `observer_tracing_collector_counter_reset`이 발생했다.
이때 감소한 것은 RSS gauge 213,565,440 → 201,175,040 bytes 하나뿐이며
누적 span counter와 uptime은 감소하지 않았다. 관측기 버그를 [이슈 #94](https://github.com/daven-park/virtual_room_test/issues/94)로
등록하고 누적 counter/uptime만 검사하도록 수정했다. RSS 감소 정상·실제 counter 감소/uptime reset 실패를 검증했다.
LB 상세 코드/nonce 전달 근거 누락은 [이슈 #95](https://github.com/daven-park/virtual_room_test/issues/95)로 보완했다.
로컬 회귀 테스트 80개 PASS다. 원래 stage/recovery FAIL을 PASS로 덮어쓰지 않는다.

소유한 1,250개 cleanup, pending/uncertain 0, 마지막 유효 관측의 잔여 0,
JWT 파일 정리·VM 재중지를 확인했다. 수정 관측기로 부하 없이 다시 검사하여
동일 Pod·health UP·대기/활성 0·CPU/메모리/DB 종료 후 표본·Collector 정상을 확인했다.
[별도 사후 점검](evidence/phase7-single-pod/phase7-20261004T051147Z-trace-1250/1250-post-run-checks.json)은
원래 회복 gate 성공과 구별한다. 원시 로그/SQL/인증값은 보존하지 않았다.

### 추가 애플리케이션 오류와 다음 gate

backend ERROR 1개에서 `IllegalStateException/queue_atomic_create_failed`를 확인했고
stack은 `QueueService.toCreatedWaitingResponse → createWaitingSession → enter`다.
LB에 애플리케이션 500 1건도 있다. 이 메서드는 Redis 결과가 null 또는 `C:`가 아니면 예외를 낸다.
`E:` 후 기존 세션 조회가 사라지는 경합 등을 조사할 필요가 있지만 실제 반환값·경합 순서는 미확정이다.
[고정 코드 근거](evidence/phase7-single-pod/phase7-20261004T051147Z-trace-1250/1250-safe-application-error.json)와
[조사 이슈 #96](https://github.com/daven-park/virtual_room_test/issues/96)을 남겼다. 이 이슈는 미해결이다.

과거 무계측 timeout과 첫 준비 실패 원인은 여전히 미확정이다. 이번 관측으로 확인한 것은
현재 진단 profile의 초기 응답 timeout·Tomcat 포화·LB backend 선택 실패·별도 입장 500과 관측기 버그다.
추가 부하·1,500 VU·replica/HPA 변경은 하지 않는다. 다음은 #96 로컬 경합 재현과
요청의 Servlet 진입 전 대기/LB health 상태/Redis 서버와 클라이언트 지연 분리 관측 준비다.
새 고부하 실행 전 관측 보완과 회복 gate를 다시 검증한다. 다중 Pod 안전 gate 없이 확장하지 않는다.

최종 검토에서 승인 tracing profile의 관측 CLI 옵션 누락 경로도
[이슈 #97](https://github.com/daven-park/virtual_room_test/issues/97)로 기록했다.
계정 생성 전 고정 오류 코드로 차단하고 회귀 검증했다. 실제 5/1250 실행은 옵션을 명시하여
이 공백의 영향을 받지 않았다. 새 부하는 실행하지 않았다.

최종 [PR #93](https://github.com/daven-park/virtual_room_test/pull/93)은 전체 CI/보안 검사 통과 후
develop `b5daaf9d8eb9aaea17da6d90e5feb67e1566ba86`에 병합됐다. 두 dev 앱 Synced/Healthy,
기존 진단 backend UID 유지·backend/Collector Ready·restart 0, 앱 health UP/API200,
부하 VM TERMINATED를 [최종 점검](evidence/phase7-single-pod/phase7-20261004T051147Z-trace-1250/final-after-merge.json)으로 확인했다.
병합 후 새 부하는 실행하지 않았다. 이 최종 점검은 문서 전용 로컬 커밋으로 보존하고 다음 실제 해결 PR에 포함한다.


## 2026-10-04 원인 검사 — 입장/퇴장 경합 로컬 재현 (#96)

### 개념과 확인한 문제

Lua 한 번의 원자성은 이후 Java 조회까지 보호하지 않는다. 현재 `enter`는 Lua가 기존 세션을
찾아 `E:`를 반환하면 별도의 HASH 조회로 세션을 재사용한다. 그 사이 정상 `exit`가 세션을
삭제하면 조회 결과는 null이고, 생성 결과 `C:` 전용 parser에 `E:`가 전달되어
`IllegalStateException/queue_atomic_create_failed`가 발생한다. 이 경로의 **코드 결함은 재현으로 확인**했다.
실제 클라우드 500의 Redis 반환값·삭제 순서는 기록되지 않았으므로 **당시 원인 확정은 아니다**.
이는 첫 timeout을 직접 설명하는 결함도 아니다.

### 재현 순서·파일·검증

[QueueLifecycleIntegrationTest](../backend/src/test/java/com/ticketing/backend/domain/queue/QueueLifecycleIntegrationTest.java)의
`existingSessionDeletedAfterAtomicLookupReproducesRecordedCreationError`가 실제 Testcontainers Redis 7과
현재 production Lua를 실행한다. 정상 입장 → 재입장 Lua의 `E:` 반환 확인 → 정상 서비스 `exit`
실행 → HASH 부재 확인 → Java 조회 재개 순서를 결정적으로 만든다. 시간 기반 sleep이나
가짜 Lua 반환값을 사용하지 않는다. Java 호출 경계에서 다른 요청의 퇴장을 끼워 넣는 재현이며
클라우드의 실제 동시 실행 순서를 복원한 것은 아니다. 테스트 DB/Redis는 로컬 전용이다.

같은 고정 예외 메시지와 최상위 `toCreatedWaitingResponse` 메서드를 확인했다.
삭제된 index도 확인했고 다음 순차 입장은 성공했다. 대조 테스트
`existingSessionWithoutConcurrentExitIsReusedSuccessfully`는 삭제가 없으면 같은 UUID 재사용을 확인한다.
`cd backend && ./gradlew test --tests com.ticketing.backend.domain.queue.QueueLifecycleIntegrationTest`:
**15개 PASS**. 재현 테스트 PASS는 현재 결함을 확인했다는 뜻이며 해결 검증이 아니다.
앱 구현·배포·클라우드 부하·계정 생성·replica/HPA는 변경하지 않았다.

### 중단 원인과 병목 해석

첫 timeout 뒤 runner의 `status == 0 or status >= 500` 분기는 불확실한 입장 생성을
회복 단계에서 동일 identity로 정리하도록 `cleanup_failed`를 즉시 설정한다.
중단 코드 자체가 Redis 삭제 실패를 증명하지 않는다. 첫 중단 시각과 별도 서버 500을
하나의 원인으로 합치지 않는다.

기존 사건 표본에서 CPU 사용 최대 0.736 cores(제한 0.750), throttled-period ratio 최대 0.982659,
Tomcat busy/current 200/200이었다. throttled-period ratio는 제한된 CPU 기간의 비율이며
잃은 CPU 시간의 비율은 아니다. 요청 처리 포화의 근거지만 agent 오버헤드 또는 Redis 서버가
유일 원인이라는 증거는 아니다. 첫 timeout의 DB acquire/SQL은 짧았고 Redis 왕복은 길었다.
LB와 Servlet span 차이에는 서로 다른 계측 경계가 있어 이를 전부 Tomcat 대기 시간으로 계산하지 않는다.
Pod restart/OOM 0이므로 Pod가 죽은 사건으로 표현하지 않는다.

### 해결·다음 실행 gate

다음 구현은 `E:` 후 사라진 세션에 대한 bounded 재시도 또는 원자적인 재사용 snapshot을
검토해야 한다. 무한 재시도와 단순 예외 삼키기를 피하고 같은 계정/콘서트의 세션 단일성·owner·
READY 권한·퇴장 정합성을 회귀 검증한다. 해결 PR에서는 현재 재현 테스트를 정상 결과를
검증하는 회귀 테스트로 전환한다. #96은 미해결 상태로 유지한다.

후속 실패 기록에는 raw UUID 없이 `create/reuse` 결과 분류, 후속 조회의
`missing/expired/not_waiting_member` 고정 코드, bounded 재시도 횟수와 request nonce를 남겨
클라우드 원인을 구분해야 한다. 추가 부하 전 Servlet 진입 전 대기, LB probe 실패 이유,
Redis 서버 처리 시간과 클라이언트 큐/왕복 시간을 분리할 관측을 준비한다.
이 조사가 1,000/1,250 VU capacity 실패 확정이나 Pod 증설 승인 근거가 되지는 않는다.


## 2026-10-04 입장 재사용 경합 수정 — 로컬 구현, 미배포

### 변경과 기술 선택 근거

#96의 재현 경로를 bounded 재시도로 수정했다. Redis Lua 이후의 Java 재조회는 별도 원자성
경계이므로, snapshot이 사라지면 기존 UUID를 신규 생성 parser에 전달하지 않고 Lua부터
다시 확인한다. 최초 실행 포함 최대 3회이며, `findExistingSession`의 null과 마지막 status
snapshot의 404만 경합으로 취급한다. 새 UUID/시각은 시도마다 생성한다. Java에서 index를
삭제하거나 owner를 강탈하지 않는다. Redis 전체 초기화와 Pod 증설로 해결할 종류의 오류가 아니다.
손상된 UUID와 알 수 없는 생성 결과는 기존 일관성 오류로 남긴다.

계속 퇴장이 교차하면 `QueueEntryContendedException`을 통해 `503/Retry-After: 1`로 수렴한다.
고정 WARN `queue_entry_retry_exhausted reason=snapshot_unavailable`과
`queue_entry_contention_total{outcome=snapshot_unavailable|retry_exhausted}`를 기록한다.
첫 outcome은 재시도가 필요한 snapshot 부재 횟수이며, 두 번째는 요청별 제한 소진 횟수다.
사용자 ID·session UUID·clientId·원시 Lua 결과·JWT·stack 전체를 이 로그/metric에 넣지 않는다.
원인 분류는 아직 snapshot 부재 집계이며 missing/expired 개별 원인을 구분한다고 주장하지 않는다.
HTTP nonce와 이 WARN의 직접 연결은 이번 구현에 포함하지 않았다.

### 회귀 검증

실제 로컬 Redis를 사용하여 최초 기존 HASH 조회 전 삭제, status snapshot 직전 삭제,
3회 연속 경합의 제한 소진, 다른 탭이 새 READY 세션을 만든 경우 owner/token 보존,
손상된 UUID를 경합으로 숨기지 않는 동작을 검증한다. 원인 조사 커밋 `17eeaad`의 예외 재현
테스트는 이번 수정에서 정상 재입장·단일 index/WAITING member를 검증하도록 전환했다.
이전 커밋과 위 조사 기록을 보존하므로 수정 전 예외 재현 근거는 남아 있다.
503 handler와 고정 metric label도 검증했다. `./backend/gradlew -p backend test` 전체 **87개 PASS**, 실패/오류/skip 0이다. 실제 클라우드 500의 경합 순서는 여전히 미확정이다.

### 추가 부하 전 관측 준비 항목

| 관측 공백 | 필요한 근거 | 현재 상태 / gate |
| --- | --- | --- |
| LB health 판정 | readiness probe의 실패 시각·상태·latency | 기존 logging OFF. 설정 변경 전 대상 health check와 GitOps ownership 검토 필요 |
| Servlet 진입 전 대기 | ingress 시각과 가장 이른 서버 진입 시각을 nonce로 연결 | 현재 Servlet root와 LB만 있음. 계측 경계·clock skew 검증 후 추가 |
| Redis RTT의 구성 | 서버 command 처리 시간, 클라이언트 pending/event-loop 지연, 왕복 | 현재 client span만 있음. 원시 key/command args 기록 금지 |
| 경합 WARN 상관관계 | 허용된 request nonce와 고정 결과 분류 | 이번 counter/WARN은 집계만 제공. 검증된 nonce 전달 계측은 후속 구현 필요 |

이 항목을 확보하지 못한 채 새 고부하를 실행하면 다시 원인 미확정으로 남을 수 있다.
현재는 로컬 수정까지만 완료하며 push/PR/dev 배포와 추가 부하는 실행하지 않는다.
다음 실제 해결 PR은 #96과 연결하고 CI·보안 검사 후 별도 이미지/values 반영 및 관측 gate를
검증해야 한다. 이후 5 VU 예비 검사부터 기존 중단·회복 조건을 적용한다. 1,500 VU와
다중 Pod는 계속 보류한다. 이번 수정은 최초 timeout/Tomcat 포화의 성능 해결을 보증하지 않는다.


## 2026-10-06 관측 보완 준비와 실행 환경 제약

미확정 지연 원인을 다음 실패에서 구분할 수 있도록 요청 nonce→서버 진입/완료/시도 분류,
원시 서버 로그 미저장 정제 reader, Redis 서버 숫자 집계 reader를 작은 작업 단위로 구현했다.
상세 구현·계측 경계·실행 인터페이스·검증은 [서버 tracing 기록](PHASE7_SERVER_TRACING.md)을 따른다.
앱/Helm 배포·LB probe logging 설정 변경·부하·계정 생성·증설은 실행하지 않았다.

현재 managed 실행 환경에서 기본 Gradle cache 쓰기, 임시 cache 사용 후 Gradle 소켓 생성,
Python HTTP mock bind가 차단됐다. 이는 클라우드 서비스 실패나 코드 회귀의 근거가 아니다.
전체 main source 직접 컴파일/선택 JUnit 12개와 신규 Python reader 13개는 통과했지만
Gradle/Testcontainers·Phase 7 전체 suite/Collector 실제 privacy gate는 완료되지 않았다.
관련 error/skip 수치는 서버 tracing 기록에 보존하며 이전 성공 결과로 대체하지 않는다.

다음은 정상 검증 환경에서 전체 회귀를 통과하고 이미지 구성 변경을 검토하는 단계다.
현재 `Dockerfile.phase7-observe`는 기존 이미지의 JAR을 상속하므로 이번 Java 수정이 자동 포함되지 않는다.
새 앱 JAR과 agent를 포함한 이미지/immutable digest·dev values 반영이 필요하며, 기존 JAR SHA/이미지
preflight 계약도 새 profile 기준으로 검토해야 한다. 기존 이미지의 SHA gate를 조용히 무시하지 않는다.
실제 이미지 push/PR·merge/dev rollout 범위를 확인한 뒤 필요한 절차를 진행한다.

LB probe 역사 기록, Tomcat connector 대기, JVM event loop/Redis 서버 대기 구분은 아직 공백이다.
추가 고부하 전에 그 공백과 수집 상한/로그 오버헤드를 검토하고 5 VU 도구 gate부터 검증한다.
최초 timeout 원인 확정과 1,000 VU capacity·다중 Pod 근거는 아직 미완료다.


## 2026-10-06 VM 우선 실행 전환과 관리 CLI 제약

사용자가 Mac 로컬 실행을 최대한 줄이도록 요청했다. [실행 위치 정책](../scripts/load/PHASE7_RUNNER.md#현재-실행-위치-정책--2026-10-06)에
따라 테스트·빌드·mock·부하는 기존 VM 우선으로 바꾸고 Mac은 편집·Git·제어·가벼운 정적 검사로 제한한다.
VM의 GKE scope 부족에 따른 Mac 읽기 관측 예외는 보존하며 원격 검증 성공으로 표현하지 않는다.

기존 VM의 상태/도구 점검을 위해 `gcloud compute instances describe`를 읽기 전용으로 시도했다.
실행은 returncode 1, stderr 207 bytes였고 원문은 저장하지 않았다. 메모리에서
`local_permission`과 `sdk_state_write` 고정 indicator를 확인했다. Cloud SDK의 credentials.db 접근에
대한 로컬 permission 오류이며, cloud 응답/VM 상태 확인이나 SSH 단계에 도달했다는 근거는 없다.
VM 현재 상태는 이번에 미확인이다. 마지막 중지 확인은 과거 실험 근거로만 남긴다.

VM 시작·계정 생성·부하·앱/인프라 변경은 하지 않았다. Mac에서 무거운 검증으로 fallback하지 않는다.
다음은 관리 CLI의 credential DB 접근이 가능한 제어 경로에서 VM 상태→도구(Docker/Java/Python/
Collector 등)→검토한 source snapshot→원격 전체 회귀를 순서대로 검증하는 것이다.
실패 시 component·고정 code·실행 조건·revision·회복/정리를 기록하고 원시 자격 증명/로그는 저장하지 않는다.

### 승인된 VM 검증 재개 시도 — 2026-10-06

사용자가 VM 접근 복구→기존 VM 상태/도구 점검→소스 고정→전체 회귀→정리 순서를 승인했다.
중지 상태라면 기존 VM 시작과 검증 후 재중지도 포함한다. 새 도구 설치는 필요한 목록과 영향을
확인한 뒤 별도 수락을 받으며, 이미지 push/PR/dev 배포·실제 GKE 부하·IAM/replica/HPA 변경은 이번 범위에 없다.

| 항목 | 확인 결과 |
| --- | --- |
| 시각·검토 소스 | 2026-10-06 14:16 KST 기록, `54628540af7dd39f22225aa2069a28e1a0c83c27` |
| 관리 CLI | 동일 VM의 읽기 전용 describe를 단독 실행했으나 exit 1. `sdk_state_write_denied` |
| 확정 근거 | Cloud SDK 로그 디렉터리와 `credentials.db`에서 `Operation not permitted`; 현재 파일 시스템 허용 범위 밖의 SDK 상태 접근이 차단됨 |
| 대체 제어 화면 | `computer-use` 안내를 읽고 Chrome 접근을 시도했으나 `Computer Use was not approved to use Google Chrome`; `console_app_access_denied` |
| 원인 확정 범위 | 실행 도구의 로컬 접근 제한. Cloud SQL 권한 오류·VM 고장·클라우드 API 거부를 의미하지 않음 |
| 미실행 | VM 상태/SSH/도구 조회·시작·소스 전송·원격 테스트·추가 설치 전부 미실행 |
| 정리·회복 | 이번 시도로 생성/시작한 원격 자원·프로세스가 없으므로 정리 대상 없음. 기존 VM 현재 상태는 미확인 |

인증 DB/ADC/SSH 키를 임시 경로로 복사하거나 다른 터미널에서 차단된 로컬 명령을 우회 실행하지 않았다.
Mac 전체 회귀로 대체하지 않았다. 원본 인증 자료·화면·로그는 저장하지 않고 고정 오류와 경로 종류만 기록한다.

재개에는 실행 환경에서 기존 Cloud SDK 설정 디렉터리 `~/.config/gcloud`의 정상 읽기/쓰기 접근,
또는 승인된 Cloud Console 앱 제어 경로가 필요하다. 현재 세션은 권한 확대 실행을 허용하지 않으므로
이 접근 조건을 자체 변경할 수 없다. 사용자 작업 범위 수락과 실행 도구의 접근 권한은 구분한다.
접근 복구 후에는 [VM 회귀 검증 순서](../scripts/load/PHASE7_RUNNER.md#승인된-vm-회귀-검증-순서--2026-10-06)부터
이어가며, 이전 실행 성공이나 로컬 선택 테스트로 전체 회귀 완료를 대체하지 않는다.

2026-10-06 14:22 KST, 사용자가 로컬 터미널에서 기존 VM을 `RUNNING`까지 진행했다고 알려주어
상태 조회를 재시도했다(검토 revision `1a3305c`). 동일한 SDK 로그/인증 DB 접근 제한으로 exit 1,
`sdk_state_write_denied`가 재확인됐다. `RUNNING`은 사용자 확인 사실이며 에이전트의 독립 조회는
실패했다. SSH/도구 점검·원격 검증에는 도달하지 않았고 에이전트가 VM 상태를 변경하지 않았다.
이번 VM 시작은 사용자가 수행했으므로 임의 중지하지 않는다. VM 시작 자체는 로컬 실행 도구의
접근 제한을 해제하지 않으며, 위 재개 조건은 계속 필요하다.

2026-10-06 14:30 KST, 사용자가 세션 권한을 전체 접근으로 변경한 뒤 재점검했다.
관리 CLI describe exit 0으로 기존 VM `RUNNING`/`e2-standard-2`를 독립 확인했고,
IAP SSH exit 0과 고정 marker `phase7_ssh_ok`를 확인했다. 이전 `sdk_state_write_denied`는
이번 조회에서 재발하지 않았다. 메타데이터 출력에서 startup script 항목은 확인되지 않았다.
사용자가 시작한 VM의 상태는 유지했으며 앱/GKE/IAM 설정은 변경하지 않았다.

SSH 읽기 점검 결과 Python 3.11.2·Temurin Java 21.0.12를 확인했다. VM 메모리 7,950 MiB 중
available 7,454 MiB, 루트 디스크 여유 16 GiB였으며 순간 값이다. Docker/Helm/Collector 명령은
PATH에서 확인되지 않았다. 다른 설치 경로·도구 checksum·Docker 권한은 아직 미확인이다.
새 설치·소스 전송·전체 회귀·실제 부하는 실행하지 않았다. 다음은 기존 도구 경로 확인 후
누락 도구의 공식 출처/버전/영향을 제시하고 수락받아 원격 검증 환경을 준비하는 단계다.

### VM 검증 도구 준비 계획 — 설치 수락 전

2026-10-06, VM 읽기 점검으로 Debian 12 bookworm/amd64와 기존 비대화형 sudo 사용 가능을 확인했다.
`/opt`, `/usr/local/bin`, 사용자 `phase7-tools`/`.cache/phase7-tools` 경로에서 해당 도구를 찾지 못했고,
`/var/run/docker.sock`도 없었다. 전체 파일 시스템의 설치 부재를 단정하는 검사는 아니다.
Java/Python/Git/curl/tar/SHA-256 도구는 기존 것을 사용한다. 아직 설치·소스 전송·회귀 실행은 하지 않았다.

| 준비 항목 | 목적·기준 | VM 영향 |
| --- | --- | --- |
| Docker Engine/CLI + containerd | backend Testcontainers와 임시 PostgreSQL/Redis. Docker 공식 Debian APT 저장소의 서명 검증·버전 고정 설치 | sudo로 시스템 패키지/서비스/컨테이너 네트워크 추가. 정확한 패키지 버전과 설치 크기는 실행 시 기록 |
| Helm 3.18.3 Linux amd64 | CI와 같은 버전으로 tracing ON/OFF·namespace/replica/image 거부 렌더 회귀 | 사용자 전용 도구 폴더에 binary/checksum 저장. 클러스터 접속 없이 template/lint만 사용 |
| Collector contrib 0.159.0 Linux amd64 | 실제 privacy 검사·VM loopback 지연 주입 | 공식 release archive SHA-256 확인 후 사용자 전용 도구 폴더에 배치 |
| Java agent 2.31.1 | 서버 내부 span 지연 주입 검증 | 기존 tools lock의 SHA-256으로 검증해 전용 폴더에 저장 |
| Gradle 9.4.1·Maven 의존성·테스트 이미지 | 저장소 wrapper와 테스트가 요구하는 다운로드 | VM 전용 캐시/디스크 사용. PostgreSQL 16·Redis 7 등 실제 내려받은 이미지 digest를 기록 |

Docker 서비스 추가/시작을 포함한 설치 목록과 영향을 사용자에게 제시하고 수락 후 진행한다.
검증에 필요한 Docker 접근은 이미 있는 sudo 권한으로 전용 작업 폴더에서만 사용한다.
사용자를 docker 그룹에 추가하거나 클라우드 IAM/scope를 변경하지 않는다. sudo 실행에는 운영 인증
환경변수를 전달하지 않으며 Testcontainers·VM tracing fixture의 임시 DB/Redis만 사용한다.
Docker 서비스는 검증 종료 후 중지하고, 후속 부하 측정 전 잔여 컨테이너/서비스와 발생기 baseline을 확인한다.
사용자가 시작한 VM 자체는 이번 계획에서 임의 중지하지 않는다.

수락 후 순서는 도구 검증→검토한 추적 소스 snapshot/hash 전송→backend 전체 test/bootJar→
Python 전체 suite(Collector·Helm skip 없이)→VM loopback tracing fixture→소유 자원 정리/결과 기록이다.
Docker/이미지/Gradle 다운로드와 빌드는 VM에서 수행한다. 디스크 여유를 단계마다 확인하고 부족하면
작업을 멈추며 기존 데이터 삭제나 디스크 증설로 해결하지 않는다. 실제 GKE 부하·이미지 push/PR/배포는 별도 단계다.

공식 준비 근거: [Docker Debian 설치](https://docs.docker.com/engine/install/debian/),
[Helm binary 설치](https://helm.sh/docs/intro/install/),
[Collector 0.159.0 release](https://github.com/open-telemetry/opentelemetry-collector-releases/releases/tag/v0.159.0).
agent checksum은 [저장소 tools lock](../deploy/helm/virtual-room/files/phase7-tools.lock.json)의 실제 값을 사용한다.

### VM 검증 도구 설치 완료 — 2026-10-06

사용자가 위 설치/전체 회귀 계획을 수락한 뒤 `ticketing-k6-load`에서 준비를 완료했다.
Docker 공식 APT 서명 검증을 사용하는 전용 source/key 파일을 추가했고, 설치 전 simulate를 통과했다.
충돌하는 Docker/containerd/runc 패키지와 기존 `/var/lib/docker`는 사전 점검에서 없었다.

| 도구 | 확인 버전·고정 근거 |
| --- | --- |
| Docker Engine/CLI | 둘 다 `5:29.8.2-1~debian.12~bookworm`; client/server 29.8.2, server API 1.56 |
| containerd | `containerd.io=2.3.6-1~debian.12~bookworm` |
| Helm | `v3.18.3+g6838ebc`; 공식 Linux archive SHA-256 `6ec85f306dd8fe9eb05c61ba4593182b2afcfefb52f21add3fe043ebbdc48e39` 일치 |
| Collector | 0.159.0; 공식 Linux archive SHA-256을 확인해 tools lock에 추가 |
| agent | 2.31.1; 기존 tools lock SHA-256 일치 |

도구는 VM 전용 `phase7-validation-20261006T054628Z/tools`에 두었다. 설치 후 디스크 여유는
15,834,779,648 bytes다. 기존 sudo를 사용하고 docker 그룹/IAM/scope는 변경하지 않았다.
운영 자격 증명을 전송하지 않았다. 검증할 소스는 commit `3e5fafe11089720ec4ba7defa52528017614047f`의
`backend`, `scripts/load`, 해당 Helm chart/dev values 추적 파일이며 Gitleaks directory 검사 통과 후 전송했다.
archive SHA-256 `012d9f9975acb2f36a71f3e0ec0c7a7e66eccdff691a5d7d66710f4879aaf518`을 VM에서도 대조했다.
이 설치 기록과 Linux lock 추가는 검증 source snapshot 이후의 별도 변경이다.
backend 전체 test/bootJar를 VM에서 시작했으며 이 기록 시점에는 전체 검증/정리 완료가 아니다.

### VM 전체 회귀·지연 주입·정리 완료 — 2026-10-06

2026-10-06 14:54 KST, 위 고정 source snapshot으로 VM 전체 검증을 완료했다.
운영 환경변수를 전달하지 않은 전용 sudo 실행 환경에서 아래 명령을 수행했다.
세부 버전·archive/JAR hash·단계 시간·image digest·정리는 [정제 JSON 근거](evidence/phase7-single-pod/vm-validation-20261006T054628Z/validation-summary.json)를 따른다.

| 검증 | 결과 |
| --- | --- |
| `./backend/gradlew -p backend test bootJar --no-daemon --console=plain` | 92 tests, failure/error/skip 0, exit 0. 174.044초 |
| Collector binary 지정 후 Phase 7 Python 전체 unittest | 93 tests, failure/error/skip 0, exit 0. 10.570초. 실제 Collector privacy와 Helm render gate 포함 |
| `check-phase7-tracing-local.py` | 임시 PostgreSQL/Redis·현재 JAR·고정 agent/Collector의 실제 연동 PASS. 50.739초 |
| trace coverage/정제 | known request 4개 coverage_complete=true, 필수 HTTP/DB acquire/DB query/Redis command 역할 확인 |
| 최종 정리 | container 0, volume 0, Java/Collector runtime process 0. Docker/socket/containerd inactive·자동 시작 disabled |

현재 빌드 JAR SHA-256은 `4f772b20c30a9b089fe0b1589e1b2487a63fdb33d76bfd11fe655e831f2bc164`다.
SQL lock·풀 획득 대기·Redis pause를 의도적으로 주입한 fixture에서 최대 acquire 1,217.161ms,
query 1,187.925ms, Redis command 377.822ms를 분리해 관측했다. 이는 도구의 지연 분류 gate이며
실제 GKE 처리량/지연·과거 timeout 원인을 측정한 수치가 아니다. agent 로그의 ERROR marker는 없었다.
Collector privacy 검사에서는 합성 민감 속성·event/message 제거와 linked span 폐기를 실제 binary로 검증했다.

이전 Mac socket 제한에 따른 전체 suite ERROR/SKIP 기록은 삭제하지 않고 이번 정상 VM 재검증과 연결한다.
이번 검증에서는 해당 환경 실패가 재현되지 않았고 새 backend/reader 전체 회귀를 통과했다.
원시 backend/OTLP 로그는 저장·전송하지 않았으며 생성된 JUnit XML/HTML은 수치 추출 후 VM에서 제거했다.
최종 디스크 여유는 14,492,786,688 bytes다. 도구·검토 소스·검증 JAR·의존성/이미지 캐시는 후속 작업용으로 남겼다.
검증 이후 서비스 자동 시작을 해제해 다음 VM 기동/부하에 검증 daemon이 자동 개입하지 않게 했다.
사용자가 시작한 VM은 계속 RUNNING으로 두며 GKE/Cloud SQL/관리형 Redis·IAM/replica/HPA는 변경하지 않았다.

남은 gate: 새 앱 JAR을 포함하는 진단 이미지 구성/preflight 계약 검토, request event/Redis reader의 실제
읽기 관측·runner 통합, 승인된 dev 반영 후 5 VU 도구 gate와 과거 실패 동일 조건 원인 조사다.
이미지 push/PR/배포·실제 부하·확장은 이번 검증에 포함하지 않았다. #96의 클라우드 당시 경합 순서와
최초 timeout의 정확한 원인은 여전히 미확정이며 VM 회귀 성공으로 종료 처리하지 않는다.

커밋 전 최초 Gitleaks staged 검사는 `generic-api-key` 1건으로 중단됐다.
탐지 위치는 정제 JSON의 `docker_key_sha256` 필드였다. 이는 공식 Docker GPG 공개 서명 파일을
다운로드해 계산한 SHA-256으로, API 인증 키가 아니며 원본 파일/인증값을 artifact에 저장하지 않았다.
공개 파일 hash임이 드러나도록 `docker_apt_signing_material_sha256`으로 필드명을 교정했다.
탐지 예외나 rule 제외를 추가하지 않았으며 Gitleaks staged 재검사와 문서 링크 424개 검사를 통과했다.

### 다음 구현 계획 — 사용자 수락 전

VM 전체 회귀 완료 후 다음 준비 범위를 정리했다. 현재 Dockerfile은 기존 앱 JAR을 상속하고,
preflight는 승인된 진단 image/env와 JAR 내부 입장 설정을 확인하지만 실제 JAR SHA 검증은 아직 없다.
request event/Redis numeric reader는 독립 도구이며 runner/원격 bridge의 관측 계약에 연결되지 않았다.
VM의 `docker buildx version`은 exit 1이었다. 공식 APT 후보는
`docker-buildx-plugin=0.37.1-1~debian.12~bookworm`이며 아직 설치하지 않았다.

| 순서·작은 커밋 단위 | 구현 범위 | 완료 기준 |
| --- | --- | --- |
| 1. 새 JAR 진단 이미지 구성 | Buildx를 기존 공식 Docker APT에서 고정 설치. Dockerfile에 검증된 현재 JAR/agent를 포함하고 source/JAR checksum을 연결 | VM에서 build와 컨테이너 내부 JAR/agent SHA 대조·기동 smoke. 기존 base digest pull 권한이 없으면 IAM 확대 없이 중단 |
| 2. 진단 profile·preflight 계약 | 새 앱의 image/JAR/agent hash와 request 진단 enablement를 검증하는 계약 추가. 기존 profile은 rollback 근거로 보존 | 잘못된 image/JAR/flag 및 임의 admission override 거부. request 진단 기본 OFF, dev 단일 Pod 제한·Helm 렌더 회귀 |
| 3. 요청 event 연결 | VM 발생기 nonce→안전한 요청 event→trace/LB 대조용 근거를 묶고 시작/중단/finally 회수 연결 | 입력·시간·메모리 상한, 구간 겹침/누락/회전·수집 실패 기록. 미관측을 요청 미도달로 단정하지 않음. 원시 로그/헤더/본문은 저장하지 않음 |
| 4. Redis 숫자 관측 연결 | INFO 숫자 표본/counter delta를 observer·원격 전달·summary의 allowlist에 연결 | 정상 gauge 감소 허용, reset/필수 표본 누락/timeout을 고정 중단 사유로 기록. Redis 설정/데이터 변경 없음. 집계 CPU와 RTT를 요청별 시간으로 혼동하지 않음 |
| 5. VM 전체 회귀·안전성·정리 | source/hash 고정 후 위 변경의 backend/Python/Helm/실제 Collector와 임시 앱 연동을 VM에서 검증 | 실패·중단·cleanup·회복·JWT 비노출 포함. 임시 프로세스/container/volume 정리, 검증 서비스 중지, 단계별 근거·한계 기록 |

이 수락 대상은 Buildx 추가 설치와 준비 코드/문서·VM 내부 이미지 build/검증이다.
Buildx는 VM CLI plugin·디스크 사용을 추가하며 기존 Docker 서비스는 검증 중 명시적으로 시작하고 다시 중지한다.
Mac은 편집/Git/제어/정적 보안 검사, VM은 테스트/mock/build를 맡는다. 기존 VM의 cloud credentials를
Mac에서 복사하지 않고 기존 VM 권한만 사용한다. 공개 원시 SQL/OTLP/운영 로그를 저장하지 않는다.
활성 dev values나 현재 런타임은 이 준비 수락으로 변경하지 않는다.

후속 실제 적용은 별도 계획/수락으로 이미지 push·registry digest 검증→구현 PR→develop 반영/dev rollout→
읽기 전용 idle 관측→5 VU 도구 gate 순서다. 로컬 image ID는 registry 배포 digest와 구분한다.
각 gate를 통과하고 회복을 확인한 뒤 과거 실패 조건의 원인 조사 범위를 다시 검토한다.
최초 timeout 원인 확정 전 증량·1,500 VU·replica/HPA 확대는 보류하며 다중 Pod 안전성 gate를 유지한다.
새 관측의 수집 오버헤드와 LB probe/connector 대기 공백도 남은 한계로 기록한다.

### 새 JAR 이미지 준비 시작 — 2026-10-06

사용자가 위 1~5단계 준비 계획을 수락했다. 공식 Docker APT의 Buildx 0.37.1 설치 성공, VM metadata identity만 사용한 승인 base image manifest HEAD HTTP 200을 확인했다. Mac credentials 복사/IAM 변경은 없다. Dockerfile은 현재 bootJar와 검증된 agent를 포함하도록 변경했다. VM build helper는 Linux amd64로 제한하고 `--load`만 사용하며 이미지 내부 두 SHA를 다시 확인한다. build stdout/stderr는 메모리만 사용하고 고정 실패 분류를 출력한다. source revision/local image ID와 registry digest를 구분하며 임시 context를 finally 제거한다. 코드 회귀/실제 build 결과는 완료 후 별도 기록한다.

### 진단 profile 준비 — 2026-10-06

기존 tools lock의 baseline image/JAR/agent는 rollback 근거로 보존했다. 새 request profile은 이전 VM에서 검증된 JAR SHA와 backend source revision을 기록하지만 registry image는 null(pending)이다. local image ID로 배포를 허용하지 않는다. preflight는 승인 profile의 컨테이너 내부 JAR/agent `sha256sum`을 비교하고 request enablement/중복 env/agent override를 거부한다. queue valueFrom override와 envFrom도 거부하며 queue override 값은 저장하지 않고 이름만 남긴다. Helm request flag 기본 OFF, dev·단일 replica·tracing·정확한 승인 published image가 모두 필요하다. pending profile은 enablement 불가다. 신규 회귀는 VM에서 수행할 예정이며 활성 dev values/런타임은 변경하지 않았다.

### 요청 event·Redis runner 연결 준비 — 2026-10-06

VM에서 새 JAR image local build와 내부 JAR/agent SHA 검증을 통과했다. registry push/digest 발급은
미실행이며 build 후 Docker 서비스는 다시 중지했다. 구현 source는 `608c10e`, app source는 이전
VM 회귀의 `3e5fafe` snapshot과 동일함을 Git diff로 확인했다. registry auth는 VM metadata identity와
repo 밖 임시 Docker config를 사용하고 finally 삭제했다. raw output/credentials는 저장하지 않았다.

요청 event/Redis numeric reader를 GKE observer·runner summary·원격 bridge·session finally에
opt-in 연결했다. stream JSONL의 nonce별 요청 근거와 summary numeric counts를 구분하고 누락/rotation 위험을
고정 실패 code로 남긴다. 관측 실패 시 stage PASS를 거부하되 원래 중단 사유/회복 결과를 보존한다.
[상한·종료·수집 계약](../scripts/load/PHASE7_RUNNER.md#준비-구현-새-이미지요청-eventredis-숫자-관측-2026-10-06-미배포)을 따른다.
VM 전체 회귀/새 이미지 기동/실제 서버 event·Redis 수치 integration 결과는 완료 후 추가한다.
고부하·GKE 적용·replica 증량은 아직 실행하지 않는다. 당시 timeout 원인 확정의 근거로 사용하지 않는다.

### 사전 점검 별칭 우회 차단 — 2026-10-06

전체 회귀 통과 후 preflight 수동 검토에서 `_JAVA_OPTIONS`와
`PHASE7_REQUESTDIAGNOSTICS_ENABLED` 별칭을 통한 JVM 설정/진단 enablement 변경이 누락된 것을 발견했다.
해당 이름은 실행 전 external configuration gate로 거부한다. 원시 env 값은 기록하지 않는다.
실제 GKE에서 우회를 실행한 것은 아니다. 기존 JVM/envFrom/admission override gate를 유지하며
새 regression은 VM 후속 검증에 포함한다.

### Redis 오류 종류와 원격 실패 전달 보강 — 2026-10-06

첫 image fixture는 HTTP/event/trace gate가 PASS였지만 Redis `evalsha.failed_calls` delta 3을 관측했다.
이 숫자만으로 OOM/권한/요청 실패를 구분할 수 없어 INFO errorstats의 고정 prefix와
`total_error_replies`를 reader/summary allowlist에 추가했다. raw Redis error 메시지를 수집하지 않는다.
[Spring script executor](https://docs.spring.io/spring-data/redis/reference/redis/scripting.html)는 cache miss에서
EVALSHA→EVAL fallback을 수행한다. fixture 숫자가 NOSCRIPT인지 확인 전에는 fallback을 원인으로 단정하지 않는다.
[INFO errorstats](https://redis.io/docs/latest/commands/info/) disabled/counter reset/누락을 고정 failure로
남기고 CONFIG 변경은 하지 않는다. 원격 실제 subprocess bridge의 새 metric/reset code 전달과 timeout pending
수치 보존을 회귀에 추가했다. 후속 VM 수치·분류·정리 결과는 검증 완료 후 별도 기록한다.

### Image build 실패 진단 보강 — 2026-10-06

신규 helper의 generic command failure만으로는 다음 실패의 원인을 설명하기 어렵다는 검토 결과에 따라,
build/embedded verify/image inspect/input stage와 numeric returncode/timeout/errno 및 fixed stderr indicators를
추가했다. 원문 stderr/명령 인자/경로/credentials는 출력하지 않는다. VM regression에는 실패 시 CLI 출력의
stage·permission classification·private sentinel 비노출을 추가한다. app/Dockerfile binary 구성은 변경하지 않았다.

### 준비 1~5단계 VM 검증 완료 — 2026-10-06

사용자 수락 범위에서 새 JAR 이미지 구성·진단 profile/preflight·요청 event/Redis observer 연결·VM 검증을
완료했다. 실제 GKE 부하/계정 생성/rollout/image push/PR/IAM/증설은 하지 않았다.
[안전한 검증 근거](evidence/phase7-single-pod/vm-preparation-20261006T061502Z/preparation-summary.json)에
source/archive/artifact SHA·단계별 결과·cleanup 수치를 보관한다. raw stdout/stderr, JUnit XML/HTML,
backend 로그/INFO/OTLP, token CSV는 근거에 포함하지 않았다.

| 검증 | 결과·해석 |
| --- | --- |
| Buildx/registry 읽기 | 공식 APT 0.37.1 설치, VM 기존 identity의 승인 base manifest HTTP 200. 임시 registry config 삭제 |
| local image build | source `608c10e`, local ID `sha256:36459cd14b6adbe4875f21169c3a782b6e1e086bb82a310e22dad8da384d978c`. 내부 JAR/agent SHA 대조 PASS |
| backend 전체 | `5d865e8` source test/bootJar 92개 PASS, 실패/오류/skip 0. 재빌드 JAR SHA가 image JAR SHA와 동일 |
| Python/Helm·remote bridge | 관측 통합 `5488d2c` 전체 107개 PASS, helper/alias 보강 후 최종 `6aebc7b` 전체 108개 PASS, 실패/오류/skip 0. 실제 subprocess/stdin에서 신규 수치·고정 reset code와 cleanup/recovery/비노출 확인 |
| 새 이미지 기동·관측 | 임시 PostgreSQL/Redis와 실제 agent/Collector에서 요청 event/trace 4건 coverage PASS, HTTP status 201 확인 |
| 지연 주입 분류 | 후속 fixture db.acquire 최대 1,243.620 ms, db.query 1,222.921 ms, redis.command 451.017 ms. VM fixture 수치이며 GKE 한계/당시 원인 근거가 아님 |
| Redis failed calls 대조 | evalsha failed_calls delta 3, INFO total_error_replies delta 3, 고정 NOSCRIPT delta 3, EVAL delta 3. HTTP/trace/event gate 모두 PASS |
| 종료 정리 | 컨테이너/volume/Java·Collector 프로세스/registry·image·fixture 임시 디렉터리 모두 0. Docker/socket/containerd inactive·autostart disabled. 검토용 이미지/검증 캐시는 유지 |

새 이미지의 app JAR SHA는 request profile의 값과 같고, agent SHA는 기존 tools lock과 같다.
backend source는 후속 observer 수정에서 변경되지 않아 재회귀에서 동일 artifact SHA를 확인했다.
registry digest는 아직 없으며 candidate image null/pending을 유지한다. 새 profile의 실제 GKE exec/SHA·flag·
INFO 권한·수집 오버헤드/freshness 확인은 배포 후 idle gate에서 수행해야 한다.

이번 임시 Redis에서 오류 prefix 3건은 모두 NOSCRIPT였다. 코드의 `RedisTemplate.execute`와
[Spring script executor의 cache fallback](https://docs.spring.io/spring-data/redis/reference/redis/scripting.html),
EVAL 성공·HTTP 201을 함께 보아 cold script cache fallback과 일치한다고 판단했다.
개별 요청별 Redis error attribution을 수집한 것은 아니며 원래 GKE 1,250 VU timeout에 이 원인을 적용하지 않는다.
이 사례는 failed_calls만으로 장애를 선언하지 않고 error prefix·HTTP/서버 event·trace를 함께 보는 이유다.
[Redis INFO](https://redis.io/docs/latest/commands/info/)의 집계와 개별 요청 경과 시간을 구분한다.

남은 공백은 VM/서버 clock 오차, LB/connector wait, log rotation/수집 상한, 관측 자체의 CPU/exec 오버헤드다.
request 누락을 미도달로 단정하지 않고 stage PASS를 거부한다. 발생기·observer·앱 실패는 고정 component/reason,
숫자·시각·nonce 근거로 구분하고 최초 stop reason 및 별도 recovery 결과를 보존한다.
사용자가 시작한 기존 VM은 조회 시 RUNNING이며 VM 중지를 요청하지 않았다.

다음 수락 대상은 검증한 local image의 registry push/digest 확인→request profile 확정→실제 구현 PR이다.
승인된 digest/소스 확인 이후 별도 dev values·rollout 범위를 검토하고, backend 1 Pod·입장 정책·자원·DB/Redis를
유지해 idle 관측→5 VU 도구 gate→직전 정상 조건 비교→기존 실패 구간 원인 검사 순서로 진행한다.
원인 확정/회복 gate 전에는 1,500 VU·replica/HPA를 실행하지 않는다. 비용 gate 해제는 기존 사용자 지시대로 유지한다.

사전 점검의 최종 검토에서 QueueProperties의 환경 binding 별칭도 범위에 포함했다.
`QUEUE_MAXCONCURRENT`·dot/dash 표기·scheduler flag 등 queue 접두 설정 전체를 차단하며,
request flag의 대소문자/dot/dash/underscore 별칭도 허용하지 않는다. 원시 이름/값 대신 고정 override marker를 남긴다.
현재 dev 선언에는 해당 override가 없으며 실제 GKE에 주입하거나 입장 정책을 변경하지 않았다.

최종 Python/Helm regression은 source `6aebc7b`(archive SHA는 근거 JSON)에 108개 PASS였다. 마지막 변경은 preflight/helper와 해당 회귀에 한정돼 backend/기동 fixture를 불필요하게 반복하지 않았으며 기존 통과 근거와 동일 JAR SHA를 연결했다. 마지막 회귀는 Docker를 시작하지 않았고 종료 후 Java/Collector 프로세스 0, 관련 서비스 inactive를 다시 확인했다. 커밋 전 문서 상대 링크 443개/누락 0, staged Gitleaks 유출 탐지 0 및 공백 검사 PASS를 확인했다. CI/GitGuardian 검증은 push하지 않아 미실행이다.

### Registry 게시 차단·구현 PR 준비 — 2026-10-06

사용자가 검증 이미지 push→digest 확인→request profile 확정→구현 PR 순서를 수락했다.
VM 기존 identity로 local image의 JAR/agent SHA·source label을 다시 확인하고 새 태그
`phase7-observe-608c10e-request-otel2311` 미존재(HTTP 404)를 점검했다.
Docker login은 성공했지만 push는 exit 1로 실패했다. 원시 출력은 메모리에서만 처리하고
[게시 실패 근거](evidence/phase7-single-pod/registry-publication-20261006T141508Z/publication-summary.json)에
시각·단계·종료 코드·고정 오류 indicator·scope/정리 결과만 남겼다.

**확정한 차단 조건:** VM metadata에서 `devstorage.read_only=true`,
`devstorage.read_write=false`, `devstorage.full_control=false`, `cloud-platform=false`를 확인했다.
[Google의 Compute Engine/Artifact Registry 기준](https://docs.cloud.google.com/artifact-registry/docs/access-control#vm)은
storage-ro를 pull 전용으로 정의한다. 현재 VM token은 이미지 게시에 필요한 scope를 충족하지 않는다.
이것은 새 이미지 게시 경로의 문제이며 과거 GKE timeout/앱 capacity 문제와 별개다.
IAM upload 권한의 추가 결함 여부는 독립 검증하지 않았으므로 IAM 오류까지 확정하지 않는다.

첫 오류 분류는 상세 원인을 잡지 못했다. 범위를 넓힌 분류에서 push의 auth/registry/error indicator를
확인했고 metadata scope를 독립 대조했다. 보조 Basic HTTP write probe의 401은 인증 challenge 가능성이
있으며, 후속 challenge parser도 실패했다. 두 probe를 IAM 거부의 증거로 사용하지 않는다.
실패한 push가 registry layer를 일부 남길 가능성은 있으며 게시 manifest/digest 성공을 주장하지 않는다.

임시 Docker 인증 디렉터리는 각 시도 finally에서 삭제하고 Docker/socket/containerd를 inactive로
되돌렸다. VM은 사용자가 시작한 RUNNING 상태로 유지했다. IAM/scope 변경·Mac credential 복사·
배포·계정 생성·GKE 부하·replica/HPA 변경은 수행하지 않았다.
request profile의 `diagnostic_image=null`과 pending 상태 및 기존 dev values를 유지했다.

구현·회귀가 준비된 코드와 게시 blocker는 develop 대상 draft PR로 검토한다. 배포 준비 완료로
전환하거나 merge하지 않는다. 다음은 별도 수락을 받은 게시 경로 확보→동일 artifact 게시/digest 및
내부 SHA 검증→profile 확정이다. 그 뒤 dev values/rollout 승인과 idle→5 VU 도구 gate를 순서대로 수행한다.
기존 VM scope/IAM 확대와 Mac credential 복사는 AGENTS.md가 금지하므로 자동 대안으로 실행하지 않는다.

종료 후 독립 재조회에서도 새 태그 manifest는 HTTP 404였다. 임시 registry config 0, Java/Collector 프로세스 0, Docker/socket/containerd inactive를 확인했다. request profile 확정·새 이미지 dev 적용은 수행하지 않았다.

구현 브랜치를 push하고 develop 대상 [draft PR #98](https://github.com/daven-park/virtual_room_test/pull/98)을 생성했다. 기록 시 develop `b5daaf9`과 충돌이 없고 merge/rollout은 하지 않았다. 최신 revision의 CI/보안 실행 결과는 PR checks와 본문을 따른다. 게시 blocker 해소 전 draft를 유지한다.


### CI 진단 이미지 경로 구현·VM 검증 — 2026-10-06

사용자가 CI 게시 권한 확인→전용 workflow→게시/digest→profile 확정을 수락했다.
기존 CI 계정의 project Artifact Registry writer, 활성 WIF provider의 repository 신뢰 조건과
workloadIdentityUser binding을 읽기 확인했다. IAM/scope/Secret은 변경하지 않았다.
권한 선언 확인을 실제 인증/게시 성공으로 해석하지 않는다.

[CI 게시 계약](PHASE7_IMAGE_PUBLICATION.md)과 source `7b7cd26`에 전용 reusable workflow·수동 기본 OFF
진입점·exact source/JAR/agent gate·독립 registry/pull 검증·실패 checkpoint/finally 정리를 구현했다.
기존 main에는 새 workflow가 없어 직접 dispatch할 수 없으므로 이미 등록된 Build and Push Images의
작업 브랜치에서 호출한다. main 병합/배포를 요구하지 않는다. 진단 concurrency를 분리해 일반 실행을
취소하지 않으며 기존 일반 job·권한·env·push trigger/default concurrency는 보존했다.

[VM 검증 근거](evidence/phase7-single-pod/ci-publication-preparation-20261006T145458Z/validation-summary.json):
CI unit 12개 PASS(실패/오류/skip 0), actionlint 1.7.12 PASS, 정상 pipeline 비교·concurrency 분리 PASS.
첫 VM 검증은 archive extract에서 실패해 테스트를 실행하지 못했다. 해당 Python의 extract filter
인자 미지원(false)을 확인했고 Git archive SHA를 대조한 뒤 경로/파일 타입을 먼저 검사하는 portable
추출로 재검증했다. 첫 실패를 삭제하거나 성공으로 기록하지 않았다.

실제 수동 CI 게시 결과는 후속 기록을 따른다. 아직 새 registry digest/profile 또는 dev 적용 성공을
선언하지 않는다. CI에서 JAR SHA가 다르면 원인을 조사하고 expected/actual hash로 기록한다.


### CI 진단 이미지 게시·digest 확정 — 2026-10-07

[수동 CI run 37483356577](https://github.com/daven-park/virtual_room_test/actions/runs/37483356577)은
source `f3b0566c7561af9df96337ef33d63eb07d43e118`의 진단 경로만 실행해 PASS했다.
일반 changes/metadata/backend/frontend job은 SKIPPED였고 자동 배포/values 변경은 하지 않았다.
[준비 summary](evidence/phase7-single-pod/ci-publication-37483356577/preparation-summary.json)와
[게시 summary](evidence/phase7-single-pod/ci-publication-37483356577/publication-summary.json)에
exact source/artifact·단계·시간·digest·정리 근거를 저장했다.

- 새 태그: `phase7-observe-f3b0566c7561-request-ci-37483356577-1`.
- registry manifest digest: `sha256:f587c2b3ffdbcbca9bba2aae54f3e7c2ae6474c549cc4cd9194897e15b49e442`.
- CI local/config image ID: `sha256:c6e3c295383e52479a96b2fa1cd16eefb2f99037d180c886f959f21f8643c87e`.
- app JAR SHA: `4f772b20c30a9b089fe0b1589e1b2487a63fdb33d76bfd11fe655e831f2bc164`; agent SHA는 기존 tools lock과 같다.

CI는 VM에서 검증한 JAR와 정확히 같은 hash를 재현했다. source label이 현재 CI revision이므로
VM의 과거 local image ID와 새 config ID는 다르다. JAR/agent/base 검증과 source label을 함께 보며
config ID를 registry manifest digest로 사용하지 않는다.
태그 사전 HTTP 404→게시 완료→tag/digest별 manifest body SHA/config 대조→immutable pull→
RepoDigest·내부 SHA·source label·linux/amd64 대조를 모두 통과했다. 별도 SDK registry 조회의 digest도 같았다.

운영 제어기의 첫 SDK 조회는 Docker 형식 `tag@digest`를 CLI 입력으로 사용해 실패했다.
profile은 pending을 유지했고 `repository@digest`로 재조회한 뒤 일치 결과를 확인했다.
게시 실패나 앱 부하 실패로 분류하지 않는다. VM 검증 archive 재추출에서도 기존 비어 있지 않은
Mac index export 폴더는 checkout-index가 덮어쓰기를 거부했다. 새 빈 임시 폴더에 다시 export하고
그 archive SHA로 검증했다. Git 사용자 파일을 덮어쓰거나 실패한 archive를 검증 근거로 채택하지 않았다.

임시 Docker auth 제거와 CI 인증 action post cleanup은 PASS이며 agent는 workflow finally에서 제거했다.
SDK/WIF token·원시 Gradle/Docker/HTTP/inspect 출력·JAR/agent는 Git/CI evidence artifact에 넣지 않았다.
request profile은 `registry-verified-pending-dev-rollout`과 검증한 `tag@digest`/image source로 확정했다.
기존 tools lock rollback·현재 dev image·backend 1·입장 정책·자원·Cloud SQL/Redis는 유지했다.
IAM/scope 확대·Mac credentials 복사·main 병합·dev rollout·계정 생성·GKE 부하·증설은 하지 않았다.

새 profile의 현재 이미지 허용·tag-only 거부·dev OFF·production 거부와 기존 pending fixture를 회귀로
확인한다. 최종 VM/PR 결과는 후속 기록을 따른다. 다음은 구현 PR 검토와 별도 dev values/rollout 수락,
idle 실제 SHA/flag/INFO 권한·clock/freshness/오버헤드 확인→5 VU 도구 gate다.
원래 1,250 VU timeout 원인 확정과 이후 비교/증량은 해당 관측 gate 이후이며 이번 게시 결과로 원인을 주장하지 않는다.

profile 반영 후 VM에서 Phase7 전체 110개와 CI 12개, 총 122개 PASS(실패/오류/skip 0)를 확인했다. 실제 Collector privacy/Helm·새 digest preflight 허용·tag-only/production 거부·pending fixture와 dev OFF 회귀를 포함한다. 종료 후 Java/Collector 프로세스 0, Docker/socket/containerd inactive이며 dev rollout/GKE 부하를 수행하지 않았다. 테스트 코드는 profile 확정 커밋에 포함하고 안전한 최종 summary를 후속 근거로 보관한다.

[최종 profile VM 회귀 summary](evidence/phase7-single-pod/ci-publication-37483356577/profile-validation-summary.json)에 archive SHA·검증한 code revision `db4cc9a`·profile/관련 테스트 파일 SHA·122개 회귀·정리 수치를 연결했다. 이후 문서 근거 추가는 같은 검증 코드에 대한 기록이며 backend/fixture를 불필요하게 반복하지 않았다.

SDK 제어 경로의 추가 읽기 재현에서 `tag@digest` 참조는 exit 1·고정 `NOT_FOUND`로 분류됐다. Docker image 참조와 SDK 조회 참조를 구분하며 digest-only 조회의 정상 일치를 함께 보관했다. 원시 SDK stderr는 저장하지 않았다. VM 소유 임시 전송 archive/control 파일을 정리한 뒤 잔여 0, Java/Collector 0, Docker/socket/containerd inactive를 다시 확인했다. 검토용 source/cache와 사용자가 시작한 RUNNING VM은 유지했다.


### 최종 검토: main 진단 요청의 production 연결 차단 — 2026-10-07

[리뷰 이슈 #99](https://github.com/daven-park/virtual_room_test/issues/99)를 등록했다.
기존 production은 main의 Build and Push Images success workflow_run을 구독한다.
진단 true는 일반 job을 생략하는데 reusable job도 main을 if로 SKIP하면 금지된 요청이 성공 처리되어
production 연결을 만들 수 있는 선언 경로다. 실제 게시 run은 feature 브랜치였고 main/production
진단 실행이나 배포가 발생한 근거는 없다. 이 위험을 live 장애로 기록하지 않는다.

reusable job의 조용한 SKIP을 제거하고 checkout 직후 `validate` 단계에서 event/repo/ref/명시적
승인·Linux·source/run ID/profile 계약을 검사한다. main/자동 이벤트/타 저장소는 cloud 인증 전에
exit 2와 `publication_context_rejected`로 실패하며 정상 feature는 허용한다. context summary는
preparation/publication과 분리하므로 guard PASS를 게시 PASS로 상속하지 않는다.
production workflow/일반 main job·권한·기본 concurrency는 변경하지 않는다.
새 guard의 CLI 거부/허용·무인증 회귀와 workflow 문법/순서를 VM에서 확인한 뒤 PR에 반영한다.
기존 feature CI 게시 이미지/digest/JAR 검증 결과는 유효하며 guard 변경으로 이미지를 다시 게시하지 않는다.

[main guard VM 검증](evidence/phase7-single-pod/ci-publication-37483356577/main-guard-validation-summary.json)은 CI 13개 PASS(실패/오류/skip 0), actionlint PASS, 정상 pipeline 보존·context 인증 전 순서·SKIP 대신 실패를 확인했다. main production을 실제 실행해 검증한 것은 아니며 dry CLI/선언 검증이다. 기존 Phase7 110개/Collector·Helm/게시 이미지 근거와 guard의 새 코드 SHA를 구분해 연결한다.

## 2026-10-07 Argo CD 접속 시 관리 API timeout 재발

사용자가 Argo CD port-forward 중 `memcache.go:265`의 API group 조회 timeout을 보고했다.
GKE public management endpoint 응답을 기다리다가 실패한 것으로, Argo CD 인증·서비스 연결 전에
중단된 사건이다. 원시 오류·현재 IP·기존 CIDR은 Git에 저장하지 않는다.

읽기 전용 조사 결과:

- Cloud SDK의 cluster describe 성공, 클러스터 상태 RUNNING.
- master authorized networks 활성화, 기존 IPv4 `/32` 허용 항목 2개.
- 현재 Mac 공인 IP는 두 항목 모두에 포함되지 않음.
- 명시적 dev context·request timeout 10초의 Kubernetes `/version` 조회는 exit 1,
  `Client.Timeout exceeded while awaiting headers`로 실패.

관리 API 허용 목록과 현재 접속 IP의 불일치를 확인했다. 2026-10-04 동일 유형의 복구 이력이
있으나 당시 허용 IP와 현재 IP는 다르다. 이번 점검으로 앱 장애·Pod 재시작·Argo sync 상태를
판정하지 않으며, 과거 1,250 VU 실패 원인과도 구분한다.

복구안은 변경 직전 허용 목록을 재조회하여 기존 항목을 보존하고 현재 Mac IPv4 `/32`만 추가하는
것이다. 네트워크 변경 실행 전 범위를 확인한다. Terraform apply·전체 인터넷 허용·IAM/scope 확대·
앱 rollout·부하·replica/HPA 변경은 이 복구안에 포함하지 않는다.
복구 후 management API `/version` → Argo server/Pod 상태 → localhost port-forward 접속을
순서대로 검증한다. 실제 적용·접속 복구는 아직 미실행이다.

### 사용자 승인 후 접속 복구

사용자가 현재 IP 추가를 승인했다. 변경 직전 허용 목록을 재조회하고 기존 2개를 유지하여
현재 Mac IPv4 `/32` 한 개를 추가했다. update exit 0, 후속 describe에서 RUNNING·허용 항목 3개·
현재 IP 포함·기존 항목 보존을 확인했다. IP/CIDR 원문과 인증정보는 근거에 넣지 않았다.

- 명시적 dev context의 Kubernetes `/version` 조회 exit 0.
- Argo CD Pod 4개 모두 Running/Ready, restart 합계 0.
- echo-dev·virtual-room-dev 모두 Synced/Healthy, revision `b5daaf9d8eb9aaea17da6d90e5feb67e1566ba86`.
- loopback `127.0.0.1:8081` port-forward 기동, `https://localhost:8081` HTTP 200.
  사용자 관리 화면 접속을 위해 포트포워딩을 유지한다. 로그인 자체는 검증하지 않았다.

[복구 근거](evidence/phase7-single-pod/20261007-control-plane-access/access-restored.json)를 보관했다.
이번 변경은 관리 API 접속 복구이며 앱 rollout·부하·Terraform apply·IAM/scope 확대·replica/HPA 변경은
수행하지 않았다. 후속 인프라 변경 시 실제 허용 목록과 비공개 admin_cidrs를 대조해 새 항목을 보존해야 한다.
다음 작업은 기존 구현 PR 검토와 dev values 준비 순서를 유지한다.

## 2026-10-07 별도 dev values PR 준비 완료

사용자 수락 후 Orca 후속 워크트리 `phase7-request-dev-values`를 만들고 선행 구현을 로컬로
포함하여 exact image와 request flag ON을 준비했다. [Draft PR #101](https://github.com/daven-park/virtual_room_test/pull/101)은
#98 브랜치를 base로 후속 변경만 검토하며, #98 develop 반영 이후 base 전환·최종 CI 재검증이 필요하다.
#101을 #98 브랜치에 먼저 병합하지 않는다. 이번 작업에서 두 PR의 실제 merge·rollout·부하는 수행하지 않았다.

VM의 code `5ddbf6c`은 Phase7 111개·CI 13개 PASS, 실패/오류/skip 0이다. Helm lint와
렌더 변경 두 경로(image·request flag), production/replica2/tag-only/tracingOFF 거부,
기존 image·requestOFF rollback 선언 일치를 확인했다. 전송 임시 파일 잔여 0,
Java/Collector 0·Docker/socket/containerd inactive, 사용자 VM RUNNING 유지를 확인했다.
근거·적용 순서는 후속 PR의 docs/PHASE7_REQUEST_DEV_ROLLOUT.md와 안전한 VM summary를 따른다.

#98의 최신 remote head `457fdfe`는 GitHub 검사 7개 모두 PASS다. #98도 request false 환경변수를
Pod template에 추가하므로 develop 병합 시 기존 이미지로 Pod 교체가 발생할 수 있음을 PR에 명시했다.
관측 코드 검증·values 준비 성공을 최초 1250 VU timeout·당시500 원인 해결로 해석하지 않는다.
후속 head `4589d71`의 [수동 GitHub safety run](https://github.com/daven-park/virtual_room_test/actions/runs/37562312676)은
documents·phase7-runner·secrets·infrastructure 4개 모두 PASS이며 GitGuardian도 PASS다.
feature base PR은 develop/main pull_request CI 대상이 아니므로 수동 safety run을 실행했다.
backend source는 후속에서 변경하지 않았으며 #101 base 전환 후 최종 CI는 별도 확인한다.

## 2026-10-07 사용자 #98 병합 후 확인

#98은 develop `66a737c`에 병합됐고 정상 Argo refresh 이후 실제 반영을 확인했다.
초기 03:09:22 UTC Recreate 교체 샘플은 backend Ready0·health/공연API502였으며,
03:11:00 UTC에는 두 앱 Synced/Healthy·backend Ready1/1·새UID·restart0·공개세경로200으로 회복했다.
기존 이미지·request false·750m/768Mi·HPA0·frontend UID 유지를 확인했다.
앱 시작 92.726초와 NEG 준비 이벤트를 기록했으나 정확한 전체 outage duration은 미측정이다.

첫 외부 readiness 조회는 Ingress의 frontend HTML 경로를 호출한 점검기 오류였다.
JSONDecodeError를 backend readiness 장애로 해석하지 않고 Kubernetes Ready 조건으로 정정했다.
초기 샘플·고정 시작 진단·최종 회복 근거는 후속 #101 브랜치의
docs/evidence/phase7-single-pod/dev-values-retarget-20261007/에 보존한다. 원시 로그는 저장하지 않았다.

#101 base는 develop으로 전환하고 충돌 없이 통합했다. code `7966d04` VM Helm6개·lint·두경로diff·
rollback 일치·기존 검증 파일 SHA 보존을 확인했다. 새 profile 적용·부하는 미실행이며,
최신 head `594cd5a`의 PR 검사 결과를 확인한 뒤 별도 적용 승인·idle/5 VU gate 순서를 따른다.

최신 head `594cd5a`의 GitHub [build](https://github.com/daven-park/virtual_room_test/actions/runs/37565763800)·
[safety](https://github.com/daven-park/virtual_room_test/actions/runs/37565763821) 및 GitGuardian 총 7개 검사가
모두 PASS다. #101 base develop·MERGEABLE·OPEN을 확인하고 검증 결과를 PR 본문에 반영했다.
다음은 별도 values 적용 승인이다. #101 merge·새 profile 적용·부하는 아직 수행하지 않았다.

## 2026-10-07 요청 진단 dev values 준비·회귀

사용자 수락 후 별도 values 브랜치에서 게시된 exact image와 request flag ON을 준비했다.
기존 Helm 테스트는 dev OFF를 가정하므로 chart 기본값 OFF·dev 명시적 ON을 구분하고,
tracing rollback fixture에는 request OFF를 명시했다. 이 가정 차이는 배포 장애로 기록하지 않는다.

VM Phase7 111개·CI 13개 PASS(실패/오류/skip 0), Helm lint·렌더 diff 두 경로·거부 gate·
기존 선언 rollback 일치를 확인했다. [적용 준비와 근거](PHASE7_REQUEST_DEV_ROLLOUT.md)를 따른다.
실제 dev 읽기 점검은 기존 image·backend 1 Pod·기존 자원을 확인했으며 merge·rollout·부하는 하지 않았다.
최초 timeout·당시 500 원인 미확정 상태를 유지한다. 다음은 #98 및 후속 values PR 검토다.

## 2026-10-07 PR #98 병합 반영과 PR #101 develop 전환

사용자가 #98을 병합했다. GitHub merge revision은 `66a737cfcf690c1f7a1236e7d3ed9ae522285526`이며,
최초 Argo 조회는 기존 `b5daaf9`의 Synced/Healthy였다. 정상 refresh를 요청하고 실제 develop revision
반영을 확인했다. manual sync·#101 병합·계정 생성·부하는 수행하지 않았다.

### Recreate 전환 중 공개 API 502

기존 이미지에 request flag false가 Pod template으로 추가되어 backend가 Recreate로 교체됐다.
03:09:22 UTC sample은 Ready 0, health·공연 API 502이며 frontend는 200이었다.
이 샘플을 삭제하거나 최종 성공으로 덮어쓰지 않는다.
[초기 확인](evidence/phase7-single-pod/dev-values-retarget-20261007/post-pr98-initial-check.json)을 보존한다.

첫 점검은 외부 `/actuator/health/readiness`도 조회해 JSONDecodeError가 발생했다.
Ingress는 `/actuator/health`만 Exact로 backend에 공개하고 그 하위 경로는 frontend로 라우팅한다.
재조회에서 해당 readiness URL의 HTTP 200·text/html을 확인했다. 이것은 점검 경로 오류이며
실제 backend readiness 오류로 분류하지 않는다. 이후 Kubernetes Pod Ready 조건을 사용했다.

backend log tail 200개에서 앱 시작 92.726초·Hikari/Tomcat 시작 완료·ERROR line 0을 확인했고,
Pod 생성 event 03:08:04 UTC, NEG Ready event 03:10:20 UTC를 확인했다.
원시 로그·event 메시지는 저장하지 않으며 [고정 진단](evidence/phase7-single-pod/dev-values-retarget-20261007/startup-diagnostics.json)만 보관한다.
이 시작 시간은 전체 외부 중단 시간과 같지 않다. 정확한 전체 outage duration은 미측정이다.

03:11:00 UTC [최종 확인](evidence/phase7-single-pod/dev-values-retarget-20261007/post-pr98-dev-check.json)은
두 앱 develop `66a737c` Synced/Healthy, backend Ready 1/1·컨테이너 restart 0·새 UID,
frontend UID 유지, 기존 image·request false·750m/768Mi·HPA 0, health UP·공개 세 경로 200이다.
전환 중 비가용 샘플과 최종 회복을 구분하며 기존 1250 VU 실패 원인의 근거로 사용하지 않는다.

### 후속 PR 기준 전환·VM 재검증

#101 base를 develop으로 전환하고 origin/develop을 충돌 없이 통합했다. 런타임·테스트 파일은
이전 검증과 동일 SHA이며 image/flag 두 경로 외 manifest 차이가 없음을 다시 확인했다.
code `7966d04`의 VM Helm 테스트 6개·lint·rollback 일치가 PASS, 실패/오류/skip 0이다.
[재검증 근거](evidence/phase7-single-pod/dev-values-retarget-20261007/validation-summary.json)를 따른다.
이전 전체 VM 111개·CI13개 근거와 이번 Helm 6개 검증을 동일 실행으로 합산하지 않는다.

최종 PR CI·보안 검사를 확인한 후 #101의 별도 적용 승인을 받는다. 값이 develop에 반영되면
새 JAR 이미지와 request ON으로 Recreate 교체된다. 이후 idle·5 VU 도구 gate를 먼저 확인하고
실패·관측 누락·회복 미통과 시 중단·기록한다. 실제 새 profile 적용과 부하는 아직 미실행이다.


## 2026-10-07 PR #101 실제 적용과 idle 준비 판정

#101 병합으로 dev 새 request image와 flag ON을 확인했고 idle·VM runner 준비를 완료했다.
[실제 적용·수치·다음 gate](PHASE7_REQUEST_DEV_ROLLOUT.md#2026-10-07-실제-dev-적용과-idle-준비-완료)를 따른다.
첫 Hikari active=0 임시 기준의 false와 remote subprocess 실패는 삭제하지 않았다. 문서 기준
baseline+1 재확인과 substring worker 검사 자체 오탐 재현을 별도 근거로 보존했다.
Redis lifetime 오류와 이번 interval 증가 0, lazy Collector counter UNKNOWN을 구분한다.
이는 준비 판정·제어 도구의 문제이며 서비스 capacity 실패나 과거 timeout/500의 원인 확정이 아니다.
새 계정/부하는 시작하지 않았고 준비 manifest는 실행 승인/계정 참조가 비어 실행 gate를 통과하지 않는다.


## 2026-10-07 새 request profile 실제 5 VU 도구 검증·회복 PASS

새 profile의 VM 5 VU는 관측 실패 없이 측정·cleanup·회복을 통과했다.
[구체 수치·요청별 근거·제약](PHASE7_REQUEST_DEV_ROLLOUT.md#2026-10-07-새-request-profile-vm-5-vu-도구-gate-pass)을 따른다.
회복 초기 false는 SQL 표본이 부하 종료 이전이었던 조건이며 나머지 actual/limit은 통과했다.
최종 종료 이후 SQL sample과 회복 PASS를 기록하고 이 대기를 오류로 분류하지 않는다.
summary 선두 event 제외와 전체 JSONL 보존, lazy exporter 실패 counter UNKNOWN,
Collector RSS/보조 container usage의 서로 다른 수치도 함께 보존한다.
이번 server event는 CREATED/attempt1이며 이전 경합이나 timeout/500은 재현되지 않았다.
따라서 #96을 종료하거나 성공만으로 원인 해결을 선언하지 않는다. 다음 진단 재시험은 별도 수락 범위다.

## 2026-10-08 새 profile 1250 VU — Redis timeout 직접 경로 확인

### 문제와 사용자 영향

승인된 단일 Pod 진단이 초기 동시 enter에서503과 응답 지연을 일으켜 본 측정 전에 중단됐다.
응답이 유실된 계정은 서버에 세션이 남았을 수 있어 정상적인 신규 부하를 멈추고 계정별 정리를
진행했다. stop의 `cleanup_failed`만 읽으면 최초 실패가 exit였는지 알 수 없으므로 실제 첫
operation·status·nonce를 대조했다. [최초 요청 증거](evidence/phase7-single-pod/phase7-20261008T025130Z-request-1250/first-failure.json)를 보존한다.

### 확인한 직접 원인과 남은 가설

client enter503·LB backend503·server BEGIN/END503·약3.1초 Redis span을 연결했고,
같은 thread의 nonce BEGIN~END 사이 warning이 JWT revocation Redis command timeout임을 확인했다.
인증 필터는 DataAccessException에서 fail-closed503을 반환하며 이 요청은 DB/controller 입장에
도달하지 않았다. 서버 enter503 전체는 JWT Redis 조회86·controller Redis54의 timeout으로
구분된다. 원시 warning은 저장하지 않고 fixed code와 숫자만 남겼다.

Tomcat200/200·GC 최대2.201초·CPU 압력은 앱 측 병목 가설을 지지한다. Redis INFO 오류 증가0,
Hikari pending/timeout0, LB backend 선택 실패0도 기록했다. 이 표본으로 Redis 서버의 순간 stall이나
네트워크·JVM scheduling 중 하나를 exclusive root cause로 확정하지 않는다. 과거 #96의 live
atomic-create 결과와 이번 timeout도 다른 사건으로 보존하며 #96은OPEN을 유지한다.

### 정리·관측 도구가 드러낸 추가 문제

기존 uncertain-enter recovery가 최대VU수의 동시 재조회로 추가enter를 만들었고 정리 중 지연과
Collector 저장량이 증가했다. 소스/수치의 연결은 확인했으나 bounded cleanup의 개선 효과는
아직 비교하지 않았다. 저장 상한 gate는 recovery 통과를 막았으며 후속 service health 정상으로
원래 FAIL을 바꾸지 않는다. 정리 pending/uncertain0·session deletion 검증과 별도 메모리 criterion
초과도 각각 기록했다. 추가부하나 replica/HPA 변경은 없었다.

whole backend로그 회수의2MiB 초과 거부와 whole trace contract_error2회를 보존했다.
bounded first-window code 수집과 후속 strict trace reader로 증거를 회수했지만 처음 trace reader
오류의 구체 원인은UNKNOWN이다. 최종 모든 nonce의 event/trace/LB와 전체Collector span이
일치해 이번 storage 위험을 실제 trace 유실로 단정하지 않는다.

### 기술 선택 근거와 다음 검증

요청 nonce로 client/LB/server를 연결하니 “부하 실패”를 인증 Redis timeout으로 좁힐 수 있었다.
DB pool 확대나 Pod 증설 전에 실패 경로·정리 재부하·계측 상한을 확인해야 하는 근거다.
다음 구현 후보는 recovery 동시성/속도 제한·직접 고정 failure code·점진 trace 회수·GC/Lettuce
시간 구간 관측이다. VM mock/회귀·소규모 도구 gate 이후 수락된 용량 재시험을 진행하고,
다중 Pod 안전성 gate 이후 확장 효과를 비교한다. 후보 구현·배포·효과는 아직 미검증이다.
[실험 조건·수치·회복 actual/limit·후속 범위](PHASE7_REQUEST_DEV_ROLLOUT.md#2026-10-08-새-request-profile-1250-vu-진단-중단)를 따른다.

## 2026-10-12 정리 재시도가 만드는 추가 부하 — 제어 구현과 VM 검증

이전1,250 VU 실험은 enter 응답 유실 계정의 세션을 찾기 위해 최대VU수만큼 동시에 재입장했다.
정리 중 추가enter5,878건·대량transport실패·trace 증가가 발생해 복구가 서비스 압력을 키울 수
있음을 확인했다. 최초 JWT Redis timeout의 근본 원인과 이 후속 현상은 구분한다.

사용자 수락 후 전체 정리 HTTP에 공통 동시성/속도 제어를 적용하고, 계정별 cap/backoff와
finally/recovery 공유 deadline을 구현했다. 일정량의 작업만 제출해 정리 중 관측도 지속한다.
기준은 [bounded-cleanup-v1](../scripts/load/PHASE7_RUNNER.md#bounded-cleanup-v1--2026-10-12)이다.
snapshot404 확인 전에는 ledger를 지우지 않으며 cap/deadline 소진·잔여 계정은 recoveryFAIL로 남긴다.

기존 VM에서 최종121개 회귀와 기본policy1,250개 정상 fake-transport 정리를 통과했다.
공통HTTP제한은 중단 직후32개 finally worker와 retry 경로를 각각 검증했다. 정상 mock 정리는
155.033초에 끝났지만1ms fake 응답 조건이므로 실제 장애 회복의 개선율로 비교하지 않는다.
서버503 직접코드·trace 저장/회수·GC/Lettuce 관측은 후속이다. 실제 재부하·배포·확장은 없다.
[소스·도구·실행·정리·한계](evidence/phase7-single-pod/cleanup-policy-validation-20261012/README.md)를 따른다.

이 사례는 장애 복구 자체에도 동시성·속도·시도 budget과 관측이 필요한 이유를 설명한다.
VM mock 검증은 실제 Redis outage 개선 효과·새 profile capacity·Pod 증설 효과를 대신하지 않는다.


## 2026-10-12 실패 원인 연결과 점진 trace 회수 보완

10-08 최초 JWT Redis timeout→503은 thread warning을 수동 대조해야 했고, 종료 후 전체 trace
회수에서는 Collector 저장 위험과 parser 실패 원인을 분리하기 어려웠다. 사용자가
[계획](PHASE7_DIAGNOSTIC_IMPLEMENTATION_PLAN.md)을 수락한 뒤 고정 source/code FAILURE와
최초 stop nonce를 연결했다. 예외 메시지에 Redis가 있다는 이유로 Redis 원인으로 분류하지 않는다.
최초 reason/trigger는 고정하고 후속 corroboration으로 대조한다. 503 매핑 이후 응답 쓰기 예외는
END 0/THREW로 남기며 실제 503 수신이나 Redis 서버 장애로 단정하지 않는다.

점진 회수는 file identity/offset/partial tail을 추적한다. 완성 line의 strict allowlist,
동일 중복 제거·충돌 FAIL, 배치 간 parent와 최종 coverage/필수 역할·counter delta를 검사한다.
읽기·집계·로그 시간도 budget에 포함한다. 읽기/저장 위험/부하/회복 판정은 분리하고,
Collector health 실패도 읽을 수 있는 trace의 최종 flush를 막지 않는다.
실패는 고정 code·시각·단계·예외형·검토한 source 위치·숫자로 기록한다.
raw warning/OTLP/SQL/JWT/Redis 키는 Git에 저장하지 않는다.

[backend/bootJar·Phase7 회귀·IO mock와 정리 근거](evidence/phase7-single-pod/diagnostic-validation-20261012/README.md)를
확인했다. 테스트 harness의 anonymous volume 정리 누락도 발견해 생성 시각·fixture 흔적·사용 여부를
확인한 뒤 소유 fixture만 정리했다. 실제 GKE 네트워크 수집 overhead·새 로그 배포·새 부하는
미실행이고 SDK loss는 UNKNOWN이다. 20MiB 위험 gate, 과거 FAIL과 #96 UNKNOWN을 보존한다.
다음은 새 image/VM source 적용 계획 수락과 idle/5 VU gate다.


## 2026-10-12 게시 후보 분리·VM timeout 연결 확인

활성 profile을 새 JAR로 먼저 바꾸면 기존 dev artifact 비교가 어긋나는 연결 문제를 코드에서 확인했다.
게시 후보를 분리하고 인증 전 근거·source/hash 검증과 준비 이후 candidate 변경 거부를 추가했다.
[VM 전체 회귀·실제 이미지·격리 fixture 근거](evidence/phase7-single-pod/publication-candidate-validation-20261012/README.md)를 남겼다.

실제 VM 임시 Redis 지연에서 JWT timeout503의 FAILURE nonce와 client status를 대조하고 복구/세션 삭제를
확인했다. 초기 fixture의 전체 로그 ERROR 검색을 agent 오류로 오해할 수 있어 fixed logger/type 분류로
보완했다. 최종 tail에는 scheduled-task ERROR1·Redis timeout 타입, agent/미분류 header0이 관측됐다.
원문은 보관하지 않는다. 이는 제어된 VM fixture 결과이며 기존 GKE 실패의 exclusive 원인 확정이 아니다.
현재 active profile/values/Helm 렌더는 그대로이며 다음은 구현 PR/CI 게시·별도 적용·idle/5VU다.

## 2026-10-13 정리·최초 실패·점진 회수 구현의 이미지 게시

1,250 VU 실패 후 준비한 bounded cleanup·고정 실패 코드/stop 연결·trace 점진 회수 구현을
[Draft PR #102](https://github.com/daven-park/virtual_room_test/pull/102)에 포함했다. 후보/활성 profile 분리 후
기존 VM 검증 JAR을 CI에서 동일 SHA로 재현했고 새 이미지의 게시/manifest/pull/내부 SHA와 인증 정리를
통과했다. [실행·보안·한계 근거](evidence/phase7-single-pod/ci-publication-38269001485/README.md)를 남겼다.
새 진단 방식의 VM fixture/CI artifact 검증이며 실제 GKE에 아직 적용하지 않았다. 기존 실패의 exclusive
원인과 #96 UNKNOWN을 유지한다. 다음은 구현 PR 검토/병합→별도 values/runner 준비→idle/5VU다.

## 2026-10-14 새 image/profile dev values와 ON 복구 준비

#102 develop 병합 후 CI 검증된 새 digest와 profile의 source/JAR을 같은 두 파일 변경으로 준비했다.
이전 request ON 복구 기준을 따로 보존하고 VM에서33개 회귀·image1경로 diff·5개 금지 조합·rollback 일치를 확인했다.
[준비·실제 이전 artifact·runner mismatch 근거](evidence/phase7-single-pod/diagnostic-values-preparation-20261014/README.md)를 따른다.
현재 실제 runner에는 tracing3개 파일이 없고12개 기대 source 중3개만 일치하므로 계정/부하 전 source 반영·
전체 handshake가 필요하다. guard를 우회하거나 기존 디렉터리를 이번에 변경하지 않았다.
이번 준비는 실제 GKE 장애 원인 확정이나 배포/성능 개선 검증이 아니다.

## 2026-10-14 새 Pod의 trace 파일 최초 미생성과 idle 진단

새 image 적용 후 앱/queue/DB/Redis idle은 정상이나 sampled 요청 이전에는 파일이 없어 stat/dd gate가 미완료였다.
agent parentbased_always_off 선언을 확인하고 읽기 전용 공연GET1건에 sampled parent를 전달하여7span·2027bytes 파일과
stat/dd·UID를 확인했다. guard/표본 시각을 완화하지 않고 재idle을 통과했다. [최초/재점검·시작 경고·복구 근거](evidence/phase7-single-pod/request-dev-rollout-20261014/README.md)를 보존했다.
파일 생성 확인은 lifecycle coverage/FAILURE/SDK loss의 증명이 아니며5VU 도구 gate가 뒤따른다.

## 2026-10-14 새profile VM5VU 도구 gate와 종료 후 DB 표본

새image/runner와 idle확인 후5VU 한 단계의846개 입장/span7283개·점진74회 회수·정리/회복을 통과했다.
회복 중 서비스 health/잔여0·자원/연결 actual/limit은 통과했으나 DB 표본이 종료 이전이라 기다렸다.
실제 종료 이후 표본 확인 뒤에만 recovery PASS로 기록했고 기준을 완화하거나 이전 표본 시각을 바꾸지 않았다.
[수치·최종checks·전체로그·계정 보존](evidence/phase7-single-pod/phase7-20261014T020200Z-newdiag-probe/README.md)를 따른다.
오류0이라 FAILURE/stop 원인은 live 미관측이며 SDK loss UNKNOWN·과거1250FAIL/#96·고부하 관측 공백을 보존한다.

## 2026-10-14 고부하 원인 관측 후보·rotation guard 보완

**문제:** 실제1250VU의 JWT Redis timeout→503은 알지만 GC·loop·server 지연의 요청 구간 대조가 부족했고,
기존 trace 회수는 저장량을 줄이지 않았다. code 검토/VM fixture에서 pinned Collector0.159.0의
`-size.jsonl` backup을 기존 reader가 허용하지 않는 문제도 발견했다.

**해결:** GC pause/cycle 수치·Lettuce native first/full·기존 loop probe를 기본 OFF로 준비하고,
정제 row/60초 window·고정 오류 code·fsync/reopen ACK·source/nonce/identity fence를 추가했다.
명명 계약은 timberjack1.4.6 소스와 실제 rotation으로 확인하고 fixed size suffix만 보완했다.
삭제는 VM 소유 임시 writer 종료 확인 후 리허설만 제공한다.

**검증:** backend102/runner·CI187·실제 GC/Redis·Boot+agent의 요청6개/6개·span48개,
Collector backup2개/80896 durable span·active 유지/재실행/정리를 검증했다.
[소유 Testcontainers 잔류·fixture 연결 deadline/잘못된 reader key의 원래 FAIL, 수정과 수치](evidence/phase7-single-pod/numeric-retention-validation-20261014/README.md)를 보존한다.
이는 관측·보관 도구의 VM 검증이며 실제1250VU exclusive cause/최신 profile1000VU·확장 성과는 미확정이다.
live numeric fetch/JFR image/mount·동시 reclaim·dev 적용안 검토가 다음이다.

## 2026-10-15 Cloud Monitoring 사전 관측의 TLS 검증 실패

문제: #109 병합 후 Argo/Pod·VM runner는 정상이었지만 환경 사전 점검이 URLError로 실패했다.
경로별 진단으로 Cloud Monitoring HTTPS의 SSLCertVerificationError/verify code20을 확인했다.
원인: 이번 PATH 기본 Python3.9.1은 기본 CA file 없음·trust store0이었다. 이전 세션과 PATH 선택이 달라진 이유는 미확정이다.
조치: 기존 설치된 정상CA Python3.14.5(CA188개)를 controller 경로로 명시하고 인증서 검증을 유지했다.
결과: 같은 Cloud SQL 지표 수집과 UP/API200·queue0·Hikari pending/timeouts0을 확인했다.
새 부하/계정 생성·CA 설치·전역PATH 변경·IAM/DB 권한 변경은 수행하지 않았다.

[최초 FAIL·원인 대조·재검증·진단 파일 재사용 기록 한계](evidence/phase7-single-pod/numeric-c4-plan-readiness-20261015/README.md)를 보존한다.
가벼운 read-only 준비 성공을 idle/5VU/capacity PASS로 이월하지 않는다.
후속 실행은 [C4 계획](PHASE7_NUMERIC_C4_EXECUTION_PLAN.md)의 수락 범위를 따른다.

## 2026-10-15 C4 VM5VU: request snapshot 범위 단절로 관측 중단

문제: numeric profile의 idle gate는 통과했으나, VM5VU는128.135초에
`observer_requests_request_event_coverage_incomplete`로 중단했다. 오류율0%·부분 p95약44.13ms·
restart/OOM0인 상태에서 request BEGIN/END10건이 누락됐다. 예정300초 측정은68.468초만 수행했다.

원인 근거: 누락 요청은01:28:41.409~44.841Z에 시작했지만 현재 kubectl log의 첫 시각은
01:28:45.668Z였다.493699bytes로2MiB 상한 미만이었고, 기존 Cloud Logging에서 같은 nonce의
BEGIN10/END10·RETURNED201과 http.request10개/총86span을 회수했다. 직접 원인은
주기적 snapshot의 노출 범위가 이동하는 사이 놓친 request event다. 최신 파일만 읽는
[Kubernetes log 회전 동작](https://kubernetes.io/docs/concepts/cluster-administration/logging/#log-rotation)과 일치한다.
node의 회전파일/inode·설정값은 직접 조회하지 않았다. backend 미처리나 Pod capacity 실패로 해석하지 않는다.

복구·결과:296enter/296정리 확인·pending/uncertain0이지만 원래 증거 누락이 남아 회복 gate는FAIL이다.
사후296/296 로그 결합으로 원래FAIL을 바꾸지 않았다. 종료 후 UP/API200·queue0·restart/OOM0·
Cloud SQL pool/종료후표본·VM worker0/17개SHA·임시JWT 정리를 별도로 확인했다. 부하 재시도·증량은 없다.

기술 선택: 실시간 관측은 identity-fenced bounded follow와 known nonce completeness로 보완하고,
Cloud Logging은 출처·시각을 구분한 사후 회수 근거로 사용한다. grace/byte cap을 늘려 누락을 숨기지 않는다.
[실제 전체 근거](evidence/phase7-single-pod/phase7-20261015T012230Z-numeric-c4/README.md)와
[bug #110/다음 구현 계획](PHASE7_REQUEST_EVENT_STREAM_PLAN.md)을 따른다. #108과 원래1250VU 단독 원인은 별도로 남아 있다.

## 2026-10-15 C4R1: JFR 물리 repository 상한 초과

- 문제: 새 request 수집을 적용한 VM5VU가 `numeric_producer_repository`→`observation_failed`로 중단했다. 원래 회복300초/최종evidence도FAIL이었다.
- 확인: [producer 최초 실패 heartbeat·파일 metadata·원래 JSONL/수치](evidence/phase7-single-pod/phase7-20261015T044738Z-request-c4r1/README.md)를 대조해16,799,855bytes >16,777,216bytes에서 fail/close한 코드 경로를 확인했다. maxAge60초/maxSize8MiB가 실제 물리 예산을 유지하지 못했으며 정확한chunk 보관/해제 조건은 VM 재현 대상이다.
- 처리: 자동 재시도/threshold 완화·rawJFR 수집/파일 삭제·Pod 재시작 없이 run639건 정리·임시JWT/worker0를 확인했다. 종료 후 앱/API/queue 정상과 원래FAIL을 분리했다. request639/639·trace5,522span coverage는 독립 확인했다.
- 다음: [#112 JFR 보완 계획](PHASE7_JFR_REPOSITORY_REMEDIATION_PLAN.md) 수락 후 동일 JDK VM 재현·고정 예산/실패 진단 수정·회귀가 필요하다. #108/기존1250VU 원인 UNKNOWN·capacity 미확정은 유지한다.


## 2026-10-15 #112: JFR 보관/최초 실패 보완 VM 검증

- 문제: C4R1의 numeric 관측 중단을 Pod capacity 실패로 오인하지 않도록 관측기 자체의 저장량 문제를 분리했다.
- 재현: 기존 VM의 선택3 event fixture에서 논리8MiB/60초 정책만으로16MiB 파일 합계 초과를 재현했다.
- 조치: 작은 JVM chunk를 요구하는 producer와 profile3 계약, 기존 profile2 렌더 호환,
  strict 실패 heartbeat/정상 pending prefix·sink 성공 sequence·독립 최종 집계를 구현했다.
- 검증: [최초 실패·회귀·실제 JFR 보관/지연 실패·종료 근거](evidence/phase7-single-pod/jfr-repository-remediation-20261015/README.md)를 따른다.
  소스/VM 검증 완료이며 실제 dev 관측 복구·1000VU 달성은 아니다. dev JRE patch/Boot+agent 검증은 후속 범위다.
- 다음: [이미지 검증·검토 준비 제안](PHASE7_JFR_REPOSITORY_REMEDIATION_PLAN.md)을 따르고,
  #108의 기존 trace 보존 gate와 원래 capacity/1250VU 단독 원인 UNKNOWN은 유지한다.


## 2026-10-15 #112 후속: 동일 JRE 이미지·게시 후보 검증

소스/JFR fixture와 dev JRE patch 차이를 해소하기 위해 기존 VM에서 같은 base/agent의 격리 앱을 실행했다.
metadata JVM의 agent/JFR 환경 옵션 상속을 제거하고 JRE 파일 SHA를 dev와 대조했다.
OFF/ON·전체 backend/runner 회귀와 새 후보·게시 guard 결과는
[전체 근거와 오류·정리 기록](evidence/phase7-single-pod/jfr-image-validation-20261015/README.md)을 따른다.
종료 후 trace metadata 최초 조회 실패는 상세 stderr 미회수로 원인UNKNOWN이며 원래 budget 재조회 성공으로 원래 FAIL을 덮어쓰지 않는다.
실제 dev/runner 적용·관측 회복·capacity는 이번 VM PASS와 구분한다.

## 2026-10-15 #112 후속: profile3 이미지 CI 게시 검증

JFR 보완을 dev와 같은 JRE/agent의 실제 배포 후보로 연결하기 위해 #113 병합 source에서 전용 CI 게시를 실행했다.
JAR 재현·작은 chunk profile3 후보·동일 base/JRE 파일 SHA를 인증/게시 경계에서 대조하고,
새 registry tag/digest의 manifest·immutable pull·내부5개 파일과 정리를 통과했다.
[실행·artifact·검사·dev/VM 보존 근거](evidence/phase7-single-pod/ci-publication-38704132391/README.md)를 따른다.
이번 게시의 관측된 검사 실패는 없지만 실제 dev는 기존 이미지/profile2이므로 관측 복구나 고부하 성공으로 기록하지 않는다.
Pod 교체 전 #108 보존 gate와 새 idle/VM5VU·용량 재검증이 남아 있다.

## 2026-10-15 #108 후속: Pod 교체 전 trace 보존 후보 VM 검증

기존 emptyDir 자료의 metadata/EOF cursor만으로 보존 완료를 주장하지 않도록0-offset 보존 helper와 읽기 전용 GKE adapter/CLI를 구현했다.
정제 snapshot·byte/nonce/counter·Collector lifecycle·fsync/reopen/외부 manifest SHA receipt를 대조한다.
저장 실패 뒤 남은 PASS 파일은 receipt 없이 재사용하지 않고, 첫 원인과 정상 prefix/미회수 범위·후속 sink 오류를 분리한다.
lazy metric 미노출은0을 가정하지 않는 UNKNOWN/FAIL이며 Pod 삭제/자동 rollout 허용은 항상false다.
[VM 최종287개·이전 검증 단계·source/정리·한계](evidence/phase7-single-pod/trace-preservation-validation-20261015/README.md)를 따른다.
실제 GKE trace 회수/내용 검증은 미실행으로 #108을 닫지 않았다. 과거 소실 span과 현재 Pod의 보존 결과를 섞지 않는다.

## 2026-10-15 #108 실제 회수 전: 관리 API 접근 gate 실패

fresh Pod metadata 조회가12초 timeout으로 끝나 실제 trace 회수 전 중단했다. 독립 진단에서 GCP cluster describe는 성공/RUNNING이지만
현재 Mac 출구 IP는 활성 관리 API 허용 목록에 없었고 TCP443도 timeout이었다. kubeconfig와 실제 endpoint 일치·proxy 없음도 확인했다.
이는 확인된 접근 차단 조건이며 허용 목록 복구 후 성공까지 확인한 배타적 원인은 아니다. Pod 다운이나 단일 Pod 용량 실패로 해석하지 않는다.
[최초 실패·진단 수치·미확정 범위·제한된 복구 제안](evidence/phase7-single-pod/trace-preservation-access-20261015/README.md)을 보존했다.
관리 API와 앱 health를 구분하고, 현재 관측 실패를 과거 정상 수치로 대체하지 않는 근거다.
실제 보존 CLI 호출/본문 회수·receipt는 없고 네트워크/Pod/runner 변경·부하는 미실행이다. 접근 복구 수락/검증과 fresh spec 재점검이 다음 순서다.

## 2026-10-16 #108 실제 보존: exporter 실패 metric 미노출

사용자 수락으로 현재 `/32`를 추가·유지한 뒤 같은 endpoint의 TCP/Pod/Argo 조회가 성공해 관리 API 접근 복구를 확인했다.
같은 Pod의 전체 known935nonce를 고정하고 trace2,096,082bytes를 한 번 읽어8,066span을 정제 보존했다.
전체 byte/nonce/role·accepted=sent=8,066과 정제 파일/외부 receipt의 별도 프로세스 검증은 통과했다.
그러나 exporter send failed 누적 지표가 없어서 필수6개 counter 대조는 `preservation_counter_unknown`으로 중단했다.
[실제 자료·최초 FAIL·source 검토·종료/다음 보완 제안](evidence/phase7-single-pod/trace-preservation-read-20261016/README.md)을 따른다.
같은 버전 exporterhelper는 양수 실패 항목에서만 해당 counter를 기록한다. 미노출과 일치하는 구현 조건을 찾았지만
VM 런타임 재현·다른 미노출 원인 배제 전 failed=0을 주장하지 않는다. 관측 계약의 미확정을 Pod 처리 한계로 해석하지 않는다.
정제 자료 검증 PASS와 전체 gate FAIL을 분리하고 #108·원래 C4/C4R1 FAIL·capacity UNKNOWN을 유지했다.

## 2026-10-16 #108 후속: 같은 Collector의 조건부 metric 재현·판정 보완

고정 digest에서 추출한 binary로 기존 VM에서 정상 저장·`/dev/full` 쓰기 실패·새 프로세스를 비교했다.
정상은 accepted/sent4/4·failed 미노출, 실패는4/0·failed4였고 둘 다 OTLP200이었다.
필수 counter의 존재를 모든 시점에 요구하던 판정과 조건부 series의 차이를 재현했으며 실제 미노출을 Pod 한계로 해석하지 않았다.
raw failed=null은 유지하고 image/config·args/env/mount·실제 config SHA·strict series와 전체 span 건수를 대조하는 경우만 조건부 판정을 추가했다.
다른 누락/양수 실패/변경/불일치는 FAIL이다. 기존 실제 FAIL을 새 코드로 검증해도 원래 FAIL로 남았다.
[최종301개·초기 archive/label 실패·실제 probe/정리·다음 읽기 제안](evidence/phase7-single-pod/counter-contract-validation-20261016/README.md)을 따른다.
첫 strict 구현은 실제 `filter` label을 `processor`로 가정해 실패했다. 이를 고치고 오류 분류를 추가했으며,
누락했던 테스트 근거2개도 archive에 포함해 기존 회귀를 완화하지 않고 통과했다.
실제 GKE 재실행·Pod/runner 적용/부하는 아직 수행하지 않았다. #108 Open·원래 C4/C4R1 FAIL·capacity UNKNOWN을 유지한다.

## 2026-10-16 #108 후속: 수정 계약의 실제 보존 PASS·배포 강제는 별도

fresh metadata에서 같은 Pod/Collector runtime·config와 전체935nonce를 다시 고정한 뒤 후보 CLI를 한 번 실행했다.
전체2,096,082bytes·8,066span/935nonce·필수 role/parent·accepted=sent와 pinned conditional-series 대조가 PASS였다.
failed=null을 유지하고 외부 receipt fsync/reopen·다른 프로세스 verify 및 종료 상태 보존도 확인했다.
[실제 자료·원래 FAIL 비교·#108 범위 검토](evidence/phase7-single-pod/trace-preservation-recheck-20261016/README.md)를 따른다.
이전 실제 FAIL과 이번 source 내용/정제 행은 같았다. 달라진 것은 검증한 지표 의미를 적용한 새 실행의 판정이며 과거 FAIL을 덮어쓰지 않았다.
Argo automated sync·Recreate는 유지됐고 영수증을 실제 배포 필수 조건으로 연결하지 않았으므로 #108은 닫지 않았다.
다음은 guard의 강제 경로·구현/기존 VM 검증과 적용 후보 준비다. 원자적 동결·SDK loss·용량 성공 또는 Pod 교체 허가로 해석하지 않는다.

## 2026-10-17 #116 — guard의 timeout override가 in-cluster 설정 선택을 막음

상태: 원인 재현·기존 환경 복구 완료, 코드 수정/새 이미지/실제 UID·정상 재검증 미실행.
실행 범위는 backend를 바꾸지 않는 profile2의 실제 Argo 차단 검증이었다. missing은 새 source의 Helm render 실패,
stale은 실제 PreSync guard의 `rollout_guard_expired`/exit2로 차단됐다. UID 단계는 예상 코드보다 먼저
`rollout_guard_source`/source·내부 명령 exit1·stderr1168bytes·connection_failed로 중단했다.
정상 fresh case·profile3·부하는 시작하지 않았다. 실패는 단일 Pod capacity나 DB/Redis 포화의 근거가 아니다.

현재 `InClusterSource.command()`의 `kubectl --request-timeout=3s`와 빈 kubeconfig 조합을 조사했다.
동일 SHA의 kubectl v1.35.9를 기존 VM의 비root/read-only/network-none 컨테이너에서 실행하고
가짜 ServiceAccount 파일/환경으로만 A/B했다. timeout 옵션이 있으면 localhost:8080을 선택하고,
없으면 가짜 in-cluster 주소를 선택했다. 두 경우 모두 listener가 없어 exit1이지만 endpoint 선택 차이는 명확했다.
client-go v0.35.9의 merged loader와 rest.Config 전체 DeepEqual·기본 설정 판별도 대조했다.
옵션에 의해 기본 config와 달라지면 in-cluster fallback 전에 merged config가 반환되는 구성 결함을 확인했다.
[공식 upstream #93474](https://github.com/kubernetes/kubernetes/issues/93474)와 일치한다.
원래 실패 stderr/endpoint는 보관하지 않았으므로 당시 원문에서 localhost를 직접 확인했다고 기록하지 않는다.

기존 이미지 smoke7개는 guard 로직과 fake kubectl 경계를 검증했지만 native client의 실제 설정 선택을 검증하지 못했다.
후속은 projected tokenFile/CA 참조의 명시 client 설정·제한 시간·값 없는 preflight/오류 분류와
native kubectl/TLS mock API 회귀를 기존 VM에 추가하는 것이다. 아직 이 대안을 구현·적용한 성과로 표현하지 않는다.

각 case 종료 후 원래 Application/develop·retry/backoff·공유 Project spec을 복구하고 소유 hook5종을 UID로 제한해 삭제했다.
같은 backend Pod/Collector Ready·restart0, 두 앱 Synced/Healthy, VM worker0·runner18개/backup 보존을 확인했다.
격리 진단의 가짜 자료/개인키·컨테이너는 제거하고 Docker3서비스를 다시 중지했다.
[실제 타임라인·안전 로그·재현/복구 근거](evidence/phase7-single-pod/guard-live-execution-20261017/README.md),
[버그 #116](https://github.com/daven-park/virtual_room_test/issues/116),
[다음 구현 범위](PHASE7_GUARD_LIVE_VALIDATION_PLAN.md#uid-실패-후-제안하는-client-보완)를 따른다.
#116/#108 Open·원래 C4/C4R1 FAIL·1250VU 단독 원인/capacity UNKNOWN을 유지한다.

2026-10-17 후속 수락으로 [명시 client 설정·safe client/error 분류·native 회귀와 새 이미지 후보 VM 검증](evidence/phase7-single-pod/guard-client-validation-20261017/README.md)을 완료했다.
projected tokenFile/CA 참조만 담은 private kubeconfig를 CLI에 명시해 endpoint 선택을 고정하면서 제한 시간을 유지했다.
격리 TLS mock의 실제 native GET·token 교체·TLS/403·timeout·canary 비노출·정리15개와 기존 smoke7개,
집중54개/전체364개 회귀가 통과했다. 최초 build는 private umask가 source 복사본에도 적용돼 runtime probe 읽기 권한으로 실패했고,
검토 source의0444 명시/회귀로 보완한 뒤 재빌드했다. 최초 FAIL은 보존했다.
현재 결과는 로컬 코드·기존 VM/새 이미지 후보 검증까지다. 실제 게시/UID·정상 재실행은 미실행이고 #116/#108 Open을 유지한다.
