# #118 native guard 출력 진단·VM 검증 — 2026-10-20

수락한 범위는 명시적 실패 진단 보완·기존 VM 재현/회귀와 문서·로컬 커밋이다. push/PR·CI dispatch·게시/GKE/부하는 미실행이다.
[PR #117 병합](merged-pr-summary.json)을 확인해 develop `abe3c7cf36f2a2201bffc6e3563c2cf53ef3fd17`을 반영했다.
원래 [게시 OFF CI 실패](../guard-client-pr-117/README.md)와 #118/#116/#108 Open·capacity UNKNOWN을 유지한다.

## 현재 VM 검증 근거

- [기존 구현 재현 시도](baseline-v1-result.json): 동일 source13개·native15개/smoke7개 PASS, stderr0·stdout972bytes. 원래 CI 실패는 VM에서 재현되지 않았다.
- [최초 집중 회귀](focused-v1-result.json): 7개 중 error1. timeout의 returncode=None을 기존 정수 진단에 전달한 TypeError다. 최초 실패를 보존하고 실제 반환 코드와 분류용 sentinel을 분리했다.
- [수정 후7개](focused-v2-result.json), [TLS 시작 정리 추가 후8개](focused-v3-result.json): 실패/오류/skip0.
- [중간 이미지](build-v1-result.json)는 진단 timeout 수정 전 source다. [중간 이미지2](build-v2-result.json)와 [인증 전 VM proof](image-summary.json)를 해당 checkpoint의 후보로 사용했다.
- 최종 이미지 native15개/smoke7개 PASS, stdout1081bytes/stderr0/exit0, case 순서·안전 출력·서버/스레드/디렉터리 정리 PASS.
- 각 VM 실행의 source/build context/network/tag 정리·container0와 Docker/docker.socket/containerd inactive를 확인했다. 공유 base/cache는 prune하지 않는다.

이 checkpoint 뒤 전체 runner/CI 회귀와 별도 native 시작 실패의 실제 격리 검증·종료 점검을 이어간다.
현재 VM 성공을 원래 CI 원인 확정이나 CI 재검증 성공으로 바꾸지 않는다. 구체 CI 원인은 UNKNOWN이다.

## 시작 실패를 실제 주입하며 발견한 진단 경계

[첫 시작 실패 주입](startup-negative-v1-result.json)은 endpoint 불일치를 주입했지만 예상한 JSON 대신 stderr933bytes/exit1로 끝나 기대 검증 FAIL이다.
새 `native_output`으로 stderr/nonempty·traceback·endpoint 고정 분류를 회수했고 정리도 PASS다. 원문은 저장하지 않았다.
첫 kubectl command 전에 `InClusterSource.client_diagnostic`은 아직 없는데 fixture의 예외 handler가 직접 읽는 결함을 확인했다.
존재하지 않는 상태는 빈 안전 metadata로 처리하고 endpoint/TLS 단위 회귀도 같은 초기 상태를 사용하도록 수정했다.
이 결함은 이번 VM 음성 검증에서 발견한 것으로 원래 CI 실패 원인이라고 소급 확정하지 않는다.

[수정 전 전체372개](full-v1-result.json)는 PASS지만 이 실제 시작 실패 경계를 놓쳤다.
[최종 집중8개](focused-v4-result.json)와 [새 최종 이미지](build-v3-result.json)는 수정 source로 PASS다.
현재 [VM proof](image-summary.json)는 build-v3의 source13개/안전 출력·native15개·smoke7개/정리와 일치한다.
이후 전체 회귀와 시작 실패 주입을 같은 최종 source에서 다시 검증한다.
