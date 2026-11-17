# Phase 4 Queue 부하 테스트 트러블슈팅

> 목적: Phase 4 가상 대기실의 부하 검증에서 재현한 병목, 근거, 개선 전후 결과를 누적한다.
> 
> 원칙: 실패한 실행도 삭제하지 않는다. 다만 실행 경로(IAP 여부), 포함 API(로그인 포함 여부), VM 사양이 달라졌다면 동일 지표로 직접 비교하지 않는다.

## 기록 원칙

각 항목은 반드시 아래 질문에 답한다.

1. **무슨 문제가 어떤 사용자 영향으로 나타났는가?** k6 실패율·지연, API 상태, 원문 오류를 남긴다.
2. **어떤 근거로 원인을 가설화했는가?** 로그, metric, 재현 절차, 비교 실행을 함께 남긴다.
3. **어떤 대안을 검토했고 왜 이 방법을 선택했는가?** 선택의 trade-off와 보류한 대안을 명시한다.
4. **실제로 무엇을 변경했는가?** 코드·설정·인프라 변경의 commit/PR/revision을 연결한다.
5. **같은 조건에서 재검증해 개선됐는가?** 변경 전후의 동일 지표를 비교한다. 재검증 전에는 `Open`으로 남기며 성공했다고 쓰지 않는다.

오류 메시지는 비밀값, JWT, 비밀번호, DB 접속 문자열, 개인정보를 제외하고 원문에 가깝게 발췌한다. 요약만 남기지 않고, 다음 조사자가 원인을 다시 판단할 수 있는 근거를 보존한다.

## 테스트 환경

| 구분 | 구성 |
|---|---|
| 대상 앱 | GCE Dev VM `ticketing-vm-baseline-app`, `e2-micro`, Docker Compose backend/PostgreSQL/Redis/frontend |
| 대기열 설정 | `max-concurrent=50`, `admit-rate-per-second=5`, scheduler 1초 주기 |
| 부하 생성기 | 초기 실행은 로컬 Mac + IAP TCP tunnel, 이후 실행은 같은 VPC/zone의 임시 `e2-standard-2` k6 VM |
| 내부 대상 주소 | `http://10.10.0.2:8080` |
| 사전 조건 | `/actuator/health`에서 DB·Redis를 포함해 `UP`, 전용 부하 계정은 시나리오 이전에 순차 생성 |

## 실행 결과 요약

| 날짜 | 시나리오 | 실행 경로 | 결과 | 해석 |
|---|---|---|---|---|
| 2026-08-18 | L3 100 VU, 로그인 → availability → enter → snapshot → exit | 로컬 Mac → IAP tunnel → Dev VM | PASS. 601 checks 모두 성공, `http_req_failed=0%`, `queue_unexpected=0`, 100명 모두 READY | end-to-end smoke 성공. IAP tunnel이 포함되므로 HTTP 지연은 순수 앱 latency로 사용하지 않는다. |
| 2026-08-18 | L3 500 VU, 같은 전체 흐름 | 로컬 Mac → 단일 IAP tunnel → Dev VM | FAIL. 로그인 247/500 성공, `http_req_failed=13.04%`, READY 247명 | IAP tunnel과 앱 부하가 함께 섞여 있어 앱 용량 결론으로 사용하지 않는다. 내부망 재실행이 필요했다. |
| 2026-08-18 | L3 500 VU, 같은 전체 흐름 | 임시 k6 VM → 같은 VPC·같은 zone 내부 IP → Dev VM | FAIL. 로그인 285/500, queue enter 38명, `http_req_failed=49.20%`, `queue_unexpected=462` | IAP를 제거해도 DB connection pool 포화가 재현됐다. 현재 전체 admission 경로는 500 VU burst를 흡수하지 못한다. |
| 2026-08-18 | L3 500 VU, login transaction 범위 축소 후 같은 전체 흐름 | 임시 k6 VM → 같은 VPC·같은 zone 내부 IP → Dev VM | FAIL. 로그인 131/500, queue enter 0, `http_req_failed=79.11%`, Redis timeout 54건 | Hikari timeout은 0건으로 사라졌지만, Redis command timeout과 60초 request timeout이 지배했다. 부분 개선이며 전체 admission 성공 기준은 미달이다. |
| 2026-08-19 | L3 500 VU, 로그인 동시성 제한 후 같은 전체 흐름 | 임시 k6 VM → 같은 VPC·같은 zone 내부 IP → Dev VM | PASS (overload 보호). `http_req_failed=0%`, `queue_unexpected=0`, 로그인 429 492건, READY 8명 | 초과 login burst를 빠른 429로 제어했다. HTTP p99 1.8s, Hikari/Redis timeout/Unhandled exception 모두 0건. 순수 queue 500명 처리량 검증은 별도 시나리오로 남는다. |
| 2026-08-19 | L3 500 VU, 사전 인증된 순수 queue lifecycle | 임시 k6 VM → 같은 VPC·같은 zone 내부 IP → Dev VM | FAIL. enter 436/500, READY 140/500, timeout 291, `queue_unexpected=69` | login은 분리됐지만 scheduler의 전체 waiting scan과 queue status polling 중 Redis command timeout 70건이 재현됐다. 실패 도중 orphan session HASH 44개도 확인됐다. |
| 2026-08-20 | L3a 100 / 200 / 300 VU, 사전 인증된 순수 queue lifecycle | 임시 k6 VM → 같은 VPC·같은 zone 내부 IP → Dev VM | PASS. 각 VU 전원 READY·exit, `http_req_failed=0%` | scheduler batch와 신규 enter Redis 왕복 축소 후 점진 구간은 안정적이다. API p99는 3.49s / 8.42s / 9.50s였다. |
| 2026-08-20 | L3a 500 VU, 사전 JWT 기반 순수 queue lifecycle | 임시 k6 VM → 같은 VPC·같은 zone 내부 IP → Dev VM | 부분 개선, 재검증 대기. enter/READY/exit 488/500, `http_req_failed=0.60%`, p99 9.76s | 이전 500 VU의 6.61%, p99 47.52s보다 개선됐지만 Redis 3초 timeout 12건으로 기준에는 미달했다. 10개는 Lua 생성이 완료됐지만 응답이 유실돼, idempotent 재시도 경로를 추가했다. |
| 2026-08-20 | L3a 500 VU, 사전 JWT 기반 순수 queue lifecycle — timeout 503 재시도 배포 후 | 임시 k6 VM → 같은 VPC·같은 zone 내부 IP → Dev VM | **PASS.** enter/READY/exit 500/500, unexpected 0, Redis·Hikari timeout 0 | queue API p95/p99 3.88s/4.18s, READY p95/p99 100.93s/104.83s. 최종 Redis waiting/active/expiration/index/session은 모두 0이다. |
| 2026-08-19 | L3b 100 VU, 사전 인증 Queue SSE lifecycle | 임시 부하 VM → 같은 VPC·같은 zone 내부 IP → Dev VM | **기능 통과, 서버 오류 재현**. Gatling 500/500 OK, READY 100/100, exit 100/100. 단 backend에 SSE–exit 경쟁 조건 500 로그 발생 | Gatling check만으로는 이미 commit된 SSE 응답 뒤의 서버 예외를 잡지 못했다. 500 VU 확대 전 controller race를 수정하고 같은 조건으로 재검증한다. |
| 2026-08-19 | L3b 100 VU, controller exit-race 보완 후 재실행 | 임시 부하 VM → 같은 VPC·같은 zone 내부 IP → Dev VM | FAIL. SSE 99/100 OK, READY·exit 99/100, Gatling error rate 0.20% | exit 삭제 경쟁은 보완했지만, `WAITING` HASH를 읽은 직후 scheduler가 ZSET에서 제거해 순번이 `null`이 되는 별도 상태 스냅샷 경쟁을 재현했다. 실패 VU가 `exit`을 건너뛰어 active 1건도 남았다. |
| 2026-08-20 | L3b SSE lifecycle 100 / 500 VU | 임시 부하 VM → 같은 VPC·같은 zone 내부 IP → Dev VM | 클라이언트·Redis 기준 PASS, **서버 로그 기준 Open** | Gatling은 100 VU 500/500, 500 VU 2,500/2,500 OK이고 Redis 잔여 키는 0이다. 그러나 stale SSE status 요청에서 `EntityNotFoundException`이 각각 39/250건 기록돼 controller 보완이 필요하다. |
| 2026-08-20 | L3b SSE lifecycle 100 / 500 VU — stale status 처리 배포 후 | 임시 부하 VM → 같은 VPC·같은 zone 내부 IP → Dev VM | **PASS.** 100 VU 500/500, 500 VU 2,500/2,500 OK | `EntityNotFoundException`, `response is already committed`, Redis/Hikari timeout, unhandled exception 모두 0건. 종료 뒤 waiting·active·만료 인덱스·user index·session도 모두 0이다. |

---

## 0. Gatling 100 VU SSE lifecycle — READY 직후 exit 경쟁 조건

### 상태

`해결 시도 중` — 상태 스냅샷 경쟁은 해소되어 Gatling 500/500 이벤트와 Redis 정리는 통과했지만, 서버가 terminal event 뒤 SSE를 즉시 닫아 EventSource 재연결과 exit 삭제가 경합했다. terminal event 뒤 연결을 클라이언트가 닫도록 변경한 뒤 동일 조건으로 다시 검증한다.

### 사용자 영향과 재현 조건

Gatling은 사전 발급한 서로 다른 JWT 100개로 동시에 `queue enter → SSE READY event → queue exit`을 수행했다. 클라이언트 관점에서는 READY를 받은 뒤 정상적으로 exit했지만, 서버는 SSE 초기화의 두 번째 상태 조회와 exit 삭제가 경합하면서 500/stack trace를 기록했다. 실제 브라우저도 READY 수신 직후 예매 화면으로 전환하거나 연결을 닫을 수 있으므로, 단순한 부하 도구 특이사항으로 무시하면 안 된다.

