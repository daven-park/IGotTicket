# Pod 교체 전 trace 보존 후보 계약

현재 순서와 수락 경계는 [게시·보존·적용 계획](../../docs/PHASE7_JFR_PUBLICATION_ROLLOUT_PLAN.md)을 따른다.
이 도구는 기존 trace를 삭제하거나 실제 Pod/runner를 변경하지 않는다.

## 목적과 상태

[보존 helper](preserve-phase7-traces.py)는 EOF 이후만 보는 실행 중 수집과 별도로, pinned 파일을0-offset부터 다시 읽는다.
허용한 span만 저장하고 fsync/reopen과 manifest SHA receipt를 확인한다. 예를 들어 파일 마지막 줄이30bytes만 기록됐으면
검증한 prefix를 보존해도 전체 결과는 `preservation_partial_tail` FAIL이고 미보존30bytes를 기록한다.

`passed=true`는 **관측한 구간에서 파일/counter가 같고 정제 snapshot을 내구성 경계까지 저장했다**는 뜻이다.
writer를 원자적으로 동결한 증명이 아니며 SDK loss는 UNKNOWN이다. `durable_ack`, `rollout_ready`는 항상false,
`deletion_count=0`이다. Pod 교체 승인이나 live 파일 reclaim 권한으로 사용하지 않는다.

현재 구현은 provider API와 [읽기 전용 GKE adapter/CLI](phase7-trace-preservation-source.py)의 코드/VM mock 검증 후보다.
실제 runtime spec·known nonce/counter 범위를 검토한 뒤 별도로 실행해야 하며 이번 구현에서는 실제 GKE trace를 읽지 않는다.

## API와 입력의 신뢰 경계

```python
# snapshot_provider는 검토한 runtime adapter다. 임의 사용자 JSON을 실제 provenance로 간주하지 않는다.
result = preservation.preserve(snapshot_provider, private_empty_directory, known_nonces,
                               reviewed_identity, budget=60)
if result['passed']:
    verified = preservation.verify_evidence(private_empty_directory, reviewed_identity,
                                            result['manifest_sha256'])
```

provider는 다음 API를 제공한다.

- `snapshot(timeout)`: 정확히 `identity`, `files`, `counters`를 반환한다. 각 호출은 전달한 timeout을 지켜야 한다.
- `read(file, offset, count, timeout)`: 고정 파일 identity의 bytes를 최대512KiB씩 반환한다.
  [PodFiles](phase7-trace-stream.py)의 bounded reader를 향후 adapter에서 재사용할 수 있다. 현재 helper는 GKE 명령을 호출하지 않는다.
- identity: Pod UID·counter epoch(UUID), source revision40hex, 정렬/중복 없는 known nonce 배열의 canonical JSON SHA256.
  nonce는32hex·all-zero 금지이며 인증/세션 식별자가 아니다. expected nonce 근거는 전체 파일의 모든 known 요청을 포함해야 한다.
- files: 이름/`device:inode`/size만 허용하고 최대3개·중복 이름/identity 금지, 합계16MiB·최소1byte다.
  active/closed 파일을 함께 읽되 파일 목록·size·Pod/epoch/revision을 매 chunk 전후와 저장 뒤 다시 대조한다.
- counters: `accepted`, `sent`, `refused`, `failed`(exporter), `receiver_failed`, `filtered`의 정수 누적값이다.
  lazy metric 미노출은 null/UNKNOWN으로 둔다. 정제 자료를 먼저 보존하고 `preservation_counter_unknown` FAIL을 기록한다.
  adapter는 고정 Prometheus metric 집계·미노출/null·runtime restart/epoch/source image를 대조한다.
  값을 임의0으로 채우거나 임의 UUID를 실제 counter epoch로 재사용하지 않는다.

counter는 읽기 구간에서 변하지 않아야 하고 accepted=sent=고유 span 수, refused/failed/receiver_failed/filtered=0이어야 한다.
동일 span 중복도 FAIL이며 충돌과 다른 코드로 구분한다. 알려지지 않은 nonce를 버리며 PASS로 만들지 않는다.
각 nonce마다 server/parent coverage와 HTTP·DB acquire/query·Redis 역할을 모두 요구한다.
이 수치 일치가 Collector 이전의 SDK 손실 부재나 과거 eviction 부재를 증명하지 않는다.

## 보존·실패 경계

- [strict reader](collect-phase7-traces.py)를 재사용한다. 중복 JSON key·비정상 metadata/시간/ID·NaN·민감 canary를 거부한다.
  최대 line512KiB·100000 span/nonce·source16MiB·evidence32MiB다. 초과를 자르거나 상한을 자동 확대하지 않는다.
- private0700·현재 사용자 소유·symlink 없는 **빈** evidence 디렉터리만 사용한다. 기존 자료를 덮어쓰지 않는다.
  `preserved-spans.json`에는 정제 span/known nonce·source·pinned snapshot·검증 byte-range/hash만 둔다.
  원시 line·OTLP·stderr·예외 메시지/명령 인자·credentials는 저장하지 않는다.
