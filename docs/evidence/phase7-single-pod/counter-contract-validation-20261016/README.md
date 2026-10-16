# Collector 조건부 실패 counter 재현·보존 판정 보완 (2026-10-16)

사용자의 후속 진행 지시로 [직전 실제 FAIL의 다음 VM 보완 제안](../trace-preservation-read-20261016/README.md)을 수행했다.
이번은 동일 Collector의 격리 VM 재현·counter 판정 구현·회귀/정리·로컬 task commit까지다.
실제 GKE 보존 재실행·Pod/runner 적용·계정/부하·push/PR/배포는 수행하지 않았다.

## 문제와 확인한 동작

실패 counter는 모든 시점에0을 노출하는 지표가 아니다. 동일 binary/config의 정상과 실제 쓰기 실패를 비교해
**미노출**, **관측한0**, **양수 실패**를 구분했다. 원래 FAIL과 정제8,066span/935nonce 자료는 보존했다.
배포 버전의 [exporterhelper endOp](https://github.com/open-telemetry/opentelemetry-collector/blob/v0.159.0/exporter/exporterhelper/internal/obs_report_sender.go#L130-L143)는
실패 항목이 양수일 때만 해당 series를 기록한다. VM 재현이 이 동작과 일치했다.
이 근거로 제한된 provenance가 있는 경우의 판정만 보완하며 absent를 일반적으로0으로 바꾸지 않는다.

## 동일 image와 실제 VM 재현

[시작 VM 점검](vm-before-summary.json)은 RUNNING·worker0, 기존 runner18개 source/inode·backup·공유 도구가 기존 근거와 같았다.
[이미지 검증](image-verification-summary.json)에서 실제 GKE에 고정한 Collector0.159.0 image를 digest로 pull하고
linux/amd64·RepoDigest를 확인했다. 임시 컨테이너에서 추출한 바이너리 SHA는
`977816fd6c999ba93db76c66fca458d0434175edb1bc220a2c920df418fc8aa0`으로 기존 공유 도구와 정확히 일치했다.
임시 컨테이너를 제거하고 Docker/socket/containerd를 inactive로 되돌린 뒤 바이너리를 직접 실행했다.
공유 도구를 덮어쓰지 않았으며 registry image cache는 유지했다.

[최종 실제 probe](runner-summary.json)의 설정 YAML SHA는
`aad0c21a44f94a5ff3d9cd12249503de4eb3c0c0496210e7de99772dee9c4ff3`이다.
동일 YAML에서 loopback 수신/health·소유 출력 경로 환경값만 바꿨다. OS 환경에서 cloud credentials나 OTEL override를 상속하지 않는다.
Linux `/dev/full`은 소유 fixture의 의도된 쓰기 실패 경로로 사용했으며 실제 dev exporter에는 장애를 주입하지 않았다.

| VM fixture | OTLP HTTP | accepted | sent | failed | 결과 |
| --- | --- | --- | --- | --- | --- |
| 최초 수신 전 | 해당 없음 | null | null | null | 아직 series 없음 |
| 정상 저장 | 200 | 4 | 4 | null | 소유 출력1,042bytes, 실제 저장 확인 |
| `/dev/full` 쓰기 실패 | 200 | 4 | 0 | 4 | exporter 실패를 양수 counter로 확인 |
| 새 프로세스 정상 저장 | 200 | 4 | 4 | null | 새 lifecycle의 초기화·정상 저장 확인 |

refused/receiver_failed/filtered는 수신 후 각각0이다. **OTLP HTTP200은 저장 성공을 보장하지 않았다.**
각 소유 프로세스를 회수했고 임시 디렉터리 제거·종료 후 metrics 접근 실패를 확인했다.
원시 OTLP는 synthetic fixture의 RAM/소유 임시 출력에만 존재했고 종료 후 제거했다. Git에는 원문을 보존하지 않았다.

## 구현과 최초 검증 실패 기록

구현 commit은 `b7dd9bad8270169a2435f89770c0acf6ec86fd75`이다.
[source/commit 대조](source-verification.json)는 실제 VM 최종 archive·9개 변경 파일이 worktree/commit과 정확히 일치함을 확인한다.
구체 계약과 파일/API는 [pinned conditional-series 계약](../../../../scripts/load/PHASE7_TRACE_PRESERVATION.md#pinned-conditional-series-후보-2026-10-16)을 따른다.

- runtime은 정확한 image/config hash·args/env/mount/annotation·Pod/Collector lifecycle에 묶는다.
  실제 공유 파일 SHA를 metrics 앞뒤로 확인하며 변경·미지원 config에는 조건부 provenance를 발급하지 않는다.
- raw failed counter는 null을 유지한다. provenance/strict metric scope와 accepted=sent=고유 정제 span 수·전체 byte/nonce/roles가 맞을 때만
  `counter_assessment.mode=verified_conditional_absence`를 기록한다. 다른 미노출·양수 실패·변한 source·불일치는 FAIL이다.
- 조회 pipeline의 wget 실패와 partial tail·잘못된 label/중복/alias/overflow/숫자를 거부한다.
  `_total`과 실제 `filter`/receiver/exporter label을 검증하고 parser 오류도 원문 대신 고정 code로 남긴다.
- manifest/독립 receipt의 재검증에서도 같은 조건을 대조한다. ACK·자동 rollout·삭제는 계속false/0이다.

| 실행 | 결과와 해석 |
| --- | --- |
| [최초 단독 probe](probe-v1-summary.json) | 정상·쓰기 실패·새 프로세스3가지 PASS; legacy 숫자 parser로 동작부터 재현 |
| [v2](full-v2-summary.json) | 300개 중 failure0/error6/skip0, 실제 strict probe FAIL |
| [label 진단](label-diagnosis-summary.json) | 실제 필터 지표가 `filter` label을 사용함을 확인; raw 값 대신 허용 shape/enum만 기록 |
| [v3](full-v3-summary.json) | 누락된 기존 evidence2개와 parser label 가정을 보완한301개·실제 probe·원래 FAIL 재열기 PASS |
| [v4 최종](runner-summary.json) | malformed 선행 공백/줄 끝 거부까지 반영한301개·실제 probe·원래 FAIL 재열기 PASS |

v2의6개 오류는 VM archive에서 기존 테스트가 참조하는 게시/검증 JSON2개를 제외한 준비 오류였다.
파일을 실행 묶음에 포함해 복구했으며 테스트를 skip하거나 기존 테스트를 완화하지 않았다.
같은 실행에서 strict probe는 초기 구현이 실제 label을 `processor`로 잘못 가정해 거부한 구현 결함이었다.
최초 generic `fixture_io`/ValueError와 후속 label 진단을 따로 보존했다. 이후 probe에는 고정 parser code 기록도 추가했다.
원래 v2 FAIL은 최종 성공으로 덮어쓰지 않는다.

최종 suite는 failure/error/skip0으로 신규14개를 포함한301개다. 새 subcase 수와 unittest method 수를 혼용하지 않는다.
provenance 변경/위조·추가 누락·양수 실패·건수 불일치·partial/중복/역할·sink/fsync/reopen 경계를 확인했다.
원래 실제 FAIL 파일은 별도 private 디렉터리에서 신뢰한 외부 receipt로 재열었고,
여전히 `preservation_counter_unknown`, passed=false·8,066span이었다. 과거 결과를 조건부 PASS로 소급 변환하지 않았다.

## 종료·한계·다음 실제 읽기 제안

[VM 정리](cleanup-summary.json)는 소유 workspace/binary/source/archive 제거·잔여 소유 process0·unknown entry0을 확인했다.
[Mac 정리](local-cleanup-summary.json)는 소유 archive3개 제거이며 Mac에서는 편집/Git·AST/문서/비밀정보 검사와 원격 제어만 수행했다.
[최종 VM](vm-after-summary.json)은 RUNNING·worker0, 기존 runner18개 source/inode·backup·공유 Collector 유지,
Docker/socket/containerd inactive다. [#108](issue-state-summary.json)은 Open이며 닫지 않았다.
실제 GKE 상태를 이번에 새로 조회하지 않았고 기존 실제 보존 FAIL·원래 C4/C4R1 FAIL·capacity UNKNOWN은 유지한다.

다음 제안은 **fresh runtime/전체 nonce 재검토 → 후보 CLI 한 번 → 독립 receipt fsync/reopen·별도 verify → 종료 metadata 검증**이다.
새 빈 evidence를 사용하고 실제 config hash/args/mount·strict metric label이 검증한 계약과 다르면 FAIL/UNKNOWN으로 멈춘다.
기존935nonce를 현재 전체 목록이라고 무조건 재사용하지 않으며 새로운 trace/run·rotation·Pod 변경 여부를 다시 조사한다.
이 실제 보존 결과와 #108 해결 범위를 검토한 뒤에만 별도 profile3/values·runner 적용을 제시한다.
조건부 snapshot PASS도 원자적 writer 동결·SDK loss 증명이나 Pod 교체 허용이 아니다.
이번 VM PASS를 실제 GKE 보존 완료·JFR 관측 회복·용량 성공으로 기록하지 않는다.

[허용 필드·파일 SHA 검토](evidence-review-summary.json)를 적용했다. 원시 로그/예외 메시지·OTLP/JFR·credentials·JWT/CSV는 저장하지 않았다.

문서 링크1,320개/실패0·staged/history Gitleaks(최종 근거 commit 전 이력337commits)·위험 패턴 검색·diff 공백 검사를 통과했다.
JSON15개 parse와 검토 대상14개 파일의 SHA/Git stage 동일성을 확인했다. 실제 VM 검증은 위 범위이며 GitHub CI는 이번에 실행하지 않았다.