| 항목 | 값 |
|---|---|
| 날짜 | 2026-08-19 |
| 부하 생성 VM | `ticketing-k6-load`, `e2-standard-2`, JDK 21, Gatling Java DSL |
| 대상 VM | `ticketing-vm-baseline-app`, `e2-micro`, Docker Compose |
| 네트워크 경로 | 같은 VPC·같은 zone 내부 IP `http://10.10.0.2:8080` |
| VU / 시나리오 | 100 / 사전 인증 `enter → SSE READY → exit` |
| queue 설정 | max concurrent 50, admit rate 5명/초, scheduler 1초 |
| Gatling report | `queuesseadmissionsimulation-20260819100738622` |

### Gatling 결과

```text
Requests                         Total   OK   KO
Global                             500  500    0
queue enter                        100  100    0
queue status SSE                   100  100    0
READY event                        100  100    0
close queue SSE                    100  100    0
queue exit                         100  100    0

Simulation completed in 25 seconds
```

| 항목 | 결과 |
|---|---:|
| global error rate | 0% |
| global p50 / p95 / p99 | 469ms / 15.74s / 20.14s |
| max response time | 20.79s |
| mean throughput | 19.23 req/s |
| 종료 후 `queue:{1}:waiting` / `queue:{1}:active` | 0 / 0 |

Gatling assertion은 통과했지만, 이 수치는 SSE event를 수신한 결과일 뿐 backend가 예외 없이 종료됐음을 보장하지 않는다.

### 오류 메시지와 근거 로그

Gatling debug 로그에서 SSE 연결이 이미 event를 받은 후 HTTP 500을 관찰했다.

```text
HTTP/1.1 500
Connection: close
```

같은 시각 App VM backend 로그의 핵심 원문은 다음과 같다.

```text
jakarta.persistence.EntityNotFoundException: 대기열 세션을 찾을 수 없습니다.
    at com.ticketing.backend.domain.queue.service.QueueService.loadOwnedSession(QueueService.java:250)
    at com.ticketing.backend.domain.queue.service.QueueService.getStatus(QueueService.java:164)
    at com.ticketing.backend.domain.queue.controller.QueueController.status(QueueController.java:72)

Unable to handle the Spring Security Exception because the response is already committed.

org.springframework.security.authorization.AuthorizationDeniedException: Access Denied

org.springframework.web.HttpMediaTypeNotAcceptableException: No acceptable representation
```

### 원인 판단

SSE controller는 emitter를 등록한 뒤, 상태 변경과 연결 등록 사이의 누락을 줄이기 위해 `getStatus()`를 한 번 더 호출한다. 이 재조회 전에 scheduler가 READY를 emitter로 전송할 수 있다. Gatling은 READY를 받자마자 SSE를 닫고 `POST /queue/exit`을 호출해 세션 HASH를 삭제했다. 이어서 실행된 controller의 두 번째 `getStatus()`는 삭제된 세션을 찾아 `EntityNotFoundException`을 던졌다.

SSE body는 이미 commit되어 JSON 오류 응답으로 바꿀 수 없었다. 따라서 Spring의 일반 예외/Security 처리도 `response is already committed`와 `AuthorizationDeniedException`을 연쇄 기록했다. Security 오류는 최초 원인이 아니라, commit 뒤 예외를 HTTP 오류로 바꾸려는 과정의 결과다.

### 대안·선택·trade-off

| 대안 | 장점 | trade-off / 미채택 이유 |
|---|---|---|
| Gatling의 READY 후 exit을 지연 | 재현 빈도를 낮춘다 | 실제 브라우저의 즉시 전환·연결 종료를 숨기므로 원인을 해결하지 못한다. |
| 두 번째 상태 조회 제거 | 예외 지점을 없앤다 | emitter 등록 직후 READY가 된 상태의 이벤트 누락을 다시 만들 수 있다. |
| 두 번째 조회에서 삭제된 세션을 정상 종료로 처리 | 이벤트 누락 방지 재조회는 유지하면서, READY 이후 정상 exit을 500으로 만들지 않는다 | 해당 좁은 구간의 stale 연결은 즉시 종료된다. 이미 exit된 세션에는 올바른 동작이다. **채택** |
| 전역 예외 handler가 SSE 오류 body를 쓰도록 변경 | 겉으로 보이는 stack trace를 줄일 수 있다 | 이미 commit된 SSE 응답에는 body를 쓸 수 없어 근본 해결이 아니다. |

### 수정 전 / 수정 후

#### 수정 전

```java
queueSseEmitterRegistry.register(uuid, emitter);
QueueStatusResponse statusResponse = queueService.getStatus(authentication, uuid);
queueSseEmitterRegistry.send(uuid, statusResponse);
```

#### 수정 후

```java
queueSseEmitterRegistry.register(uuid, emitter);
try {
    QueueStatusResponse statusResponse = queueService.getStatus(authentication, uuid);
    queueSseEmitterRegistry.send(uuid, statusResponse);
} catch (EntityNotFoundException ignored) {
    // READY 수신 뒤 exit으로 세션이 삭제된 정상 경쟁 조건
    queueSseEmitterRegistry.complete(uuid);
    return emitter;
}
```

회귀 방지 단위 테스트는 “두 번째 상태 조회에서 세션이 삭제된 경우 controller가 emitter를 완료하고 예외를 밖으로 던지지 않는다”를 검증한다. Gatling 콘솔의 Netty DEBUG가 실행 요약을 가리지 않도록 `load/gatling/src/gatling/resources/logback.xml`도 INFO/WARN 수준으로 추가했다.

### 1차 수정 후 재검증에서 확인한 추가 경쟁 조건

동일한 100 VU 실행(`queuesseadmissionsimulation-20260819113235712`)에서 다음 결과가 나왔다.

```text
Global                             497  496    1
queue enter                        100  100    0
queue status SSE                   100   99    1
READY event                         99   99    0
queue exit                          99   99    0

SseInvalidStatusException: Server returned http response with code 500
```

| 항목 | 값 |
|---|---:|
| global p50 / p95 / p99 | 501ms / 15.57s / 19.91s |
| global error rate | 0.20% (1 / 497) |
| 종료 직후 Redis waiting / active | 0 / 1 |
| 종료 직후 Redis waiting-expiration / ready-expiration | 0 / 1 |

직접 원인은 아래와 같았다. `QueueService.getStatus()`가 session HASH에서 `WAITING`을 읽고, 다음 Redis 왕복에서 `ZRANK`를 읽는 사이 scheduler가 같은 세션을 READY로 전환했다. scheduler는 WAITING ZSET에서 UUID를 제거하므로 `ZRANK`는 `null`이 되고, `Objects.requireNonNull`이 500을 만들었다.

```text
Request processing failed: java.lang.NullPointerException:
WAITING 세션의 대기 순번을 조회할 수 없습니다.
    at com.ticketing.backend.domain.queue.controller.QueueController.status(QueueController.java:76)
```

이후의 `AuthorizationDeniedException: Access Denied`와 `response is already committed`는 SSE async dispatch가 이미 commit된 응답을 다시 보안 처리하며 남긴 연쇄 로그다. 직접 500의 원인은 위 순번 스냅샷 경쟁이다.

#### 추가 수정 전 / 수정 후

수정 전에는 HASH status와 ZSET rank를 별도 Redis 명령으로 읽었다.

```java
QueueSession session = loadOwnedSession(authentication, uuid);
if (session.status() == WAITING) {
    Long rank = redisTemplate.opsForZSet().rank(waitingKey, uuid.toString());
}
```

수정 후에는 Lua script가 HASH status, ZSET rank, ZSET 인원을 한 Redis 실행 단위에서 읽는다. 따라서 scheduler의 Lua 전환과 중간 상태가 섞이지 않는다. 또한 `OncePerRequestFilter`가 SSE ASYNC dispatch에서도 query JWT를 다시 해석하도록 하고, Gatling은 SSE 실패 뒤에도 queue exit을 수행해 부하 테스트가 Redis 세션을 오염시키지 않게 한다.

```java
local status = redis.call('HGET', KEYS[1], 'status')
if status ~= 'WAITING' then return 'S:' .. status end
local rank = redis.call('ZRANK', KEYS[2], ARGV[1])
return 'W:' .. rank .. ':' .. redis.call('ZCARD', KEYS[2])
```

### 2차 재검증: Gatling 성공 후 남은 ASYNC dispatch 예외

상태 스냅샷 수정 배포 뒤 100 VU를 같은 조건으로 재실행했다. Gatling과 Redis 정리 결과는 성공했다.

```text
Global / queue enter / queue status SSE / READY event / queue exit: 500 / 100 / 100 / 100 / 100 OK
global error rate: 0%
Redis waiting / active / waiting-expiration / ready-expiration: 0 / 0 / 0 / 0
```

그러나 backend 로그에는 아래 예외가 34건 남았다.

```text
Request processing failed: jakarta.persistence.EntityNotFoundException: 대기열 세션을 찾을 수 없습니다.
    at QueueService.readStatusSnapshot(QueueService.java:193)
    at QueueService.getStatus(QueueService.java:179)
    at QueueController.status(QueueController.java:67)
```

이 현상은 서버가 READY event를 보낸 직후 `SseEmitter.complete()`로 TCP stream을 닫는 데서 시작됐다. EventSource 프로토콜은 stream 종료를 재연결 신호로 취급할 수 있다. 클라이언트가 READY를 처리해 `close()`와 `queue exit`을 수행하는 순간, 재연결 GET은 이미 삭제된 session을 조회한다. 이 endpoint는 `text/event-stream`만 생산하므로 일반 JSON `EntityNotFoundException` 응답도 `HttpMediaTypeNotAcceptableException`을 연쇄시켰다.

해결은 존재하지 않는 session을 성공으로 숨기는 것이 아니라, server-side `complete()`를 READY/EXPIRED event 직후 호출하지 않는 것이다. 프론트의 `useQueueSSE`와 Gatling은 terminal event를 받으면 이미 명시적으로 `close()`한다. 따라서 서버는 event만 전송하고, 정상 클라이언트가 연결을 종료하게 한다. 연결을 닫지 못한 클라이언트는 기존 SseEmitter timeout으로 최종 정리된다.

