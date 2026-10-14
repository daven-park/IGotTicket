# Virtual Room — 이력서·포트폴리오 프로젝트 정리

> 작성 기준: 2026-10-12. 진단 profile 실제 적용·실패 요청 연결과 정리 재시도 제한의 구현·VM 검증까지 반영한 초안이다. 새 실제 부하의 개선 효과는 미검증이다.
> 실제 이력서 제출 시 프로젝트 기간·본인 역할·기여 범위는 확인하여 추가한다.
> 배포·실험 상태의 최신 기준은 [PROGRESS](PROGRESS.md), 결과의 조건과 수치는 연결한 원본 근거를 따른다.

## 1. 프로젝트 소개

**Virtual Room: 대기열 제어부터 단일 Pod 부하 검증과 장애 진단까지**

콘서트 예매의 동시 요청과 트래픽 급증을 다루는 학습 프로젝트다. Spring Boot·PostgreSQL·Redis로
예매와 가상 대기실을 구현하고, GKE 개발 환경에서 부하·장애를 재현하여 데이터 정합성,
트래픽 제어, 관측 및 배포 경로를 검증했다.

프로젝트의 목표는 문제를 측정하고 기술을 선택한 이유를 설명하는 것이다. 동시 예매 충돌에서
출발하여 DB 락, Redis 선점, 대기열 제어를 적용했고, 단일 Pod 지속 부하와 실패 분석으로
확장 여부를 판단할 근거를 쌓았다. 현재 backend는 단일 Spring Boot 모듈이며 MSA 분리,
HPA 비교, Runbook/AX 자동화는 후속 목표다.

주요 기술: Java·Spring Boot, PostgreSQL·JPA·Flyway, Redis·Lua, React·TypeScript·SSE,
k6·Python, GCP GKE·Cloud SQL·Memorystore, Terraform·Helm·Argo CD·GitHub Actions,
Prometheus·Grafana·OpenTelemetry, Testcontainers·JUnit·Playwright.

## 2. 이력서에 사용할 요약

### 프로젝트 설명

> Spring Boot·PostgreSQL·Redis 기반 콘서트 예매 서비스와 가상 대기실을 구현하고,
> GKE 개발 환경에서 지속 부하·장애 실험을 통해 데이터 정합성, 입장 제어,
> 요청 진단 및 재현 가능한 배포 경로를 검증.

### 핵심 성과 문장

- **예매 정합성 확보:** PostgreSQL 비관적 락·unique constraint와 Redis 원자 선점으로
  동시 좌석 요청을 제어하고, 부하 중 발견한 공연 잔여 좌석 수 갱신 유실을 수정·검증.
- **단일 Pod 지속 부하 검증:** 별도 부하 VM에서 사전 인증 대기열 REST lifecycle을 반복하여
  **1,000 VU·5분 측정에서 약 516 req/s, API p95 41.5ms** 기록. 429·5xx·transport 오류 및
  OOM·재시작 0건, 종료 후 세션 정리와 회복 확인.
- **장애 분석 체계 구현:** 60초 오류율·지연 감시, 관측 실패·OOM·재시작 중단,
  `finally` 정리 및 회복 검증을 자동화. 요청 식별자·OpenTelemetry trace·Redis 숫자 지표를
  연결하고 민감정보를 제외한 진단 근거 수집 구현.
- **배포 산출물 검증:** Terraform·Helm·Argo CD 기반 GKE dev 운영을 검증하고 기존 CI 인증
  경로로 진단 이미지를 게시. 소스·JAR·agent checksum과 registry digest·이미지 내부 산출물을
  대조하며 production 연결을 차단하는 실행 조건 검증 추가.

백엔드 지원 시 정합성·Redis 선점·대기열 경합 사례를 앞에 배치한다. 플랫폼/DevOps 지원 시
관측·실험 자동화·GitOps·산출물 검증을 앞에 배치한다. 최신 경합 수정과 요청 진단 profile은
구현·VM 검증·이미지 게시 후 #101 병합으로 실제 dev 적용·idle 확인까지 완료했다. 새 profile의 VM 5 VU·요청 event/trace coverage·정리/회복을 검증했다. 고부하 원인 확인이 남아 있어 개선 효과를 확정하지 않는다.

## 3. 포트폴리오 본문 — 문제와 선택 근거

### 3.1 동시 예매에서 무엇을 보호해야 하는가

