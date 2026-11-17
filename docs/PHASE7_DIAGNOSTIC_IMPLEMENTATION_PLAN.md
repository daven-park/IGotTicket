# Phase 7 고정 실패 코드·trace 점진 회수 구현 계획

> 2026-10-12 사용자 수락 후 A 구현과 VM 검증을 진행한다. A 구현·VM backend95개/bootJar·Python126개 검증을 완료했다. B 점진 회수 구현·VM 전체146개/IO mock 검증도 완료했다. [검증 근거](evidence/phase7-single-pod/diagnostic-validation-20261012/README.md)를 따른다. 현재 dev 이미지에는 미반영이며 마지막 실제 실패는 [실행 기록](PHASE7_REQUEST_DEV_ROLLOUT.md)을 따른다.

## 목적과 순서

서버 warning을 thread로 수동 대조했던 작업을 고정 nonce event로 바꾸고, 종료 후 trace
전체 파일 회수에 의존한 경로를 실행 중 점진 회수로 보완한다. A 구현/VM 검증 후 B를 진행한다.
각 단위는 구현·회귀·근거를 작은 커밋으로 남긴다. 과거FAIL과 미확정 원인을 그대로 보존한다.

## A. 고정 실패 코드와 최초 stop 연결

1. [Phase7RequestDiagnostics](../backend/src/main/java/com/ticketing/backend/global/observability/Phase7RequestDiagnostics.java)에
   고정 source/code의 FAILURE event를 추가한다. 예시는
   `event=FAILURE request_id=<NONCE> source=JWT_REVOCATION code=REDIS_TIMEOUT status=503`이다.
   기존 validated nonce/ThreadLocal을 재사용하고 진단OFF·invalid nonce·context clear 후에는
   nonce event를 출력하지 않는다. nonce는 계정/session ID가 아니다.
2. [JWT filter](../backend/src/main/java/com/ticketing/backend/global/filter/JwtAuthenticationFilter.java)와
   [controller timeout handler](../backend/src/main/java/com/ticketing/backend/global/exception/GlobalExceptionHandler.java)의
   호출 지점에서 event를 기록한다. 예외 메시지 문자열로 원인을 판단하지 않고 호출 지점·
   허용 예외 타입/cause chain을 이용한다. chain 길이 제한·순환 방어와UNKNOWN 분류를 둔다.
   controller QueryTimeout의 datastore 종류가 불명확하면 DATASTORE_TIMEOUT으로 남긴다.
   해당 warning도 rawcause 대신 고정 코드를 쓰며 HTTP503·Retry-After·응답 계약은 유지한다.
3. [request reader](../scripts/load/collect-phase7-request-diagnostics.py)와
   [evidence observer](../scripts/load/phase7-evidence-observer.py)를 같은 스키마로 갱신한다.
   BEGIN→FAILURE→END, source/code/status 조합·unknown/duplicate/conflict를 검증한다.
   기존 BEGIN/attempt/END 근거도 읽는다. rawwarning/thread/exception/SQL/키/JWT는 저장하지 않는다.
4. [runner](../scripts/load/run-phase7-queue.py)의 최초 stop에 실제 operation/status·안전 nonce·
   transport 분류를 연결한다. 서버 event는 나중에 도착할 수 있으므로 최초 stop을 수정하지 않고
   후속 원인 대조를 같은 nonce로 기록한다. 증거가 없으면UNKNOWN이다. GET snapshot/exit의
   UUID를 로그 nonce로 쓰지 않는다. remote/session도 안전 필드와 최초 판정을 보존한다.

검증: backend JWT/controller·진단 필터 tests, Python reader/observer/runner/remote/session 회귀.
JWT/controller503 코드 연결, 타입/unknown/cyclic cause, OFF/invalid/context clear,
민감 sentinel 비노출·HTTP 계약·최초 stop 보존·기존 회귀PASS가 A 완료 기준이다.
Redis span error=false와 호출자 timeout은 별도 상태이며 Redis 서버 장애로 단정하지 않는다.

