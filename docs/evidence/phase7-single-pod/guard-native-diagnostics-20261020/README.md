# #118 native guard 출력 진단·VM 검증 — 2026-10-20

수락한 **안전 진단 보완·기존 VM 재현/회귀·문서/로컬 커밋**을 완료했다.
[PR #117 병합](merged-pr-summary.json)을 확인해 develop `abe3c7cf36f2a2201bffc6e3563c2cf53ef3fd17`을 반영했다.
현재 구현은 `1f7f7a4`까지의 코드이며 최종 검증 source는 `5afae3c`의 non-document 파일과 일치한다.
원래 [게시 OFF CI 실패](../guard-client-pr-117/README.md)는 VM에서 재현되지 않았고 **구체 원인은 UNKNOWN**이다.
#118/#116/#108은 Open이다. 새 push/PR·CI dispatch·registry 게시·GKE 조회/적용·계정/부하는 이번에 실행하지 않았다.

## 문제와 구현

기존 `guard_image_native_output`은 stderr 발생·stdout 크기 초과·canary 검출을 구분하지 못하고 native case 결과도 버렸다.
새 builder는 조건을 그대로 유지하며 `native_output`에 exit/byte count·조건 boolean·JSON 정제 여부·traceback/고정 class/indicator만 기록한다.
원문 stderr/stdout·exception message·주소/환경/명령·인증 헤더/응답은 저장하지 않는다.
안전하게 읽을 수 있는 부분 JSON은 stderr로 실패하더라도 `native_client`에 허용 stage/active_case/순서가 맞는 case 결과·고정 진단만 보존한다.
잘못된 JSON·중복 key·비표준 숫자·case 순서/타입은 차단한다. 출력 검사를 경고로 완화하지 않는다.

fixture의 import/binding/endpoint/server/TLS/thread 시작도 같은 예외·정리 경계에 넣었다.
서버·스레드·디렉터리 정리, complete stage, native15개와 안전 출력이 없으면 인증 전 VM proof 및 게시 준비 gate를 통과하지 않는다.
production guard 모듈9개는 변경하지 않았고 test driver는 폐기용 파생 이미지에만 포함된다.
계약은 [guard 이미지](../../../../scripts/load/rollout-guard-image/README.md), 절차는 [게시 계획](../../../PHASE7_GUARD_IMAGE_PUBLICATION_PLAN.md)을 따른다.

## 실행 순서·정상/실패 근거

| 실행 | 결과와 의미 |
| --- | --- |
| [기존 source baseline](baseline-v1-result.json) | native15개/smoke7개 PASS, stderr0·stdout972bytes. CI 실패 미재현 |
| [집중 회귀 최초](focused-v1-result.json) | 7개 중 error1. timeout returncode=None을 정수 진단에 전달한 TypeError. 값 보존과 분류용 sentinel을 분리해 수정 |
| [수정 후7개](focused-v2-result.json), [TLS 정리 추가8개](focused-v3-result.json) | 실패/오류/skip0 |
| [중간 build1](build-v1-result.json), [중간 build2](build-v2-result.json) | 정상15개/7개 PASS. 각각 이후 수정 전 source로 현재 후보와 구분 |
| [수정 전 전체](full-v1-result.json) | 372개 PASS였지만 아래 실제 시작 실패의 진단 공백을 놓침 |
| [첫 시작 실패 주입](startup-negative-v1-result.json) | endpoint 불일치 주입. 기대 검증 FAIL: stderr933bytes/exit1·JSON 없음. 아래 handler 경계 발견 |
| [최종 집중 회귀](focused-v4-result.json) | 실제 pre-command 상태를 반영한8개 PASS |
| [최종 정상 build](build-v3-result.json) | native15개/smoke7개 PASS, exit0·stdout1081bytes/stderr0·서버/스레드/디렉터리 정리 PASS |
| [최종 전체 회귀](full-v2-result.json) | 372개, 실패/오류/skip0. 기존 Collector/Helm/mock HTTP·publisher gate 포함 |
| [최종 시작 실패 주입](startup-negative-v2-result.json) | **기대한 음성 검증 PASS**. fixture exit2·stderr0·stdout402bytes, stage=endpoint/ValueError/cases=[]와 정리 확인. image.passed=false 유지 |

## 실제 시작 실패에서 발견한 두 번째 진단 경계

첫 kubectl command 이전에는 `InClusterSource.client_diagnostic`이 아직 없다.
이때 endpoint/TLS 시작 실패를 잡은 fixture handler가 해당 속성을 직접 읽어 JSON 보고도 실패했다.
존재하지 않는 상태는 빈 안전 metadata로 처리하고 단위 회귀도 client state가 없는 초기 상태로 고쳤다.
코드 대조와 수정 후 실제 주입 검증으로 이 경계를 확인했다. 원시 traceback은 보관하지 않았다.
이 문제와 최초 timeout 진단 TypeError는 이번 보완 과정의 결함이며 **원래 CI 실패 원인으로 소급 확정하지 않는다.**
주입한 endpoint 불일치는 검증용 synthetic 조건이다. 실제 CI에서 endpoint가 불일치했다고 주장하지 않는다.

## 소스 고정·정리·기존 환경 보존

- [현재 인증 전 VM proof](image-summary.json)는 최종 build-v3의 source13개/후보 SHA/불변 입력/runtime/15개/7개/정리와 일치한다.
- [전송 manifest](vm-source-manifest.json), [소스 대조](source-verification-summary.json): RAM archive310개 파일, non-document303개가 현재 파일 및 검증 Git blob과 byte SHA 일치.
- [시작 전](vm-before-summary.json), [종료 후](vm-after-summary.json): 기존 runner18개 SHA/inode·private/이전 backup·Collector 보존, worker0, VM RUNNING.
- 각 build의 owned network/context/파생·guard tag와 container 정리, Docker/docker.socket/containerd inactive를 확인했다. 공유 base/cache는 prune하지 않았다.
- [최종 원격 정리](remote-cleanup-summary.json): 안전 결과12개의 내용 SHA·owner/identity/예상 목록을 대조한 뒤 이번 전용 디렉터리만 제거했다. source/archive/임시 인증서·키를 남기지 않았다.
- 활성 dev/Argo/infra/backend/frontend/workflow 선언 diff0이며 GKE에는 접속하지 않았다. 따라서 현재 앱 Healthy를 새로 관측한 근거는 아니다.

## 다음 실행 경계

[실행 검토](execution-review-summary.json)와 [이슈 진행](issue-progress-summary.json)을 따른다.
다음 제안은 검토한 구현/근거의 push·Draft PR·정확한 head CI와 새 진단을 포함한 **게시 OFF 수동 CI 한 번**이다.
그 CI에서 실패하면 분기/단계/case를 회수해 원인을 확인한다. 통과하더라도 원래 실패의 구체 원인을 소급 확정하지 않는다.
#118 범위 대조 뒤 별도 guard 게시/digest·실제 UID/fresh 정상 Argo gate·#116/#108 검증으로 이어간다.
실제 계정/부하·capacity 재측정·다중 Pod 확장은 이번 준비의 후속 범위다.