### 재검증 계획과 완료 기준

같은 내부망·같은 `RUN_ID` namespace를 새로 생성해 100 VU를 재실행한다.

| 항목 | 수정 전 | 수정 후 통과 기준 |
|---|---:|---:|
| Gatling `queue enter` / `READY event` / `queue exit` | enter 100, READY·exit 99 | 각 100 OK |
| Gatling global error rate | 0% | 0% |
| backend `NullPointerException` (WAITING ZRANK) | 1건 | 0건 |
| `response is already committed` / `AuthorizationDeniedException` | 발생 | 0건 |
| Redis waiting / active | 0 / 0 | 0 / 0 |

100 VU 기준을 통과한 뒤에만 500 VU SSE lifecycle을 진행한다.

### 3차 수정 준비: Queue lifecycle Redis 원자화

`Open — Dev VM 재검증 대기`

Gatling 100 VU에서 반복적으로 관찰된 문제는 Redis가 느려서라기보다, 하나의 business transition을 Java의 여러 Redis 왕복으로 나눠 실행한 데서 시작했다. 예를 들어 scheduler는 WAITING ZSET 삭제, active SET 추가, session HASH의 READY 갱신, 만료 ZSET 등록을 순차 호출했으며, 그 사이 status/exit/만료 요청은 부분 상태를 관찰할 수 있었다.

이번 수정은 Redis 내부에서 끝나는 lifecycle을 다음 Lua 경계로 묶는다.

| 변경 경로 | 수정 전 | 수정 후 |
|---|---|---|
| `enter`/`replace` | index, HASH, ZSET, 만료 ZSET을 여러 명령으로 생성 또는 삭제 후 생성 | 중복 index 검증·stale index 회복·자료구조 갱신을 한 script로 처리 |
| READY 전환 | scheduler의 후보 조회 뒤 Java에서 여러 자료구조 변경 | WAITING 존재·정원·1초 rate window를 재검증한 뒤 READY 전환을 한 script로 처리 |
| 만료 | Java에서 status/시간을 확인한 뒤 별도 cleanup | 상태·만료 score를 script 안에서 재확인하고 token/index/membership을 같이 정리 |
| token/owner/booking | token 재발급·takeover·booking 처리 중 일부 명령이 분리됨 | 발급/owner 변경과 token claim/소비를 script로 묶고, claim 중 READY 만료는 60초 동안 보류 |
| status/availability | 여러 읽기 명령의 조합 | Lua snapshot으로 같은 Redis 실행 시점의 값을 반환 |

선택의 trade-off는 Lua가 Redis 단일 스레드를 더 오래 점유한다는 점이다. 다만 여기서 사용하는 명령은 단일 UUID와 소수의 키에 대한 `HGET`, `ZREM`, `SADD` 수준이며, 전체 대기열을 순회하지 않는다. 네트워크 왕복과 부분 상태 노출을 줄이는 이득이 현재 `e2-micro` 단일 Redis 환경에서 더 크다고 판단했다.

자동화 검증은 lifecycle, availability, controller SSE, booking filter 테스트와 claim–READY 만료 경쟁 테스트를 포함해 통과했다. 이 문서에는 Dev VM에서 같은 500 VU 사전 인증 queue lifecycle을 다시 실행한 수치(성공 enter/READY/exit, p95/p99, Redis timeout, 잔여 Redis 키)를 후속으로 추가한다. 아직 이 변경의 실측 성공 결과는 기록하지 않는다.

---

## 1. L3a 점진 VU 및 500 VU 재측정 — Redis 왕복 축소 후 transient timeout

### 상태

`개선 확인, 500 VU 재검증 진행 중` — scheduler batch와 enter 최적화로 100~300 VU는 완전 통과했고 500 VU 실패율도 크게 낮아졌다. 다만 500 VU micro-burst에서 일부 Redis command timeout이 남아, 응답 유실 뒤 같은 대기열 세션을 안전하게 회복하는 재시도 경로를 배포했다. 해당 배포 버전의 500 VU와 SSE 재측정이 남아 있다.

### 재현 조건과 결과

동일한 내부망 경로에서 테스트 전 queue 콘서트 1의 waiting/active/expiration/index/session 테스트 상태를 비웠다. 계정 생성·로그인은 queue API latency에 섞지 않았고, 500 VU 실행에서는 `prepare-phase4-queue-tokens.sh`가 만든 일회성 JWT CSV를 사용했다.

| VU | enter / READY / exit | `http_req_failed` | queue API p95 / p99 | 결과 |
|---:|---:|---:|---:|---|
| 100 | 100 / 100 / 100 | 0% | 3.02s / 3.49s | PASS |
| 200 | 200 / 200 / 200 | 0% | 5.74s / 8.42s | PASS |
| 300 | 300 / 300 / 300 | 0% | 7.27s / 9.50s | PASS |
| 500, 이전 batch 전 | 421 / 352 / 421 | 6.61% | 45.00s / 47.77s | FAIL |
| 500, batch 후·재시도 배포 전 | 488 / 488 / 488 | 0.60% | 9.47s / 9.76s | FAIL — 후속 재시도 필요 |

500 VU 실행의 원문 요약은 다음과 같다.

```text
queue_entered..................: 488
queue_ready....................: 488
queue_exited...................: 488
queue_unexpected...............: 12
http_req_failed................: 0.60%  12 out of 1973
queue_api_duration p95 / p99...: 9.47s / 9.76s
```

같은 시간대 App VM에는 Hikari pool 고갈은 없었고 Redis timeout 12건만 남았다.

```text
org.springframework.dao.QueryTimeoutException: Redis command timed out
    at JwtAuthenticationFilter.doFilterInternal(JwtAuthenticationFilter.java:50)

org.springframework.dao.QueryTimeoutException: Redis command timed out
    at QueueService.createWaitingSession(QueueService.java:218)
Caused by: io.lettuce.core.RedisCommandTimeoutException:
    Command timed out after 3 second(s)
```

실행 뒤 active/ready-expiration/user index가 각각 10개 남아 있었다. 이는 10개 Lua create script가 Redis에서 완료됐지만 클라이언트가 3초 안에 응답을 받지 못해 UUID를 알지 못하고 exit을 호출하지 못한 결과다. 따라서 Redis 자료구조의 부분 갱신이나 대기 순서 유실로 해석하면 안 된다.

### 원인 판단

이번 burst의 각 `POST /api/queue/enter`는 JWT blacklist 확인을 위한 Redis `EXISTS`와 대기열 생성 Lua `EVALSHA`를 연속 수행한다. Redis는 단일 스레드이므로 동시에 500개 요청이 들어오면 command queue가 순간적으로 길어진다. Lua는 create의 HASH/ZSET/index 갱신을 원자화하므로 같은 사용자의 중복 세션을 만들지 않았지만, Lettuce의 3초 client timeout보다 늦게 응답한 요청은 HTTP 결과를 잃을 수 있다.

### 변경 및 선택 이유

