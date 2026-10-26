# 유한 무삭제 capacity 실험의 진입 조건

2026-10-26 현재 [READY 전제 재현과 controlled WAITING 전체 VM 선행 검증](evidence/phase7-single-pod/retry-state-validation-20261026/README.md)을 통과했다. 실제 저장 budget 중단·in-flight drain/증가량·정상 누적 보존과 별도 JWT 역할 FAIL을 검증했으며 과거 FAIL/누락 상태 UNKNOWN은 유지한다.
[#134](https://github.com/daven-park/virtual_room_test/issues/134)의 VM 선행 근거를 준비했지만 실제100VU 이상은 아직 실행하지 않았다. 변경 검토/병합과 fresh 실제 Pod/Collector/source·누적 저장 여유·한 단계 실행 gate가 남아 있다.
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
| 유한 무삭제 실험 입구 | 고정 시간·한 단계·고정 표본 정책, 실제 누적 저장 여유, 중단 후 drain/회복/누적 보존, live 파일 삭제0 | controlled WAITING VM 선행 근거 확인. 변경 검토/병합과 fresh 실제 gate가 남아 있다. |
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
| #134 추가 fixture | [controlled WAITING 전체 VM·최종 회귀/보존/정리](evidence/phase7-single-pod/retry-state-validation-20261026/README.md) 통과 | READY 기본 정책 전체 동등성·hard bound·실제 고부하 용량 미확인 |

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
   immutable published image는 아래 새 adapter로 검증한다. 기존 스크립트가 그대로 published image를 받는다고 가정하지 않는다.

3. **cap 경계 실제 HTTP**: production `Transport`/`TraceSampling`을 import한 fixture에서 quota 선택 뒤 barrier를 두고 실제 HTTP wave를 동시 해제한다.
   선택 cap에 도달한 요청과 초과 비표본 요청을 함께 확인하며 모든 enter의 서버 BEGIN/END/고정 실패를 대조한다.
   합성 quota clock은 짧은 시간에 cap 경계를 만들기 위한 fixture 변수로 표시한다. 기본 실제 시간 bucket 검증과 분리하고 운영 rate로 환산하지 않는다.
   선택 실패·재시도에서 slot이 환불되지 않고 stop 이후 recovery enter가00인지를 확인한다.

4. **최악 경로 재현**: 정상 created/reused, 마지막 attempt 성공/최대 attempt 소진, Redis timeout·회복 경로를 구분한다.
   [QueueService](../backend/src/main/java/com/ticketing/backend/domain/queue/service/QueueService.java)의 retry 상한과
   [기존 통합 테스트](../backend/src/test/java/com/ticketing/backend/domain/queue/QueueLifecycleIntegrationTest.java)의 실제 주입점을 기준으로 한다.
   기존 테스트의 `StringRedisTemplate` 교체는 고정 JAR HTTP에서 최악 retry가 재현됐다는 증명이 아니다.
   새 loopback RESP proxy가 필요하면 실제 Redis 응답과 검증한 Lua/fixture keyspace만 대상으로 legal exit/recreate 순서를 제어한다.
   proxy 후보의 timeout·소유 연결·payload 비노출·finally 종료와 실제 Lua/서버 attempt를 따로 검증해야 한다.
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

새 후보는 아래 파일에 있다. 기존 runner의 runtime guard/source 보호 목록은 변경하지 않는다.

| 새 후보 | 책임과 검증 경계 |
| --- | --- |
| [bounded VM fixture](../scripts/load/check-phase7-bounded-capacity-local.py) | 실제 loopback HTTP·전체 고정 진단 연속 reader·numeric gate·공유 quota 경쟁·누적 저장량·strict 보존. Linux 명시 실행만 허용한다. |
| [VM runtime helper](../scripts/load/phase7-vm-fixture-runtime.py) | 게시 digest/JAR/agent/entrypoint/JRE·고정 native/config 검증, exact owner/ID container 정리. pull/build/systemctl·기존 image/volume 삭제는 하지 않는다. |
| [Redis fixture proxy](../scripts/load/phase7-redis-fixture-proxy.py) | 소유 loopback Redis의 정확한 pinned Lua·허용 fixture user/concert만 제어. 실제 reply/합법적 삭제·재생성·JWT 조회 지연을 사용하고 원시 RESP/키/토큰은 기록하지 않는다. |
| [fixture 회귀](../scripts/load/tests/test_phase7_bounded_capacity_local.py)·[runtime 회귀](../scripts/load/tests/test_phase7_vm_fixture_runtime.py)·[proxy 회귀](../scripts/load/tests/test_phase7_redis_fixture_proxy.py) | 누적 진단·비밀값 폐기·inode/설정 변조·최초/후속 실패 분리·소유 정리·실제 loopback socket 프로토콜을 VM에서 검사한다. 단위 PASS는 실제 JAR의 경로 검증과 다르다. |

cap fixture는 실제 `Transport` 공유 quota의 선택이 끝나 lock이 풀린 뒤 HTTP barrier를 해제한다. 합성 quota clock은 정책 bucket을 빠르게 진행할 뿐이며 실제 HTTP/Collector 시간·운영 RPS로 환산하지 않는다. 실제 기본 시간 bucket 검증은 별도다.

저장 경계 근처에서는 앞선 HTTP cohort의 export와 별도 HTTP cohort의 DB 대기가 겹치도록 disposable SQL의 소유 lock을 사용할 수 있다. `pg_stat_activity.application_name`과 실제 granted lock을 대조하고, budget 중단 시 COMMIT→HTTP 종료→cleanup00→0/10/20초 파일·counter 안정→보존 순서를 기록한다. 실제 HTTP/선택 HTTP in-flight가 중단 시0이면 해당 필수 조건은 FAIL이며 단순 저장량 도달로 승격하지 않는다. 이 제어는 VM fixture 스케줄링이며 클라우드 장애 재현이나 최악 byte의 수학적 상한을 증명하지 않는다.

운영자가 새0700·빈 출력 경로와 고정 source를 준비한 기존 VM에서만 다음 명시 실행을 사용한다. native binary 경로·현재 runner/백업·서비스의 전후 대조와 서비스 시작/원복은 외부 제어기의 책임이다. Mac fallback은 없다.

```bash
python3 scripts/load/check-phase7-bounded-capacity-local.py --execute \
  --workdir /private-owned-empty-output \
  --collector-bin /verified-existing-tools/otelcol-contrib-0.159.0
```

summary·허용 목록의 보존 payload/manifest는 새 소유 경로에만 생성한다. 최초 오류와 release/disarm/cleanup 오류를 구분하며 고정 오류 코드·UTC·예외class·허용 source 위치·명령 exit/폐기 byte 수를 보존한다. 일반 예외 문구·stderr·RESP·JWT·응답은 저장하지 않는다.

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

## 2026-10-26 후보 준비와 검증 이력

게시 digest가 VM 캐시에 없어 최초 pull이 exit1로 실패했다. 당시 stdout0B/stderr289B를 폐기했고 앱/계정/부하는 시작하지 않았다. 후속 읽기에서 Docker 설정 없음·익명 manifest401·기존 VM 서비스 계정 인증200을 구분했다. 같은 VM 자격 증명을0700 임시 Docker 설정에만 연결한 새 pull은 성공했고 설정 삭제·서비스 inactive3 복귀를 확인했다. Mac credential 복사·IAM/scope 확대·새 build는 없다. 원래 stderr 원문이 없어 최초 실패의 배타적 세부 원인을 소급 확정하지 않는다.

첫 VM 회귀 wrapper는 상대 경로만 허용하는 CLI에 절대 start-directory를 넘겨 보고서 생성 전 중단됐다. 원본 FileNotFoundError와 테스트0개를 보존하고 wrapper 인자만 고쳤다. 후속59개와 진단 보완 후 같은59개의 재실행을 모두 통과했다. 두 실행을118개 독립 성공으로 합산하지 않는다. 실제 socket proxy 회귀와 stub runtime/파일·로그 회귀이며 실제 게시 JAR/Collector 통합 PASS는 아니다.

실행 전 독립 검토에서 빈0700 보존 대상 생성, 실제 설정 SHA/프로세스·binary fence, 실제 HTTP in-flight 확인, 최초 오류와 release/disarm/정리 오류의 분리·소유 SQL 자식 kill/reap을 보완했다. 최종 진단 중복 제거는 예외 객체의 강한 참조를 유지해 다른 후속 오류의 ID 재사용 누락을 막는다. 당시 발견은 실제 서비스 장애로 쓰지 않는다.

후속으로 SIGTERM/SIGINT도 고정 `fixture_interrupted`로 기록하고 finally 정리·summary 저장까지 이어가도록 보완했다. 정리 중 두 번째 신호는 후속 오류로 남기고 정리를 재중단하지 않는다. 실제 신호 회귀1개를 추가한 같은 후보의 VM60개(18/26/16)·FAIL/ERROR/SKIP0와 runner/백업·inactive3 불변을 확인했다. 앞선59개 성공도 보존한다. 강제 SIGKILL이나 VM 자체 소실의 정리 성공까지 주장하지 않는다.

첫 실제 VM 통합은 [calibration drain FAIL·직접 원인·정리 근거](evidence/phase7-single-pod/bounded-capacity-validation-20261026/README.md)에 기록했다. 전체 Python438개 PASS와 실제 통합 FAIL을 분리하며, 원래 파일0/None→2723B/9span 변화와 별도 보존 PASS를 유지한다. complete 증거를 관측한 뒤 실제20초·동일 snapshot3개를 요구하는 DrainWindow와60초 PASS 경계·오류 후 최종 요청 진단을 보완했고 VM64개 회귀가 PASS했다. 당시 실제 수정 통합/저장 경계는 재검증 전이었고 이후 실제 판정과 현재 보류 상태는 아래에 기록한다.

후속 실제 실행은 cap72의201 8건·200 64건과 retry3 성공200/소진503을 확인한 뒤 저장 경계 수락 공백을 발견해 통제 중단했다. 원래 중단과 보존·정리 PASS를 [실제 근거](evidence/phase7-single-pod/bounded-capacity-validation-20261026/README.md)에 구분했다. fast64 감시·관측된 stop 뒤 새 wave 차단·SQL lock 이후 신규 HTTP 직전 gate·최초 초과 관측을 보완한 VM73개 회귀가 PASS했다. 뒤이은 실제 통합은 아래 WAITING 사전조건으로 중단했다. 이 guard는 polling이며 연속 감시·이미 제출된 HTTP 시작0의 증명은 아니다.


## 현재 중단과 다음 순서

[실제 READY 전제 거부 재현·controlled WAITING 전체 VM 결과](evidence/phase7-single-pod/retry-state-validation-20261026/README.md)를 현재 기준으로 삼는다. READY를 관측하면 WAITING 전용 ZRANK가 생략돼 기존 proxy guard의 거부/서버503이 재현됨을 확인했다. 이전 네 번째 실행의 누락 상태는 UNKNOWN으로 유지한다.

VM 전용 scheduler OFF는 상태 경합을 제거하기 위한 명시 제어이며 production 정책/배포·기존 proxy/오류/보존 gate는 유지했다. `scenario.waiting_precondition`의 고정 enum과 seed의 실제 snapshot HTTP 상태/경과 시간을 남긴다. 응답 후에도 seed deadline을 검사하고 부분 scope 성공을 전체 fixture/용량 성공과 분리한다.

1. **완료**: READY 전제 거부 재현, WAITING snapshot 확인·최악3attempt 성공/소진, 실제 저장 budget/in-flight stop·관측 drain/증가량/최종 여유·정상 전체 누적 보존·별도 JWT503 예상 역할 FAIL·독립 receipt/종료 점검. 정확한 수치는 위 기준 기록을 따른다.
2. **다음**: 구현 변경 검토/병합과 #134 해결 범위/이슈 state 대조. VM 결과의 원판정과 수락 범위를 유지한다.
3. **실제 증량 전**: 현재 Pod/Collector epoch·전체 기존 nonce의 누적 보존/실저장 여유·runner 관측·회복/정리·한 단계 시간과 계정을 fresh 검증하고100VU 한 단계 실행을 판단한다. 과거 snapshot이나 VM 합성 quota를 실제 fresh PASS로 대체하지 않는다.
4. 단계별 용량과 최초 병목을 확정한 후 원래7-04 분산 안전성 gate와7-05 확장 비교로 이어간다. 일반 C5 live reclaim/ACK/unlink는 별도 미완료다.

controlled WAITING 결과는 READY 기본 정책의 전체 저장/drain 동등성·SDK 무손실·수학적 hard byte bound·최대 capacity를 증명하지 않는다. 기본 scheduler ON cap/drain의 [앞선 실제 결과](evidence/phase7-single-pod/bounded-capacity-validation-20261026/README.md)는 별도로 연결한다. VM 선행 PASS만으로 실제 증량이나 replica/HPA 변경을 자동 실행하지 않는다.


## 2026-10-26 후속 재현 계획 — READY와 WAITING 분리

아래는 사용자 후속 요청으로 확정했던 실행 전 계획이며, 실제 결과는 위 현재 기준 기록으로 연결한다. 기존 VM의 격리 재현을 대상으로 했다. 고정 이미지/JAR/agent/JRE·750m/768Mi·Collector/config·입력 계정8개·오류/저장/보존 gate는 유지한다. 실행은 GKE·Cloud SQL·Memorystore와 연결하지 않는다. 기존 runner/백업과 Docker 상태는 매 실행 전후 대조한다.

1. **READY 재현**: `--retry-seed-state ready --through-case retry`로 기본 admission scheduler를 유지하고, seed의 실제 HTTP snapshot이 READY임을 확인한 뒤 기존 WAITING 주입을 arm한다. READY에서는 QueueService의 WAITING용 ZRANK가 생략되므로 proxy guard의 거부를 가설로 둔다. snapshot enum·주입 전제·서버 고정 오류가 맞는지 검사하고 원래 FAIL·cleanup/보존을 그대로 기록한다. 이 의도적 거부의 확인만 다음 제어 실험의 근거가 되며 실제 용량/저장 경계 성공이 아니다.
2. **WAITING 제어 검증**: READY 재현/정리를 확인한 뒤 `--retry-seed-state waiting`을 별도 실행한다. 이 옵션은 VM 소유 앱에만 `QUEUE_SCHEDULER_ENABLED=false`를 명시해 background admission과 주입 사이의 경합을 제거한다. seed snapshot이 WAITING이 아니면 arm하지 않고 FAIL한다. 기존 proxy의 WAITING/ZRANK·3attempt/삭제·재생성 검사는 유지한다. 실제 dev 정책이나 배포 값을 수정하는 옵션이 아니다.
3. WAITING 조건에서만 실제 저장 경계·in-flight stop/증가량·drain·정상 누적 보존과 JWT 별도 epoch를 확인한다. 이 결과는 WAITING 경로의 controlled VM fixture로 한정한다. 기본 admission ON의 과거 cap/실제 bounded5 근거와 구분하고 hard byte bound·GKE capacity·일반 C5를 선언하지 않는다. 예상 밖 오류나 다른 gate 선행 중단이면 복구·증거 수집까지만 진행한다.

`--through-case retry`는 요청 범위를 summary에 기록하고 해당 범위 완료와 전체 fixture 완료를 별도 필드로 남긴다. 부분 replay가 성공해도 `full_fixture_completed=false`이며 #134 전체를 완료하지 않는다. seed의 실제 UUID/응답/JWT는 메모리에서만 사용하고 보고서에는 요청 상태·poll 수·경과 시간과 고정 주입 관측만 남긴다. 이 재현으로 이전 네 번째 실행의 누락된 상태를 소급 복구하지 않는다.