같은 좌석을 여러 사용자가 요청하는 상황에서 중복 예매를 방지하기 위해 DB 비관적 락과
unique constraint를 적용했다. 그러나 모든 경쟁 요청이 DB transaction과 row lock에 진입하면
연결 풀과 락 대기가 병목이 될 수 있었다.

Redis `SET NX EX`/Lua로 한 요청만 좌석을 선점하고, 선점한 요청만 별도 Spring bean의
DB transaction으로 진입하도록 구성했다. Redis 호출과 DB 최종 확정의 경계를 분리하여
경쟁에서 탈락한 요청의 DB 진입을 줄이고, commit·rollback·취소에 따른 보상 경로를 마련했다.

후속 부하에서는 좌석과 예매 데이터가 일치해도 공연 전체 `available_seats` 갱신이 유실되는
문제를 발견했다. 중복 예매와 잔여 수량 정합성을 별도 불변조건으로 검증하고, 수정 후
booking·SOLD 좌석·available 수량을 함께 대조했다.

**설명할 역량:** transaction 경계, DB/Redis 역할 분리, 경쟁 제어, 실패 보상, 정합성 사후 검증.

근거: [Phase 1/2](PHASE1_PHASE2_TROUBLESHOOTING.md),
[Redis 선점 설계·실험](PHASE3_REDIS_RESERVATION.md), [Phase 5 결과와 위험 기록](ROADMAP.md).

### 3.2 대기열로 서비스 진입량을 제어한다

대기열은 사용자를 WAITING에 두고 정책에 따라 READY로 전환하며, READY token으로
예매 API 진입을 제어한다. Redis Lua로 lifecycle 상태 변경을 원자화하고 SSE로 상태를 전달한다.
로그인 burst에는 bulkhead를 적용해 초과 요청이 비용이 큰 인증·DB·Redis 작업으로 전파되는 것을
제한했다.

API 응답 시간과 READY까지의 대기 시간을 별도로 측정했다. 입장 속도를 제한하면 대기 시간이
늘어날 수 있으므로, 이를 API/DB 포화와 구분해야 했다. 로그인 제한·대기열·자원 확장은 서로
다른 역할을 가지며, 대기열 REST 결과를 로그인·SSE·예매 처리량으로 확대 해석하지 않았다.

**설명할 역량:** admission control, overload 보호, 상태 전이, 사용자 대기와 서버 지연의 구분.

근거: [Phase 4 부하·트러블슈팅](PHASE4_LOAD_TEST_TROUBLESHOOTING.md),
[대기열 계약](services/queue.md).

### 3.3 Pod를 늘리기 전에 단일 Pod를 측정한다

기존 runner는 사용자마다 한 번 실행하는 burst였다. VU 증가만으로 지속 부하를 검증할 수 없어
반복 lifecycle, warm-up·측정 분리, 60초 window 감시, 중단·정리·회복 검증을 갖춘 runner를 구현했다.
발생기·관측 경로 문제를 서비스 용량 실패와 구분하기 위해 기존 부하 VM에서 비교 실험을 수행했다.

아래 세 단계는 같은 VM 발생기에서 각각 1회 수행한 결과다.

| VU | 측정 시간 | 대기열 API p95 | 요청률 | 부하·회복 |
| --- | --- | --- | --- | --- |
| 500 | 300초 | 36.326ms | 266.877 req/s | 통과·통과 |
| 750 | 300초 | 29.313ms | 392.093 req/s | 통과·통과 |
| 1,000 | 300초 | 41.479ms | 515.587 req/s | 통과·통과 |

고정 조건: backend 1 Pod, CPU limit 750m·메모리 768Mi, Cloud SQL·Memorystore,
사전 인증 queue REST closed-loop, 입장 5명/초·동시 READY 50명 정책. 각 단계는 warm-up 60초 후
측정 300초를 수행했다. 예약·좌석 변경·SSE·동시 로그인 burst는 포함하지 않았다.

1,000 VU에서 429·5xx·transport 오류·관측 실패·OOM·재시작은 모두 0이었다.
entered/cleanup_verified 2,755/2,755, 측정 중 완료 lifecycle 1,470건이며 종료 후 잔여 세션 0과
health·Ready·Hikari 및 실제 post-load Cloud SQL sample을 확인했다.
READY 관측 p95는 203.838초로 API p95와 구분했다. CPU throttling도 관측되어 자원 여유가
충분하다고 단정하지 않았다.

