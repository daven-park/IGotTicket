# Phase 7 수치 관측·trace ACK 후보 계약

현재 상태·VM 결과는 [구현 계획/기록](../../docs/PHASE7_HIGH_LOAD_OBSERVABILITY_PLAN.md)을 따른다.
이 후보는 새 profile이나 실제 runner에 자동 적용되지 않는다.

## GC를 보는 이유

JVM pause가 요청 처리·Redis 응답 처리와 겹치는지 확인하려는 목적이다. GC cycle은 pause와 다르다.
`jdk.GCPhasePause` 최상위 구간만 union하고 하위 pause나 GC cycle을 더하지 않는다.
GC·CPU quota·event-loop lag·native latency가 같은 구간에서 커져도 단독 원인은 UNKNOWN이다.
시각 오차·flush heartbeat·요청 구간 coverage가 부족하면 overlap도 UNKNOWN이다.
C1은 heartbeat UTC/monotonic bracket으로 시각 일관성을 검사한다. flush는 event watermark가 아니며
관측한 양의 overlap만 기록한다. 요청별 coverage/단독 원인은 UNKNOWN이다.

## 후보 코드·활성화 경계

- backend `global/observability/Phase7NumericConfiguration`: `phase7.numeric.enabled` 기본 OFF.
  `dev` 또는 `phase7-fixture`에서만 생성하며 `prod`/`production`이 함께 있으면 비활성화한다.
- 새 producer는 전용 빈 repository와 정확한 JVM
  `-XX:FlightRecorderOptions=repository=<owned-path>,maxchunksize=1m` 하나가 필요하다.
  중복 FlightRecorderOptions/추가 recording 옵션은 거부한다. numeric profile3이 이 옵션을 선택한다.
  기존 profile2의 이미지/옵션은 읽기·렌더링 호환을 유지하지만 새 producer를 legacy 옵션으로 시작할 수는 없다.
  기존 recording이 있으면 거부한다. 3개 event만 stack OFF·threshold0, retention8MiB/60초,
  물리 repository16MiB 감시를 유지한다. chunk 옵션도 strict filesystem hard cap의 수학적 보장은 아니며
  예산 초과 시 fail/close한다. [재현·보완 근거](../../docs/PHASE7_JFR_REPOSITORY_REMEDIATION_PLAN.md)를 따른다.
- GC/Redis callback은 숫자 buffer/command window에만 기록한다. 8192 buffer, 초당 출력64KiB까지,
  별도 진단 scheduler에서 `phase7_numeric {JSON}`을 출력한다. raw event/exception/주소/args는 저장하지 않는다.
- Lettuce 기존 `ClientResources`와 recorder/NettyCustomizer를 delegate한다. 새 Netty pool/group을 만들지 않는다.
  이미 연결된 channel의 loop8개 상한·loop당 outstanding1개를 감시한다.
  native 완료 표본이 없는 timeout을 0ms로 기록하지 않는다. API span/INFO 의미와 구분한다.
- [strict reader](collect-phase7-numeric.py)/[sampler adapter](phase7-numeric-observer.py)는
  sequence·clock·heartbeat/flush5초·repository·overflow 실패를 드러낸다. reader 최대8192행·batch64KiB,
  시각 일관성 uncertainty 상한100ms·수집4초를 사용한다. 검증 행은 개별 `numeric_event_evidence`로 기록하고 메모리에는60초 window만 유지한다. window8192행 초과·seq gap은 중단하며 numeric source 실패는 sticky다. 숫자 소비·삭제 실패는 고정 code이며 raw 원문은 보관하지 않는다.
- C1 adapter/source와 opt-in flag는 아래 계약대로 연결했다. 새 helper는 source handshake에 포함한다.
  실제 VM runner 설치·GKE numeric 적용은 C1 이후 별도 범위다. A→B tail 검증 기록은 과거 근거로 보존한다.

## durable ACK와 정리

[retention helper](phase7-trace-retention.py)는 closed backup 전체를 strict reader로 다시 읽는다.
EOF cursor/baseline skip은 ACK가 아니다. active/unknown nonce/partial/orphan/identity 변경은 거부한다.
후보2개 backup·합계16MiB·300000 span·100000 nonce·512KiB line 상한이며 일반 파일/link1/소유 uid를 확인한다.
source Pod UID·counter epoch·revision·검토한 nonce artifact SHA, inode/dev/size/mtime/ctime, 전체 byte range/content/span-key SHA를 기록한다.
정제 evidence fsync→재열기→checkpoint atomic rename→디렉터리 fsync→재열기가 먼저다.
fsync 실패·disk full·재열기/rename 실패를 DURABLE 성공으로 기록하지 않는다.