- `preservation-manifest.json`은 최초 고정 code/phase·안전 diagnostic·파일별 read/validated 범위·미보존 bytes,
  누락/orphan/역할 누락 nonce·coverage·prefix 내구성과 payload SHA를 남긴다.
  provenance 변경 뒤 정제한 prefix는 조사 자료이며 해당 source의 완전한 coverage/ACK로 승격하지 않는다.
- 안전 prefix를 저장해도 FAIL은 유지한다. 저장 오류가 겹치면 첫 source 원인과 `evidence_write_failure`/별도 diagnostic을 반환한다.
  disk full·fsync/reopen·manifest 오류에서는 정상 receipt를 반환하지 않는다. 결과가 메모리에만 남을 수도 있으므로 호출자가 safe FAIL을 별도로 기록한다.
- `manifest_sha256`는 모든 atomic write/fsync/reopen·독립 verify가 성공한 뒤 **반환값으로만** 발급한다.
  호출자는 이 receipt를 별도 durable 실행 기록에 보관해야 한다. 디스크에 PASS 파일이 보인다는 이유로 receipt를 자체 발급하지 않는다.
  저장 실패 뒤 rename된 manifest가 남더라도 신뢰한 receipt 없는 재사용은 거부한다.
- `verify_evidence`는 필드/정제 span/파일/coverage와 외부 receipt SHA를 재검증하며 ACK/삭제/자동 rollout을 허용하지 않는다.
- 기본60초/최대120초의 협력적 deadline을 read/snapshot·parse·저장 경계에서 검사한다.
  동기 파일 I/O 자체를 강제 선점하는 wall-clock 보장은 없으며 provider/파일시스템 hang의 별도 실행 감독이 필요하다.
  `elapsed_seconds`는 source 검사까지, 반환 `total_elapsed_seconds`는 evidence 작업까지 포함한다.

## 실행·복구 순서

1. 기존 `ticketing-k6-load` VM의 격리 source에서 mock/실제 filesystem·sink 실패·canary/회귀를 검증한다.
2. adapter의 검토 spec/known nonce 근거와 현재 runtime metadata를 읽기 전용으로 대조해 실제 회수 범위를 제시한다.
3. 수락 뒤 고정 Pod/nonce/counter 범위의 읽기 전용 회수를 실행하고 receipt와 재열기·coverage/미회수를 검토한다.
4. 실패하면 원래 자료/현재 Pod를 유지하고 원인부터 확인한다. 강제 truncate/delete·전체 volume reset·자동 재시도는 하지 않는다.
   재실행이 필요하면 원래 FAIL/정제 prefix/receipt를 보존하고 새로운 빈 evidence 디렉터리에서 수행한다.
5. 실제 보존 gate 검토 뒤 별도 image/profile3/values·runner 적용으로 진행한다. 과거 Pod의 소실 자료는 UNKNOWN으로 유지한다.

실제 VM 검증 결과는 [현재 진행 현황](../../docs/PROGRESS.md)을 따른다. 후보의 mock PASS를 실제 GKE 회수 완료로 사용하지 않는다.

## GKE 읽기 명령 준비 (이번에는 미실행)

```sh
python3 scripts/load/phase7-trace-preservation-source.py \
  --context gke_virtual-room-504602_asia-northeast3-a_virtual-room-dev \
  --pod REVIEWED_BACKEND_POD --spec /private/reviewed-preservation-spec.json \
  --evidence-dir /private/new-empty-0700-directory --budget 120
```

CLI는 `virtual-room-dev` backend에서 get/stat/dd/고정 loopback Collector wget만 사용한다.
실제 image/source는 tracked active request profile, Collector image는 tools lock에 고정한다.
spec의 필드는 `pod_uid`, `collector_container_id`(containerd SHA), `collector_started_at`, `expected_ids`,
`nonce_evidence_sha256`뿐이다. 민감 필드·다른 context·mutable image·잘못된 nonce hash는 실제 명령 전에 거부한다.
Collector epoch는 검토한 Pod UID/containerID/시작 시각에서 UUID5로 유도하고 실제 get Pod와 매번 대조한다.
backend/Collector Ready·restart0·이미지·container lifecycle, Pod UID와 파일 identity를 반복 fence한다.
metrics는1MiB로 제한하고 uptime·정수 counter를 검사한다. missing counter를0으로 채우지 않는다.
실제 읽기 수락 전 collector lifecycle spec과 전체 known nonce 목록을 구성·검토하고, lazy counter UNKNOWN을
어떻게 판정할지 명시해야 한다. argv에는 JWT/계정 자격 증명이 없다. 출력은 안전 JSON이므로 호출자가
receipt 포함 결과를 별도로 fsync/reopen해야 한다. stdout을 읽지 않고 파일 존재만으로 완료 처리하지 않는다.