**설명할 역량:** 실험 조건 고정, VU·요청률·예매 성공량 구분, 발생기 관측, 단계별 판정과 회복.

근거: [실제 실행 기록](PHASE7_SINGLE_POD_CAPACITY_RESULTS.md),
[1,000 VU summary](evidence/phase7-single-pod/phase7-20261003T090502Z/1000-summary.json),
[runner 계약](../scripts/load/PHASE7_RUNNER.md).

### 3.4 실패를 설명할 수 없었던 상황에서 관측을 개선한다

초기 실패에는 관측 명령 실패라는 분류만 남아 구체 원인을 확정하기 어려웠다. 이후 실패 단계·시각,
return code·timeout·고정 오류 분류를 JSONL로 기록하고, 중단 직전 window·관측값 및 회복 actual/limit을
보존하도록 개선했다. 요청 식별자로 클라이언트·LB·서버 이벤트를 대조하고 DB 연결 획득·쿼리·Redis
호출을 trace로 구분하는 진단 경로를 준비했다.

대표적인 조사와 수정은 다음과 같다.

| 문제 | 조사·변경 | 검증 및 남은 한계 |
| --- | --- | --- |
| 정상 유휴 DB 연결을 회복 실패로 판단 | 실제 SQL/Hikari 지표와 배포 라이브러리의 pool 동작 확인 후 pool-aware 회복 기준 적용 | 회복 오탐 수정 검증. 과거 실패를 소급해 PASS로 바꾸지 않음 |
| 입장 재사용과 정상 퇴장의 경합 | Lua가 기존 세션을 반환한 뒤 Java 재조회 전에 삭제되는 경로를 실제 Redis로 재현 | 최대 3회 원자 생성 재시도, 소진 시 503/Retry-After. owner·READY token·손상 데이터 회귀 검증. 최신 수정은 dev 적용·5 VU 도구 gate 확인, 고부하 개선 효과 미검증 |
| Redis 오류 집계 해석 | failed_calls·INFO 오류 종류·fallback을 대조 | VM fixture의 NOSCRIPT와 EVAL fallback을 확인. 사용자 요청 실패나 과거 GKE timeout 원인으로 단정하지 않음 |
| 지연 구간·요청 연결 부족 | OpenTelemetry agent/Collector, nonce 기반 서버 event, Redis 숫자 reader와 runner 연결 | VM 실제 연동·지연 주입·coverage·privacy 검증, GKE 적용·idle 확인. 최신 profile의 실제 VM 5 VU event/trace·정리/회복 검증 완료. 고부하 원인은 남음 |

JWT·SQL·요청 본문·원시 OTLP·원시 명령 로그는 결과물에 포함하지 않는다. 필요한 고정 분류와
허용된 수치만 추출하며, 관측 누락은 실험 중단 조건으로 취급한다.

**설명할 역량:** 증상과 원인 구분, 동시성 재현, 관측 자체의 오탐 조사, 민감정보를 고려한 진단 설계.

근거: [Phase 7 트러블슈팅](PHASE7_TROUBLESHOOTING.md),
[서버 tracing 계약](PHASE7_SERVER_TRACING.md).

### 3.5 검증한 코드와 배포할 산출물을 연결한다

GKE dev 환경에서 Terraform·Helm·Argo CD 배포와 Git revert 복구를 검증하고,
Cloud SQL·Memorystore 연결, NetworkPolicy, 관측 및 의존성 장애의 probe 분리 결과를 기록했다.

최신 Java 수정은 기존 이미지의 JAR을 그대로 상속하는 것만으로 포함되지 않아, 새 JAR과 agent를
넣는 진단 이미지 경로를 구성했다. VM 게시 scope 제한에는 권한 확대 대신 기존 CI WIF 인증 경로를
사용했다. 검토한 source·JAR·agent checksum, 새 태그 미존재, registry manifest digest,
immutable pull 이후 내부 artifact·label·platform을 검증했다.

CI 재빌드 JAR은 VM 검증 JAR과 같은 checksum을 재현했다. 진단 경로는 기본 OFF로 분리하고,
main에서 금지된 진단 요청이 SKIP success를 통해 production workflow로 연결될 수 있는 위험은
인증 전 실패 guard로 차단했다. 이 위험은 선언 검토에서 발견한 것으로 실제 production 사고는 아니다.

검증 결과는 서로 다른 실행 단계의 근거다. 하나의 동일 실행에서 모두 수행한 것으로 합산하지 않는다.