기본 `dry_run`은 삭제0이며 writer 종료 증거가 없으면 DURABLE 후보로만 남긴다. mutating CLI/GKE command는 없다. 삭제 리허설 함수는 종료를 확인한
소유 `Popen` writer와 `phase7-retention-*` private 임시 폴더만 받는다. private quarantine으로
atomic move한 **실제 inode와 bytes**를 재확인한 뒤 unlink하고 디렉터리를 fsync한다.
변경된 object는 삭제하지 않고 격리 상태로 남긴다. active 파일은 건드리지 않는다.
완료 journal은 재실행 idempotent, 불완전 RECHECKED journal은 `retention_recovery_required`로 중단하고
추가 삭제0이다. 자동 crash 복구/실행 중 Collector와 동시 reclaim은 아직 준비 완료가 아니다.

session의 일반 이벤트는 기존 flush 방식이다. 새 `write_durable_event`만 명시적으로 fsync하며,
일반 이벤트의 존재만으로 ACK를 인정하지 않는다. reader의 `retention_readiness()`도 항상 durable ACK=false다.

## 검증 위치·후속 범위

backend/runner 회귀, 실제 GC·owned Redis 지연/timeout·loop delay, pinned Collector rotation 및
private 파일 리허설은 기존 `ticketing-k6-load` VM에서 수행한다. Mac은 편집·Git·정적 검사/원격 제어만 한다.
실패·skip·cleanup 실패는 원래 기록을 보존한다. ON/OFF fixture 수치는 고부하 보증이 아니다.
VM raw JFR chunk·OTLP·컨테이너/volume·원시 테스트 보고서는 finally에서 소유 범위만 정리한다.

후속 실제 적용은 새 artifact/PR/게시·JFR mount/권한·numeric fetch/source fence·동시 reclaim protocol을
별도 검토한 뒤 idle/5VU gate로 시작한다. 현재 dev profile/values·20MiB trace 위험 gate·1 Pod·입장 정책은 그대로다.

실제 Spring Boot+agent 조합의 추가 VM 검증은 `check-phase7-tracing-local.py`의
`PHASE7_FIXTURE_NUMERIC_ENABLED=1` 후보를 사용한다. 이 옵션은 소유 Java subprocess의 전용
repository만 허용하며 컨테이너 image 경로와의 혼용은 거부한다. 기본 fixture는 production/numeric OFF다.
검증의 bounded log tail은 전체 sequence coverage가 아니며 실제 live fetch gate로 이월하지 않는다.

후속 [dev 적용 준비 계획](../../docs/PHASE7_NUMERIC_DEV_ROLLOUT_PLAN.md)은 현재 production profile의 비활성,
seq1/bootstrap 연결·clock 입력·flush 관측 시각과 event coverage 구분·JRE/권한·live 보관 gate를 다룬다.
현재 overlap의0/coverage 가정은 실제 전달 범위로 증명된 결과가 아니며, C1에서 UNKNOWN 경계와 tests를 보완한다.
후속 계획 작성은 이 후보 코드의 변경/새 VM 검증이나 실제 dev 활성화를 뜻하지 않는다.

## C1 숫자 로그 연결·runtime 후보 계약 (2026-10-14)

이 절은 C1 구현 계약이다. VM 검증 결과는 [C 적용 준비 기록](../../docs/PHASE7_NUMERIC_DEV_ROLLOUT_PLAN.md)을
따르며 실제 dev/VM runner 적용·새 부하는 뒤의 gate다. 기존 활성 image/profile/values는 유지한다.

- heartbeat schema2: JVM 시작 epoch, UTC와 그 호출 전후 monotonic ns를 숫자로 기록한다.
  인접 heartbeat의 UTC delta가 monotonic bracket/2ms rounding 오차를 벗어나거나
  bracket uncertainty가100ms를 넘으면 `numeric_clock_unknown`으로 중단한다.
  이것은 같은 JVM 시각 일관성 검사이며 네트워크 RTT나 절대 UTC 정확도 인증이 아니다.
- [source](phase7-numeric-source.py)는 follow를 snapshot보다 먼저 열고 최신 heartbeat를 baseline으로
  기록한다. baseline 이전 skipped 수와 coverage UNKNOWN을 남긴다. 이후 seq는 연속이어야 하고
  중복은 동일 row만 허용한다. Pod UID/container start/image/restart를 before/after 고정한다.
  초기 baseline은 preflight UID/image와도 일치해야 한다. EOF·gap·conflict·producer 실패·overflow·
  heartbeat/flush 신선도 실패·정해진4초 sample budget 초과는 고정 코드로 실패시킨다.
- raw snapshot256KiB, line64KiB, follow4MiB/초, pending8192, parse batch512/64KiB,
  history60초/8192를 제한한다. source stdout/stderr/stack/본문은 저장하지 않는다.
  [observer](phase7-numeric-observer.py)는1초마다 독립 sampler를 실행하며 finally에서 owned follow와
  sampler를 종료한다. 세션은 계정 생성 전에 readiness를 검증하고 stage 실행 전 다시 연결한다.
