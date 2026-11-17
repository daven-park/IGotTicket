# #111 병합 후 C4 재검증 계획 사전 점검

2026-10-15 사용자 “다시 다음단게 진행해줘”에 따라 병합·실제 환경·다음 실행 범위를 확인했다.
이번은 읽기 점검/이슈 완료 확인/계획·문서 commit까지이며 실제 idle/부하·계정 생성은 미실행이다.
[구체 실행 계획](../../../PHASE7_REQUEST_C4_RECHECK_PLAN.md)을 다음 검토 기준으로 따른다.

## 병합·해결 범위

[PR/CI 근거](merged-pr-summary.json)는 #111 develop `9bcc68ce3e7b0e9f97684e9fa6c35a3d719b3aa0` 병합,
기존 head `7c23c81` 검사7개 PASS와 테스트한 구현22d64dd/설치 소스 일치를 확인했다.
[Git 규칙](../../../GIT_RULES.md)에 따라 #110을 completed로 닫고 [Closed 재조회](resolved-issue-summary.json)를 남겼다.
미해결#108은 OPEN으로 유지했다. 원래 C4 FAIL과 후속 실제 부하 검증은 이슈의 구현 완료와 구분한다.

## 실제 사전 점검

- [GKE/Argo](live-readonly-summary.json): 두 앱9bcc68c Synced/Healthy, 같은 Pod UID3e39790e…/
  imagef894…·JAR5fb23b…·agentbbf83c…·backend/Collector Ready/restart0/OOM0.
  trace file inode2049:664151/663,926bytes 유지, 내용 읽기·ACK·삭제 없음.
- [VM](vm-readonly-summary.json): 소스18개 전체 SHA가 병합된 controller와 일치, worker0,
  runner inode2049:439885와 docker/docker.socket/containerd inactive 유지.
- [Cloud SQL/Redis·앱](preflight-01-summary.json): PostgreSQL16/db-f1-micro RUNNABLE,
  Redis7.2/BASIC1GiB READY, backend1/HPA없음·입장정책 유지, healthUP·frontend/concert200,
  waiting/active0·Hikari pending/timeouts0. SQL CPU0.09205(약9.2%)·connections8(앱6/관리2),
  원시 표본 age약100.8초로 준비 gate180초 이내였다. 이 시각의 점검이며 실제 실행 직전 다시 읽는다.
- [controller TLS](controller-tls-summary.json): 명시한 기존 Python3.14.5/CA188·인증서 검증 ON.
  PATH·CA 설정·VM scope/IAM·credentials 복사는 변경하지 않았다.
- [프로필·source 종합](readiness-review-summary.json): request/numeric/approved tracing 모두ON,
  18개 source 일치·worker0. 새 테스트/빌드·runner 교체·이미지/values·실제 부하를 실행하지 않았다.

port-forward listener 준비 polling에서 `ConnectionRefusedError`/errno61이6회 관측됐다.
기존 readiness 재시도 안에서 후속 health가 성공했고 전체 사전 점검은 PASS였다. 해당 고정 분류/시각·phase도
preflight 근거에 보존했으며 원문 stderr나 인증정보는 저장하지 않았다.

[소유 프로세스 종료 점검](owned-process-cleanup-summary.json)은 대상 follow/port-forward0·이번 idle/부하/계정 생성 없음을 확인했다.

## 다음 절차

계획 설명 → 사용자 수락 → fresh preflight/idle120초 → PASS 때 새 계정5개·기존VM5VU 한 번 →
bounded cleanup/회복·safe request/trace/numeric 증거 → worker0/임시 정리·기록 순서다.
새 request follow도0VU idle에서 열고 감시·종료해 연결 수명/관측 비용을 확인한다.
다음 부하는 고정 RPS가 아니며 이전 부분 결과11.772req/s는 이번 목표값·성공 보증이 아니다.
C4 재검증이 PASS해도 #108 live retention gate 전에는100~1500VU·replica/HPA로 넘어가지 않는다.
