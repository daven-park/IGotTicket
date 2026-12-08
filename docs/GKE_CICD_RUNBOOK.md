# GKE develop 자동 배포 운영

[2026-12-08 실제 runtime 검증](evidence/gke-runtime-acceptance-20261208/README.md)을 현재 결과로 확인한다.
[전날 연결과 야간 pending](evidence/gke-cicd-20261207/README.md)은 당시 기록이다.

2026-12-07 사용자 선택: develop은 기존 `vr-test-gke` 테스트 환경에 실제 배포하고 main 앱 소스는 검증만 한다.
기준은 [배포 계약](GKE_CICD_SPEC.md)이다. 기존 AWS 앱·데이터는 보존하며 AWS와 legacy GCP 자동 배포는 끈다.

## 흐름

1. develop push → 전체 PR 검사·저장소 검사·독립 game/catalog 검사·합성 core/game 복귀 rehearsal.
2. 성공 후 WIF publisher로 core/game/frontend 세 이미지를 지정 GAR에 게시한다. SQL 이력과 source SHA,
   run ID, digest만 담은 `gke-develop-release` artifact를 올린다.
3. 기본 브랜치 main의 controller가 성공한 현재 develop head artifact만 선택하고 별도 WIF deployer로 연결한다.
4. 기존 app image와 상태가 일치하고 core/game SQL fingerprint가 같을 때 image/annotation만 바꾼다.
5. readiness·실제 GKE IP와 신뢰하는 HTTPS·공개 API·관리 경로 차단을 확인한다. 실패 시 이전 app image로
   돌아가 같은 검증을 통과해야 복귀를 기록한다. DB 변경·복구나 Secret/PVC 재생성은 수행하지 않는다.

main push에는 `Main validation only`가 실행된다. main 앱 소스를 게시하거나 GKE로 배포하지 않는다.
main에 놓인 `GKE develop deploy controller`는 develop의 성공 build, 평일 예약, 수동 실행에서만 작동한다.

## 운영 시간과 결과

worker 예약은 평일 09–18시 KST다. 새 rollout은 평일 09:10–17:30에만 시작한다.
평일 KST 09:17·09:47·10:17·12:17·15:17·17:17에 controller가 현재 develop의 성공 artifact를 다시 확인한다.
하루 한 번의 이벤트 누락이 종일 미반영으로 이어지지 않도록 재시도한다. GitHub 예약은 지연·누락될 수 있으며,
자연 schedule 실행 성공은 수동 workflow 성공과 구분해 관측한다.
worker가 없으면 CI는 기동하지 않고 기다린다. 수동 `verify_now`는 이미 가동한 테스트 worker에서만 시간 창을
한 번 우회한다. CI 계정에는 worker resize 권한이 없다.

| 결과 | 의미·다음 조치 |
| --- | --- |
| VERIFIED / RECOVERED | 새 이미지 또는 중단된 transaction의 readiness와 HTTPS 확인 완료 |
| UNCHANGED | 이미 검증된 source/image. 추가 rollout 없음 |
| DEFERRED | 시간 밖 또는 worker 없음. 다음 운영 창까지 대기, 실제 배포 성공과 구분 |
| NO_CURRENT_SUCCESSFUL_BUILD / STALE_SOURCE_SKIPPED | 최신 develop의 성공 artifact 없음. 기존 transaction 복구만 허용 |
| DB_REVIEW_REQUIRED | core/game SQL 이력 변경. DB 호환성과 복구 계획을 별도로 검토하기 전 자동 적용 보류 |
| PREVIOUSLY_FAILED | 같은 source가 실패·복귀함. 자동 반복 금지, 원인 수정 또는 검토한 수동 검증 필요 |
| FAILED | 이전 image 복귀 여부는 ConfigMap phase와 후속 검증으로 확인. 성공으로 취급하지 않음 |

GitHub Actions 요약에는 고정 상태만 남긴다. 로그·artifact에 토큰, 인증 파일, Secret, DB 행이나 원시 stderr를 넣지 않는다.
ConfigMap `gke-release-state`는 image/source/fingerprint만 보관하며 resourceVersion으로 충돌을 거부한다.
수동으로 앱 image를 바꾸면 자동 배포가 drift를 거부하므로 운영자가 검증 후 기준을 조정해야 한다.

## 권한과 변경 경계

publisher: develop push·지정 workflow·`gke-test-images` 환경만 허용하고 GAR writer만 가진다.
deployer: main controller·허용 event·`gke-test-deploy` 환경만 허용한다. GKE get/connect와 GAR reader,
core/game Deployment get/patch, 지정 ConfigMap get/update, worker 확인을 위한 Node list만 허용한다.
Secret 조회·exec·PVC API·scale subresource·cluster resize 권한은 부여하지 않는다.
Deployment patch는 RBAC만으로 필드를 제한하지 못한다. 검토된 controller가 image/annotation만 구성하고
replica·Caddy·env·data 선언은 보존한다. 관리자가 workflow를 변경하는 신뢰 경계까지 막는 admission 정책은 아니다.
GKE DNS API endpoint와 단기 인증을 쓰며 operator IP allowlist는 보존한다.

| 설정 | 값 |
| --- | --- |
| CLOUD_PLATFORM | gcp |
| AWS_DEVELOP_DEPLOY_ENABLED / AWS_OBSERVABILITY_DEPLOY_ENABLED | false |
| LEGACY_GCP_EXECUTION_ENABLED | false |
| GKE_DEVELOP_DEPLOY_ENABLED | 모든 gate와 controller 준비 후 true. false로 게시·배포를 중지할 수 있음 |

실제 Terraform 입력·state·plan·kubeconfig는 ignored 로컬 경로에 두며 커밋하지 않는다.
IaC 변경은 [test root](../infra/gcp-gke/test/main.tf), 최초 서비스 배포와 데이터 보존은
[GKE 절차](../deploy/gke-test/README.md)를 따른다. main 운영 자원과 데이터 이전은 이번 범위에 없다.

## 검증 기준

Python 계약 검사 `python -B scripts/gke/checks.py`, workflow actionlint, Terraform mock는 가벼운 정적·합성 검사다.
무거운 앱 check/build, game HTTP/JaCoCo, catalog class gate와 복귀 rehearsal은 disposable GitHub runner에서 실행한다.
root backend 커버리지는 독립 game/catalog 커버리지를 포함하지 않는다. 독립 검증은 원본 JaCoCo counter,
production class 분모, source tree와 실제 assertion을 대조한다.
실제 GCP 인증·권한·off-hours 보류와 실제 runtime rollout은 각각 별도 근거로 기록한다.
