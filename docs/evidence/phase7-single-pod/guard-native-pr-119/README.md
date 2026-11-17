# Draft PR #119·Docker 시작 원인 확인/수정·게시 OFF CI PASS — 2026-10-20

수락한 구현 push·Draft PR·exact-head 필수 검사·게시 OFF CI 검증과 필요한 원인 조사/수정을 완료했다.
[PR #119](https://github.com/daven-park/virtual_room_test/pull/119)는 develop 대상 Draft/Open이며 병합하지 않았다.
최종 검증 head는 `cb5f2a9d149e0d20a18adf3720e824bc14356f79`, develop 기준은 `abe3c7cf36f2a2201bffc6e3563c2cf53ef3fd17`이다.
[최종 실행39366800009](https://github.com/daven-park/virtual_room_test/actions/runs/39366800009)은 **PASS**다.
실제 registry 게시·GKE 조회/적용·Pod/runner 교체·계정/부하는 실행하지 않았다.

## 문제 → 원인 확인 → 수정

기존 opaque native 출력 오류에 exit/byte count·분기·Python stage/부분 case를 추가해 첫 CI를 실행했다.
[첫 실행39364601164](https://github.com/daven-park/virtual_room_test/actions/runs/39364601164)은 exit125/stdout0/stderr275bytes로 실패해 Docker run 경계로 좁혔다.
Docker 고정 분류·Engine 버전/값 없는 network 조건을 추가하고 [추가 실행39365688269](https://github.com/daven-park/virtual_room_test/actions/runs/39365688269)에서 원인을 직접 확인했다.

[직접 원인 근거](docker-root-cause-summary.json)는 Engine28.0.4의 `static_ip_requires_configured_subnet`·`invalid_endpoint_settings`다.
자동 할당 subnet에 `--ip`를 요청한 구성이 거부됐다. address_in_subnet=true였으므로 범위에 포함되는 주소를 고른 것만으로 static IP 요청 계약을 만족하지 못했다.
VM Engine29.8.2에서는 같은 구성의 native15개/smoke7개가 통과해 VM/CI 차이도 함께 기록했다. 모든 Docker 버전으로 일반화하지 않는다.
[Docker network 기준](https://docs.docker.com/reference/cli/docker/network/create/)과 [exit 상태 기준](https://github.com/docker/cli/blob/master/docs/reference/run.md#exit-status)을 참고했다.

수정은 Docker allocator가 선택한 비충돌 범위를 소유한 빈 internal bridge network의 `--subnet`으로 명시하는 것이다.
소유/비어 있음/격리·같은 범위/주소를 재검증하고 다른 owner/사용 중인 network는 삭제하지 않는다. 재생성 충돌 시 범위 변경/fixture 자동 재시도 없이 실패·정리한다.
명시 subnet/allocator 범위 재사용·안전 출력·서버/스레드/디렉터리 정리를 인증 전 VM proof/게시 준비 gate에도 요구한다.
production guard 모듈9개·native driver·활성 선언은 이 subnet 수정에서 유지했다.

## 실제 CI 전후 비교

| 단계 | 검증 head/run | 결과 |
| --- | --- | --- |
| 진단 보강 최초 | 3206060 / 39364601164 | 필수7개 PASS, native Docker exit125 FAIL, 세부 분류 미기록 |
| Docker 분류/Engine metadata 추가 | 0bba758 / 39365688269 | 필수7개 PASS, 명시 subnet 요구 오류 확인, Python/case/smoke 미진입 |
| 명시 subnet 수정 | cb5f2a9 / 39366800009 | 필수7개·native15개·smoke7개 PASS, exit0/stdout1081bytes/stderr0 |

두 실패와 최종 성공은 각각 변경된 source/후보 SHA로 한 번씩 실행했다. 실패 원인을 숨기거나 무변경 재실행으로 덮어쓰지 않았다.
[최종 필수 검사](attempt3-implementation-pr-review.json), [수락 입력/시각](attempt3-dispatch-summary.json), [실제 job/step](attempt3-workflow-summary.json)을 따른다.
VM의 [전체375개/집중11개·native15개/smoke7개·Git blob305개/정리](../guard-network-ipam-validation-20261020/README.md)와 연결한다.
이전 [진단 보강 VM 최초 실패들](../guard-native-diagnostics-20261020/README.md) 및 [Docker 분류 VM373개](../guard-docker-start-validation-20261020/README.md)도 보존했다.

## artifact/인증/정리와 source 고정

- [첫 실패 artifact 검토](attempt1-artifact-review-summary.json), [원인 확인 artifact 검토](attempt2-artifact-review-summary.json), [최종 artifact 검토](attempt3-artifact-review-summary.json): 예상 JSON4개씩, 크기·중복 key/필드/민감 패턴·source/runtime를 검사하고 받은 byte SHA 그대로 저장했다.
- [최종 원격 source](attempt3-remote-source-summary.json)의 dispatcher/workflow/publisher/candidate4개와 검토 head가 byte SHA 일치한다. runtime module9개·kubectl binary/버전·Python/입력 lock도 VM과 같다.
- [context](attempt3-ci-context-summary.json), [preparation](attempt3-ci-preparation-summary.json), [workflow](attempt3-ci-workflow-summary.json), [cleanup](attempt3-ci-cleanup-summary.json)을 보존한다. auth/SDK/publish·일반 앱 jobs는 모두 skipped다.
- preparation의 local_image_retained=true는 cleanup 이전 상태다. 별도 cleanup에서 소유 guard tag1개 제거 PASS, native network/private context/파생 이미지 정리도 확인했다. VM shared base/cache는 prune하지 않았다.
- 원문 workflow/native stderr·명령/환경/주소·OTLP/JFR·cloud credential은 다운로드/보관하지 않았다. CI Docker 오류는 메모리에서 고정 분류만 남겼다.

## 해결 이슈와 후속 경계

[실행 검토](execution-review-summary.json)와 [PR/이슈 연결](issue-resolution-summary.json)을 따른다.
이번 PR의 해결 범위는 #118의 진단 공백과 #120의 CI subnet 기동 오류다. PR 본문에 종료 키워드를 연결하고 병합 후 검사/범위와 Closed 여부를 확인한다. 병합 전에는 Open을 유지한다.
실제 UID/fresh 정상 Argo 검증이 남은 #116/#108은 닫지 않는다. 과거39140091653은 직접 stderr가 없어 그 구체 원인을 소급 확정하지 않는다.
이번 비교에서 직접 확인한 원인은 run39365688269이며 과거 실제 FAIL/capacity UNKNOWN도 유지한다.

다음은 PR 검토/병합 → 별도 guard 전용 이미지 게시/digest·관측 후보 proof 갱신 → UID/fresh 실제 gate·복구 → profile3/runner/idle/VM5VU 순서다.
CI PASS는 실제 Kubernetes 인증/exec/RBAC·Argo gate나 부하/무손실/용량 검증 PASS가 아니다.
