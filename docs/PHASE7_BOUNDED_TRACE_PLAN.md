# Phase 7 제한된 trace 표본과 전체 요청 진단 후보

## 목적·현재 상태

단일 Pod의 지속 부하를 관측하면서 진단 자료가 Collector 저장량을 먼저 소진하는 문제를 줄인다.
2026-10-08에는 최초 Redis timeout 뒤 uncertain-enter 정리가 enter5878건을 추가했고,
최종 trace98288span/23884KiB로 저장 위험 gate도 실패했다.
[원래 사건·정리 증폭 근거](evidence/phase7-single-pod/phase7-20261008T025130Z-request-1250/incident-summary.json)를 보존한다.

이 후보는 **기본 full tracing을 유지하고 opt-in 실행에서만 span 표본을 제한**한다.
모든 enter의 안전 nonce·BEGIN/FAILURE/END와 HTTP·GC·Redis·Pod/SQL 관측은 그대로 요구한다.
실행 중 파일 삭제·공유 mount 쓰기 권한 확대·새 저장소/IAM 변경은 없다.
코드 후보 작성은 VM 회귀·새 이미지 게시·실제 dev 적용·C5 완료나 capacity 측정의 성공이 아니다.

## 서로 다른 두 coverage

| 대상 | 범위와 통과 의미 |
|---|---|
| 요청 진단 | cleanup을 포함한 모든 enter nonce의 client status와 서버 BEGIN/FAILURE/END를 기존 strict reader로 대조한다 |
| 분산 trace | 실행 전에 정한 quota로 선택한 enter nonce만 HTTP/parent·DB/Redis 역할과 Collector counter에 대조한다 |
| 비표본 요청 | HTTP/고정 서버 실패 코드·시각·전체 수치 관측은 남지만 자식 span의 세부 지연은 UNKNOWN이다 |

서버 filter는 정확한 W3C v00·동일 trace ID/nonce·유효 parent ID·단일 header의
`00`과 `01` flags만 허용한다. `00`은 span export를 선택하지 않으면서 요청 진단을 유지한다.
`02`/`ff`·다른 version·중복·all-zero·nonce 불일치는 계속 진단에서 거부한다.
요청·인증·입장 정책과 HTTP 응답 동작은 바꾸지 않는다.

## opt-in 정책과 실행 위치

[runner](../scripts/load/run-phase7-queue.py)의 `BOUNDED_TRACE_POLICY`가 구현 기준이다.
manifest는 다음 정책을 명시하고 session CLI의 `--bounded-tracing`을 별도로 요구한다.
입력 flag와 manifest가 다르거나 필드/타입/범위가 잘못되면 계정 준비 전에 거부한다.
단독 queue CLI는 전체 진단 sink가 있는 session 제어기를 사용하도록 bounded manifest/config를 거부한다.

```json
{
  "trace_sampling": {
    "version": "bounded-enter-v1",
    "max_sampled_enters": 64,
    "bucket_seconds": 10,
    "samples_per_bucket": 1
  }
}
```

기존 VM의 한 stage에서 모든 VU가 같은 잠금/quota를 공유한다. 첫 enter부터10초 bucket마다
먼저 시작하는1개까지, stage 전체64개까지만 `01`로 보낸다. 확률 표본이나 모든 VU의 균등 표본이 아니다.
기존360초 warmup+measurement 전체에서 enter가 발생한 각 bucket에 슬롯이 남도록 기본값은1개다.
슬롯은 HTTP 전에 소비하며 transport 실패·429·재시도로 환불하지 않는다. cleanup enter는 항상 `00`이다.
명시적인 범위 안에서 더 작은 cap/bucket 정책을 검토할 수 있으며64개 상한을 늘릴 수 없다.
기본 full 모드에는 이 cap·bucket·cleanup 표본 제외를 적용하지 않는다.

signup/login·exit/snapshot에는 기존과 같이 sampled header를 붙이지 않는다.
측정 부하는 기존 `ticketing-k6-load`에서 실행하며 Mac은 제어/허용된 읽기 관측 경계를 유지한다.
policy는 credential 없는 source hello 검증 뒤 기존 stdin protocol로 전달한다.
VM worker가 독립적으로 같은 strict policy를 검증한다. 토큰·계정 식별자는 정책/요약에 넣지 않는다.

## 새 이미지와 실제 적용 선행 조건

기존 published profile3 이미지의 request filter는 `01`만 진단하므로 이 후보의 `00`을 처리할 수 없다.
따라서 새 filter의 backend 회귀·JAR/source/agent/JRE 검증·별도 진단 이미지 게시가 먼저 필요하다.
새 `tag@digest`와 실제 source/JAR가 검증된 request profile에만 다음 capability를 함께 반영한다.

```json
{ "request_diagnostics_trace_flags": ["00", "01"] }
```

이 marker만으로 앱의 동작을 인증하지 않는다. 같은 profile의 published artifact/SHA와 실제 Pod 검증을 함께 따른다.
marker 없음·다른 image·numeric/request/tracing 비활성에서는 opt-in을 계정 생성 전에 거부한다.
기존 full 모드는 marker를 요구하지 않는다. 새 이미지/values의 실제 적용은
[보존 영수증 guard](../scripts/load/PHASE7_ROLLOUT_GUARD.md)와 reviewed GitOps 절차를 따른다.

