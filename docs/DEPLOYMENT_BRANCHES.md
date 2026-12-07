# 환경별 배포 브랜치

2026-12-07 사용자 변경: [GKE CI/CD](GKE_CICD_RUNBOOK.md)에 따라 develop만 기존 GKE 테스트에 자동 배포하고 main은 앱 검증만 한다. 아래 AWS 배포 설명은 이전 시점 기록이며 AWS 자동 실행은 꺼 둔다.

2026-12-07 후보 source로 [새 데이터 GKE·DuckDNS 서비스](evidence/gke-fresh-start-20261207/README.md)를 실제 배포했다. 후보 branch만 push하고 native operator로 적용했으며 develop/main merge·push와 AWS 배포는 수행하지 않았다.

2026-12-07 `daven-park/gcp-placement-preflight-codex`의 [GKE 테스트 후보](GKE_CORE_GAME_SPEC.md)는 read-only 검증 CI와 별도 native operator 배포를 사용한다. 사용자가 실제 GKE 생성·AWS 데이터 이전·DuckDNS 전환을 요청했으며 [실제 진행 범위](evidence/gke-test-cutover-20261207/README.md)를 따른다. main/develop push·merge와 기존 자동 배포 경로의 승격은 수행하지 않는다.

2026-12-02 offline proposal for review: [GCP test and production VM placement](GCP_VM_PLACEMENT.md).

## 현재 AWS 기준

이전 GCP 배포 흐름을 운영한 뒤 현재는 AWS 기준으로 전환했다.
2026-11-18 최신 develop `c1d15c8`의 실제 AWS CI 배포와 runtime source/digest 일치를 [실행 근거](evidence/aws-develop-ci-20261118/live-deployment.json)로 확인했다. 이후 commit은 별도 배포 결과로 판단한다.
[현재 AWS 상태와 전환 기준](CLOUD_TRANSITION.md)을 기준으로 판단한다.

| 브랜치 | 현재 역할 | 실행 경계 |
| --- | --- | --- |
| develop | 통합 검증 | PR CI와 UX E2E, 명시적 활성화 후 테스트된 이미지의 ECR 게시와 기존 EC2 배포 |
| main | 검증된 변경의 승격 | 이번 변경 대상 제외, AWS 앱 승격과 기존 main workflow 정리는 별도 작업 |
| 기능 브랜치 | 구현과 회귀 검증 | AWS 이미지 build-only 가능, ECR 게시는 develop 또는 main에서만 허용 |

이미지 build, ECR 게시, EC2 재배포, EKS 적용은 별개다. [develop AWS CI](AWS_DEVELOP_CI_SPEC.md)는 명시적 활성화와 배포 역할 준비 후 develop push에서 테스트 성공한 이미지 쌍만 기존 EC2로 배포한다. 비활성 상태에서는 앱을 재배포하지 않는다. main은 이번 작업에서 변경하지 않는다.
EKS와 Argo 선언은 준비 후보이며 실제 설치와 Sync를 완료했다고 표시하지 않는다.

## GCP 시기의 배포 브랜치와 추적 전환 기록

아래 내용은 당시 동작과 실제 수행 이력이며 보존한다. 현재 배포 매핑은 위 AWS 기준이다.

## 기준

| 브랜치 | 환경 | 배포 경로 |
| --- | --- | --- |
| develop | dev | 이미지 build/push → dev Helm values의 고정 태그 갱신 → Argo CD → GKE |
| main | production | 기존 main 이미지 빌드와 production VM workflow 유지. production GKE는 미구성 |
| 기능 브랜치 | 검증/개발 | PR CI. 정식 환경 추적 브랜치로 사용하지 않음 |

dev frontend는 동일 origin의 /api를 사용한다. develop 빌드 후 기존 VM을 자동 재배포하지 않는다.
수동 VM workflow는 과거 baseline 실험용으로 남긴다. VM 리소스 자체를 종료·삭제하지 않는다.

## 이미지와 GitOps의 경계

Argo CD는 소스 코드를 빌드하지 않는다. 새 이미지가 build/push돼도 dev values에 고정 태그를
반영하는 PR이 병합되기 전까지 기존 이미지를 유지한다. 이미지 태그 PR 자동 생성은 아직 미구현이다.
latest 태그는 GitOps 배포에 사용하지 않는다. production 승격은 별도 main PR과 환경 검증을 따른다.

## 추적 전환 순서

1. dev 선언이 포함된 PR을 develop에 병합하고 파일과 이미지 태그를 확인한다.
2. 실제 Application의 targetRevision을 develop으로 반영한다. root Application이 없으므로 자동 변경되지 않는다.
3. Synced/Healthy, revision 및 앱 smoke를 확인한다. 실험용 redis-fault Application은 새로 생성하지 않는다.
4. 결과를 PROGRESS에 기록한다. 변경 선언과 실제 클러스터 반영 완료를 구분한다.

이 문서는 현재 배포 매핑의 기준이다. 기존 VM/Phase 6 초기 브랜치 설명은 당시 기록으로 해석한다.

## 2026-10-03 실제 전환 결과

phase6-gke의 문서 전용 commit `a2c6f277`과 사용자 인계에서 옮긴 당시 검증 기록이다.
Phase 7 워크트리에서 클러스터를 재조회한 결과는 아니다.

- PR #87의 develop 병합 commit `6505959da70e71334543019021bc44adeb545db2` 확인.
- 기존 phase6-gke HEAD와 develop의 Helm/dev values/Application 선언에 차이가 없음을 확인했다.
- 실제 `virtual-room-dev`, `echo-dev` Application의 targetRevision만 develop으로 patch하고 refresh했다.
- 두 Application 모두 위 develop revision에서 Synced/Healthy 확인.
- 앱 health UP, frontend 및 공연 API HTTP 200, echo baseline 응답 정상.
- backend/frontend Pod UID 유지, restart=0. 추적 전환으로 앱 rollout은 발생하지 않았다.
- redis-fault Application 재생성, 신규 테스트 계정 생성, 부하·예약 실행은 하지 않았다.
- main production, 기존 VM 리소스 및 이미지 태그는 변경하지 않았다.
