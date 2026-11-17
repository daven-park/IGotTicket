# #113 병합 후 점검·다음 게시 준비 (2026-10-15)

사용자 후속 진행 지시에 따라 병합/해결 이슈·현재 환경을 확인하고 다음 계획을 작성했다.
이번 변경은 문서·안전 summary의 로컬 task commit이며 새 게시/적용/부하 실행은 아니다.

## 병합·검사·이슈

- [PR #113](https://github.com/daven-park/virtual_room_test/pull/113)은 07:17:18 UTC에 `develop` `7408b9cf6b26e28b5fe957fdf07c0b9450bb4dbc`로 병합됐다.
- [병합·검사·#112 Closed 근거](merged-pr-issue-summary.json): PR head `6b9bc7b`의 검사7개 모두 PASS.
  병합 tree는 검토한 head와 같고, local 기능 브랜치도 해당 develop merge로 fast-forward했다.
- [후보/source 대조](candidate-source-summary.json): 검증 source `acbb1a7`와 병합 revision의 backend7개 경로 Git object가 모두 같다.
  profile3·동일 dev JRE/base·VM104개 backend/runtime 검증 근거와 후보 JAR SHA를 대조했다. 새 build/test를 실행한 수치가 아니다.
- develop은 기본 브랜치 `main`과 달라 닫기 키워드만으로 #112가 종료되지 않았다.
  해결 범위/검사·이슈 본문의 실제 PR 연결을 확인한 뒤 `completed`로 종료하고 Closed를 재조회했다. #108은 Open이다.
- [병합 push의 일반 build/push workflow](merge-push-workflow-summary.json)는 SUCCESS다.
  진단 전용 job은 SKIPPED이며 일반 이미지 build/push를 새 profile3 진단 이미지의 digest 검증으로 대체하지 않는다.

## 실제 읽기 점검

[dev snapshot](dev-readonly-summary.json)은 07:47:20 UTC부터 조회한 상태다.
Argo `virtual-room-dev`/`echo-dev`는 develop `7408b9c`에서 Synced/Healthy이며 backend/Collector Ready·restart0·직전 OOM 없음이다.
backend1 Pod UID `3e39790e-aea6-40df-892c-357670a7de33`·기존 numeric profile2 이미지/JAR는 유지됐다.
이 조회의 PASS는 읽기 점검/Ready 상태이며 numeric producer 회복 판정이 아니다.
앞서 관측한 sticky failure를 reset하거나 새 recording/Pod 재시작을 수행하지 않았다.

trace는 `trace.jsonl`, inode `2049:664151`, 2,096,082bytes로 이전 metadata와 같다.
내용은 읽거나 저장·삭제하지 않았다. 전체 byte-range/schema/hash·known nonce/counter·fsync/reopen을
검증한 것이 아니므로 coverage/durable ACK는 UNKNOWN이고 #108 적용 전 보존 gate는 미완료다.
이번 준비에서 public API/Cloud SQL/Redis 지표 freshness를 새로 검증하지 않았으며 다음 실제 부하의 preflight를 대체하지 않는다.

[기존 VM 점검](vm-final-state-summary.json)은 RUNNING·worker0, 실제 runner18개 SHA/inode와 backup 전체 SHA/identity,
공유 Collector를 보존했고 Docker/socket/containerd는 inactive다. 새 runner 설치나 VM 테스트/빌드는 수행하지 않았다.

## 다음 순서·한계

[게시·보존·적용 계획](../../../PHASE7_JFR_PUBLICATION_ROLLOUT_PLAN.md)의 다음 수락 범위는 **진단 이미지 CI 게시·digest 검증만**이다.
그 뒤 #108의 자료 보존 구현/검증→별도 profile3/values·runner 적용→idle/VM5VU→live 보관 gate/용량 단계 순서다.
이번에는 수동 dispatch·새 진단 이미지 digest 확정·values/Pod/runner 쓰기·계정/부하·증량을 수행하지 않았다.
과거 C4/C4R1 FAIL·1250VU 단독 원인/capacity UNKNOWN을 보존한다.

[허용 필드·파일 SHA 검토](evidence-review-summary.json)를 통과한 수치/고정 상태만 저장한다.
원시 stderr/Secret/env·trace/OTLP/JFR/JWT는 Git/채팅 근거로 저장하지 않는다.

문서 링크1,201개/실패0·staged/history Gitleaks(이력329 commits)·diff 공백 검사를 통과했다.
코드/실행 설정을 바꾸지 않은 문서·점검 기록 작업이므로 새 backend/runner 회귀·빌드는 실행하지 않았다.
로컬 commit으로 보관하며 이 문서만의 독립 PR이나 추가 push를 수행하지 않는다.
