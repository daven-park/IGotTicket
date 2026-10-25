# 유한 무삭제 capacity 실험의 진입 조건

2026-10-26 준비 문서다. 추가 VM fixture·Redis proxy는 **설계이며 구현·실행 전**이다.
[#134](https://github.com/daven-park/virtual_room_test/issues/134)의 cap 동시성·in-flight drain·최악 요청 경로·중단 후 저장량 검증을 완료하기 전에는 실제100VU 이상 증량을 보류한다.
이 문서는 기존 중단 조건을 완화하거나 C5 전체를 완료 처리하지 않는다.

## 개념: 표본 제한, 유한 실험, 전체 C5

bounded sampling은 모든 enter의 고정 서버 진단을 수집하면서 일부 enter만 trace로 선택한다.
선택 quota는 요청 전에 공유 lock으로 차감하고 실패·재시도에도 되돌리지 않는다.
cleanup enter는 비표본이어도 고정 서버 진단의 대상이다. 구현과 정확한 정책은
[bounded 계약](PHASE7_BOUNDED_TRACE_PLAN.md), [Transport/TraceSampling](../scripts/load/run-phase7-queue.py)을 따른다.

표본 개수 제한은 byte/span 상한을 보장하지 않는다. 이미 시작한 HTTP·SDK export·Collector batch는
중단 신호 뒤에도 완료될 수 있다. 따라서 감시가 중단을 요청한 순간과 파일/counter가 안정된 순간을 각각 측정해야 한다.
저장량은 같은 Collector lifecycle의 앞선 단계까지 누적하며, stage가 바뀌었다고 파일을 비우거나 총량을0으로 해석하지 않는다.
실제 저장량 중단 기준은 [bounded_trace_budget](../scripts/load/phase7-gke-observer.py),
전체 보존 상한은 [보존 계약](../scripts/load/PHASE7_TRACE_PRESERVATION.md)을 기준으로 한다.
현재 총량4MiB 중단 기준도 이 코드·계약에서 함께 확인한다. rotation의 정확한 byte 경계·backup 수·최대 line을
추정해 여유를 계산하지 않고 [실제 Collector 설정](../deploy/helm/virtual-room/files/phase7-collector.yaml)과 도구 버전으로 검증한다.

| 범위 | 필요한 보장 | 현재 판단 |
| --- | --- | --- |
| 유한 무삭제 실험 입구 | 고정 시간·한 단계·고정 표본 정책, 실제 누적 저장 여유, 중단 후 drain/회복/누적 보존, live 파일 삭제0 | 별도 준비 중. #134 VM 선행 검증과 fresh 실제 gate가 필요하다. |
| 전체 C5 live retention/reclaim | writer와 동시 보존·ACK·소유권·quarantine/inode 재확인·crash 복구·감사·제한된 unlink의 구현/적용 | [원래 C5](PHASE7_NUMERIC_DEV_ROLLOUT_PLAN.md#c5-live-trace-보관-gate--고부하-전-별도-구현적용안) 전체 실행 guard는 미구현이다. |
| Phase7 전체 종료 | 단일 Pod 용량 근거와 원래7-04 분산 안전성·7-05 확장 비교 | [원래 Phase 계획](PHASE7_SINGLE_POD_CAPACITY.md)에 따라 별도로 남아 있다. |

유한 실험은 안전한 저장 여유 안에서 한 번 실행하고 멈추는 경로다. 무기한 운영·임의 단계 반복·자동 파일 정리를 허용하지 않는다.
이를 선택해도 전체 C5가 완료된 것은 아니며, 원래 고부하 선행 조건과 다른 실행 경로의 조건/수락 범위를
[실행 진입점](PHASE7_20261024_EXECUTION.md)에 명시해야 한다. 조건을 만족하지 못하면 실행하지 않는다.
기존 generic VM quarantine/unlink 리허설은 종료한 소유 writer에 대한 근거이며 live Collector reclaim의 증명이 아니다.
[retention 경계](../scripts/load/PHASE7_NUMERIC_RETENTION.md)를 유지한다.

## 확인한 것과 남은 것

| 근거 | 완료한 범위 | 이 근거로 선언할 수 없는 범위 |
| --- | --- | --- |
| [동일 앱 OFF/ON VM fixture](evidence/phase7-single-pod/bounded-image-validation-20261024/README.md) | ON64표본/68enter의 실제 HTTP·전체 고정 진단·비표본 span0·정리, 누적572span/144,918B와 accepted=sent | cap 경계 실제 HTTP 동시성·4MiB 경계·중단 후 overshoot·hard byte bound |
| 같은 fixture의 quota | 합성 clock으로 bucket을 진행한 shared cap 검증 | 기본 시간 간격의 지속 부하·VU/RPS·동시64개 HTTP 검증 |
| [요청별 역할 gate](PHASE7_BOUNDED_TRACE_PLAN.md#bounded-최종-정합-gate) | 각 sampled nonce의 필수 역할을 검사하는 구현/회귀 | 과거 fixture의 누적 역할 union을 개별 요청 완전성으로 소급 해석 |
| [최신 full5·누적 보존](evidence/phase7-single-pod/numeric-diagnostic-retest-20261025/README.md) | 해당 실행의 측정/회복/보존, 앞선 실패 집합과의 누적 근거 | bounded 고부하·전체 C5·최대 capacity, 과거 numeric 실패의 원인 확정 |
| [보존 거부 경로 검증](evidence/phase7-single-pod/preservation-negative-validation-20261025/README.md) | 합성 입력의 TTL·schema·identity 등 거부와 VM 소유 상태 보존 | 실제 live producer의 최악 출력량·동시 reclaim |
| [실제 bounded5·읽기 전용 누적 보존](evidence/phase7-single-pod/bounded5-readonly-20261026/README.md) | 동일5VU 측정/회복·전체 enter 진단/상세 표본·종료 점검·전체 누적 snapshot 검증 | cap 포화·4MiB 경계·최대 overshoot·일반 live reclaim·100VU 이상 용량 |
| #134 추가 fixture | 계획만 준비 | 구현·VM 실행·PASS·고부하 진입 모두 미완료 |

기존 ON 파일 전체에는 앞선 full 요청도 포함된다. bounded64개만의 byte/span으로 나누어 상한을 만들지 않는다.
과거 FAIL·원인 UNKNOWN과 최신 성공을 별도 보존한다. 현재 상태는 [PROGRESS](PROGRESS.md)를 따른다.

## 예시 스케치: 중단과 drain을 분리하기

다음은 fixture의 관측 순서 예시다. 실제 실행 코드나 임의 값으로 통과시키는 mock gate가 아니다.

```python
# real_local_provider: 소유 VM container/file/counter만 실제 읽는 검토 대상 adapter
before = real_local_provider.snapshot()
start_owned_concurrent_http_wave()
try:
    while owned_http_in_flight():
        actual = real_local_provider.snapshot()
        bounded_trace_budget(actual)  # 실제 코드와 동일 기준. threshold 변경 없음.
except ReviewedBudgetStop:
    preserve_first_stop()
    stop_new_work()                  # 진행 중 HTTP/export 취소 성공으로 간주하지 않음
finally:
    join_owned_http_with_deadline()
    bounded_cleanup_with_trace_flag_00()
    observe_export_and_file_stability_with_deadline()
    after = real_local_provider.snapshot()
    record_stop_to_final_byte_and_span_delta(before, after)
    preserve_from_zero_and_independently_verify_receipt()
```

실제 구현은 예외를 고정 분류하고 source/HTTP/cleanup/export/preservation 오류를 각각 남겨야 한다.
중단이 의도한 결과인 fixture라도 원래 stage FAIL은 유지하며, `expected_stop_verified` 같은 fixture 판정과 구분한다.
accepted=sent를 한 번 읽거나 잠시 sleep한 것만으로 SDK/export drain 완료를 선언하지 않는다.
SDK loss는 기존 계약대로 UNKNOWN이며 counter 일치로 무손실을 주장하지 않는다.

## 준비와 실행 순서

1. **입력·환경 고정**: 현재 runner와 보존 backup의 파일 map/SHA·inode·mode, worker 수, Docker/socket/containerd 상태,
   기존 container/volume/image 목록을 fresh 읽기로 고정한다. 실제 source·published image digest·JAR·agent·JRE·Collector binary/config SHA를 대조한다.
   [active request profile](../deploy/helm/virtual-room/files/phase7-request-profile.json),
   [tools lock](../deploy/helm/virtual-room/files/phase7-tools.lock.json),
   [게시 근거](evidence/phase7-single-pod/bounded-image-publication-40095244884/README.md)를 연결하되 marker/status 문자열만으로 현재 runtime을 인증하지 않는다.
   과거 VM image/source는 정리됐을 수 있다. cache 존재를 가정하거나 재빌드로 자동 전환하지 않는다.
   미존재/다른 SHA/도구 실행 실패는 준비 FAIL로 기록하고 필요한 고정 artifact 확보 범위를 먼저 정한다.

2. **작은 VM 환경 한 번 기동**: 기존 `ticketing-k6-load`의 새 소유 디렉터리와 loopback에서 disposable SQL/Redis·고정 앱·Collector를 사용한다.
   numeric ON과 실제 agent/Collector 설정을 유지한다. 계정·JWT·세션은 이 fixture 메모리 안에서만 다루고 GKE·Cloud SQL·기존 Redis에는 연결하지 않는다.
   현재 [로컬 tracing fixture](../scripts/load/check-phase7-tracing-local.py)는 prebuilt JAR/cache를 요구하며 image 인자도 local tag로 제한한다.
   immutable published image를 재사용할 새 adapter는 별도 구현/검토 대상이다. 기존 스크립트가 그대로 published image를 받는다고 가정하지 않는다.

3. **cap 경계 실제 HTTP**: production `Transport`/`TraceSampling`을 import한 fixture에서 quota 선택 뒤 barrier를 두고 실제 HTTP wave를 동시 해제한다.
   선택 cap에 도달한 요청과 초과 비표본 요청을 함께 확인하며 모든 enter의 서버 BEGIN/END/고정 실패를 대조한다.
   합성 quota clock은 짧은 시간에 cap 경계를 만들기 위한 fixture 변수로 표시한다. 기본 실제 시간 bucket 검증과 분리하고 운영 rate로 환산하지 않는다.
   선택 실패·재시도에서 slot이 환불되지 않고 stop 이후 recovery enter가00인지를 확인한다.

4. **최악 경로 재현**: 정상 created/reused, 마지막 attempt 성공/최대 attempt 소진, Redis timeout·회복 경로를 구분한다.
   [QueueService](../backend/src/main/java/com/ticketing/backend/domain/queue/service/QueueService.java)의 retry 상한과
   [기존 통합 테스트](../backend/src/test/java/com/ticketing/backend/domain/queue/QueueLifecycleIntegrationTest.java)의 실제 주입점을 기준으로 한다.
   기존 테스트의 `StringRedisTemplate` 교체는 고정 JAR HTTP에서 최악 retry가 재현됐다는 증명이 아니다.
   새 loopback RESP proxy가 필요하면 실제 Redis 응답과 검증한 Lua/fixture keyspace만 대상으로 legal exit/recreate 순서를 제어한다.
   proxy는 아직 미구현이며 timeout·소유 연결·payload 비노출·finally 종료를 따로 검증해야 한다.
   경쟁 요청을 반복했어도 최대 attempt 도달을 관측하지 못하면 해당 경로는 미검증이다.

5. **실제 저장 경계와 drain**: 같은 Collector epoch에서 실제 앱 요청만으로 파일을 누적한다.
   logical stage마다 quota를 새로 만들더라도 전체 파일과 이전 sampled nonce는 유지한다.
   실제 `du` 총량·파일 inventory·고유 span으로 기준 직전 상태를 확인하고 concurrent wave에서 실제 중단 함수를 실행한다.
   임의 padding·raw OTLP 재주입·누락 counter의0 보충·threshold 변경으로 경계를 만들지 않는다.
   다른 span/오류/관측 gate가 먼저 중단하면 최초 FAIL과 저장량 경계 미도달을 기록한다.
   신규 작업 중단→진행 중 HTTP 종료→기존 bounded cleanup→export/file 안정→회복 확인→전체 nonce 보존 순서를 측정한다.

6. **JWT503의 별도 epoch**: sampled JWT 단계 Redis 실패는 DB에 도달하지 않아 네 역할을 모두 가질 수 없다.
   정상/재시도 경로의 보존을 먼저 끝내고 같은 고정 binary/config의 별도 Collector lifecycle/출력 디렉터리에서 이 작은 실패 fixture를 실행한다.
   원래 파일을 지우거나 새 epoch counter를 이전 epoch에 합산하지 않는다. HTTP/Redis·고정 JWT 실패 코드를 확인하되
   strict 역할 gate의 FAIL을 유지한다. 이것을 exporter loss나 단독 계측 장애로 단정하지 않는다.

7. **정리와 다음 단계 판단**: finally에서 정확히 소유한 HTTP worker/proxy/앱/Collector·container·임시 source만 종료/정리한다.
   기존 runner/backup/cache/image/volume을 보존하고 시작 전 상태와 inode/hash/mode를 다시 대조한다.
   일괄 prune·활성 trace truncate/delete·기존 백업 복원/삭제를 하지 않는다. 처음 inactive였던 서비스만 원래 상태로 돌린다.
   계정/session 반납·회복 실패나 cleanup 소유권 불명은 별도 FAIL이다. 필요한 증거가 보존되기 전에 출력 파일을 삭제하지 않는다.
   VM fixture 통과 후에도 fresh 실제 Pod/Collector/source/저장 여유와 한 단계 실행 조건을 다시 확인해야 한다.

## 파일과 오류 기록

추가 fixture/helper는 아직 없다. 구현 시 기존 fixture를 새 소유 경로에서 재사용하고 runtime guard/source 보호 목록을 변경하지 않는다.

| 기준 파일 | 재사용할 책임 |
| --- | --- |
| [check-phase7-tracing-local.py](../scripts/load/check-phase7-tracing-local.py) | 격리 SQL/Redis·실제 HTTP·DB lock/Redis pause·실제 agent/Collector·기본 정리 |
| [run-phase7-queue.py](../scripts/load/run-phase7-queue.py) | 공유 quota/Transport·중단·bounded cleanup·회복, 정확한 정책 상한 |
| [phase7-gke-observer.py](../scripts/load/phase7-gke-observer.py) | 실제 bounded budget·요청별 정합 gate. VM adapter가 GKE 호출을 대체하되 값을 꾸미지 않음 |
| [phase7-trace-stream.py](../scripts/load/phase7-trace-stream.py) | 실제 파일 identity/offset·known nonce·중복/partial/unknown 검사 |
| [phase7-tracing-observer.py](../scripts/load/phase7-tracing-observer.py) | Collector metric allowlist·storage·실패/리셋 경계 |
| [preserve-phase7-traces.py](../scripts/load/preserve-phase7-traces.py) | 누적 source0-offset 회수·전체 역할/건수·fsync/reopen·독립 receipt |
| [bounded_sampling 회귀](../scripts/load/tests/test_phase7_bounded_sampling.py) | cap atomicity·재시도/cleanup routing·요청별 역할 누락 거부 |

환경 준비·binary/SHA 불일치·source identity 변경·HTTP 실패·관측 실패·cleanup 실패·보존 실패를 고정 phase/code로 구분한다.
원래 오류가 cleanup 오류로 덮이지 않도록 first failure와 secondary failure를 각각 기록한다.
필수 수치는 stop/HTTP 완료/cleanup 완료/drain 최종의 byte·`du`·span·Collector counter·uptime,
in-flight 수·selected/unsampled/cleanup 수·최대 관측 attempt·회복 상태·미회수 byte와 threshold 이후 증가분이다.
rotation/보존 한계까지 남은 여유는 검증한 설정과 실제 최종값으로 계산한다.
원시 stdout/stderr·RESP·SQL·OTLP/JFR·Authorization·JWT·계정/세션 ID·응답 본문은 저장하지 않는다.
[SECURITY](../SECURITY.md)와 [runner 로그 계약](../scripts/load/PHASE7_RUNNER.md)에 따라 allowlist JSON·SHA·원래 판정만 남긴다.

## 통과 기준과 고부하 보류 조건

- #134의 실제 shared cap HTTP 경쟁·cleanup00·최악 attempt 경로·중단 후 drain·저장량 경계/최종 여유가 각각 증거로 확인되어야 한다.
  합성 timing·실제 HTTP·기본 시간 정책의 검증 범위를 구분하고 누락 항목은 pending으로 남긴다.
- 정상/재시도 epoch는 전체 sampled nonce의 개별 역할·부모 관계와 모든 enter 고정 진단이 일치해야 한다.
  Collector accepted/sent와 고유 정제 span 수를 실제 누적 범위로 대조한다. 실패/거부/필터 counter 누락은
  [검증된 conditional provenance](../scripts/load/PHASE7_TRACE_PRESERVATION.md)가 없으면 UNKNOWN/FAIL이다.
- unknown nonce·중복·orphan·partial tail·미회수 byte·source 변경·설정 불일치·최종 저장 여유 부족은 FAIL이다.
  JWT503 별도 epoch의 예상 역할 FAIL은 정상 epoch의 receipt로 숨기거나 C5 PASS로 승격하지 않는다.
- cleanup/회복·worker0·기존 runner/backup과 서비스 상태 보존·소유 정리의 실제 종료 근거가 필요하다.
  JSON 파일 존재만으로 성공을 선언하지 않고 프로세스 exit·실제 receipt·독립 검증을 함께 확인한다.
- 위 VM 선행 조건과 fresh 실제 실행 gate가 충족되기 전100VU 이상을 실행하지 않는다.
  유한 무삭제 실험 중에도 첫 문제에서 증량을 멈추고 원인·복구·증거를 검토한다.
  삭제/설정 완화/Pod 재생성/증설로 자동 우회하지 않는다.

이 준비 문서 자체는 실행 결과가 아니다. 현재 최신 진단 profile의 최대 용량과 다운 임계치는 미확정이며,
과거 다른 profile의 성공 수치를 개선 성과로 합산하지 않는다. 원래7-04/7-05와 전체 C5의 남은 구현·비교는
[ROADMAP](ROADMAP.md)과 [Phase7 계획](PHASE7_SINGLE_POD_CAPACITY.md)을 따른다.