| 검증 범위 | 결과 |
| --- | --- |
| VM backend 전체 회귀 | 92개 PASS, 실패·오류·skip 0 |
| 게시 profile 반영 후 VM Phase7 회귀 | 110개 PASS, 실패·오류·skip 0 |
| 최종 CI context guard VM 회귀 | 13개 PASS, 실패·오류·skip 0, actionlint PASS |
| 최신 구현 head fd36bb3의 GitHub 검사 | 7개 모두 PASS |

진단 이미지와 request profile은 게시·digest 검증까지 완료했다. 최신 경합 수정·요청 진단 profile의
dev 적용·실제 Pod SHA·idle 관측·VM runner 준비를 #101 병합 뒤 확인했다. 새 profile의 실제 VM 5 VU 도구 gate를 통과했고 승인된1,250 VU 진단에서 최초 Redis timeout→503 경로를 확인했다. 본 측정은 미진입이며 underlying 원인과 개선 효과 검증은 남아 있다. [후속 적용·진단 근거](PHASE7_REQUEST_DEV_ROLLOUT.md#2026-10-08-새-request-profile-1250-vu-진단-중단)를 따른다.

**설명할 역량:** GitOps, immutable artifact, 실행 경로 격리, 기존 권한 활용, 실패·인증 정보 정리.

