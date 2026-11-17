# Phase 7 서버 내부 추적 준비

> 앞부분은 초기 진단 이미지 준비 당시의 기록이다. 날짜별 배포·실험 결과를 아래에 보존한다. 요청 event/Redis 관측은 #101로 실제 dev 적용됐고 도구 gate 후 2026-10-08 승인된 1,250 VU를 진단했다. [현재 실패 경로·수집 한계·다음 관측 보완](PHASE7_REQUEST_DEV_ROLLOUT.md#2026-10-08-새-request-profile-1250-vu-진단-중단)을 따른다.

## 진단 이미지는 무엇인가

`backend:phase7-observe-6505959-otel2311`은 **느려진 요청의 원인을 찾기 위한 진단용 backend 이미지**다.
기존 앱의 비즈니스 로직·API·DB migration을 그대로 두고 OpenTelemetry Java agent만 추가한다.
기존/진단 앱 JAR의 SHA-256이 같음을 확인했다. 단일 Pod의 처리 용량을 높이는 변경은 아니다.

요청이 5초 안에 끝나지 않으면 총 시간만으로는 원인을 알 수 없다. 이 이미지는 같은 요청 ID에
HTTP 처리, DB 연결 획득 대기, SQL 실행, Redis 호출의 시간과 부모 관계를 남겨 지연 구간을 좁힌다.
예를 들어 DB 연결 획득만 길면 풀 대기를 조사하고, SQL만 길면 쿼리·잠금·DB 자원을 조사한다.
기술을 선택한 이유와 개선 전후 근거를 포트폴리오에 설명하기 위한 관측 장치다.

| 구성 | 역할 | 저장하거나 변경하는 것 |
| --- | --- | --- |
| 기존 backend 앱 | 입장·대기열 API 처리 | 기존 프로그램 그대로 |
| 추가 Java agent | 요청과 DB/Redis 호출의 실행 구간 계측 | 시간·부모 관계·수치형 상태를 Collector로 전달 |
| 같은 Pod의 Collector sidecar | 민감한 속성 제거·파일 용량 제한 | 고정 역할명, 무작위 trace/span ID, 시간·상태만 저장 |
| 부하 runner와 안전한 reader | 발생기/LB/서버 요청 대조·누락 판정 | 알려진 실험 요청의 정제된 근거만 보고서에 반영 |

JWT·SQL 본문·사용자 정보·원시 예외는 trace 근거에서 제거한다. 파일은 임시 Pod volume에 저장하므로
Pod를 삭제하거나 되돌리기 전에 회수해야 한다. agent와 Collector가 CPU·메모리를 사용하므로
**이전 무계측 실험과 조건이 달라진다.** 적용 후 먼저 5 VU로 계측·부하·정리·회복을 검증한다.

이미지 push는 registry에 파일을 올리는 단계이고, draft PR 생성은 변경을 검토하는 단계다.
둘 다 현재 실행 중인 Pod를 바꾸지 않는다. 실제 교체는 활성 dev values 반영과 Argo sync 이후이며
backend 1개를 유지하는 Recreate 과정에서 짧은 중단과 Pod UID 변경이 생긴다.
이번 승인 범위는 문서 정리 → 진단 이미지 push → 누적 Phase7 변경의 develop 대상 draft PR 생성이다.
PR merge·실제 dev 적용·부하 재실행은 아직 승인된 실행에 포함하지 않는다.

## 문제와 선택 이유

과거 1,250 VU 초기 enter 2건이 5초 timeout으로 중단됐다. 후속 동일 Pod 진단 재시험은 PASS여서
정확한 원인은 미확정이다. [실행 기록](PHASE7_SINGLE_POD_CAPACITY_RESULTS.md)과
[트러블슈팅](PHASE7_TROUBLESHOOTING.md)을 보존한다. 평균 CPU/GC/Hikari 수치만으로 특정 요청이
DB 연결을 기다렸는지, SQL 또는 Redis에 지연됐는지를 구분할 수 없다.

