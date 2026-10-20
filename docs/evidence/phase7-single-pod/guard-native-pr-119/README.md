# Draft PR #119·게시 OFF native Docker 시작 오류 — 2026-10-20

수락한 구현 push·Draft PR·정확한 head CI·게시 OFF CI를 진행한다.
[PR #119](https://github.com/daven-park/virtual_room_test/pull/119)의 최초 head `3206060bbcdb386fc5556df8961d5d2e9f80063e`의 필수7개는 PASS다.
[첫 수동 실행39364601164](https://github.com/daven-park/virtual_room_test/actions/runs/39364601164)은 native Docker run exit125·stderr275bytes·stdout0으로 FAIL했다.
fixture case JSON/기존 smoke는 미진입이며 auth/SDK/publish·일반 앱 jobs skipped, 소유 network/context/tag 정리와 cleanup PASS다.
[받은 artifact 검토](attempt1-artifact-review-summary.json)와 [실제 steps](attempt1-workflow-summary.json)를 보존한다.

새 진단으로 Python fixture case 실패와 Docker run 자체 오류를 구분했지만 Docker stderr의 구체 분류는 미확정이다.
[Docker 공식 exit 의미](https://github.com/docker/cli/blob/master/docs/reference/run.md#exit-status)를 참고하되 exit125만으로 network/IPAM 오류라고 단정하지 않는다.
현재 후속은 Docker 오류의 고정 분류·Engine 버전/값 없는 network 조건을 추가해 VM에서 검증하고, 변경된 SHA로 CI를 한 번 재검증하는 것이다.
원문/명령/주소·인증정보는 저장하지 않으며 판정 완화·이미지 게시/GKE·부하는 진행하지 않는다.

## 구체 원인 확인과 수정 범위

[추가 실행39365688269](https://github.com/daven-park/virtual_room_test/actions/runs/39365688269)의
[안전 artifact](attempt2-artifact-review-summary.json)/[원인 요약](docker-root-cause-summary.json)은 CI Engine28.0.4의
static_ip_requires_configured_subnet·invalid_endpoint_settings를 확인했다. 주소 자체는 subnet에 포함됐지만 명시적 --subnet 없이 --ip를 요청한 구성이 거부됐다.
VM Engine29.8.2에서는 동일 입력이 통과했다. 현재 실패의 직접 원인은 확인됐으며 과거39140091653의 직접 stderr 미보존/UNKNOWN은 그대로 둔다.
Docker allocator가 선택한 범위를 소유 network의 --subnet으로 명시하는 수정과 인증 전 proof gate·VM/CI 검증을 진행한다.
실제 GKE/daemon 설정·부하는 변경하지 않는다. 원래 두 CI FAIL과 정리 결과를 덮어쓰지 않는다.
