# #115 병합 후 점검과 실제 guard 검증 제안 (2026-10-16)

이번 작업은 사용자 후속 진행 요청에 따라 **병합 확인·읽기 전용 점검·적용/복구 diff 준비**를 수행했다.
실제 Project/RBAC/Application/Job/Sync 변경은 수행하지 않았다.

- [병합·검사](merged-pr-summary.json): #115는 develop `68461eb01481cc6e5f6561f76bcd9411b9de5368`에 병합됐다.
  PR 최종 head와 merge tree가 같고 해당 head의 검사7개가 PASS다. 로컬 branch도 fast-forward 반영했다.
- [사전](baseline-summary.json)·[종료](baseline-post-summary.json)·[비교](baseline-comparison-summary.json):
  두 앱이 위 revision에서 Synced/Healthy다. backend 1 Pod UID `3e39790e-aea6-40df-892c-357670a7de33`,
  backend/Collector Ready·restart0·이전 OOM 없음, Deployment/Pod template·image·Argo source/policy·Project·NetworkPolicy가 전후 같다.
  namespace NetworkPolicy0은 VPC/다른 namespace의 정책이 없다는 뜻이 아니다.
- [VM 읽기](vm-final-summary.json): RUNNING·worker0, 기존 runner18개 SHA/디렉터리 identity·private backup/이전 backup·공유 Collector가 유지됐다.
  Docker/docker.socket/containerd는 inactive다. 새로운 테스트/빌드/부하·runner 교체는 하지 않았다.
- [runtime/실제 CRD schema](runtime-schema-summary.json): server v1.35.8과 guard kubectl v1.35.9의 minor가 같다.
  실제 Application schema의 operation retry.limit·revision·hook.force 지원을 읽기 전용으로 확인했다.
  이는 실제 in-cluster 인증/exec 전송 검증이 아니다.
- [제안 요약](proposal-summary.json): 실제 UID/spec test가 있는 [Application 정방향](application-proposed-patch.json)/[복구](application-restore-patch.json),
  [Project 정방향](project-proposed-patch.json)/[복구](project-restore-patch.json), [한 Pod Role](role-scope-review.json),
  [전체 Sync 검토 요청](full-sync-request-review.json)을 준비했다. **적용하지 않은 검토 자료**다.

현재 후보에 fresh binding이 없으므로 위 병합 SHA는 missing case로만 사용할 수 있다.
stale/UID/정상 validation ref·실제 binding은 아직 생성하지 않았다. 정상 자료는 새 실제 보존·독립 receipt 검증으로만 만든다.
이 준비만으로 전체 gate 준비 PASS나 #108 해결 완료로 기록하지 않는다.

[실행 계획](../../../PHASE7_GUARD_LIVE_VALIDATION_PLAN.md)에 고정 조건·실패별 판정·권한 증가·전체 Sync·TTL·중단/복구·UID 한정 정리를 명시했다.
자동 Sync는 OutOfSync 조건이 있으므로 같은 backend 선언만으로 hook이 반드시 실행된다고 가정하지 않는다.
명시적 전체 Sync는 중복 operation이 없을 때만 제출하며 selective/force/prune/무한 retry를 사용하지 않는다.

[실행 범위/제약](scope-summary.json): SQL/Redis metric freshness·trace 내용/전체 nonce는 이번에 새로 읽지 않았다.
실제 trace 새 회수·권한/Sync·profile3·idle/5VU와 고부하는 미실행이다. #108 Open·원래 FAIL/capacity UNKNOWN을 유지한다.
기존 VM350개 결과를 이번 재실행으로 쓰지 않는다. 준비 중 잘못 가정한 template 경로 조회1건은 실제 경로로 바로잡았다.
원시 오류/응답·Secret·JWT·OTLP/JFR는 저장하지 않았다.

다음은 사용자가 요청한 계획 설명→수락 순서에 맞춰 **실제 권한/Argo 검증 범위**를 확인하는 것이다.
이 문서 전용 기록으로 독립 PR/push를 만들지 않고 다음 구현/검증과 함께 보관한다.