- 같은 JVM BEGIN epoch/END elapsed로 오류 요청 구간과 관측한 `GCPhasePause` 구간의 union만
  `observed_gc_pause_overlap_ns`에 기록한다. `GarbageCollection` 전체 cycle은 pause에 더하지 않는다.
  flush callback의 wall 시각은 event watermark가 아니다. 표본이 없거나 구간이 부족하면 null,
  전체 GC coverage/단독 원인은 항상 UNKNOWN이다. 원래 stop·고정 server failure는 별도로 보존한다.
- Helm `numericEnabled` 기본 OFF. ON은 dev namespace·backend1·request/tracing ON·검토 profile,
  정확한 agent/JFR 옵션과 `SPRING_PROFILES_ACTIVE=dev`가 필요하다. production logging 수준을 보존한다.
  disk emptyDir32Mi는 backend만 `/var/lib/phase7-jfr`에 mount한다. trace mount는 기존 read-only다.
  stream8MiB/60초와 physical16MiB 중단은 유지하며 volume 값은 순간별 hard cap 증명이 아니다.
- 고정 [entrypoint](../../backend/phase7-entrypoint.sh)는 ON일 때만 private0700 빈 repository를 만들고
  `exec java`한다. 기존 파일·symlink·부정확한 옵션/profile이면 삭제나 재사용 없이 거부한다.
  이미지 app/agent/script SHA와 entrypoint를 함께 검사한다. 원시 JFR은 upload/artifact/Git 금지,
  owned VM fixture 종료 후 finally로 소유 임시 repository를 제거한다.

C3-B는 follow에만 request timeout0을 적용하고 finite snapshot/fence3초·sampler4초·heartbeat5초를 유지한다.
고정 source 실패 진단과 실제 적용 결과는 [로그 계약](PHASE7_RUNNER.md#c3-b-follow-수명실패-진단-2026-10-15)과
[검증 근거](../../docs/evidence/phase7-single-pod/numeric-c3b-fix-validation-20261015/README.md)를 따른다.

## Producer 실패 경계 보존

strict reader는 schema/중복 key/숫자 범위/enum/clock을 모두 검사한 실패 heartbeat만
`NumericFailure.producer_failure`로 전달한다. 실패 행은 정상 `numeric_event_evidence`/window에 넣지 않는다.
`numeric_observation_failed`는 이 실패 heartbeat와 `repository_limit_bytes`, 마지막 sink 성공 sequence,
실패 heartbeat 앞의 미보존 sequence 수, pending 검증의 후속 고정 실패코드를 기록한다.
source의 최초 수신 UTC와 heartbeat의 JVM UTC는 서로 다른 clock domain이다.
수치가 없거나 행이 잘못되었으면 producer 상세는 null이며 추측으로 채우지 않는다.

source는 감지한 최초 실패코드를 유지하고 정상 pending prefix를 제한된 batch로 전달한다.
observer는 즉시 중단을 요청한 뒤 그 prefix만 기존 sequence/clock/sink 검증으로 보존한다.
후속 identity/sequence/close 오류는 최초 원인을 덮어쓰지 않는다. identity 검사가 실패한 prefix는 수용하지 않는다.
`preserved_sequence`는 sink 반환까지 완료한 행이다. fsync/durable ACK 또는 전체 coverage를 뜻하지 않는다.
누락·sink 실패는 기록하고 UNKNOWN을 유지한다. 최종 numeric FAIL이어도 request/trace의 독립 허용 집계는 남긴다.


## JRE 이미지 검증의 metadata JVM

`phase7-jre-runtime.py`는 고정 JRE release 허용 필드와 release/libjvm SHA만 추출한다.
격리 fixture의 모듈 확인 child JVM에서는 `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, `_JAVA_OPTIONS`를 제거한다.
앱 agent/JFR 옵션을 metadata JVM에 재적용해 새 agent나 공유 repository 접근을 만드는 것을 피한다.
앱의 numeric ON/OFF 각각에서 JRE metadata를 기록하고 dev의 읽기 전용 파일 SHA 기준과 대조한다.
실제 dev에서는 모듈 확인 child JVM을 실행하지 않는다. 검증 helper는 실제 VM runner 설치 대상에 포함하지 않는다.


현재 JFR 게시 후보는 `scripts/ci/phase7-jfr-publication-candidate.json`이며
[JRE 이미지 검증 근거](../../docs/evidence/phase7-single-pod/jfr-image-validation-20261015/README.md)를 따른다.
publisher는 이 후보의 고정 검증 경로에서 JRE 일치/파일 SHA·numeric profile3·고정 base·JAR/entrypoint를 함께 확인한다.
기존 C1 candidate는 과거 기록으로 남기고 자동 게시 후보로 재사용하지 않는다.
준비 상태의 base/JRE 불일치는 인증 전 거부하고, 향후 빌드·pull image의5개 파일 SHA도 검증한다.
VM local image ID는 registry digest나 실제 dev 적용 증거가 아니다.