OpenTelemetry Java agent로 요청과 자식 호출의 시간·부모 관계를 연결한다.
예를 들어 같은 trace의 `db.acquire`가 길면 연결 획득 경로, `db.query`가 길면 쿼리 경로를 조사한다.
Redis span에는 client scheduling/네트워크/서버 실행이 포함될 수 있어 Redis 서버 자체 문제로 단정하지 않는다.
GC·CPU throttling·Tomcat busy·VM transport·LB 근거를 같은 시간축으로 대조한다.
중첩 span 시간은 합산하지 않는다. SQL 실행 계획이나 JVM thread 대기는 이 추적만으로 확정할 수 없다.

## 초기 준비 당시 구현과 적용 범위

GKE 배포·부하 재실행은 미실행이다. 사용자 승인 후 진단 이미지를 Artifact Registry에 push하고
원격 digest를 확인했다. develop 대상 [draft PR #88](https://github.com/daven-park/virtual_room_test/pull/88)을 생성했다. merge·배포는 미실행이다.
기본 tracing 값은 OFF다. dev values 이미지도 기존 태그를 유지한다.

```text
VM enter nonce = trace ID → HTTP server → Hikari acquire / JDBC / Lettuce
                                           ↓ localhost OTLP
                          같은 backend Pod Collector → 정제 → bounded emptyDir
                                           ↓ 안전한 reader → 요청별 시간/coverage
```

- [agent 설정](../deploy/helm/virtual-room/files/phase7-agent.properties): parentbased_always_off.
  runner의 enter만 sampled traceparent를 보내고 일반 signup/login/조회에는 보내지 않는다.
  이번 Boot/Lettuce 로컬 조합에서 기본 SPI 경로의 Redis span이 없었다. agent 소스의
  `common.v3-preview=true` 직접 advice 경로로 바꾸자 Redis 지연이 계측됐다.
  preview 설정은 진단 전용이며 계측 오버헤드·호환성 비교가 필요하다.
  SPI 누락의 세부 원인은 미확정이므로 Micrometer 충돌로 단정하지 않는다.
- [Collector 설정](../deploy/helm/virtual-room/files/phase7-collector.yaml): 수신은 Pod 내부 loopback.
  별도 Service·Ingress·Cloud Trace exporter·IAM을 추가하지 않는다.
- span 이름은 `http.request`, `db.acquire`, `db.query`, `redis.command`, `internal`로 고정한다.
  resource/scope/span 속성, 이벤트, status message, tracestate를 제거한다.
  link가 있는 span은 전체 폐기한다. 고정 OTel schema URL은 남을 수 있고 reader에서 형식을 제한한다.
  SQL·JWT·URL·사용자·client ID·호스트·원시 예외를 근거에 저장하지 않는다.
- Collector 원시 로그 출력은 `/dev/null`로 보낸다. 오류는 수치형 exporter/receiver/processor 지표와
  종료 코드·readiness·coverage로 기록한다. 오류 문맥에 raw span이 출력되는 위험을 피한다.
- 파일은 8 MiB, backup 2개, 최대 1일 rotation; emptyDir 상한 64 MiB. Pod 삭제 시 사라지므로
  장애 후 rollout보다 안전한 trace 회수가 먼저다. rotation 누락과 exporter 실패를 관측해야 한다.
- [안전한 reader](../scripts/load/collect-phase7-traces.py)는 알려진 nonce 목록만 대조한다.
  예상 외 필드는 원문 출력 없이 거부하며 server span 누락·부모 누락 시 exit 1로 끝난다.
  이 coverage만으로 모든 DB/Redis 계측 또는 Collector 무손실을 보장하지 않는다.

버전·SHA는 [tool lock](../deploy/helm/virtual-room/files/phase7-tools.lock.json)에 고정한다.
GitHub의 0.162.0 바이너리는 존재했으나 컨테이너 태그를 가져오지 못해 실제 pull 가능한 0.159.0을 선택했다.

## 이미지와 GitOps 변경 검토

[진단 Dockerfile](../backend/Dockerfile.phase7-observe)은 기존 backend digest를 상속하고 agent만 추가한다.
앱 JAR을 재빌드하지 않는다. 로컬 amd64 이미지 `phase7-observe-local:2.31.1`를 만들었고
기존/진단 `/app/app.jar` SHA가 tool lock의 값으로 일치했다. agent SHA도 일치했다.
최초 로컬 builder의 arm64 stage/amd64 base 충돌은 동일 baseline을 stage로 재사용해 해결했다.
원격 이미지 push와 digest 검증을 완료했다. [검토용 values 예시](../deploy/envs/dev/phase7-tracing-values.example.yaml)의
`phase7-observe-6505959-otel2311`은 검증한 원격 태그이며 예시에 digest도 고정했다.
Argo는 이 예시를 참조하지 않는다. rollout 승인 후 활성 dev values에 반영한다.
원격 digest: `sha256:e24588ba765049cb3bdcc4a0bc6139fba5c204dae77aaabc6e6c09fdb314ee6f`.
[이미지 등록 근거](evidence/phase7-single-pod/20261003-server-tracing-image.json)를 따른다.

[Helm template](../deploy/helm/virtual-room/templates/phase7-tracing.yaml)는 dev namespace,
backend replica 1, 진단 이미지 태그를 강제한다. 활성화하면 Recreate로 잠깐 dev 중단 후 Pod UID가 바뀐다.
backend CPU limit 750m/메모리 limit 768Mi 조건은 유지하되 agent 오버헤드는 추가된다.
Collector sidecar requests 50m/64Mi, limits 100m/128Mi가 추가되므로 이전 무계측 결과와 조건이 다르다.
Recreate는 rollout 중 일시적인 backend 2 Pod를 방지한다. tracing OFF 렌더는 기존 index 기준과 동일하다.

## 다음 실행 순서와 중단 기준

1. **완료**: 사용자 승인 범위로 진단 이미지 push·digest 검증과 develop 대상 draft PR #88 생성을 진행했다.
   merge/apply를 PR 생성 승인과 혼동하지 않는다. 실제 rollout은 미실행이다.
2. 이미지 digest를 검증해 dev values에 실제 태그/digest와 tracing ON을 넣는다.
   Argo Sync/Healthy, 새 UID/restart 0, DB/Redis 회복을 기록한다.
3. **부하 전 도구 gate**: localhost receiver/health, 필수 HTTP·Hikari·JDBC·Redis span,
   parent 연결, Collector 자체 accepted/refused/dropped/export failure 지표 수집을 검증한다.
   `tracing_enabled: true` observer 설정으로 수치 지표·sidecar ready/restart/OOM·저장 공간을 감시한다.
   실패 코드(`observer_tracing_collector_export_failed` 등)와 allowlist 수치 지표를
   JSONL observation_failure에 남겨 중단 사유를 구분한다. 원시 오류 문장은 저장하지 않는다.
   [추적 관측기](../scripts/load/phase7-tracing-observer.py)의 실패는 runner observation_failed로 중단한다.
   지표는 lazy 생성이므로 probe 전 누락을 0건으로 주장하지 않는다. 실제 도구 gate 검증 전 실험하지 않는다.
4. 5 VU probe에서 부하·cleanup·회복과 trace coverage를 모두 통과한다.
   agent 큐 포화/Collector 거부·export 오류·rotation 유실·관측 실패도 중단 사유다.
   receiver accepted와 exporter sent 차이는 batch drain 후 비교하고 정책상 drop과 구분한다.
5. 이후 기존 중단 조건을 유지한 1,250 VU 진단 재시험만 한다. 실패면 증량을 멈추고
   해당 nonce의 transport/LB/서버 자식 span과 JVM/DB/Redis 수치를 회수한다.
6. 오류 종류·실패 시각·중단 gate·원인 확정 여부·수정·재검증·회복·한계를 트러블슈팅에 기록한다.
   미재현이면 Open/원인 미확정으로 유지한다. 1,500 VU와 replica 증가는 별도 gate다.

Rollback은 이전 backend 이미지와 tracing OFF를 GitOps에 반영한다. Recreate rollback의 UID 변경과
짧은 중단도 기록한다. Pod 삭제 전에 안전한 증거를 회수한다. DB/Redis reset은 필요하지 않다.
JFR recording·Cloud Trace·SQL query insights 설정은 이번 준비에 포함하지 않았다.

## 로컬 검증

```sh
PHASE7_COLLECTOR_BIN=/path/to/verified/otelcol-contrib-0.159.0 \
  python3 -m unittest discover -s scripts/load/tests -p 'test_phase7_*.py'
python3 scripts/load/collect-phase7-traces.py \
  --traces /private/safe-traces.jsonl --request-ids /private/known-enter-nonces.json
# 또는 명시한 dev Pod에서 정제 파일을 메모리로 읽고 검사한 결과만 출력
python3 scripts/load/collect-phase7-traces.py \
  --context REVIEWED_CONTEXT --pod REVIEWED_BACKEND_POD \
  --request-ids /private/known-enter-nonces.json
```

실제 Collector privacy 테스트는 synthetic 민감값의 모든 속성·이벤트·메시지 제거,
linked span 폐기, 동일 scope의 연속 Hikari span 분류를 검증한다.
실제 JDBC acquire span의 scope는 `io.opentelemetry.jdbc`이므로 scope만으로 분류하지 않고
정제 전 고정 getConnection 메서드 형태와 DB system을 확인한다. 원래 span 이름은 저장하지 않는다.
Helm 테스트는 OFF 렌더 회귀 및 namespace/replica/image 위반 거부를 검증한다.
로컬 실제 연동은 [전용 검사](../scripts/load/check-phase7-tracing-local.py)로 실행한다.
먼저 `backend`에서 `./gradlew bootJar -x test` 후, 검증된 도구 디렉터리를
`PHASE7_TOOL_CACHE`, Java 21 실행 파일을 `PHASE7_JAVA_BIN`으로 지정한다.
Docker의 임의 이름 전용 PostgreSQL/Redis에서 SQL lock·풀 획득 대기·Redis pause를 주입한다.
GKE나 Cloud SQL/Redis에는 연결하지 않는다. finally에서 소유한 프로세스·컨테이너·volume만 제거한다.
로컬 fixture의 풀 크기 2는 지연 재현용이며 GKE 풀 설정을 바꾸는 제안이 아니다.
최초 local `pg_isready`가 DB 생성보다 먼저 통과한 문제와 풀 1의 기동 연결 대기는
실제 DB SELECT 준비 검사와 풀 2/동시 요청 3으로 교정했다. GKE 실패 원인으로 일반화하지 않는다.

Collector binary를 지정하지 않으면 해당 실제 테스트는 skip이며 성공 근거로 기록하지 않는다.

공식 근거: [Java agent](https://opentelemetry.io/docs/zero-code/java/agent/),
[Java SDK 설정](https://opentelemetry.io/docs/languages/java/configuration/),
[Collector span context](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/v0.159.0/pkg/ottl/contexts/ottlspan/README.md),
[file exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/v0.159.0/exporter/fileexporter/README.md).


[실제 로컬 연동 근거](evidence/phase7-single-pod/20261003-server-tracing-local.json):
HTTP/DB acquire/SQL/Redis 필수 구간과 알려진 요청 4개 coverage를 통과했다.
로컬 빌드 JAR도 기존 이미지와 SHA가 같았다. GraalVM/macOS 실행이므로 GKE JVM/CPU 조건 검증을 대체하지 않는다.
Collector 컨테이너 자체 config validate도 비루트·read-only 조건으로 통과했다.
SDK agent export queue의 즉시 유실 수치는 아직 직접 수집하지 않는다. 최종 nonce coverage와
Collector drain 수치로 유실을 판정하므로 이 관측 한계를 실제 5 VU gate에서 확인해야 한다.

최종 로컬 검증: Phase7 회귀 74개·문서 테스트 4개 PASS, index 문서 링크 326개 실패 0,
Helm lint·Collector container validate·staged Gitleaks·whitespace PASS. 원격 CI/GitGuardian은 미실행이다.

2026-10-04 검토에서 agent의 `JAVA_TOOL_OPTIONS`를 preflight가 거부하는 문제를 수정했다.
검증한 immutable 진단 이미지와 정확한 agent/config 설정만 허용하며 임의 외부 설정 차단은 유지한다.
재현·수정·회귀 근거는 [트러블슈팅](PHASE7_TROUBLESHOOTING.md)을 따른다. 실제 dev 도구 gate는 아직 미실행이다.


2026-10-04 PR #88을 develop에 병합했다. dev tracing 활성화 전 관리 API 접속이 차단됐고
현재 Mac IP의 허용 목록 불일치를 확인했다. 앱 HTTP 200·health UP이며 tracing 적용·부하는 미실행이다.
[접속 중단 원인과 복구 gate](PHASE7_TROUBLESHOOTING.md)를 따른다.
세션/원격 runner의 tracing 감시 전달을 보완했고 로컬 회귀 테스트 77개 PASS다.

2026-10-04 사용자가 현재 Mac /32 추가를 승인했고 기존 허용 항목을 유지하여 변경했다.
관리 API 복구 확인 후 dev 진단 profile을 적용하고 5 VU gate부터 검증한다.

2026-10-04 dev tracing 적용을 완료했다. 첫 5 VU 준비는 계정 0개/부하 시작 전 중단됐고
원인은 미재현·미확정이다. VM 재중지와 임시 JWT 정리를 완료했다.
[중단 기록과 강화한 준비 로그](PHASE7_TROUBLESHOOTING.md)를 따라 5 VU 도구 gate부터 재검증한다.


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


## 2026-10-06 요청 진단 로그 연결 — 로컬 구현, 기본 OFF

[진단 filter](../backend/src/main/java/com/ticketing/backend/global/observability/Phase7RequestDiagnosticsFilter.java)는
`phase7.request-diagnostics.enabled=true`일 때만 등록된다. 현재 dev values에 설정하지 않았으며 미배포다.
등록 시 Spring Security보다 먼저 실행하고, `POST /api/queue/enter`의 단일 `phase7Request`
32자리 소문자 hex와 단일 sampled v00 traceparent의 trace ID 일치를 검사한다. all-zero ID·중복·
잘못된 형식은 기록 없이 기존 요청을 계속 처리한다. 이 값은 인증이나 세션 식별자로 사용하지 않는다.

[고정 event logger](../backend/src/main/java/com/ticketing/backend/global/observability/Phase7RequestDiagnostics.java)는
BEGIN의 서버 epoch milliseconds, END의 단조 시계 elapsed microseconds/응답 status/completion,
입장 시도별 고정 분류/attempt만 출력한다. 본문·Authorization·사용자·UUID·clientId·SQL·원시 Lua
결과·예외 메시지를 출력하지 않는다. 완료/예외 양쪽에서 ThreadLocal을 제거한다.
END `completion=THREW,status=0`은 filter 밖에서 예외 처리가 이어져 실제 HTTP status를 모른다는
뜻이며 500 응답을 증명하지 않는다. `RETURNED`는 filter가 관측한 status이며 클라이언트 수신 보장은 아니다.

이 계측의 시작은 **가장 이른 등록 application filter 진입**이다. Tomcat connector/스레드 큐,
로드밸런서·네트워크 대기와 filter 이전 처리를 개별 측정하지 않는다. LB/Servlet span과 대조 시
서버/클라우드 시계 차이와 계측 경계를 검토한다. 진단 로그 자체의 비용도 실험 조건이다.

소켓 제한 때문에 Gradle 실행은 실패했다. 캐시 경로를 임시 디렉터리로 바꾼 뒤에도
`FileLockContentionHandler / SocketException: Operation not permitted`로 시작 단계에서 중단됐다.
캐시된 동일 프로젝트 의존성을 사용해 Java 21 javac로 전체 main source와 신규 test를 컴파일하고,
JUnit Platform Launcher로 신규 filter 5개 + 기존 handler 4개 + metric 3개, **12개 PASS**를 확인했다.
기본 OFF/ON, 정상 상관관계, 식별자 거부, SSE·일반 요청 제외, 보안 거부/예외, 민감값 미출력,
문맥 정리를 검증했다. 최초 테스트 nonce fixture가 33자리여서 거부된 2건은 32자리 fixture로
교정 후 통과했다. 이번 전체 Gradle/Testcontainers/실제 HTTP 서버 검증은 미실행이며 이전 87개
통과를 새 변경의 전체 회귀 성공으로 재사용하지 않는다. 배포 전 정상 환경에서 재검증해야 한다.


## 2026-10-06 요청 event reader — 로컬/mock 검증

[request reader](../scripts/load/collect-phase7-request-diagnostics.py)는 `kubectl logs` 결과를 메모리에서
검사하거나 stdin으로 직접 받아 known enter nonce의 안전한 event만 JSON으로 출력한다.
정상 schema의 고정 event/attempt·시간·status/completion 이외 필드는 거부하며 원시 줄·로그 prefix·
예외 메시지를 출력하지 않는다. unknown nonce는 결과에서 제외하지만 event schema 검사는 유지한다.
원시 로그를 파일로 저장하지 않는다. 최대 입력 2 MiB, 요청당 event 16개, 중복 BEGIN/END·
완료 이후 event·알 수 없는 분류·숫자·초과 입력은 exit 2다. BEGIN/END 누락은 coverage=false/exit 1이다.

```sh
python3 scripts/load/collect-phase7-request-diagnostics.py \
  --context REVIEWED_CONTEXT --pod REVIEWED_BACKEND_POD \
  --since-time 2026-10-06T00:00:00Z --request-ids /private/known-enter-nonces.json
```

`--stdin`은 직접 pipe용이며 원시 로그 파일 저장을 뜻하지 않는다. 입력 범위와 since-time은
실행별로 고정한다. 알려진 모든 nonce 중 LB backend 선택 거부가 있으면 server event 부재가
자연스러울 수 있으므로 LB 대조 후 backend 도달 eligible nonce의 coverage를 별도로 검토한다.
누락을 “서버 진입 없음”으로 확정하지 않는다. 기능 OFF·logger level·rotation·입력 상한·
수집 시각도 조사해야 한다. 고부하 전 bounded 수집으로 필요한 nonce 범위를 확보할 수 있는지
5 VU부터 검증하며 상한을 조용히 무시하지 않는다.

reader의 allowlist·민감값 제거·누락·중복·THREW status·CLI fail-closed 테스트 **7개 PASS**다.
이는 synthetic input 검증이며 실제 GKE 수집·HTTP/trace event 교차 대조는 미실행이다.


## 2026-10-06 Redis 서버 숫자 관측 준비 — 미실행

[Redis numeric reader](../scripts/load/collect-phase7-redis-stats.py)는 기존 backend 환경의 AUTH 방식과
단일 `INFO server clients stats cpu commandstats latencystats`를 사용한다. 전용 계정/인프라를 만들거나
Redis 설정을 바꾸지 않는다. 비밀번호는 Pod shell의 환경변수에서만 읽고 로컬 인자·로그에
출력하지 않는다. 원시 INFO·서버 run ID·경로·호스트·사용자·key/command args는 저장하지 않는다.
명시한 dev Pod에서 두 표본만 읽고 정제 결과·시각·수집 소요 시간·누적 counter 차이를 출력한다.

```sh
python3 scripts/load/collect-phase7-redis-stats.py \
  --context REVIEWED_CONTEXT --pod REVIEWED_BACKEND_POD --interval 5
```

uptime, connected/blocked client 수, 총 command 수, 고정 CPU counter와 대기열 관련 고정 command의
calls/usec/rejected/failed 숫자만 추출한다. [Redis INFO 공식 정의](https://redis.io/docs/latest/commands/info/)에서
commandstats의 usec는 누적 command CPU 시간이며 usec_per_call은 평균 CPU 소비다.
서버 command별 p50/p99/p999가 있으면 저장하되 수명이 긴 누적 분포이며 요청별 또는 해당
5초 window의 percentile로 표현하지 않는다. 설정 변경 없이 읽으므로 percentile이 없으면 미관측이다.
Counter/uptime 감소는 reset 실패, connected clients 같은 gauge 감소는 정상이다. 새 counter는
초기값 0으로 추정하지 않으며 delta에서 제외한다. calls delta 0의 평균은 null이다.

서버 CPU 집계·percentile과 Lettuce span RTT를 같은 실행 시각에 비교할 추가 근거다.
이를 빼서 client queue/network 시간을 확정할 수 없다. Lua와 그 내부 command는 중첩될 수 있어
CPU 시간을 합산하지 않는다. Redis의 서버 대기, 네트워크, JVM event loop를 완전히 분리한 도구가 아니다.
collection_seconds에는 kubectl exec/프로세스 실행 지연도 들어가므로 Redis 왕복 시간으로 표현하지 않는다.

Synthetic RESP/INFO·민감 필드 제외·counter reset/gauge 감소·누락·입력 상한 테스트 **6개 PASS**.
실제 Redis/GKE 연결은 미실행이며 기존 runner에 아직 연결하지 않았다. 관측 권한·해당 Redis 7
응답 형식/field·수집 비용·간격·실패 중단을 먼저 읽기 전용 idle gate로 검증한 뒤 runner에 통합한다.
CONFIG SET/RESETSTAT·CLIENT LIST·MONITOR·SLOWLOG GET·key scan·데이터 변경은 사용하지 않는다.

이번 전체 Phase 7 Python 회귀 시도는 **93개 중 82개 PASS, 10개 ERROR, 1개 SKIP**다.
10개 ERROR는 모두 로컬 HTTP mock의 socket.bind `PermissionError: Operation not permitted`이며,
1개 SKIP은 실제 Collector binary 미지정에 따른 privacy test다. 전체 suite 성공으로 기록하지 않는다.
새 reader 13개는 모두 통과했다. 정상 소켓/Docker 환경에서 전체 회귀·실제 도구 연동 재검증이 필요하다.

## 2026-10-06 VM 전체 재검증 완료

사용자 승인으로 기존 load VM에 검증 도구를 준비한 뒤 새 backend source의 전체 test/bootJar,
Phase 7 Python 전체 suite, 실제 Collector privacy/Helm 검사와 VM loopback 지연 주입을 통과했다.
이전 Mac 환경 실패 기록은 당시 결과로 보존한다. 수치·고정 source/hash·정리 근거는
[VM 전체 회귀 기록](PHASE7_TROUBLESHOOTING.md#vm-전체-회귀지연-주입정리-완료--2026-10-06)을 따른다.
Linux Collector 배포본 checksum도 [tools lock](../deploy/helm/virtual-room/files/phase7-tools.lock.json)에 추가했다.

실제 GKE request event/Redis reader 연결·runner 통합·새 앱 이미지/values 반영은 미실행이다.
현재 진단 Dockerfile은 기존 이미지 JAR을 상속하므로 이번 VM bootJar를 포함하도록 구성과
preflight SHA gate를 다음 구현에서 함께 검토해야 한다. 기존 SHA 검사나 OFF 기본값을 무시하지 않는다.
도구 gate 성공은 과거 클라우드 실패 원인 확정과 별개이며 추가 고부하는 기존 중단/회복 순서를 따른다.

## 2026-10-06 현재 JAR 이미지·관측 runner 연결 검증

이전 VM 재검증 이후 사용자 수락으로 current JAR을 포함한 local image, request profile의 artifact SHA/flag gate,
bounded request event/Redis numeric observer와 remote/session finally 연결을 구현했다.
기존 baseline tools lock은 복구 근거로 유지하며 새 request profile은 registry digest 검토 전까지 pending이다.
기본 OFF, dev·단일 Pod·정확한 승인 image·실제 JAR/agent SHA 확인을 모두 요구한다. 활성 dev values는 변경하지 않았다.

실패 요청을 설명할 때 client nonce/시각/HTTP status→server BEGIN/END/고정 attempt 사유→정제 trace/LB 근거를
교차 확인한다. 새 JSONL의 per-request event와 summary numeric counts를 구분한다. Redis INFO는 숫자와 고정
error prefix만 추가하고 counter reset/누락/disabled/timeout을 기록한다. 각 수집 상한·grace·finally·privacy와
예시 실행 flag는 [runner 계약](../scripts/load/PHASE7_RUNNER.md#준비-구현-새-이미지요청-eventredis-숫자-관측-2026-10-06-미배포)을 따른다.

VM에서 backend 전체·Python/Helm·실제 subprocess bridge와 새 이미지/agent/Collector·임시 DB/Redis 연동을
통과했다. 소스·해시·실패 counter 해석·정리 및 다음 적용 순서는
[준비 완료 근거](PHASE7_TROUBLESHOOTING.md#준비-15단계-vm-검증-완료--2026-10-06)를 따른다.
기존 GKE timeout 원인은 아직 미확정이며 이번 VM synthetic 지연 주입을 실제 단일 Pod 용량으로 해석하지 않는다.

현재 registry 게시는 VM storage-ro scope로 차단됐다. [게시 실패 기록](PHASE7_TROUBLESHOOTING.md#registry-게시-차단구현-pr-준비--2026-10-06)의 근거와 다음 순서를 따르며 새 request profile의 digest는 아직 확정하지 않았다.

2026-10-07 새 진단 이미지는 CI 게시/digest·내부 artifact 검증을 통과했고 request profile을 확정했다. [게시 완료 기록](PHASE7_TROUBLESHOOTING.md#ci-진단-이미지-게시digest-확정--2026-10-07)을 따른다. 실제 dev 적용·idle/5 VU gate와 과거 고부하 원인 확정은 아직 남았다.

후속 values 브랜치에서 정확한 image와 request ON을 준비했다. 실제 develop/dev 적용은 미실행이며
[검토·적용 순서](PHASE7_REQUEST_DEV_ROLLOUT.md)의 두 PR 역할·default OFF·VM 검증·rollback을 따른다.

2026-10-07 후속: #101 병합 뒤 실제 dev 새 진단 이미지·request ON과 내부 SHA를 확인하고 idle/VM runner 준비를 통과했다. [적용 후 근거·다음 5 VU 범위](PHASE7_REQUEST_DEV_ROLLOUT.md#2026-10-07-실제-dev-적용과-idle-준비-완료)를 따른다. 새 profile 부하·coverage·종료 후 회복은 미실행이다.

2026-10-07 새 request profile의 기존 VM 5 VU 도구 gate·부하·cleanup·회복을 통과했다. [실제 event/trace·수치·관측 한계·다음 계획](PHASE7_REQUEST_DEV_ROLLOUT.md#2026-10-07-새-request-profile-vm-5-vu-도구-gate-pass)을 따른다. 이 도구 gate는 과거 고부하 원인 확정이나 새 profile의 1,000/1,250 VU capacity 검증이 아니다.

2026-10-12 사용자 수락 범위의 source 점진 회수 구현은 [runner 계약](../scripts/load/PHASE7_RUNNER.md#incremental-trace-v1-구현-2026-10-12)을 따른다. 최종 전체cat 의존 경로를 실행 중 bounded 회수로 보완한다. 저장소 gate·과거FAIL·SDK loss UNKNOWN은 유지하며 현재 dev 이미지에는 미반영이다.

## 2026-10-14 후속 계획과 실제 현재 근거

점진 회수와 새 진단 image는 #102/#103 이후 실제dev에 반영했고
[VM5VU의846요청/7283span·점진74회·정리/회복](evidence/phase7-single-pod/phase7-20261014T020200Z-newdiag-probe/README.md)을 확인했다.
위 미반영/미검증 문구는 해당 날짜의 준비 기록이다. 최신profile1000VU와 과거1250근본원인은 아직 미확정이다.
[고부하 전 GC/Lettuce·보관 계획](PHASE7_HIGH_LOAD_OBSERVABILITY_PLAN.md)은 새 관측/ACK 계약의 검토안이며
실제 코드·dev 설정은 변경하지 않았다. JFR repository를 무조건메모리전용으로 표현하거나 flush만으로
파일 삭제 전 내구성을 주장하지 않는다. 현재20MiB/strict reader/SDK UNKNOWN gate를 유지한다.

## 2026-10-14 GC/native latency·ACK 후보 VM 검증

[후보 계약](../scripts/load/PHASE7_NUMERIC_RETENTION.md)과
[실제 검증/실패/정리 근거](evidence/phase7-single-pod/numeric-retention-validation-20261014/README.md)를 따른다.
선택 JFR 숫자·native delegate/기존 loop·60초 reader·durable ACK/VM stopped-writer 리허설까지 검증했다.
현재 dev profile은 그대로이며 live numeric fetch/source/clock fence·전용 JFR mount와 실제 JRE image·
동시 reclaim/불완전 journal 자동 복구는 미완료다. callback raw event/주소/args/JWT·raw JFR/OTLP를 Git에 넣지 않는다.