근거: [Phase 6 완료 범위](PHASE6_EXIT_CRITERIA.md),
[진단 이미지 게시 계약](PHASE7_IMAGE_PUBLICATION.md),
[게시 summary](evidence/phase7-single-pod/ci-publication-37483356577/publication-summary.json),
[구현 Draft PR #98](https://github.com/daven-park/virtual_room_test/pull/98).

## 4. 1,250 VU 결과와 현재 한계

1,250 VU는 결과 하나만 골라 성공으로 요약하지 않는다.

| 실행 조건·순서 | 관측 결과 | 해석 |
| --- | --- | --- |
| 최초 후속 실행 | warm-up 초기 enter 5초 timeout 2건, 본 측정 미진입, 회복 PASS | 원인 미확정. 다운 임계치로 표현하지 않음 |
| 외부 진단 관측 추가 재시험 | 300초, p95 63.069ms, 637.203 req/s, 오류 0·회복 PASS | 해당 조건의 성공 기록. 최초 timeout 미재현이며 해결 입증은 아님 |
| 서버 tracing profile 후속 재시험 | warm-up timeout·cleanup gate에서 중단, 본 측정 미진입 | LB 선택 실패·Tomcat 포화·입장 500·관측기 오판을 구분. 원래 FAIL 보존, 별도 회복 점검 기록 |
| 새 request profile의 2026-10-08 진단 | 첫 JWT Redis timeout→503에서 중단, 본 측정 미진입 | 모든 enter의 event/trace/LB 연결. 직접 실패 경로는 확인했지만 exclusive한 JVM/Redis 원인·과거500 원인은 남음 |

후속 성공과 실패는 관측 조건이 달라 단순한 성능 개선 전후 비교로 사용하지 않는다.
1,500 VU는 미실행이며, 최대 용량·다운 임계치·최초 timeout root cause·Pod 증설 효과는 미확정이다.

| 사용할 수 있는 표현 | 아직 사용할 수 없는 표현 |
| --- | --- |
| 단일 Pod에서 1,000 VU 사전 인증 대기열 지속 부하 검증 | 초당 1,000건 예매 처리 |
| 1,250 VU 진단 조건 재시험의 5분 성공 기록과 후속 실패 보존 | 1,250 VU 안정 운영 보장·장애 원인 해결 |
| Redis 입장/퇴장 경합 재현·수정·VM 회귀 검증 | 당시 클라우드 500의 원인 확정·운영 오류 제거 |
| GKE dev GitOps·복구 검증 | production 고가용성·MSA 운영 완료 |
| 단일 Pod 결과와 분산 안전성 과제를 근거로 확장 순서 설계 | HPA·다중 Pod 개선 효과 입증 |

## 5. 기술을 선택한 이유

| 기술·구조 | 해결하려던 문제 | 확인한 경계·후속 과제 |
| --- | --- | --- |
| DB 락·제약 조건 | 중복 예매와 정합성 | 공연 수량 갱신·부하 지연 별도 검증 |
| Redis 선점·Lua 대기열 | DB 경쟁 진입 감소·여러 상태 변경의 원자성·입장 제어 | DB 보상 경로와 Lua 이후 재조회 경합 |
| 로그인 bulkhead | 인증 과부하의 DB·Redis 전파 | JVM-local 제한의 다중 Pod 전역화 필요 |
| 별도 부하 VM | 발생기·관측 경로와 서비스 문제 혼동 | 발생기 CPU·FD·연결 상태도 관측 |
| 요청 event·OpenTelemetry·Redis 숫자 집계 | 집계 지표만으로 요청 지연 구간을 설명하기 어려움 | 누락·오버헤드·민감정보 관리, 실제 적용 gate |
| Helm·Argo CD·digest 고정 | 선언·검증 코드·배포 artifact 불일치 | 최신 profile 적용·rollback·도구 검증 |

## 6. 면접에서 설명할 핵심 질문

- **왜 Redis를 도입했는가?** 모든 경쟁 요청의 DB 진입을 줄이는 선점과 서비스 진입량을 제어하는
  대기열 역할을 구분한다. DB 최종 확정·보상은 별도로 유지했다.
- **왜 바로 Pod를 늘리지 않았는가?** 관측 실패·생성기·DB/Redis 병목은 replica 증가로 해결된다고
  가정할 수 없다. scheduler leadership·SSE fan-out·전역 login limiter 안전성도 먼저 검증해야 한다.
- **1,000 VU는 무엇을 의미하는가?** 해당 자원·입장 정책에서 사전 인증 REST lifecycle을 반복한
  가상 사용자 수다. RPS, 동시 READY 인원, 예매 성공량, 장시간 운영 보장과 다르다.
- **재시험이 성공했는데 왜 해결로 기록하지 않았는가?** 실패가 재현되지 않으면 실패 요청의 지연
  구간을 대조할 수 없다. 성공·실패·조건 변경을 보존하고 다음 관측을 준비했다.
- **어떤 실패를 통해 운영 관점을 배웠는가?** 정상 pool의 회복 오탐, 입장/퇴장 경합,
  원인 분류가 부족한 로그, VM 게시 scope 제한, production trigger 연결 위험을 사례로 설명한다.

## 7. 다음 보강 순서

1. 구현·values PR 병합, 실제 dev SHA/flag·idle·VM source 준비 완료 근거를 유지한다.
2. 새 profile VM 5 VU 도구 gate와 승인된1,250 VU 진단의 최초 Redis timeout 경로·FAIL·정리 근거를 유지한다.
3. 정리 재부하·저장 상한·GC/Lettuce 시간 구간 관측을 보완하고, 수락된 도구/용량 재시험으로 미확정 원인을 조사한다.
4. 확장이 필요하면 scheduler leadership·SSE fan-out·전역 로그인 제한과 2 Pod 안전성을 먼저 검증한다.
5. 동일 시나리오에서 수동 확장·HPA 효과를 측정해 포트폴리오에 추가한다.

이 순서는 계획이다. 완료되지 않은 작업의 효과를 성과 문장에 미리 포함하지 않는다.


## 2026-10-07 보강 — 실제 요청을 끝까지 연결한 도구 검증

새 진단 profile을 GitOps로 적용하고 기존 VM 5 VU에서 300초 반복 lifecycle을 검증했다.
입장848건의 server BEGIN/END와 HTTP·DB acquire·SQL·Redis trace를 모두 연결하고,
Collector 수신/전송7,218 spans·parent 누락0·전체 session 삭제확인·종료 이후 SQL 회복을 확인했다.
이 근거는 “왜 요청별 추적이 필요한가”를 설명하는 도구 검증이며 최대 capacity 성과로 쓰지 않는다.
기존 1,250 timeout/500은 미재현·원인 미확정이고 다음은 동일 profile의 실패 구간 진단 계획이다.
[실험 조건·숫자·관측 한계](PHASE7_REQUEST_DEV_ROLLOUT.md#2026-10-07-새-request-profile-vm-5-vu-도구-gate-pass)를 따른다.

## 2026-10-08 보강 — 실패 요청을 기술 선택의 근거로 연결

이력서에 추가할 수 있는 문장:

> 단일 Pod 1,250 VU 진단에서 client·로드밸런서·서버 이벤트·OpenTelemetry trace를 같은 nonce로
> 연결해 최초503을 JWT revocation Redis 조회 timeout으로 특정했다. 입장7,128건의 event/trace/LB
> coverage와 parent 연결을 검증하고, 세션1,250개 정리·원래 회복FAIL·별도 서비스 정상화를 구분해 기록했다.

포트폴리오에서는 처음 `cleanup_failed`만으로는 실패 operation을 알기 어려웠던 문제부터 설명한다.
첫 요청은 약4.06초에503을 받았고 LB도backend503, 서버는 Redis 약3.1초·DB span없음,
warning은JWT Redis timeout이었다. 입장503 전체는 인증86·controller54건으로 구분됐다.
이를 통해 DB pool 확대 전에 실제 실패한 의존성 경로를 확인해야 하는 이유를 설명할 수 있다.

Tomcat200/200·긴 GC·CPU 압력은 추가 가설이며 Redis 서버 용량 부족으로 확정하지 않는다.
정리 재시도가 부하와 trace 저장량을 키운 사실은 bounded recovery와 증거 점진 회수가 필요한
근거다. “1,250 VU 안정 운영”, “Redis가 다운됨”, “Pod 증설로 해결”은 이번 결과로 주장하지 않는다.
최신 profile의 지속1,000 VU 검증·exclusive root cause·분산 안전성·확장 비교는 후속 과제다.
[원인 근거·정리·한계와 다음 순서](PHASE7_REQUEST_DEV_ROLLOUT.md#2026-10-08-새-request-profile-1250-vu-진단-중단)를 따른다.

## 2026-10-12 보강 — 장애 복구 요청에도 제어가 필요한 이유

실패 이후 세션 정리의 재입장이 추가 부하를 만드는 문제를 확인하고, 동시성·HTTP속도·
계정별 시도·backoff·공유deadline을 갖춘 복구 제어를 구현했다. 기존 VM121개 회귀와
기본policy1,250개 정상 mock 정리·관측 지속을 검증했다. 시도 소진 계정은 미정리로 남겨
실패를 숨기지 않는다. 이 근거로 “장애 시 복구 절차도 서비스 자원을 보호해야 한다”를 설명한다.

이력서에 추가할 수 있는 표현은 “복구 재시도에 동시성·속도·시간 budget을 적용하고 VM 회귀로
삭제 확인·실패 보존을 검증”이다. 실제 Redis outage 회복 개선·GKE 처리량 증가·Pod 확장 성과는
이번 mock 결과로 주장하지 않는다. [구현·VM 검증·한계](PHASE7_REQUEST_DEV_ROLLOUT.md#2026-10-12-정리-재시도-제한-vm-검증-완료)를 따른다.

## 2026-10-14 새 진단 구현 실제 적용·5VU 검증

#102의 bounded cleanup·최초 실패 code/stop 연결·점진 trace 회수 구현과 #103의 새image/profile을 develop에
반영하고 실제 JAR/agent·Argo/API·1 Pod/자원·VM source를 대조했다.
[전체 실행·안전한 진단 로그·회복/정리 근거](evidence/phase7-single-pod/phase7-20261014T020200Z-newdiag-probe/README.md)를 따른다.

5VU·측정300초에서3,559요청·11.863req/s·API p95 25.254ms·오류0·회복PASS를 기록했다. 입장846개
client/server/trace와7,283span을 대조했고 필수HTTP/DB/Redis 역할·최종coverage·orphan/partial tail/미회수0을 확인했다.
점진74회 읽기의 최대2.7479초와final0.493초로 실제 읽기 budget을 확인했다. 직접SDK loss는UNKNOWN이다.
세션846개 정리·잔여0·worker/JWT 파일 제거·PodUID/restart 유지와 실제 종료 이후Cloud SQL 표본 회복을 확인했다.

이전에는 종료 후 전체 파일 회수/수동warning대조에 의존했다. 검증된artifact/source와 실제 dev를 연결하고
실행 중 제한된 회수·정리/회복 actual/limit·최초 미완료 로그를 기록하는 운영 절차를 검증한 성과로 설명할 수 있다.
읽기 전용sampled조회 이전의 파일 미생성은 agent sampling 선언과7span/첫파일 생성으로 조사했고
최초idle미완료를 보존한 후재검증했다. 성능 개선율이나최신profile1000VU 성공·1250근본원인 해결로 표현하지 않는다.

다음은 고부하 전GC/Lettuce직접관측·저장보관 공백 검토와 조건별단계실험, 분산안전성 후확장비교다.