## B. trace 점진 회수와 completeness 검증

1. [trace reader](../scripts/load/collect-phase7-traces.py)에 bounded chunk/완성 JSONL line 검증을
   준비하고 observer/session에서 실행 중 회수한다. rawOTLP는 메모리에서만 처리하며 strict
   allowlist를 통과한 nonce/span/parent/role/time/status·숫자만 output JSONL에 flush한다.
2. file identity·offset·미완성 tail을 추적한다. rotation/truncate·Pod 변경·counter reset,
   oversized line/chunk·invalid JSON/schema를 고정 코드로 남긴다. 미완성 tail과 완성 line의
   schema 오류를 구분하며 무제한 재읽기·오류 무시는 하지 않는다.
3. `(request_id, span_id)`의 동일 중복은 제거하고 내용 충돌은 실패로 남긴다. 배치 사이
   parent/child 도착 순서를 고려해 최종 known nonce coverage·parent·필수 역할·Collector
   숫자를 대조한다. 이전run의 counter/span을 새run에 이월하지 않으며 SDK loss 한계는 유지한다.
4. parser/command 실패마다 시각·단계·고정 reason·예외 유형·검토한 source 위치·안전 수치를
   기록한다. 읽기 시간/용량 budget과 실제 관측 오버헤드를 검증하고, 최초 부하/정리 실패가
   후속 회수 실패로 가려지지 않게 판정을 분리한다.

[현재 Collector](../deploy/helm/virtual-room/files/phase7-collector.yaml)의8MiB×백업2와
[20MiB 위험 gate](../scripts/load/phase7-tracing-observer.py)는 유지한다. **점진 읽기는 저장소를
비우지 않는다.** 파일 삭제·상한 확대·gate 완화는 하지 않으며 도달 시 원래FAIL과 회수 상태를
보존한다. 지속 저장 공간 운영·실제 새 profile rollout은 별도 검토/승인 경계다.

검증: partial tail/rotation/truncate, 동일 중복/충돌, 배치 간parent, coverage 누락·counter reset,
읽기 지연/용량·로그 쓰기 실패·최초 증거flush·privacy와 기존 회귀. mock/synthetic과
실제 실행 소스 SHA·실패/skip·정리는 별도로 기록하며 수집 성공을 capacityPASS로 바꾸지 않는다.

## 실행 위치와 수락 범위

기존 `ticketing-k6-load` VM의 Java21/Python/도구·권한·다른 부하를 먼저 확인한다.
별도 Git source snapshot으로 관련 단위/전체 backend 회귀·bootJar 및 전체Phase7 회귀를 실행한다.
Docker가 중지 상태라면 VM Testcontainers 검증에만 시작하고 소유 임시PostgreSQL/Redis/컨테이너를
정리한 뒤 초기 상태로 복원한다. Mac 테스트/build로 fallback하거나 scope/IAM을 확대하지 않는다.
[실행 위치·안전한 기록 계약](../scripts/load/PHASE7_RUNNER.md)을 따른다.

수락 대상은 A→B 코드 구현·기존 VM 검증/필요한 Testcontainers·문서·로컬 커밋이다.
image/profile 후보 확정·registry push·PR/push·dev values 적용·실제 GKE 부하/계정 생성,
replica/HPA/IaC/IAM 변경·DB/Redis 전체 reset은 포함하지 않는다. 서버 코드를 구현해도
현재 dev image에 반영된 것으로 기록하지 않는다. JAR/image/profile 적용은 별도 계획이다.

## 완료와 다음 경계

A→B 구현·검증·정리 결과는 [실행 근거](evidence/phase7-single-pod/diagnostic-validation-20261012/README.md)를 따른다. 새 이미지/VM 실제 runner 적용·PR/push·실제 부하는 미실행이다. 다음은 별도 적용 계획 설명→사용자 수락→PR/CI와 values 적용 검토→idle/5VU tool gate다. 이전FAIL/UNKNOWN·20MiB gate·다중Pod 안전성 gate를 유지한다.
