# 배포 전 영수증 guard 후보·VM 검증 — 2026-10-16

사용자 후속 진행 수락 범위의 **guard 구현·실제 강제 경로 후보·기존 VM 검증·profile3/rollback 준비**를 완료했다.
구현 commit은 [source 검증](source-verification.json)의 `bbe5daf`이며 검증한23개 파일의 SHA가 해당 Git object와 모두 같다.
실제 guard image build/게시·권한/Argo/Pod 적용·runner 설치·계정/부하·push/PR/merge는 미실행이다.

## 문제 → 대응 → 검증

문제는 외부 snapshot PASS를 확인해도 develop 자동 Sync가 Pod의 emptyDir를 Recreate할 수 있다는 점이다.
오래된 영수증은 이후 늘어난 trace를 포함하지 않는다. 대응으로 [guard/계약](../../../../scripts/load/PHASE7_ROLLOUT_GUARD.md)에
receipt/target 유효성·같은 Pod/Collector lifecycle·전체 파일 내용 SHA와 counter 재대조를 연결했다.
Argo PreSync Job·최소 RBAC/Project/Application 후보와 CI receipt 재열기를 준비했으며 기본 OFF다.

기존 `ticketing-k6-load`의 격리 source에서 최종 **319개·failure0/error0/skip0**, Helm lint와
기본 OFF의 기존 backend template 렌더링 대조를 통과했다. 비교는 빈 줄만 정규화했고 실제 리소스 출력은 같다.
새18개 검증에는 receipt 위조/만료/시각·실행 중 source 변화·내용 변조·counter/epoch·마지막 fence·deadline·안전 오류 출력,
projected ConfigMap symlink reader·실제 adapter 명령을 통과하는 fake kubectl+loopback HTTP fixture,
CI receipt/payload/manifest 재열기·PR base rollback 예외 차단·Helm unarmed 후보/최소 RBAC·profile3/rollback hash를 포함한다.
HTTP fixture는 실제 Kubernetes API 인증·WebSocket/SPDY·설치 Argo의 hook 실행 검증이 아니다.

| 단계 | 결과·근거 |
| --- | --- |
| 사전 점검 | [VM before](vm-before-summary.json): RUNNING·worker0·기존18개 SHA/inode/backup 유지·Docker3개 service inactive |
| 첫 전체 회귀 v2 | [initial](initial-validation-summary.json): 316개·failure1/error1/skip0, 최초 원인 아래 보존 |
| 보완 v3 | [intermediate](intermediate-validation-summary.json): 317개·failure0/error0/skip0 |
| ConfigMap/CI receipt 보완 v4 | 같은 중간 근거: 319개·failure0/error0/skip0·기본 OFF 대조/lint PASS |
| 최종 v5 | [validation](validation-summary.json): 319개·failure0/error0/skip0·기본 OFF 대조/lint PASS |
| 소스 | [source-verification](source-verification.json): VM 최종 source23개 SHA=구현 commit object·archive SHA 고정 |
| 원격 정리 | [cleanup](cleanup-result.json): 모르는 항목0·소유 결과5개만 제거·작업 폴더 제거 |
| 종료 점검 | [VM after](vm-after-summary.json): worker0·runner18개/설치 inode/두 backup 보존·shared Collector SHA 동일·Docker inactive·VM RUNNING 유지 |
| 로컬 정리 | [local-cleanup](local-cleanup-summary.json): 소스 archive5개 제거, private 안전 controller 요약 유지 |

최종 archive SHA는 `4b1ddb376896a4641c881df813f9f6632b7df8de31fb39cbe8ed05322b017b1b`다.
기존 실제 runner와 별도 추출 source에서 테스트했다. 무거운 테스트/HTTP fixture·Helm은 VM에서만 실행했다.
기존 Collector 실 바이너리 fixture도 전체 회귀에 포함됐으며 Docker daemon은 시작하지 않았다.
이번 변경은 backend/JAR/IaC가 아니므로 backend build/전체 Terraform 검사는 실행하지 않았다.

## 최초 실패와 수정 근거