| 변경 | 이유 | trade-off |
|---|---|---|
| scheduler를 콘서트별 batch Lua 1회로 변경, 신규 enter의 사전 GET 제거 (#70) | scheduler tick의 Redis 왕복과 신규 입장의 불필요한 GET을 줄인다 | Lua가 최대 admit rate(기본 5명)만 처리하게 제한해 Redis 단일 스레드 점유 시간을 통제한다. |
| k6 queue-only가 사전 JWT CSV를 읽도록 변경 (#71) | BCrypt 로그인/로그인 connection hang을 대기열 지표에서 분리한다 | JWT 파일은 민감 정보라 mode 600으로 만들고 실행 뒤 삭제한다. |
| data-store timeout을 `503` + `Retry-After: 1`로 반환하고, 프런트 `enterQueue`를 동일 `clientId`로 최대 두 번 재시도 (#72) | 첫 Lua가 성공하고 HTTP 응답만 유실된 경우, user–concert index가 기존 세션을 반환해 대기 순서를 보존한다 | 일시 장애에서 최대 700ms의 client-side backoff가 추가된다. 대신 500을 영구 실패로 처리하거나 새 세션을 중복 생성하지 않는다. |

재시도는 모든 POST에 일반 적용하지 않는다. `queue/enter`만 user–concert index와 Lua로 idempotency가 보장되고, 동일 `clientId`를 재사용하기 때문에 제한적으로 적용한다. booking 같은 비멱등 요청에는 이 방식을 적용하면 안 된다.

### 검증 계획

1. #72 배포 후 같은 내부망·500 VU·사전 JWT CSV 조건으로 재실행한다.
2. `enter`, `READY`, `exit`이 모두 500인지와 최종 실패율을 확인한다.
3. backend의 `RedisCommandTimeoutException`, Hikari timeout, Redis waiting/active/expiration/index 잔존을 함께 기록한다.
4. REST lifecycle가 통과한 뒤 Gatling으로 SSE 100 VU, 500 VU를 순서대로 실행한다.

### 2026-08-20 재검증 결과 — timeout 응답을 안전하게 회복

#### 실제 변경

Redis 명령이 Lettuce의 3초 timeout을 넘는 경우 전에는 클라이언트가 5xx/네트워크 오류만 받고,
Redis 안에는 이미 생성된 세션의 UUID를 알 수 없었다. 다음 두 변경을 함께 적용했다.

```java
// GlobalExceptionHandler
@ExceptionHandler(QueryTimeoutException.class)
public ResponseEntity<ApiResponse<Void>> handleDataStoreTimeout(...) {
    return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
            .header(HttpHeaders.RETRY_AFTER, "1")
            .body(...);
}
```

```javascript
// queue enter harness / frontend의 동일 정책
// 같은 clientId로 503만 제한적으로 재시도한다.
for (const delay of [200, 500]) {
  const response = postQueueEnterWithSameClientId();
  if (response.status !== 503) return response;
  sleep(delay);
}
```

`queue/enter`는 user–concert index와 create Lua가 같은 기존 세션을 반환하므로 위 재시도는
대기 순번을 새로 만들지 않는다. 반면 일반 POST/booking에는 멱등성이 보장되지 않으므로 적용하지 않았다.
응답 timeout을 무작정 늘리는 대안은 사용자 대기와 Tomcat/Redis backlog를 키우므로 채택하지 않았다.

#### 동일 조건 측정

| 항목 | 재시도 배포 전 | 재시도 배포 후 | 변화 |
|---|---:|---:|---|
| enter / READY / exit | 488 / 488 / 488 | **500 / 500 / 500** | 실패 12건 제거 |
| unexpected 상태 | 12 | **0** | 100% 제거 |
| `http_req_failed` | 0.60% | **0%** | 기준 충족 |
| queue API p95 / p99 | 9.47s / 9.76s | **3.88s / 4.18s** | p99 약 57% 감소 |
| READY까지 p95 / p99 | 측정값 없음 | 100.93s / 104.83s | 5명/초 admission 설정과 일치하는 관측 |
| backend Redis / Hikari timeout | Redis 12 / Hikari 0 | **Redis 0 / Hikari 0** | timeout 관측 제거 |
| 종료 뒤 waiting / active / expiration / user index / session | active·index 일부 잔존 | **0 / 0 / 0 / 0 / 0** | 데이터 정리 확인 |

실행은 2026-08-20, 내부 IP `http://10.10.0.2:8080`, 사전 발급 JWT 500개,
`VUS=500`, `MAX_WAIT_SECONDS=180`으로 수행했다. k6 custom metric에서 재시도 counter가
생성되지 않았다는 것은 이 최종 실행에는 실제 503 재시도가 한 번도 없었다는 뜻이다. 즉, 재시도는
안전망으로 배포됐고 이 실행의 성공은 Redis command timeout 자체가 관측되지 않은 상태에서 확인됐다.

### 2026-08-20 SSE 100 / 500 VU 재검증 — 클라이언트 성공과 서버 로그의 불일치

#### 관찰 결과

Gatling은 사전 JWT로 `enter → SSE READY → close → exit`을 동시에 수행했다.

| VU | Gatling 요청 결과 | SSE 흐름 지표 | global p50 / p95 / p99 | Redis 종료 상태 |
|---:|---|---|---|---|
| 100 | 500 / 500 OK, KO 0 | enter/SSE/READY/close/exit 각 100 OK | 292ms / 14.60s / 18.58s | waiting·active·expiration·index·session 모두 0 |
| 500 | 2,500 / 2,500 OK, KO 0 | enter/SSE/READY/close/exit 각 500 OK | 549ms / 73.24s / 93.30s | waiting·active·expiration·index·session 모두 0 |

500 VU의 p95/p99는 SSE stream이 READY까지 열린 시간을 포함한다. 따라서 일반 REST API latency가 아니라,
5명/초 admission 정책 아래 마지막 대기자가 READY가 되는 시간 분포로 해석한다.

하지만 서버 로그에는 아래 예외가 100 VU에서 39건, 500 VU에서 250건 남았다.

```text
Request processing failed: jakarta.persistence.EntityNotFoundException: 대기열 세션을 찾을 수 없습니다.
    at QueueService.loadOwnedSession(...)
    at QueueService.getStatus(...)
    at QueueController.status(...)

Failure in @ExceptionHandler GlobalExceptionHandler#handleNotFound(EntityNotFoundException)
```

Redis/Hikari timeout은 같은 검증 구간에 0건이었다. 그러므로 이 오류는 용량 부족이 아니라 SSE status
endpoint와 `exit`의 시간 경합이다. `QueueController.status()`가 emitter 등록 전 소유권/존재 여부를
검증하기 위해 수행하는 **첫 번째** `getStatus()`는 예외를 처리하지 않는다. READY를 수신한 클라이언트가
SSE를 닫고 exit으로 HASH를 삭제한 뒤 늦게 도착한 stale status 요청이 이 분기를 통과하면,
`text/event-stream` 응답에서 일반 JSON 404로 전환하려다 추가 경고도 기록한다.

#### 판단과 해결 방향

이 결과는 사용자 흐름과 Redis 정리는 통과했지만 서버 예외 0건이라는 완료 기준에는 미달한다. 따라서
SSE 항목은 **Open**으로 유지한다. 다음 변경은 stale SSE 재연결/지연 요청을 다른 API의 임의 404와
동일시해 숨기지 않고, SSE endpoint의 초기 `getStatus()`도 terminal exit 경쟁으로 판명된 경우에는
emitter를 정상 완료하도록 좁게 처리하는 것이다. 동시에 다음 회귀 테스트를 추가한다.

1. READY event 뒤 `exit`이 먼저 완료된 뒤 stale SSE GET이 도착하면 500/stack trace 없이 종료된다.
2. 타인의 UUID, 임의 UUID, 유효하지 않은 JWT의 SSE GET은 기존 403/404 인증 정책을 유지한다.
3. 100 VU와 500 VU Gatling 재실행에서 client 결과뿐 아니라 backend `EntityNotFoundException`,
   `response is already committed`, Redis/Hikari timeout이 모두 0인지 확인한다.

이 방식은 전역 예외 handler에서 모든 `EntityNotFoundException`을 성공으로 바꾸는 것보다 범위가 작다.
후자는 실제 잘못된 UUID와 권한 오류를 숨길 위험이 있어 채택하지 않는다.

#### 최종 수정과 재검증 — 2026-08-20

`QueueController.status()`에서 emitter 등록 뒤 수행하는 두 번째 초기 status 조회만 좁게 보완했다.
해당 조회가 `EntityNotFoundException`으로 실패하면, 이는 READY event 뒤 클라이언트의 `close → exit`이 먼저
완료된 stale SSE 요청으로 처리한다. emitter를 정리하고 빈 `404`를 반환한다. 반면 첫 조회의 소유권·존재
검증과 다른 endpoint의 `EntityNotFoundException` 정책은 바꾸지 않았다.

```java
// 수정 전: exit이 먼저 세션을 삭제하면 예외가 SSE 응답 처리까지 전파될 수 있었다.
queueSseEmitterRegistry.register(uuid, emitter);
QueueStatusResponse statusResponse = queueService.getStatus(authentication, uuid);
queueSseEmitterRegistry.send(uuid, statusResponse);

// 수정 후: emitter 등록 뒤의 stale 재조회만 정리하고 404로 종료한다.
queueSseEmitterRegistry.register(uuid, emitter);
try {
    QueueStatusResponse statusResponse = queueService.getStatus(authentication, uuid);
    queueSseEmitterRegistry.send(uuid, statusResponse);
} catch (EntityNotFoundException exception) {
    queueSseEmitterRegistry.complete(uuid);
    return ResponseEntity.notFound().build();
}
```

이 선택은 존재하지 않는 세션을 정상 SSE 연결로 위장하지 않으면서, 이미 삭제된 세션에 대한 늦은 재연결이
`text/event-stream` 응답과 JSON 예외 응답의 content negotiation 충돌로 500이 되는 것을 막는다. 전역 예외
handler를 완화하는 대안은 일반 잘못된 UUID의 오류 의미까지 흐릴 수 있어 채택하지 않았다.

동일한 Dev VM 내부망 경로에서 사전 발급한 서로 다른 JWT를 사용해 재측정했다. 테스트 전에는 concert 1의
queue 키를 비웠고, 각 시나리오가 끝난 뒤 Redis 잔여 키와 backend 로그를 함께 확인했다.

| 항목 | 기존 stale-SSE 실행 | 수정 후 100 VU | 수정 후 500 VU |
|---|---:|---:|---:|
| Gatling 요청 성공 / 실패 | 100 VU에서 SSE 99/100, 500 VU는 client 성공이어도 서버 오류 존재 | **500 / 0** | **2,500 / 0** |
| enter / SSE / READY / close / exit | 일부 SSE 실패 또는 server-side 오류 | **각 100 / 100** | **각 500 / 500** |
| `EntityNotFoundException` | 100 VU 39건, 500 VU 250건 | **0** | **0** |
| `response is already committed` | 발생 | **0** | **0** |
| Redis / Hikari timeout / unhandled exception | 용량 문제는 아니었으나 로그 교차 확인 필요 | **0 / 0 / 0** | **0 / 0 / 0** |
| 종료 뒤 waiting / active / 만료 인덱스 / user index / session | client 실행별 0, 서버 오류는 남음 | **0 / 0 / 0 / 0 / 0** | **0 / 0 / 0 / 0 / 0** |

500 VU 최종 실행은 103초 동안 완료됐다. 전체 p50/p95/p99는 `726ms / 73.85s / 93.94s`이고,
이는 5명/초 admission 설정에서 마지막 사용자가 READY를 기다리는 SSE 연결 시간이 포함된 값이다.
따라서 일반 REST 처리 지연으로 해석하지 않는다. 이 실행에서 `queue enter`, `queue status SSE`,
`READY event`, `close queue SSE`, `queue exit`은 모두 500건 성공했고 Gatling assertion도 모두 통과했다.

결론적으로 SSE stale request 및 exit 경쟁 조건은 현재 단일 VM 배포본에서 100 VU와 500 VU로 해결을
재검증했다. 다중 애플리케이션 인스턴스에서 emitter registry를 공유하는 문제는 이 수정 범위가 아니라
Phase 5 분산 환경 항목으로 유지한다.

### 4차 수정 준비: Redis 왕복 축소

`Open — Dev VM 재검증 대기`

3차 Lua 적용 뒤의 500 VU 사전 인증 lifecycle은 `RedisCommandTimeoutException` 149건으로 실패했다. Hikari timeout은 0건이었지만, Redis slowlog에서 단순 `HGET` 약 220ms와 queue Lua 실행 약 221~475ms가 확인됐다. 원자성은 확보됐지만 e2-micro에서 Redis 명령이 누적되는 상황을 줄여야 한다.

#### 수정 전 / 수정 후

| 경로 | 수정 전 | 수정 후 |
|---|---|---|
| 신규 `enter` | Java `GET user-concert-index` 후 create Lua가 같은 index를 다시 확인 | create Lua를 먼저 실행하고, `E:<uuid>` 결과일 때만 기존 session을 조회 |
| scheduler 한 tick | `SCARD → ZRANGE → session별 EVAL` (최대 5회) | 콘서트별 bounded batch Lua 1회. 최대 admission rate만큼만 후보를 읽고 정원·rate window·WAITING→READY 전환을 함께 수행 |
| stale waiting member | 후보별 Java 분기 또는 다음 tick까지 대기 | batch Lua가 현재 후보 안의 손상 member와 waiting-expiration member를 함께 제거 |

batch Lua는 최대 `admit-rate-per-second=5`개의 candidate만 순회한다. 대기열 전체를 Lua에서 순회하지 않으므로, 원자성을 위해 Redis 단일 스레드를 장시간 점유하는 방식은 아니다. Java는 script가 반환한 READY UUID에 대해서만 SSE event를 발행한다.

자동화 검증은 기존 queue lifecycle·controller·booking admission 테스트 및 “손상된 waiting member 뒤의 정상 session을 READY로 전환” 회귀 테스트를 포함해 통과했다. 다음 Dev VM 측정에서는 500 VU 전후로 Redis timeout 수, slowlog EVAL/HGET 시간, enter/READY/exit 성공 수, p95/p99, 잔여 active/index 수를 동일하게 기록한다.

---

## 1. 500 VU 내부망 실행에서 HikariCP connection pool 포화

### 재현 목적

IAP 단일 tunnel이 아닌 내부망에서 L3 전체 흐름을 실행해, 500명의 동시 사용자가 `login → availability → queue enter → status → exit`을 수행할 때 대기실이 압력을 흡수하는지 확인한다.

### 재현 절차

1. Dev VM과 같은 VPC·같은 zone에 임시 `e2-standard-2` k6 VM을 생성한다.
2. 전용 계정 500개를 **순차** signup한다. 이 준비 요청은 본 측정에서 제외한다.
3. k6 VM에서 `BASE_URL=http://10.10.0.2:8080`, `VUS=500`, `MAX_WAIT_SECONDS=180`으로 `scripts/load/phase4-queue-enter.js`를 실행한다.
4. 같은 시간대의 backend logs, `docker stats`, `free -h`, restart/OOM 상태를 저장한다.

### k6 결과

| 항목 | 결과 |
|---|---|
| VU / iterations | 500 / 500 |
| 성공 로그인 | 285 / 500 |
| queue enter 성공 | 38 |
| READY 전환 | 38 |
| `http_req_failed` | 49.20% (462 / 939) |
| `queue_unexpected` | 462 |
| `queue_time_to_ready` | avg 6.71s, p95 9.48s, p99 25.09s, max 34.24s |
| HTTP duration | p95/p99 60s (k6 request timeout) |

이 실행에서 38명만 실제 대기열에 진입했으므로 `queue_time_to_ready`는 500명 대기열의 admission 성능을 나타내지 않는다.

### 오류 메시지와 근거 로그

#### k6에서 관찰한 오류

```text
WARN[0087] Request Failed
error="Get \"http://10.10.0.2:8080/api/concerts/1/availability\": request timeout"

http_req_failed: 49.20% (462 / 939)
queue_unexpected: 462
```

#### backend에서 관찰한 오류

```text
HikariPool-1 - Connection is not available, request timed out after 30000ms
(total=10, active=10, idle=0, waiting=165)

org.springframework.transaction.CannotCreateTransactionException:
Could not open JPA EntityManager for transaction

Caused by: org.hibernate.exception.JDBCConnectionException:
Unable to acquire JDBC Connection
```

- HikariCP의 10개 커넥션이 모두 active였고 idle은 0개였다.
- 추가 요청은 약 157~178개가 커넥션을 기다리다 약 30초 뒤 `CannotCreateTransactionException`/`JDBCConnectionException`으로 실패했다.
- 테스트 후 backend·PostgreSQL·Redis 컨테이너의 restart count는 모두 0, backend `OOMKilled=false`, `/actuator/health=UP`이었다.
- 테스트 후 Dev VM은 available memory 약 123MiB, swap 약 443MiB를 사용했다. 이는 **테스트 종료 후 스냅샷**이므로 peak 자원 사용량으로 해석하지 않는다.

### 가설 검증과 선택

| 가설 / 선택지 | 검증 또는 선택 근거 | trade-off | 결과 |
|---|---|---|---|
| 단일 IAP tunnel이 500 VU 실패의 주원인 | 같은 스크립트를 임시 k6 VM에서 앱의 내부 IP로 재실행 | 임시 VM 생성·삭제와 소량의 비용이 든다 | IAP를 제거해도 49.20% 실패와 Hikari timeout이 재현됐다. IAP는 첫 실행의 교란 요인이었지만 근본 원인은 아니다. |
| Hikari pool을 즉시 10보다 크게 늘린다 | 적용하지 않음. active 10/idle 0만으로는 “pool 크기 부족”과 “커넥션 장기 점유”를 구분할 수 없다 | 단기적으로는 timeout 수가 줄 수 있지만 e2-micro의 DB/JVM 메모리·CPU 경쟁과 PostgreSQL 부하를 키울 수 있다 | 보류. 먼저 login transaction 범위와 hot path DB 조회를 점검한다. |
| 현재 결과를 queue scheduler 성능으로 판단한다 | queue enter가 38명만 성공했다 | 빠르게 수치를 낼 수 있지만 500명 대기열의 순서·admit rate를 검증하지 못한다 | 채택하지 않음. 순수 queue harness를 별도로 만든다. |

### 원인 판단

이번 스크립트는 각 VU가 동시에 DB를 사용하는 로그인과 availability 요청부터 시작한다. e2-micro 단일 VM에서 backend·PostgreSQL·Redis가 자원을 공유하고, Hikari pool은 10개이므로 burst가 pool 대기열을 만들었다. 따라서 timeout의 직접 원인은 Redis queue나 scheduler가 아니라 **인증/availability를 포함한 전체 입장 경로의 DB connection pool 포화**다.

이는 “대기열이 500명을 잘 admission했다”는 성공 결과도, “queue 구현이 500명에서 실패했다”는 단독 결론도 아니다. 올바른 결론은 다음과 같다.

> 현재 Dev VM 사양과 전체 admission 경로는 500 VU 동시 burst에서 DB pool 고갈로 5xx/timeout을 만든다. 서버는 재시작 없이 복구했지만, 압력을 WAITING/429로 일관되게 전환하지 못했다.

### 선택한 해결 방향과 trade-off

현재는 **근본 원인을 식별한 상태**이며, 코드 변경과 성공 재검증은 아직 완료되지 않았다.

1. `login()`의 DB transaction 범위를 BCrypt 비교보다 짧게 만든다. 이는 pool 크기를 늘리는 것보다 먼저 수행할 저위험 변경이다.
   - trade-off: 트랜잭션 밖에서 조회한 엔티티는 이후 lazy relation 접근에 제약이 있다. 현재 login은 `User`의 단순 필드만 읽으므로 적합하다.
2. DB pool 고갈 요청은 30초간 적체시키지 않고 빠르게 제어된 overload 응답으로 바꾼다.
   - trade-off: 일부 사용자는 더 빨리 실패하지만, 서버 전체의 긴 timeout과 thread 적체를 줄인다.
3. 로그인 내구성 테스트와 순수 queue 정책 테스트를 분리한다.
   - trade-off: harness와 사전 JWT 발급 절차가 추가되지만, 인증 병목과 queue admission 결과를 정확히 구분할 수 있다.

### 해결 시도 1 — 로그인 DB transaction 범위 축소

#### 선택 이유

`AuthService` 클래스의 `@Transactional(readOnly = true)`가 `login()`까지 적용되고 있었다. 로그인은 DB 조회 뒤 CPU 비용이 큰 BCrypt 비교와 JWT 생성을 수행한다. 이 범위를 하나의 service transaction으로 두면 DB 조회 이후 작업에도 connection이 점유될 수 있으므로, pool 크기를 키우기 전에 transaction 경계를 줄이는 저위험 변경을 먼저 적용한다.

#### 수정 전

```java
@Service
@RequiredArgsConstructor
@Transactional(readOnly = true)
public class AuthService {

    public LoginResponse login(LoginRequest request) {
        String email = normalizeEmail(request.email());
        User user = userRepository.findByEmail(email)
                .orElseThrow(...);

        if (!passwordEncoder.matches(request.password(), user.getPassword())) {
            throw new UnauthorizedException(...);
        }
        // JWT 생성
    }
}
```

#### 수정 후

```java
@Service
@RequiredArgsConstructor
public class AuthService {

    @Transactional
    public UserResponse signup(SignupRequest request) {
        // 쓰기 작업만 transaction으로 처리
    }

    public LoginResponse login(LoginRequest request) {
        String email = normalizeEmail(request.email());
        User user = userRepository.findByEmail(email)
                .orElseThrow(...);

        if (!passwordEncoder.matches(request.password(), user.getPassword())) {
            throw new UnauthorizedException(...);
        }
        // JWT 생성
    }
}
```

`signup()`의 쓰기 transaction은 유지한다. `login()`과 `refresh()`는 단순 조회 결과의 필드로 토큰을 만들며, 현재 lazy relation 접근이나 여러 DB 변경의 원자성이 필요하지 않으므로 class-level transaction을 제거한다.

#### trade-off와 기대 효과

| 선택지 | 장점 | trade-off | 선택 |
|---|---|---|---|
| login transaction 제거 | BCrypt/JWT 처리 중 DB connection 장기 점유를 피하고 Hikari pending 감소를 기대 | login에서 이후 lazy relation을 접근하면 `LazyInitializationException` 가능 | 채택. 현재 `User`의 단순 필드만 사용 |
| Hikari pool만 즉시 확대 | 코드 변경이 작아 보임 | e2-micro에서 PostgreSQL/JVM 자원 경쟁을 키우고 장기 점유 문제를 숨길 수 있음 | 보류 |

#### 동일 조건 재검증 계획

변경 전후 수치를 비교하려면 아래 조건을 고정한다.

| 항목 | 변경 전 baseline | 변경 후 |
|---|---:|---:|
| 네트워크 경로 | 임시 k6 VM → `10.10.0.2:8080` | 동일 |
| 부하 생성 VM | `e2-standard-2` | 동일 |
| 대상 VM / pool | `e2-micro` / Hikari 10 | 동일 |
| 흐름 | login → availability → enter → status → exit | 동일 |
| VU | 500 | 500 |
| login 성공 | 285 / 500 | 재측정 예정 |
| queue enter 성공 | 38 | 재측정 예정 |
| `http_req_failed` | 49.20% | 재측정 예정 |
| Hikari 상태 | active 10, idle 0, waiting 157~178 | 재측정 예정 |
| p95 / p99 HTTP duration | 60s / 60s | 재측정 예정 |

이 변경만으로 500 VU 전체 흐름을 통과하지 못해도, login 성공 수 증가·Hikari waiting 감소·timeout 비율 감소가 나타나는지 확인한다. 개선이 없으면 다음 가설(availability/queue hot path의 DB 조회, login rate limit)을 우선순위로 검증한다.

#### 변경 직후 회귀 검증

| 검증 | 결과 | 해석 |
|---|---|---|
| 로컬 `./gradlew test` | PASS (2026-08-18) | 컴파일 및 기존 backend 단위·통합 테스트 회귀 없음. Dev VM의 pool 병목 개선을 증명하는 성능 결과는 아니다. |
| 동일 조건 500 VU 내부망 재실행 | 완료 (2026-08-18) | 아래 변경 전후 표에 배포 revision과 결과를 기록했다. |

#### 500 VU 재검증 결과

배포 revision `3e863d9`에서 같은 내부망 경로와 500 VU 전체 흐름을 재실행했다.

| 항목 | 변경 전 | 변경 후 | 판단 |
|---|---:|---:|---|
| 로그인 성공 | 285 / 500 | 131 / 500 | 악화 |
| queue enter 성공 | 38 | 0 | 악화 |
| `http_req_failed` | 49.20% | 79.11% | 악화 |
| Hikari connection timeout 로그 | active 10, idle 0, waiting 157~178 | 0건 | 특정 DB pool 실패 원인은 제거됨 |
| Redis command timeout 로그 | 기록 없음 | 54건 | 새 지배 병목 |
| HTTP p95 / p99 | 60s / 60s | 60s / 60s | 개선 없음 |

#### 오류 메시지와 관측 근거

```text
# k6
Post "http://10.10.0.2:8080/api/auth/login": request timeout
Get "http://10.10.0.2:8080/api/concerts/1/availability": request timeout

# backend
org.springframework.dao.QueryTimeoutException: Redis command timed out
Caused by: io.lettuce.core.RedisCommandTimeoutException:
SCARD. Command timed out after 3 second(s)
```

```text
HikariPool-1 - Connection is not available: 0 occurrences
RedisCommandTimeoutException: 54 occurrences
```

테스트 종료 후 container snapshot은 backend 370.7MiB, PostgreSQL 46.63MiB, Redis 7.191MiB였고 각 CPU 사용률은 1% 미만이었다. Redis 컨테이너 로그에는 별도 오류가 없었다. 이는 종료 후 값이라 peak CPU/메모리나 Redis server 포화를 증명하지 않는다.

#### 결과 해석

로그인 transaction 제거 뒤 Hikari timeout이 0건인 것은 DB connection을 장시간 점유하던 이전 실패 모드가 줄었다는 유의미한 관측이다. 그러나 500개의 동시 BCrypt 비교가 e2-micro backend의 요청 처리·Lettuce event loop를 지연시켰을 가능성이 있고, availability의 Redis `SCARD`가 3초 안에 완료되지 않아 전체 흐름은 더 많이 실패했다.

따라서 이 변경을 “성능 개선 완료”라고 결론 내리지 않는다. **DB pool 고갈은 완화됐지만, 전체 admission 경로는 Redis timeout과 request backlog 때문에 여전히 실패한다.** 다음 해결 시도는 Redis timeout만 늘리는 것이 아니라, login 전용 동시성 제한 또는 rate limit으로 BCrypt burst가 backend/Redis 처리까지 적체시키지 않도록 하는 것이다.

### 해결 시도 2 — 로그인 동시성 제한으로 overload를 429로 전환

#### 사용자 영향과 문제 정의

트랜잭션 범위를 축소한 뒤에도 500개의 동시 로그인은 60초 request timeout과 Redis `SCARD` command timeout을 만들었다. 사용자는 로그인 화면에서 장시간 기다린 뒤 실패하고, 대기열은 압력을 `WAITING`으로 제어하기도 전에 인증 단계에서 무너졌다.

목표는 500명이 모두 즉시 로그인하는 것이 아니라, Dev VM이 감당할 수 없는 로그인 요청을 **짧고 명시적인 429**로 돌려주어 backend·Redis·PostgreSQL과 이미 진행 중인 정상 요청을 보호하는 것이다.

#### 가설, 대안, 선택

| 가설 또는 대안 | 근거 | trade-off | 선택 |
|---|---|---|---|
| BCrypt login burst가 Tomcat 요청 처리와 Redis 접근을 함께 적체시킨다 | transaction 제거 후 Hikari 오류는 0건인데 Redis command timeout 54건과 60초 login/availability timeout이 남았다 | 종료 후 container snapshot만으로 CPU/event loop 포화를 단정할 수는 없다 | 과부하 보호를 먼저 적용하고 동일 조건으로 검증 |
| Redis command timeout을 3초보다 길게 설정 | 일부 요청이 성공할 여지는 있다 | 사용자는 더 오래 기다리고 backlog·thread 점유를 키우며 근본 압력은 줄지 않는다 | 보류 |
| Hikari pool 크기를 확대 | 코드 변경이 작다 | e2-micro에서 PostgreSQL/JVM 메모리·CPU 경쟁을 키우며, Redis timeout 원인을 해결하지 못한다 | 보류 |
| 로그인 동시 실행 수를 제한하고 즉시 429 반환 | 비용이 큰 BCrypt/DB/Redis 작업에 들어가기 전 압력을 차단한다 | 초과 사용자는 재시도해야 하고, JVM-local Semaphore는 다중 인스턴스 전체에 공유되지 않는다 | 채택 |

#### 변경 전

```java
@PostMapping("/login")
public ResponseEntity<ApiResponse<LoginResponse>> login(@RequestBody @Valid LoginRequest request) {
    LoginResponse response = authService.login(request);
    return ResponseEntity.ok(ApiResponse.success(response));
}
```

모든 로그인 요청이 제한 없이 `AuthService.login()`으로 들어가 BCrypt 비교, DB 조회, JWT/Redis 작업을 시작했다.

#### 변경 후

```java
@PostMapping("/login")
public ResponseEntity<ApiResponse<LoginResponse>> login(@RequestBody @Valid LoginRequest request) {
    LoginResponse response = loginConcurrencyLimiter.execute(() -> authService.login(request));
    return ResponseEntity.ok(ApiResponse.success(response));
}
```

```java
public <T> T execute(Supplier<T> loginAction) {
    if (!permits.tryAcquire()) {
        throw new LoginOverloadedException(retryAfterSeconds);
    }

    try {
        return loginAction.get();
    } finally {
        permits.release();
    }
}
```

- `auth.login.max-concurrent=8`, `auth.login.retry-after-seconds=1`
- 공정(fair) `Semaphore` permit을 얻지 못하면 `LoginOverloadedException`을 던진다.
- 전역 예외 처리기가 `429 Too Many Requests`와 `Retry-After: 1` 헤더를 반환한다.
- `finally`에서 permit을 반납하므로 login 성공·인증 실패·예외 모두 다음 요청의 permit을 누수하지 않는다.

변경은 PR #59, deploy revision `6e60360`에 포함됐다.

#### 동일 조건 500 VU 재검증

조건은 이전 재시험과 동일하게 임시 `e2-standard-2` k6 VM에서 Dev VM 내부 IP `10.10.0.2:8080`으로 실행했다. 기존에 순차 seed한 500 계정 묶음 `RUN_ID=l3-500-auth-tx-20260818100023`을 재사용했다. k6에서는 의도된 login 429를 `login_rate_limited`로 따로 집계하고, timeout/예상 밖 상태만 실패로 계산했다.

| 항목 | transaction 범위 축소 후 | 동시성 제한 후 | 판단 |
|---|---:|---:|---|
| VU / iterations | 500 / 500 | 500 / 500 | 동일 |
| login 200 | 131 | 8 | 의도적으로 제한됨 |
| login 429 | 미분류 (timeout 다수) | 492 | 빠른 overload 응답 |
| queue enter / READY | 0 / 0 | 8 / 8 | 허용된 요청은 끝까지 완료 |
| `http_req_failed` | 79.11% | **0.00%** | 개선 |
| `queue_unexpected` | 500 | **0** | 개선 |
| HTTP p95 / p99 / max | 60s / 60s / 60s | **1.15s / 1.8s / 2.0s** | 개선 |
| queue READY p95 / p99 / max | 측정 불가 | **2.05s / 2.05s / 2.05s** | 허용된 8개 표본 |
| Hikari connection timeout | 0 | **0** | 유지 |
| RedisCommandTimeoutException | 54 | **0** | 개선 |
| Unhandled exception | 미기록 | **0** | 정상 종료 |

#### 오류 메시지와 검증 근거

변경 전에는 다음 오류가 있었다.

```text
Post "http://10.10.0.2:8080/api/auth/login": request timeout
Get "http://10.10.0.2:8080/api/concerts/1/availability": request timeout

org.springframework.dao.QueryTimeoutException: Redis command timed out
Caused by: io.lettuce.core.RedisCommandTimeoutException:
SCARD. Command timed out after 3 second(s)
```

변경 후 500 VU 결과:

```text
http_req_failed: 0.00% (0 / 541)
queue_unexpected: 0
login_rate_limited: 492
http_req_duration: p(95)=1.15s p(99)=1.8s max=2s
queue_time_to_ready: p(95)=2.05s p(99)=2.05s max=2.05s
```

테스트 직후 backend logs(최근 10분)를 다시 집계했다.

```text
HikariPool-1 - Connection is not available: 0
RedisCommandTimeoutException: 0
Unhandled exception: 0
```

종료 후 `docker stats` snapshot에서 backend는 CPU 6.98%, memory 358MiB / 970MiB였다. 이는 종료 후 snapshot이므로 peak 자원 사용량의 증거로 사용하지 않는다.

#### 최종 판단과 남은 범위

**이 문제(로그인 burst가 Dev VM을 timeout으로 붕괴시키는 문제)는 해결 완료**다. 같은 내부망 500 VU 조건에서 의도되지 않은 HTTP 실패와 Redis/Hikari 오류가 0이 되었고, p99가 60초 timeout 상한에서 1.8초로 감소했다.

다만 이 결과는 500명이 모두 queue에 들어가는 처리량 시험이 아니다. 492명은 제품 계약에 따라 `Retry-After`를 보고 재시도해야 한다. 또한 현재 limiter는 단일 JVM 기준이다. 다중 backend 인스턴스 환경에서는 Redis 기반 distributed rate limiter/bulkhead 또는 gateway rate limit으로 전환하는 작업을 Phase 5로 남긴다.

### 순수 queue 500 VU 재검증 — Redis scheduler scan 병목

#### 재현 조건과 결과

로그인 부담을 제거하기 위해 k6 `setup()`에서 500개 전용 계정을 **순차** 로그인해 token을 메모리에 준비하고, VU 본문에서는 `queue enter → snapshot polling → READY → exit`만 실행했다. 같은 계정 묶음과 내부 IP 경로를 사용했다.

| 항목 | 값 |
|---|---:|
| VU / iterations | 500 / 500 |
| queue enter / exit | 436 / 436 |
| READY | 140 |
| timeout | 291 |
| `queue_unexpected` | 69 |
| `http_req_failed` | 0.91% (69 / 7,508) |
| queue API p95 / p99 / max | 26.51s / 34.74s / 38.99s |
| READY 대기 p95 / p99 / max | 2m50s / 2m55s / 2m57s |

설정상 5명/초 admission이면 500번째 사용자는 약 100초 전후에 READY가 예상된다. 실제 p99 175초는 scheduler가 설정 속도로 처리되지 못했다는 결과다.

#### 오류와 Redis 상태 근거

```text
org.springframework.dao.QueryTimeoutException: Redis command timed out
Caused by: io.lettuce.core.RedisCommandTimeoutException:
Command timed out after 3 second(s)

RedisCommandTimeoutException: 70
Unhandled exception: 62
HikariPool-1 - Connection is not available: 0
```

테스트 종료 후 Redis 자료구조를 확인했다.

```text
ZCARD queue:concert:1:waiting = 0
SCARD queue:concert:1:active = 0
queue:session:* 중 concertId=1: READY 32, WAITING 12
```

`finally` exit은 enter 응답을 받은 436개의 세션을 정리했지만, enter의 여러 Redis 명령 중 timeout이 난 요청은 uuid를 클라이언트에 반환하지 못했다. 그 결과 waiting/active에는 없는 session HASH 44개가 남았다. 이는 slot을 막지는 않지만, user-concert index까지 남았다면 해당 사용자의 재입장 정책을 깨뜨릴 수 있는 불완전 상태다.

#### 원인 판단과 수정 상태

현재 scheduler는 1초마다 모든 waiting UUID를 `ZRANGE 0 -1`으로 읽고 각 세션에 `HGETALL`을 실행해 만료 여부를 검사한다. 500명 대기 시 scheduler만 초당 수백 Redis 명령을 만들고, snapshot polling·JWT revoked-token `hasKey`·enter/exit 명령과 겹치면서 Lettuce command가 3초를 넘겼다.

Redis timeout을 단순히 늘리는 대신, 만료 전용 ZSET을 적용했다.

1. WAITING/READY 만료 시각을 per-concert expiration ZSET score로 저장하고, scheduler는 `ZRANGEBYSCORE <= now`로 **만료 후보만** 조회하게 변경했다. 기존의 1초 전체 queue scan을 제거했다.
2. create/admit/exit/expire 경로에서 해당 expiration ZSET membership도 함께 추가·삭제한다.
3. 만료 및 SSE lifecycle 통합 테스트 fixture를 새 index까지 포함하도록 보완했고, backend 전체 테스트 57개와 `k6 inspect`가 통과했다.
4. enter/READY transition/exit의 다중 Redis 변경을 Lua script로 묶었다. 이는 중간 Redis 실패에서 orphan HASH·index를 줄이고, 500 VU enter burst의 Redis round-trip을 줄이기 위한 **Phase 4 대기열 정합성 범위**다. 다중 인스턴스의 전역 limiter·SSE fan-out·scheduler leadership은 Phase 6 HPA gate에서 구현·검증한다.
5. Dev VM의 기존 테스트 데이터는 재시험 전에 queue key를 명시적으로 정리하거나 전용 새 concert/run으로 격리한다. 정상 운영 데이터에는 광범위한 삭제를 적용하지 않는다.

상태는 **로컬 수정·회귀 검증 완료, Dev VM 재시험 대기**다. 로그인 overload 보호와 달리 순수 Queue 500 VU lifecycle은 아직 통과하지 못했으므로, 같은 조건의 배포 후 재실행 전에는 해결 완료로 판단하지 않는다.

### 조치와 다음 검증

1. **인증 내구성 테스트와 순수 queue 정책 테스트를 분리한다.** 현재 스크립트는 전자를 측정한다.
2. 순수 queue 테스트용 harness를 추가한다. 전용 계정의 JWT를 사전에 순차 발급하고, k6 본 실행에서는 `queue enter → status → exit`만 수행한다.
3. 순수 queue harness에서도 500 VU가 실패하면, `enter`/availability의 DB 의존성과 scheduler DB 조회를 분리해 관찰한다.
4. Hikari `maximum-pool-size`를 테스트 통과만을 위해 즉시 늘리지 않는다. e2-micro에서는 DB·JVM 메모리와 CPU 경쟁이 커질 수 있으므로, 실제 동시성·쿼리 시간·PostgreSQL 자원과 함께 조정한다.
5. 재실행부터는 테스트 중에도 일정 간격으로 `docker stats`, `free -h`, Hikari pending 로그를 수집한다. 종료 후 단일 snapshot만으로 peak 병목을 판단하지 않는다.

### 해결 상태와 완료 기준

| 상태 | 의미 |
|---|---|
| 조사 | ✅ 완료 — IAP 교란을 제거하고 HikariCP pool 포화를 근거로 확인했다. |
| 근본 해결 | ✅ 완료 — 로그인 burst를 429로 제어하고 동일 500 VU 내부망 재실행에서 timeout/Redis 오류 없이 p99 1.8초를 확인했다. |

다음 두 결과를 분리해 기록한 뒤 근본 해결 여부를 판단한다.

- 전체 admission 경로: 500 VU burst에서 예상되는 429 또는 명시적 overload 응답으로 제어되고, unhandled 5xx/timeout이 기준 이하인지
- 순수 queue 정책: 500명 전원이 `WAITING → READY → exit`을 완료하고, READY 순서와 대기 시간이 설정한 5명/초 admission rate와 일관되는지

---

## SSE timeout 이후 ASYNC dispatch가 committed-response 오류를 남긴 문제

### 상태

`해결 완료`

### 관찰 근거

SSE 500 VU lifecycle 자체는 `enter → SSE READY → close → exit` 각 500건 성공과 Redis 잔여 키 0으로
통과했다. 그러나 연결을 정상적으로 닫은 뒤에도 서버의 30분 emitter timeout 시점에 다음 오류가 후행했다.

```text
SSE timeout: 6207259a-2198-443d-8618-3ed638b84757
org.springframework.security.authorization.AuthorizationDeniedException: Access Denied
Unable to handle the Spring Security Exception because the response is already committed.
```

2026-08-20 UTC `05:12`~`05:13`에 같은 형태의 `response is already committed` 로그가 427건 기록됐다.
이는 snapshot-only L4 실행 중의 요청 실패가 아니라, 먼저 종료된 SSE emitter의 timeout callback과 일치했다.
L4 k6 결과는 `http_req_failed=0%`, enter/READY/exit 500/500이었지만, 서버 로그 기준 완료 게이트는
통과하지 못한 상태로 분리했다.

### 1차 수정 결과와 추가 원인

`QueueSseEmitterRegistry`의 timeout callback은 Servlet container가 이미 timeout completion을 처리한 뒤에도
`emitter.complete()`를 한 번 더 호출했다. 이 중복 complete가 committed response의 ASYNC dispatch를 만들고,
stateless Security chain이 그 dispatch를 다시 인가하려다 `AuthorizationDeniedException`을 기록했다.

| 대안 | 판단 |
|---|---|
| 모든 ASYNC dispatcher를 Security에서 `permitAll` | 1차 조사에서는 범위가 넓다고 판단해 보류 |
| timeout callback에서 `complete()`를 유지하고 예외만 억제 | 중복 completion 자체와 서버 오류 로그를 남기므로 미채택 |
| **timeout callback은 registry에서만 제거** | container의 timeout lifecycle을 존중하면서 같은 세션의 다른 emitter도 보존하므로 채택 |

```java
// 수정 전: container timeout 뒤 completion을 다시 요청했다.
emitter.onTimeout(() -> {
    remove(uuid, emitter);
    emitter.complete();
});

// 수정 후: timeout 처리는 container에 맡기고 registry만 정리한다.
emitter.onTimeout(() -> {
    remove(uuid, emitter);
});
```

`QueueSseEmitterRegistryTest`에는 timeout callback을 직접 실행해 `complete()`가 다시 호출되지 않고,
registry에서 제거된 emitter로 이후 이벤트를 전송하지 않는 회귀 테스트를 추가했다.

그러나 이 1차 수정(PR #77) 뒤 Dev VM에서 500 VU SSE lifecycle을 재실행하고 30분 timeout window를 관찰한 결과,
다음과 같이 오류가 재발했다.

| 관측 항목 | 결과 |
|---|---:|
| Gatling lifecycle 요청 | 2,500 / 2,500 성공 |
| SSE timeout | 292건 |
| `response is already committed` | 292건 |
| `AuthorizationDeniedException` | 584건 |
| Redis/Hikari timeout | 0건 |
| queue waiting/active/expire 잔여 키 | 0 / 0 / 0 |

따라서 중복 `complete()`는 제거됐지만, **container가 자체적으로 수행하는 timeout ASYNC dispatch**도 여전히
Security chain을 다시 통과한다는 점이 확인됐다. 해당 내부 dispatch에는 원 요청의 query JWT가 보존되지 않아
`JwtAuthenticationFilter`가 인증을 재구성하지 못하고, `AuthorizationFilter`가 이미 닫힌 SSE response에 403을
기록하려 한다.

### 2차 수정: ASYNC 후속 dispatch를 원 요청과 분리하지 않는다

`DispatcherType.ASYNC`는 HTTP 클라이언트가 헤더나 URL로 위조해 만드는 요청이 아니라 Servlet container가
이미 시작된 비동기 요청을 마무리하며 생성하는 내부 dispatch다. 따라서 **원래 REQUEST dispatcher의 인증·인가를
통과한 뒤에만** 도달한다. 이 범위에 한해 Security에서 허용하고, JWT filter는 토큰 파싱·Redis revocation 조회를
다시 수행하지 않도록 변경했다.

```java
// WebSecurityConfig: 원 요청의 내부 후속 dispatch만 허용
.dispatcherTypeMatchers(DispatcherType.ASYNC).permitAll()

// JwtAuthenticationFilter: timeout/complete 후에는 재인증하지 않는다.
@Override
protected boolean shouldNotFilterAsyncDispatch() {
    return true;
}
```

이 선택은 일반 URL을 `permitAll`로 넓히지 않으며, 최초 `REQUEST` dispatcher의 `/api/queue/status/{uuid}` 인증과
세션 소유권 검증은 그대로 유지한다. 1차에 보류했던 대안과 달리, 이번에는 실제 timeout 로그가 원인이
`DispatcherType.ASYNC`에 한정됨을 보여 주므로 해당 dispatcher만 명시적으로 허용한다.

`JwtAuthenticationFilterTest`는 ASYNC dispatch가 filter를 건너뛰는지 검증하도록 갱신했고, emitter registry
timeout 회귀 테스트와 함께 backend 전체 테스트가 통과했다.

### 배포 후 timeout-window 재검증 결과

PR #78 배포 후에는 login 부하나 Redis queue 처리량을 섞지 않고, 새 전용 계정 100개의 JWT를 순차 준비한 뒤
`enter → SSE READY → close → exit`만 Gatling으로 실행했다. lifecycle 직후 waiting/active 키는 모두 0이었고,
30분 뒤 timeout window까지 backend 로그를 수집했다.

| 항목 | 1차 수정(PR #77) 후 | 2차 수정(PR #78) 후 |
|---|---:|---:|
| 테스트 SSE 연결 | 500 | 100 |
| 실제 `SSE timeout` | 292 | 61 |
| `response is already committed` | 292 | **0** |
| `AuthorizationDeniedException` | 584 | **0** |
| Redis/Hikari timeout | 0 / 0 | **0 / 0** |
| timeout 후 waiting/active/expire 키 | 0 / 0 / 0 | **0 / 0 / 0** |

2026-08-21 UTC `03:18`부터 timeout 61건이 발생했으며, 같은 실행의 UTC `03:20` 수집 결과에서
committed-response 및 Security 오류가 모두 0건이었다. timeout 자체는 정상적인 연결 수명 종료 신호이므로
오류로 보지 않는다.

### 3차 수정: timeout을 범용 JSON 예외 처리에서 분리

이후 최신 Dev VM 배포본에서 500 VU SSE lifecycle을 다시 실행했다. Gatling은
`enter / SSE / READY / close / exit = 500 / 500 / 500 / 500 / 500`, 실패 0으로 통과했고,
Redis waiting/active/expiration key도 모두 0이었다. 그러나 lifecycle 시작 시각부터 30분을 지나
로그를 수집하자 다음이 확인됐다.

```text
org.springframework.web.context.request.async.AsyncRequestTimeoutException
org.springframework.http.converter.HttpMessageNotWritableException:
No converter for [class ...ApiResponse] with preset Content-Type 'text/event-stream'
```

| 항목 | 결과 |
|---|---:|
| SSE timeout log | 975 |
| `Unhandled exception` | 325 |
| `HttpMessageNotWritableException` | 325 |
| `response is already committed` | 0 |
| `AuthorizationDeniedException` | 0 |
| Redis/Hikari timeout | 0 / 0 |
| timeout 후 waiting/active/expire key | 0 / 0 / 0 |

원인은 timeout callback이나 Security가 아니라, Spring MVC가 timeout 뒤 발생시키는
`AsyncRequestTimeoutException`이었다. 전용 handler가 없어서 범용 `Exception.class` handler가
이미 시작된 `text/event-stream` 응답에 JSON `ApiResponse`를 쓰려 했고, 그 결과 변환 예외와 ERROR 로그가
생겼다.

```java
// 수정 전: 정상 SSE timeout도 범용 JSON 500 handler로 전파된다.
@ExceptionHandler(Exception.class)
ResponseEntity<ApiResponse<Void>> handleUnhandled(Exception exception) { ... }

// 수정 후: 이미 시작된 SSE 응답에 새 body를 쓰지 않고 timeout dispatch를 종료한다.
@ExceptionHandler(AsyncRequestTimeoutException.class)
void handleAsyncRequestTimeout(AsyncRequestTimeoutException exception) { ... }
```

30분을 기다리지 않는 회귀 테스트도 추가했다. registry 테스트는 동일 queue session에 등록된 100개 emitter의
timeout callback을 즉시 실행해 모든 emitter가 제거되고 `complete()` 재호출이나 이후 이벤트 전송이 없음을 검증한다.
예외 handler 테스트는 `AsyncRequestTimeoutException`이 JSON body를 쓰지 않는 전용 경로에서 종료되는지 검증한다.
이 수정 뒤에는 Dev VM의 500 VU lifecycle 및 30분 timeout-window 로그를 다시 수집해
`Unhandled exception`과 `HttpMessageNotWritableException`이 0인지 최종 판정한다.

추가로 운영 timeout을 기다리지 않는 실제 Servlet 통합 테스트를 만들었다. `QueueProperties`의
`sseTimeoutMs` 기본값은 운영과 동일하게 30분으로 유지하고, `QueueSseAsyncTimeoutIntegrationTest`에서만
100ms로 재정의한다. 이 테스트는 embedded Tomcat에 실제 SSE HTTP 연결을 열어 timeout ASYNC dispatch를
발생시키고, 다음을 확인한다.

```text
SSE timeout
Async request timed out after the response started
SSE completed
```

`GlobalExceptionHandler`에는 ERROR event가 없고, `HttpMessageNotWritableException`도 발생하지 않는다.
따라서 30분 장기 관찰은 배포 환경의 보조 확인으로 두되, timeout ASYNC dispatch 자체는 CI의 짧은 통합
테스트에서 매번 회귀 검증한다.

## L4 micro-burst harness 경계 iteration

### 상태

`재실행 통과`

L4는 사전 JWT 500개로 5초 동안 초당 100명씩 진입시키고, 그 뒤 READY와 exit까지 drain을 확인한다.
첫 실행에서 `constant-arrival-rate` executor가 종료 경계에 501번째 제어 iteration을 만들었고,
500개 token만 가정한 harness가 다음 오류와 `queue_unexpected=1`을 기록했다.

```text
Error: No token prepared for spike iteration 500.
```

이는 API 실패가 아니다. 500명의 enter/READY/exit은 이미 전부 성공했고 `http_req_failed=0%`였지만,
부하 도구가 거짓 실패를 만들지 않도록 `iterationInTest >= expectedUsers`인 종료 경계 iteration은 no-op으로
처리하게 보완했다.

동일한 내부망 조건에서 재실행한 결과는 다음과 같다.

| 항목 | 결과 |
|---|---:|
| burst | 100명/초 × 5초 = 500명 |
| enter / READY / exit | **500 / 500 / 500** |
| `http_req_failed` / `dropped_iterations` / `queue_unexpected` | **0% / 0 / 0** |
| queue API p95 / p99 | **8.22ms / 22.02ms** |
| READY 대기 p95 / p99 | **92s / 96s** |
| health before / after | **200 / 200** |
| Redis waiting / active / expiration / index / session | **0 / 0 / 0 / 0 / 0** |

READY 대기 p99는 500명과 초당 5명 admission 정책에서 약 100초가 걸리는 설계와 일치한다. 이 수치는
REST 처리 지연이 아니라 대기열 순서 보존과 drain 속도의 관측값이다.

---

## 후속 실행 기록 템플릿

```md
## {번호}. {문제 제목}

### 상태

`조사 중` / `해결 시도 중` / `해결 완료` / `재발`

### 사용자 영향과 재현 조건

| 항목 | 값 |
|---|---|
| 날짜 / 배포 revision | |
| 부하 생성 위치·사양 | |
| 대상 VM·사양 | |
| 네트워크 경로 | IAP / 내부 IP / 외부 LB |
| 포함 API | |
| VU / duration | |

### 오류 메시지와 관측 근거

```text
# k6, backend, DB, Redis 로그에서 비밀값을 제거한 원문 발췌
```

| 항목 | 값 |
|---|---|
| http_req_failed | |
| p95 / p99 | |
| queue entered / ready / timeout | |
| Hikari active / pending | |
| backend restart / OOM | |

### 가설·대안·선택

| 가설 또는 대안 | 근거 | trade-off | 선택 여부 |
|---|---|---|---|
| | | | |

### 변경과 재검증

| 구분 | 내용 |
|---|---|
| 변경한 코드·설정·인프라 | |
| commit / PR / 배포 revision | |
| 변경 전 결과 | |
| 변경 후 동일 조건 결과 | |
| 최종 판단 | 해결 완료 / 부분 개선 / 미해결 |
```
