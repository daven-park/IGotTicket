# JFR profile3 진단 이미지 CI 게시·검증 (2026-10-15)

사용자 후속 진행 지시에 따라 [게시 계획1단계](../../../PHASE7_JFR_PUBLICATION_ROLLOUT_PLAN.md)를 실행했다.
dev/runner 적용과 부하는 포함하지 않았다.

## 실행과 불변 이미지

- [CI 실행38704132391 / attempt1](https://github.com/daven-park/virtual_room_test/actions/runs/38704132391): `workflow_dispatch`, ref `develop`, 실행 SHA `7408b9cf6b26e28b5fe957fdf07c0b9450bb4dbc`.
- 진단 publish job은 08:13:31→08:15:58 UTC에 SUCCESS. 일반 변경 감지/metadata/backend/frontend build job은 모두 SKIPPED다.
- local 문서 head `2e2b67e`를 실행한 것이 아니다. 검토/검증 backend source `acbb1a7`와 CI image label source `7408b9c`를 구분한다.
- 새 tag: `phase7-observe-7408b9cf6b26-request-ci-38704132391-1`.
- registry digest: `sha256:c1dfebfd5d31f792e4cf831587cba1848db84102f62c02dade7e711531d03bd6`.
- 실제 `tag@digest`와 local image/config ID는 [게시 summary](publication-summary.json)에 있다. local image ID는 registry manifest digest와 다른 값이다.

[실행 요청](dispatch-summary.json)·[실행 전 source/후보 대조](preparation-review-summary.json)·[전체 job/step 결과](workflow-summary.json)를 보존했다.
진단 dispatch는 한 번이며 자동 재시도하지 않았다.

## 검증한 항목

1. [context summary](context-summary.json): profile3 후보·VM 근거와 candidate SHA를 인증 전에 대조했다.
2. [preparation summary](preparation-summary.json): 실행 checkout/source Git object를 검증하고 CI bootJar를 재현했다.
   JAR SHA `4408bd3f30e163e669e65fc3c7e53d44403978b245a63a800b5d44768ef52737`가 검토한 VM 결과와 같다.
   preparation52.489초는 build/agent 준비 시간이며 새 회귀 테스트 실행 시간이 아니다.
3. [publication summary](publication-summary.json): 새 태그404를 확인한 뒤 게시했다. tag/digest manifest body SHA·config digest와
   immutable digest pull/RepoDigest를 검사하고, JAR/agent/entrypoint/JRE `release`/`libjvm.so`의 내부5개 파일 SHA를 대조했다.
   동일 dev JRE/base 근거와 일치하며 `manifest_hash_verified`, `pulled_artifact_verified`, `jre_verified`가 모두 true다.
   게시 단계43.311초·stage complete·failure_code null이다.
4. 임시 Docker 인증 디렉터리 제거가 true이며 agent 정리와 CI WIF 인증 post-cleanup step도 SUCCESS다.
   기존 CI identity를 사용했고 Mac/VM credentials 복사·scope/IAM 확대는 수행하지 않았다.
5. [종합 대조](completion-verification-summary.json)는 후보/실행 SHA·JRE/base·정리·actual dev/VM 유지13개 검사를 통과했다.
   #112 Closed와 #108 Open을 재조회했다.

이 게시 job은 새 backend/runner 회귀를 실행하지 않고 bootJar와 artifact를 검증했다.
전체 backend104/runner258·동일 JRE Boot+agent OFF/ON은 [앞선 VM 검증](../jfr-image-validation-20261015/README.md)의 결과다.
이번 실제 CI의 내부5개 파일·pull/JRE 검증과 앞선 mock publisher 검사를 구분한다.
이번 dispatch/게시/추가 읽기 점검에서 관측된 실패는 없다. 원래 C4/C4R1 FAIL과 과거 도구 실패 기록은 덮어쓰지 않는다.

## 종료 후 실제 dev·VM 보존

[시작 dev 점검](dev-readonly-summary.json)과 [종료 dev 점검](dev-post-readonly-summary.json)에서
Argo 두 앱은 develop `7408b9c` Synced/Healthy, backend/Collector Ready·restart0·직전 OOM 없음이다.
Pod UID `3e39790e-aea6-40df-892c-357670a7de33`, 기존 profile2 이미지/JAR·자원·trace metadata가 같다.
trace는 inode `2049:664151`/2,096,082bytes이며 내용 회수/삭제·durable ACK는 수행하지 않았다.
현재 producer 회복·trace coverage를 PASS로 바꾸지 않는다. Cloud SQL/Redis freshness·public API는 이 게시 작업에서 새로 검증하지 않았다.

[시작 VM 점검](vm-final-state-summary.json)과 [종료 VM 점검](vm-post-state-summary.json)은 RUNNING·worker0,
runner18개 SHA/inode·private backup 전체 SHA/identity·공유 Collector 유지, Docker/socket/containerd inactive다.
실제 runner 설치·새 VM 테스트/빌드·계정 생성/부하·replica/HPA 증량은 수행하지 않았다.

## 보관과 다음 경계

[artifact 회수](artifact-collection-summary.json)는 CI의 안전한 summary3개만 RAM에서 ZIP 해제·필드 검증한 뒤 저장했다.
원시 ZIP·명령 로그·OTLP/JFR/JWT/Secret은 로컬/Git 근거로 저장하지 않았다.
CI artifact는 workflow의7일 보존 정책이며, Git에는 [허용 필드·파일 SHA 검토](evidence-review-summary.json)를 통과한 자료만 기록한다.
기존 publication candidate의 pending 계약과 활성 profile2/values는 그대로다. 새 게시 결과는 이 실행 근거로 확정했다.

다음 수락 제안은 [#108 보존 gate 코드·기존 VM 회귀/mock 검증·문서/로컬 task commit](../../../PHASE7_JFR_PUBLICATION_ROLLOUT_PLAN.md)이다.
실제 GKE trace 내용 회수와 profile3/values·Pod/runner 적용·idle/VM5VU는 뒤의 별도 범위다.
게시 PASS는 dev 관측 회복이나1000/1500VU capacity 결과가 아니다. 과거1250VU 단독 원인/capacity UNKNOWN을 보존한다.

문서 링크1,228개/실패0·staged/history Gitleaks(이력330 commits)·diff 공백 검사를 통과했다.
이 결과 기록은 로컬 task commit으로 보관하며 추가 push·문서만의 독립 PR은 수행하지 않는다.
