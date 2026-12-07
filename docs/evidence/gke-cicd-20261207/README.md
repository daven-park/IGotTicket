# develop 실제 GKE 자동화와 main 검증 연결 결과

2026-12-07 사용자의 선택대로 **develop만 기존 GKE 테스트에 자동 배포**, **main 앱 소스는 검증만** 연결했다.
CI/CD 연결의 실제 검증을 완료했다. 운영 시간 밖 첫 새 이미지의 runtime rollout은 **DEFERRED**이며
실제 앱 이미지 교체/HTTPS 재검증 완료와 구분한다. [계약](../../GKE_CICD_SPEC.md)과
[운영 절차](../../GKE_CICD_RUNBOOK.md), 정제된 [상태 요약](summary.json)을 따른다.

## 실제 GitHub와 GCP 결과

| 단계 | 결과·근거 |
| --- | --- |
| main CI-only 반영 | [PR170](https://github.com/daven-park/virtual_room_test/pull/170) merge346d967. 앱 source tree 변경 없음 |
| develop 통합 | [PR171](https://github.com/daven-park/virtual_room_test/pull/171) merge dae57c4. exact head PR 검사 모두 성공 |
| 인증 수정 | [PR177](https://github.com/daven-park/virtual_room_test/pull/177) merge6e41a09. 앱/IAM/data 변경 없음,33 계약 검사 green |
| 실제 develop 자동 게시 | [run47790396951](https://github.com/daven-park/virtual_room_test/actions/runs/47790396951) SUCCESS. 전체 검사와 합성 복귀 rehearsal 후 core/game/frontend3개 digest 게시 |
| 실제 자동 controller | [run47791906629](https://github.com/daven-park/virtual_room_test/actions/runs/47791906629) workflow_run SUCCESS. 단기 WIF·DNS exec·RBAC·artifact 검증 후 **DEFERRED** |
| main 앱 검증 | [run47791827416](https://github.com/daven-park/virtual_room_test/actions/runs/47791827416) SUCCESS. main push의 테스트/build만 수행, 게시·배포 없음 |
| Infra | 별도 WIF publisher/deployer 적용, DNS API endpoint 활성화, operator IP 제한 보존. Terraform mock5개 green, actual plan drift0 |
| 실제 권한 | Deployment/state/Node 조회3개 허용; Secret·exec·scale·PVC·data 변경5개 거부,8/8 일치 |
| 종료 상태 | worker Node0·실행 worker VM0, core/game desired replica각1, 기존 검증 이미지 유지, 평일09–18 KST 예약2개 ENABLED |

[게시 manifest](release.json)와 [실제 release state](release-state.json)는 source/run/image digest/SQL fingerprint만 담는다.
현재 검증된 runtime source는 fed35a9, pending source는 develop dae57c4다. 다음 평일09:15 KST controller가
최신 성공 build를 다시 선택한다. GitHub 예약은 지연될 수 있으며 미래 예약 성공·새 runtime rollout은 아직 관측 전이다.
CI에는 worker resize, Secret/exec, PVC API와 DB 변경 권한을 부여하지 않았다. Deployment patch의 필드 제한은
검토된 image-only controller 코드로 적용하며, RBAC 자체가 image 필드만 제한하는 admission 정책은 아니다.

실제 핵심 코드 [cicd.py](../../../scripts/gke/cicd.py):

```python
if nodes < 1 or not (in_window(now) or verify_now):
    backend.write_state(release_state('pending', verified, release))
    return 'DEFERRED'
```

## SDD/TDD와 독립 검증

spec370c00d → red5e4a961(18 errors) → 구현 green, 이후 중단 복구·수동 수정 race·양쪽 SQL 이력·실패 build와
native 인증을 각각 red 후 수정했다. 최종 합성33개 green이며 hosted workflow에서 최초18-error red를 재현했다.
무거운 테스트/build/rehearsal은 disposable GitHub runner에서 수행했다. 로컬은 편집·정적/합성 검사만 실행했다.

- root backend 독립 [fresh run47788366212](https://github.com/daven-park/virtual_room_test/actions/runs/47788366212):
 469개, 실패/오류/skip0, Gradle exit0. Git blob253개 해시·production source141개·compiled class166개와 XML 분모 일치.
 전체 line2044/2166=94.37%, branch619/701=88.30%. 변경 실행 line33/33·branch30/30. [독립 대조](independent-root.json).
- 독립 모듈 [run47789415772](https://github.com/daven-park/virtual_room_test/actions/runs/47789415772) SUCCESS:
 game compiled28개와 XML28개 일치, JUnit3개·HTTP8개. game 자체 변경 line77/77·branch48/50=96%.
 catalog 지정 class gate line51/51·branch20/20, 변경 code 전체 line29/29·branch6/6.
 [모듈 대조](independent-modules.json)와 [변경 수치](independent-module-changes.json).
- 전체 module95% 달성으로 해석하지 않는다. catalog artifact에는 compiled 목록/JUnit 집계가 없어 해당 교차 대조는
 미확인이다. 원본 XML의 선언 source12개와 측정12개·지정 class gate counter는 독립 확인했다.
- 복귀 실패/부분 적용/중단/수동 drift/SQL 변경은 합성 transaction 테스트, 실제 서비스 계층 복귀는 격리 rehearsal로
 확인했다. 이번 야간 CI 연결 검증에서 실제 GKE에 실패 이미지를 주입하거나 DB를 변경하지 않았다.

## 실패와 보완, 보존

최초 game HTTP와 fixture는 성공했지만 evidence 생성에 필요한 기준 Git 이력이 없어 비교가 실패했다.
fetch-depth0으로 고친 뒤 새 hosted 실행을 통과했다. 최초 수동 controller47790698755는 WIF/cluster discovery 후
구형 gcp auth-provider 설정으로 실패했다. [고정 action 소스](https://github.com/google-github-actions/get-gke-credentials/blob/3da1e46a907576cefaa90c484278bb5b259dd395/src/client.ts)
확인 후 native DNS exec 생성·정적 credential 거부 검사로 수정했고, 실제 자동 controller 성공으로 재검증했다.
실패 시 앱 image/data 변경은 없었다. 검토 지적 issue172–176은 수정·검증·merge 후 Closed를 확인했다.

AWS develop/관측 자동 배포와 legacy GCP flag는 false, 기존 legacy build/production workflow는 disabled_manually다.
GKE develop flag만 true다. AWS 원본, GCP data/Secret/PVC/Caddy와 app replica를 보존했다.
production 환경/namespace/cluster는 만들지 않았으며 main 앱은 승격하지 않았다.
실제 자격 증명, kubeconfig, tfvars/state/plan, Secret, DB 행과 원시 stderr는 근거에 넣지 않았다.
