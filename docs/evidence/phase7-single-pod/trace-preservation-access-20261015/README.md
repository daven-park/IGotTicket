# #108 실제 trace 회수 사전 접근 중단 (2026-10-15)

사용자 후속 진행 지시로 [fresh spec·읽기 전용 보존 절차](../../../PHASE7_JFR_PUBLICATION_ROLLOUT_PLAN.md)를 시작했다.
첫 Pod metadata 조회가 시간 초과하여 동일 Pod/Collector·Ready/restart·파일 목록을 고정하지 못했다.
따라서 nonce spec 구성과 실제 보존 CLI 이전에 중단했다. 보존 helper 자체의 FAIL이나 앱 부하 실패로 해석하지 않는다.

## 관측 근거

| 시각 UTC | 점검 | 실제 결과 |
| --- | --- | --- |
| 14:50:41 시작 | [최초 Pod metadata](metadata-summary.json) | controller 제한12초에서 `metadata_timeout`, stderr265bytes; 원문 미보관 |
| 14:53:43 완료 | [독립 접근 진단](access-diagnostic-summary.json) | API TCP443 연결5.007초 timeout; GCP cluster describe 성공·RUNNING |
| 같은 진단 | 관리 API 허용 목록과 현재 출구 IP 대조 | 허용 목록 활성·기존4개 항목에 현재 출구 IP 미포함 |
| 후속 정적 점검 | [환경 proxy 유무](proxy-presence-summary.json) | HTTP/HTTPS/ALL proxy 환경변수 모두 없음; 값은 저장하지 않음 |
| 14:54:33 시작 | [접속 대상 대조](endpoint-comparison-summary.json) | kubeconfig endpoint와 실제 cluster endpoint 일치, kubeconfig proxy 없음, TLS 검증 우회 없음 |

GCP 관리 API의 조회 성공과 Kubernetes API 연결 성공은 별개다. 현재 출구 IP 미허용이라는 차단 조건과 TCP timeout을 확인했다.
허용 목록 복구 후 동일 경로 성공을 아직 확인하지 않아 **복구로 검증한 배타적 원인**이라고 주장하지 않는다.
최초 명령의 stderr 원문은 폐기했고 timeout 외 상세 indicator는 추출하지 못했다. 후속 진단으로 과거 출력 내용을 복원했다고 기록하지 않는다.
현재 Pod UID/health·Argo sync·trace 크기·VM worker 상태는 이번에 재확인하지 못했으며 이전 시각의 정상 수치로 대체하지 않는다.

## 실행 범위·보존 결과

[실행 요약](execution-summary.json)과 [허용 필드/SHA 검토](evidence-review-summary.json)를 따른다.
실제 보존 CLI 호출0회·trace 본문 읽기0bytes·신규 보존 span0개·receipt 미발급이다.
본문 회수나 파일 삭제 없이 중단했으며 과거 근거는 유지했다. 전체 trace의 현재 보존/소실 여부는 UNKNOWN이다.
Pod/runner·관리 네트워크·계정/세션을 변경하지 않았고 부하·push/PR·병합/배포·증설은 수행하지 않았다.
#108은 이번 점검으로 해결되지 않았다. 기존 C4/C4R1 FAIL과 capacity UNKNOWN도 그대로다.
JSON은 고정 상태/수치/시각/hash만 검토해 저장했다. 실제 출구 IP·허용 CIDR·kubeconfig·credentials·원시 stderr/OTLP/JFR는 저장하지 않았다.

## 다음 복구 제안 — 아직 미실행

변경 대상은 `virtual-room-504602` / `asia-northeast3-a` / `virtual-room-dev`의 관리 API 허용 목록뿐이다.
기존4개 항목을 모두 보존하고 **실행 직전 다시 확인한 현재 Mac IPv4의 `/32` 한 항목**만 추가하는 제안이다.
기존 항목 삭제·광역 CIDR·IAM/scope/RBAC·VM credentials 복사·Pod/replica/HPA·IaC apply는 포함하지 않는다.
이는 이번에 수락한 읽기 전용 범위를 벗어나는 네트워크 변경이므로 실행 전 사용자 수락이 필요하다.

수락하면 최신 목록/현재 출구 IP·대상 endpoint를 다시 읽어 변경분을 확인하고, 예상과 다르면 변경하지 않는다.
변경 후 기존 항목 보존·현재 `/32` 포함 여부와 TCP/Kubernetes 접근을 검증한다. 실패 시 추가 변경이나 부하로 넘어가지 않는다.
접근이 복구된 뒤 fresh Pod/Collector spec과 전체 known nonce를 다시 검토해 보존 CLI를 한 번 실행한다.
독립 receipt fsync/reopen과 별도 verify가 끝나기 전 Pod 교체·다음 profile 적용은 보류한다.
실제 보존에서 FAIL/UNKNOWN이면 첫 실패와 안전 prefix를 보존하고 자동 재시도하지 않는다.

## 기록 검증

안전 JSON6개 parse·대상5개 SHA 재대조와 허용 필드 수동 검토·위험 패턴 검색을 통과했다.
문서 링크1,270개/실패0, staged Gitleaks·reachable history333commits Gitleaks와 diff 공백 검사를 통과했다.
변경은 기록/문서뿐으로 회귀 테스트·빌드·mock/부하는 이번에 실행하지 않았다. 이전 VM287개 PASS와 이번 접근 실패를 구분한다.
