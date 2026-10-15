# C4 계획 사전 점검 — 2026-10-15

현재 [C4 실행 계획](../../../PHASE7_NUMERIC_C4_EXECUTION_PLAN.md)을 준비하기 위한 읽기 근거다.
idle120초/실제5VU·계정 생성·배포·증량을 수행하지 않았다.

[PR #109](merged-pr-summary.json)는00:13:39Z에 develop`7b219dde4dd28b87b3e25a3a69248b4a1d9263dc`로 병합됐고 head03d91ee 검사7개가 통과했다.
기본 브랜치main/develop 병합 때문에 Closes만으로 열려 있던 [#107 종료·해결 PR 연결](resolved-issue-summary.json)을 확인했다.
[#108](https://github.com/daven-park/virtual_room_test/issues/108)은 미해결이다.

[Argo/Pod 읽기](live-readonly-summary.json): 두 앱7b219dd Synced/Healthy,
이전 UID3e39790e…·imagef894…·JAR5fb… 유지, backend/Collector Ready/restart0. 새 rollout/Pod 삭제는 없다.
[VM 읽기](vm-readonly-summary.json):17개 모두 SHA 일치·worker0·inode2049:439782,
Docker/socket/containerd inactive, 추가 교체/worker/계정 실행 없음.

## 사전 점검 실패 → 원인 → 확인

[최초 URLError FAIL](live-preflight-initial-failure.json)은 그대로 보존한다.
[분리 진단의 고정 실패 필드](live-preflight-tls-failure.json)는 Cloud Monitoring HTTPS에서
URLError→SSLCertVerificationError/errno1, collect410→cloud_metric111→http50을 확인했다.
internal health/Prometheus는 성공했고, readiness 초기 ConnectionRefused/errno61은 이후 열린
소유 port-forward의 준비 재시도와 구분한다. 종료한 port-forward를 부하/앱 실패로 표현하지 않는다.

[두 인터프리터 TLS 대조](python-tls-diagnosis-summary.json): 현재 PATH의 framework Python3.9.1은
기본 CA file 없음·trust store0·verify code20(missing local issuer)이다. 기존 Homebrew Python3.14.5는
CA188개·정상 인증서 검증/HTTP404다. 이404는 인증 없이 root URL을 읽은 TLS 성공 근거이며 API metric 성공과 별개다.
이전 세션과 PATH 선택이 달라진 이유는 미확정이다. 인증서 검증 해제/CA 설치/전역PATH 수정/자격 증명 복사를 하지 않았다.

[검증한 Python3.14의 실제 사전 점검](live-preflight-verified-python-summary.json)은
Cloud SQL metrics 수집·UP·frontend/concert200·queue0·Hikari pending/timeouts0를 통과했다.
SQL connections8(앱6/관리2), cpu 표본124.416초/connections64.416초로 준비 기준180초 이내다.
15초 통과·C4 idle/5VU 성공·capacity 개선으로 표현하지 않는다. 실행은 매번 표본과 UID/hash를 재고정한다.

## 기록 한계와 정리

[진단 경로 재사용 오류](diagnostic-preservation-summary.json): 재시도 helper가 상세 요약과 같은 경로를 써
최초 상세 JSON이 후속 성공 결과로 바뀌었다. 보존 확인은 AssertionError였다. 최초 일반 FAIL 파일은 남아 있으며
상세 TLS 필드는 이미 출력된 allowlist tool 결과에서 별도 파일로 옮겼다. 상세 파일을 원래 immutable 원본이라고 주장하지 않는다.
후속 probe는 시도마다 다른 파일을 만들고 기존 경로에는 쓰지 않는다. 원시 로그/credential은 기록하지 않았다.

owned port-forward는 기존 finally terminate/wait/kill 경로로 종료됐다. VM process/Pod 변경·전체DB/Redis reset은 없다.
이번은 읽기·계획/문서 변경이며 새 회귀 테스트를 실행하지 않았다. 선행VM227/CI7 PASS와 구분한다.