## 저장량·중단·복구

표본 개수 제한은 byte/span의 수학적 상한이나 무손실 보장이 아니다. 특정 표본에서 내부 span이
증가하거나 외부 marked 트래픽이 섞이면 여전히 실패할 수 있다. 안전한 source 전체는
[보존 계약](../scripts/load/PHASE7_TRACE_PRESERVATION.md)의16MiB/100000span 한계 안에서 회수해야 한다.

bounded 모드의 추가 감시는 총 trace 저장량4MiB 또는 현재 stage의 읽은 span20000개에서 중단한다.
기존20MiB rotation-risk·필수 관측/coverage·GC/JFR·오류/지연·cleanup/회복 gate도 유지한다.
같은 Pod에서 이전 stage가 남긴 저장량도 총량에 포함하며 stage마다0으로 재해석하지 않는다.
추가 gate는 이미 진행 중인 표본의 출력을 소급 취소하지 않으므로 실제 고부하 전에
동일 Collector VM fixture에서 cap 동시성·in-flight drain·최악 요청 경로와 저장 여유를 검증해야 한다.
이를 실제 데이터로 확인하기 전 C5의 live 보관 gate를 PASS로 선언하지 않는다.

추가 중단은 `bounded_trace_budget_exceeded`에 시각·bytes/span 종류·actual/limit을 기록한다.
기존 고정 observer code와 최초 stop을 보존하고 bounded cleanup·회복·최종 증거 수집을 수행한다.
cleanup이 비표본이어도 모든 enter의 서버 고정 실패 코드는 수집해야 한다.
threshold를 완화하거나 active 파일을 truncate/delete해 통과시키지 않는다.

정상 종료 뒤 전체 known **sampled** nonce를 검토한0-offset 회수·fsync/reopen·독립 receipt로 보존한다.
다른 stage와 같은 Pod를 사용하면 그 Pod의 앞선 sampled nonce도 함께 검토한다.
필요한 stage 사이 fresh Pod는 별도의 reviewed guard/GitOps 변경으로만 만들고
새 UID/JVM/counter epoch·emptyDir 경계를 고정 조건으로 기록한다. 동일 values sync를 재생성으로 간주하지 않는다.

## 실패 기록과 검증 기준

summary의 `trace_sampling`은 mode/policy·전체 enter·sampled/unsampled·cleanup enter 수를 구분한다.
`first_stop_trace_sampled`는 확인한 boolean 또는 UNKNOWN이다. 비표본 첫 실패에 자식 span이
없는 것을 exporter loss로 쓰거나 원인을 span으로 확인했다고 주장하지 않는다.
모든 요청의 진단 coverage와 표본 trace coverage를 각각 기록하고 기존 full trace 조건과
동일한 관측 오버헤드로 비교하지 않는다. VU/RPS/READY/예매 처리량도 계속 구분한다.

검증은 기존 VM에서 backend filter 양 flags·malformed flag·고정503/문맥정리,
공유 cap 동시성·bucket/재시도·cleanup00·전 요청 nonce/표본 routing·누락 metadata 거부,
실제 subprocess bridge 정책 전달·기존 full 회귀와 같은 Collector의 저장량/정제를 확인한다.
그 뒤 새 이미지 적용의 idle→VM5VU를 다시 검증하고 실제 결과에 따라 C5와 용량 재측정 진입을 판단한다.
VM 검증·게시·실제 실행 여부와 최초 실패는 각각 별도 근거로 기록한다.

## Bounded 최종 정합 gate

이 모드는 최종 EOF 회수 뒤 unknown nonce·중복 span·partial tail·미회수 byte를0으로 요구하고, 전체 표본 coverage/roles와 matched/expected 수를 검증한다. 실제 accepted/sent delta 두 값을 고유 정제 span 수와 각각 대조한다. metric 누락·비정수·상반된 수를0으로 추론하지 않고 고정 bounded_trace_integrity_failed 이유/안전 수치와 기존 tracing 실패 code로 중단한다. 이 강화는 기본 full 모드와 guard runtime13을 바꾸지 않는다.

필수 HTTP/DB acquire/DB query/Redis 역할은 **각 표본 nonce마다** 요구한다. 다른 요청의 역할 union으로 누락을 메우지 않으며 `sampled_required_roles_missing`과 누락 요청 수만 남긴다. [#125](https://github.com/daven-park/virtual_room_test/issues/125)의 두 요청 union 회귀로 이를 확인한다. JWT 단계에서 실패해 DB 역할이 없는 표본도 증거 완전성 FAIL이며, 원래 JWT 실패 원인을 유지하고 instrumentation의 단독 장애로 단정하지 않는다. 앱 OFF/ON smoke의 HTTP coverage·누적 역할 검증과 이 최종 gate를 구분한다.

새 Pod의 Collector는 lazy counter가 없을 수 있다. bounded 세션의 계정을 만들기 전에 별도 승인된1표본 calibration 또는 full5VU 도구 gate를 먼저 수행하고 실제 accepted/sent 값과 새 profile identity를 확인한다. constructor도 queue 부하 직전에 두 counter의 실제 정수·일치를 다시 확인한다. 이전 stage가 남긴 전체 known sampled nonce와 저장량은 다음 보존 gate까지 유지한다.
