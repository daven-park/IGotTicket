# #108 trace 보존 후보·읽기 전용 adapter VM 검증 (2026-10-15)

사용자 후속 진행 지시로 [보존 계획2단계](../../../PHASE7_JFR_PUBLICATION_ROLLOUT_PLAN.md)의 코드·기존 VM 검증을 수행했다.
이번은 helper/adapter/CLI 구현·격리 VM 회귀·문서/로컬 task commit까지다. 실제 GKE trace 내용 회수·Pod/runner 적용·부하는 수행하지 않았다.

## 구현과 source

- 구현 commit: `447cbcc7acf869f91281d541138c74427bcf29e8`.
- [source 대조](source-verification.json): 실행 archive SHA와 신규 helper·adapter·테스트2개·계약 문서5개 SHA가 commit/worktree와 모두 같다.
- [보존 계약·API·실제 읽기 명령 준비](../../../../scripts/load/PHASE7_TRACE_PRESERVATION.md)를 따른다.
  strict reader/PodFiles bounded read와 기존 atomic fsync/reopen을 재사용했다. live runner의 설치/handshake source는 바꾸지 않았다.
- helper는0-offset부터 파일/byte-range·내용 hash·known nonce·parent/요청별4개 role과 counter를 대조한다.
  Pod/Collector lifecycle·image/source/epoch·목록/inode/크기/counter 변화를 반복 fence한다.
- 정제 자료·manifest를 재열고 외부 manifest SHA receipt로 검증한다. 저장 실패 뒤 디스크에 남은 PASS 파일만으로 재사용하지 않는다.
  첫 source 실패는 후속 disk/sink 실패로 덮어쓰지 않고 정상 prefix·미회수 bytes/nonce·고정 diagnostic을 남긴다.
- CLI의 image/source는 tracked active profile, Collector image는 tools lock에 고정한다. 검토 spec 이외 필드와 다른 context는 명령 전에 거부한다.
  Collector epoch는 실제 Pod UID/containerID/시작 시각과 대조한다. argv/raw 로그·Secret/env·OTLP/JFR/JWT를 evidence에 저장하지 않는다.

## 기존 VM 결과

| 순서 | 범위 | 결과 |
| --- | --- | --- |
| [v1](targeted-v1-summary.json) | 최초 core 대상 테스트 | 21개 PASS, failure/error/skip0 |
| [v2](full-v2-summary.json) | 빈 active 파일 SHA·cross-file parent/실제 filesystem 보완 후 전체 runner/CI | 280개 PASS, failure/error/skip0 |
| [v3 최종](runner-summary.json) | 읽기 전용 adapter/CLI·lazy counter UNKNOWN 포함 전체 runner/CI | **287개 PASS**, failure/error/skip0 |

최종 신규 테스트는 core23개·adapter6개로29개다. 테스트 method 수와 parameterized subcase 수는 다르다.
실제 파일 읽기·동기화/재열기·SHA·inode/mtime 보존과 chunk/line 경계·다중 파일/parent·빈 파일을 확인했다.
rotation/growth/truncation·Pod/Collector epoch/image/restart·missing/변한 counter·unknown nonce/중복/충돌·partial/orphan/roles,
schema/민감 canary·상한/deadline·disk full/manifest rename 뒤 오류/reopen/receipt 위조를 검증했다.
backend/이미지 빌드·실제 GKE 수집·cloud 계정/부하는 이번 검증에 포함하지 않았다. tests의 raw stdout/stderr는 VM RAM에서 버리고 고정 결과만 회수했다.
[초기 시도·구현 중 발견/보완 기록](initial-attempts.json)은 새 test FAIL과 단순 source 경로 조회 miss를 구분한다.

## 종료·한계

[중간 VM 점검](vm-mid-state-summary.json)과 [최종 VM 점검](vm-post-state-summary.json)은 VM RUNNING·worker0,
기존 runner18개 SHA/inode·private backup 전체 SHA/identity·공유 Collector 유지, Docker/socket/containerd inactive다.
[정리](cleanup-summary.json)에서 두 실행 묶음의 소유 VM source/archive/workspace와 로컬 archive3개 제거를 확인했다.
모르는 원격 entry는0이며 shared tool/Gradle 캐시·기존 runner/backup은 보존했다. 이번 작업에서 실제 GKE health를 새로 조회하지 않았다.

`passed=true`도 원자적인 writer 동결/SDK loss 증명은 아니다. `durable_ack`, `rollout_ready`는 항상false이며 삭제0이다.
failure counter가 lazy metric으로 안 보이면0을 추정하지 않고 null/`preservation_counter_unknown` FAIL로 남긴다.
이때 자료를 모두 정제해 보존할 수 있어도 전체 보존 gate PASS로 바꾸지 않는다. 실제 counter 표본/조건을 검토해야 한다.
수신 metric의 중복 label 집계·실제 Collector runtime/명령 비용은 mock으로 확정하지 않는다.
동기 filesystem I/O hang을 강제 선점하는 wall-clock 보장은 없으며 협력적 budget과 별도 실행 감독의 경계를 계약에 명시했다.

## 다음 수락 범위

[계획의 실제 읽기 제안](../../../PHASE7_JFR_PUBLICATION_ROLLOUT_PLAN.md)을 따른다. 현재 Pod UID/image/Collector lifecycle을 fresh metadata로 고정하고,
전체 known nonce 근거·counter 범위를 검토한 spec으로 **읽기 전용 회수·정제 snapshot/receipt 재열기 검증**만 수행하는 단계다.
실패·UNKNOWN이면 최초 결과와 정제 prefix를 보존하고 자동 재시도/Pod 교체·파일 삭제를 하지 않는다.
#108은 아직 Open이며 코드/mock PASS를 실제 보존 완료로 사용하지 않는다. 원래 C4/C4R1 FAIL·1250VU 단독 원인/capacity UNKNOWN을 유지한다.
PR/push·values/Pod/runner 쓰기·계정/부하·확장은 이 구현 완료 범위 이후다.

[허용 필드·파일 SHA 검토](evidence-review-summary.json)를 통과한 안전한 수치/상태만 기록한다.

문서 링크1,258개/실패0·staged/history Gitleaks(이력332 commits)·diff 공백 검사를 통과했다.
코드와 근거를 로컬 task commit으로 나눠 보관하며 이번 범위에서 push/PR은 수행하지 않았다.
