# Phase 7 요청 진단 dev values — 검토·적용 순서

> 2026-10-07: 사용자 수락 범위는 구현 PR 검토와 별도 dev values 변경 준비다.
> 이 브랜치의 values는 적용 후보이며 실제 develop·GKE dev는 기존 이미지·request OFF를 유지한다.
> PR 생성·push·테스트와 실제 merge·rollout·부하는 별개다.
>
> 후속 확인: #98이 develop `66a737c`에 병합되어 실제 dev Synced/Healthy·request OFF를 확인했다.
> [PR #101](https://github.com/daven-park/virtual_room_test/pull/101)의 base는 develop으로 전환했으며 values 적용은 미실행이다.

## 두 PR의 용도

PR은 변경 내용·검증 결과·배포 영향을 검토하여 기준 브랜치에 반영하기 위한 요청이다.
Draft는 검토용 변경을 보여주되 아직 병합하지 않는 상태다.

- [병합된 구현 PR #98](https://github.com/daven-park/virtual_room_test/pull/98): 입장 경합 재시도,
  요청 event·Redis 숫자 관측·runner·진단 이미지 게시·artifact guard를 포함한다.
  활성 dev image·request ON을 변경하지 않는다. 다만 chart가 request 환경변수 기본 false를
  Pod template에 추가하여 이번 반영에서는 기존 이미지로 Pod가 교체됐다. 새 JAR의 앱 수정은
  values 이미지 교체 전까지 실제 dev에 포함되지 않는다.
- [후속 values PR #101](https://github.com/daven-park/virtual_room_test/pull/101): 아래 두 선언을 바꾼다.
  #98의 chart/profile이 선행 조건이므로 처음에는 #98 브랜치를 base로 검토했다.
  #98 병합 후 develop을 충돌 없이 통합하고 base를 develop으로 옮겼다. 최종 diff·CI를
  확인하고 별도 적용 승인 후 병합한다.

values 변경은 [이슈 #100](https://github.com/daven-park/virtual_room_test/issues/100)으로 추적한다.
구현·준비 완료를 원래 1,250 VU timeout의 원인 해결로 표현하지 않는다.

## 변경과 유지 조건

| 항목 | 적용 후보 |
| --- | --- |
| backend.image | [registry 검증된 request profile](../deploy/helm/virtual-room/files/phase7-request-profile.json)의 정확한 tag@digest |
| phase7Tracing.requestDiagnosticsEnabled | true, dev에서만 명시적 활성화 |
| chart 기본 request flag | false 유지 |
| backend replica·자원·Hikari·DB/Redis·입장 정책 | 기존 조건 유지 |
| 기존 tracing·Collector·frontend·Ingress·관측 interval | 기존 선언 유지 |
| 배포 전략 | 기존 tracing의 Recreate 유지; 교체 시 일시적 서비스 중단 가능 |
| production·IAM/scope·IaC | 변경하지 않음 |

실제 dev 점검에서는 기존 image digest·backend 1/1·CPU limit 750m/768Mi와 Collector를 확인했다.
이 점검은 읽기 전용이며 실제 image/flag 교체를 수행하지 않았다.

## VM 검증

코드 revision `5ddbf6c`을 archive SHA로 고정하여 기존 load VM에서 검증했다.

- Phase7 전체 111개, CI 13개 PASS, 실패·오류·skip 0. 실제 pinned Collector privacy와 Helm 포함.
- Helm lint PASS. 기존 values와 후보의 렌더링 차이는 backend container image와 request flag value
  두 경로뿐이다. replicas·resources·Collector·probe·frontend 등 나머지 객체 선언은 일치한다.
- 정확한 profile image·flag ON·replica 1·Recreate를 확인했다.
- production, replica 2, tag-only image, tracing OFF/request ON 조합은 렌더링 거부를 확인했다.
- 기존 image·request flag false로 되돌린 렌더링은 기존 values 결과와 정확히 일치했다.
- Java/Collector 프로세스 0, Docker/socket/containerd inactive. VM은 사용자가 시작한 RUNNING 유지.

[안전한 VM summary](evidence/phase7-single-pod/dev-values-preparation-20261007/validation-summary.json)는
revision·archive/파일 SHA·suite 결과·변경 경로·거부/rollback gate만 보관한다.
raw 테스트 출력·렌더 YAML·credentials는 Git 근거에 넣지 않는다.

기존 테스트의 dev OFF 가정은 chart 기본 OFF와 dev 명시적 ON 검증으로 분리했다.
rollback tracing fixture는 request OFF를 명시한다. 이 변경은 새 적용 조건의 회귀 계약이며
실제 클라우드 성능 개선이나 당시 원인 확정의 근거가 아니다.

## 적용 전후 gate

현재 #98 반영·실제 dev 회복과 #101 base 전환·VM Helm 재검증을 완료했다.
[retarget 근거](evidence/phase7-single-pod/dev-values-retarget-20261007/validation-summary.json)는
Helm 6개·lint·두 경로 diff·rollback 일치·기존 검증 파일 SHA 보존을 확인한다.
최종 GitHub 검사 상태는 현재 PR의 checks를 따른다. 아래 values 적용·idle·부하는 아직 미실행이다.

1. #98 최신 head 검토·검사와 chart 변경 영향을 확인하고 별도 승인 후 develop에 반영한다.
2. Argo 동기화·실제 Pod image/flag·Ready/restart를 확인한다. #98의 template 변경에 따른 Pod
   교체 가능성을 포함하며, 이전 UID 유지 여부를 추정하지 않는다.
3. values PR base를 develop으로 바꾸고 실제 후속 diff·CI·rollback을 다시 확인한다.
4. 별도 적용 승인을 받은 뒤 values PR을 develop에 반영한다. Argo는 develop을 자동 추적하므로
   이 merge가 실제 rollout 경계다. feature branch push만으로 dev를 바꾸지 않는다.
5. 실제 Pod의 image digest·JAR/agent SHA·request flag·collector·단일 replica를 읽기 확인한다.
6. idle에서 INFO 권한, sample freshness·clock, event/trace 수집과 관측 오버헤드를 확인한다.
7. 별도 부하 승인 후 VM 5 VU 도구 gate에서 요청 event·trace coverage·Redis 숫자 관측,
   cleanup·회복을 검증한다. 실패·관측 누락은 중단·기록하고 고부하로 넘어가지 않는다.

세부 기준·실행 인터페이스는 [서버 tracing](PHASE7_SERVER_TRACING.md),
[runner](../scripts/load/PHASE7_RUNNER.md), [Phase 7 gate](PHASE7_SINGLE_POD_CAPACITY.md)를 따른다.
초기 준비에서는 merge·rollout을 수행하지 않았다. 이후 사용자가 #98을 병합했고 그 자동 반영을
확인했다. #101의 실제 merge·새 image/flag 적용·계정 생성·부하·replica/HPA 변경은 수행하지 않았다.

## 복구

values 적용 후 실패하면 승인된 GitOps 경로에서 values 변경을 되돌린다. 기존 image와 request OFF,
기존 tracing/Collector가 복구 후보이며 VM에서는 기존 선언과의 렌더 일치를 확인했다.
이전 tracing까지 문제가 있으면 [기존 tracing rollback](PHASE7_SERVER_TRACING.md)을 별도 적용한다.
원인 근거·trace 안전 회수를 먼저 확인하고 정리 결과·회복 actual/limit을 기록한다.
실제 rollback 성공은 발생 시 실제 환경에서 검증하며 준비 결과로 대체하지 않는다.

다음 고부하·1,500 VU·다중 Pod는 원인 조사와 분산 안전성 gate 이후다.