1. v2 `test_hook_order_exact_pod_rbac_deadline_and_target_change_blocked`는 테스트가 `backend.resources.limits.cpu`를
   바꿨으나 실제 chart가 참조하는 경로는 `resources.backend.limits.cpu`였다. 렌더링이 바뀌지 않은 fixture 오류다.
   실제 경로를 바꾼 뒤 target mismatch로 render가 실패함을 확인했다. 배포 guard가 실제 CPU 변경을 놓쳤다고 기록하지 않는다.
2. v2 Collector privacy 검증의 `FileNotFoundError`는 검증 실행기가 제거된 이전 workspace의 `otelcol-contrib`를 지정한 준비 오류다.
   이미 SHA 검증한 shared `otelcol-contrib-0.159.0` 경로로 바꿨고 v3~v5에서 해당 실제 바이너리 검증을 통과했다.
   Collector/GKE 장애나 새로운 부하 실패로 해석하지 않는다.
3. 후속 코드 검토에서 root-owned projected ConfigMap symlink가 기존 private/no-symlink reader와 맞지 않음을 확인했다.
   external receipt는 기존 엄격한 reader를 유지하고 Job의 고정 읽기 전용 mount에만 별도 bounded fd reader를 추가했다.
   projected 경로/쓰기 가능/크기 초과 검증을 v4/v5에 포함했다. 실제 GKE 마운트에서 재현·성공했다고 주장하지 않는다.
4. 근거 정리 controller의 pretty JSON을 마지막 줄만 읽어 발생한 `JSONDecodeError`는 전체 JSON 우선 decode로 복구했다. 검증 결과 파일은 바꾸지 않았다.
5. 사전 오래된 파일명/glob 조회와 문서 patch anchor 불일치는 [준비 메모](preparation-notes.json)에 따로 남겼고 실제 경로/다시 읽은 anchor로 복구했다.

모든 원문 stdout/stderr/예외 메시지는 메모리에서 버리고 test ID·고정 class·파일/line·code·수치/SHA만 기록했다.
최초 v2 실패와 중간 성공을 삭제하거나 최종 결과로 덮어쓰지 않았다.

## 실제 적용 전 남은 gate

- [profile3·guard ON·rollback 후보](../../../../deploy/candidates/phase7-profile3/)는 활성 Argo 경로 밖에 있다.
  image 빈값/새 receipt 부재로 현재 후보는 render FAIL이 정상이다. active profile2/values 원문은 rollback byte SHA로 보존했다.
- 다음 제안은 기존 VM의 guard runtime 이미지 불변 Python/kubectl 입력 검토·build/비root/read-only smoke와 게시 경로 준비다.
  이후 별도 수락 범위에서 Project/RBAC/Application·기존 target의 실제 missing/stale/UID 차단/full-sync 검증을 진행한다.
  Project kind 허용만으로 Argo controller의 실제 RBAC 권한까지 보장되지는 않는다. 실제 권한 확인 없이 확대하지 않는다.
- 실제 설치 Argo의 PreSync 차단/Pod 유지·in-cluster auth/transport는 미검증이다. 현재 CI 검사 연결 역시 아직 push/CI 실행 전의 VM 검증이다.
  #108을 이번 후보 구현만으로 닫지 않았다. 실제 GKE/Argo API는 이번 작업에서 새로 조회하지 않았다.
- 마지막 fence→Recreate 사이의 writer 경쟁은 남는다. SDK loss·과거7span/이후 손실은 UNKNOWN이며
  atomic snapshot/ACK/delete/무손실/rollout 허가를 주장하지 않는다. selective sync/수동 apply를 사용하지 않는다.
- 원래 C4/C4R1 FAIL과 capacity UNKNOWN은 유지한다. 실제 적용/runner→idle/5VU→고부하 전 gate 순서는 기준 계획을 따른다.

[보안·실행 범위](scope-and-security-review.json)는 staged/history 검사·문서 링크·filename-only 검토와
GitGuardian/실제 권한 변경·이미지 build/게시·배포/부하 미실행을 구분한다.
