# GKE develop 자동 배포와 main 검증 계약

2026-12-07 사용자가 develop/main 기준 GKE 자동화를 요청했고, **develop만 기존 테스트 GKE에 실제
자동 배포하며 main은 운영 환경 준비 전까지 검증만** 수행하도록 선택했다. 추가 production cluster,
namespace, 데이터 이전과 replica/HPA 확대는 하지 않는다.

현재 워크트리의 완료 범위는 이 테스트 배포 경로의 구현·PR 통합·단기 인증·예약 재시도 보완과 실제
develop 이미지 반영, HTTPS/core/game/대기열/예매·복귀·데이터 보존 검증 및 정제 기록이다.
main 운영 환경 신설·main 앱 승격, AWS 데이터 이전과 다중 replica/HPA 확장은 별도 작업이다.
외부 GitHub 예약의 미래 무누락은 완료 보증에 포함하지 않으며 자연 schedule 실행과 수동 실행 근거를 구분한다.

## 대상과 동작

develop 대상은 project `igotticket-516502`, Seoul cluster/namespace `vr-test-gke`,
`https://igott.duckdns.org`다. core/game replica 각 1과 기존 PVC·TLS·Secret version을 보존한다.
main의 앱 소스는 승격하지 않고 별도 CI 설정 PR만 반영한다. develop에는 현재 미반영된 game/bridge와
배포 선언을 함께 검증해 PR로 통합한다. main push에는 cloud credential과 실제 배포 권한을 주지 않는다.

GitHub 기본 브랜치가 main이므로 develop의 성공한 build를 처리하는 workflow_run과 평일 09:15 KST
재확인 workflow 정의는 main에 둔다. 이 controller의 source는 검증된 develop commit만 허용한다.
main 앱 소스를 GKE에 배포하는 경로는 없다. 운영 시간 밖 또는 종료 30분 전부터 새 rollout은 대기하고,
다음 운영 시간의 controller가 최신 develop release를 반영한다. 대기를 실제 rollout 성공으로 기록하지 않는다.
DNS API kubeconfig는 native gcloud의 exec plugin으로 생성하고 token/client key/구형 auth-provider가 없음을
검사한다. 구형 gcp auth-provider를 만드는 action 옵션은 사용하지 않는다.

## 수락 기준

| ID | 관찰 결과·오류 경계 | 테스트/실제 근거 |
| --- | --- | --- |
| CD-01 | first-party repository ID/owner ID, develop ref, 정확한 workflow와 event를 검사한다. fork·PR·다른 ref·잘못된 source SHA·stale head는 인증/쓰기 전에 거부한다. main push는 검증/build만 한다. | `scripts/gke/test_cicd.py` context/artifact cases, workflow lint/PR CI |
| CD-02 | build publisher와 deployer를 분리하고 짧은 WIF 인증만 사용한다. publisher는 지정 GAR repository writer, deployer는 cluster get/connect·GAR reader와 namespace 내 지정 Deployment/ConfigMap 권한을 가진다. worker 0과 앱 readiness 장애를 구분하기 위해 Node 목록 읽기만 추가한다. Secret/exec/DB/PVC/scale subresource/cluster resize 권한은 없다. Deployment patch의 필드 제한은 controller의 image-only 구현으로 검사한다. | Terraform mock와 실제 WIF/RBAC positive/negative 검사 |
| CD-03 | full PR tests와 isolated core/game rehearsal 후 core/game/frontend를 immutable digest로 게시한다. frontend는 same origin, 미승인 UI/수집 off를 유지한다. manifest는 source SHA·run ID·DB migration fingerprint와 고정 이미지 참조만 담는다. | hosted test/build/publish와 manifest guard |
| CD-04 | controller는 성공한 develop build의 run/repository/event/workflow path/head SHA와 artifact를 검증한다. artifact zip은 정확한 JSON 한 개·작은 크기만 허용하고 내용은 실행하지 않는다. deploy 직전 branch head를 재확인한다. | artifact/fork/stale/zip negative cases |
| CD-05 | 현재 검증된 상태와 image가 일치할 때만 지정 app container image/annotation을 변경한다. replicas·env·Secret·data image·PVC·Service/TLS 설정은 그대로 유지한다. 단일 concurrency와 ConfigMap resourceVersion으로 상태 충돌을 거부한다. | image patch/state conflict/preservation cases, 실제 rollout |
| CD-06 | 동일 DB migration fingerprint에서만 자동 전개/앱 image 복귀를 수행한다. SQL 이력이 바뀌면 기존 runtime을 유지하고 DB_REVIEW_REQUIRED를 보고한다. readiness와 GKE peer IP/TLS·public/private 경로 검사 실패 시 이전 검증 image로 복귀하고 복귀 확인 전 성공 처리하지 않는다. | failure/rollback/fingerprint cases와 실제 안전한 실패 rehearsal |
| CD-07 | 한국시간 평일 09:10–17:30의 rollout window와 가동 상태를 확인한다. off-hours에는 worker를 깨우거나 app image를 바꾸지 않고 pending release를 기록한다. 09:15 재확인 또는 수동 controller가 최신 성공 build를 선택한다. | clock/deferred/no-write cases와 실제 node 0 대기/다음 검증 |
| CD-08 | GKE DNS 기반 API endpoint를 IAM 인증으로 사용하고 기존 operator IP 제한은 유지한다. 정적 SA key, 로컬 cloud credential 복사, Secret/사용자 행/원시 stderr/token artifact는 금지한다. | endpoint Terraform/identity tests, 정제된 결과와 비밀 검사 |
| CD-09 | 현재 후보 → develop PR, main에는 CI/controller 파일만의 별도 PR로 반영한다. 기존 AWS 배포와 legacy GCP 경로는 꺼 두며 원본 서버/DB는 보존한다. 실제 IAM·repo flag·PR/CI·최종 실행을 각각 기록한다. | 정확한 PR diff/commit과 check 결과, 실제 develop 자동 게시/배포 또는 off-hours pending |

## 구현·검증 순서

SDD commit → 합성/infra red → 구현 → hosted green → 좁은 IAM/RBAC와 DNS endpoint 적용 → CI-only main PR과
develop 통합 PR → 활성화 → 실제 build/publish/controller 확인 순서다. 워크플로/운영 코드라 앱 coverage gate
제외지만 함께 승격되는 backend 변경은 기존 PR의 baseline/diff 95% gate와 독립 검증 규칙을 따른다.
무거운 테스트·Docker build는 disposable GitHub runner에서 수행하며 로컬에서는 편집/정적 검사만 한다.

이미 worker 0이면 pending 경로를 성공한 runtime 배포로 보고하지 않는다. 실제 기동 검증이 필요하면 기존
승인된 GKE에서 한시적으로 수행하고 운영 시간 밖 최종 worker 0과 평일 예약을 복구한다.
새로운 DB migration, main의 앱/운영 승격과 production 자원 생성은 별도 범위다.
Fingerprint는 core와 독립 game의 Flyway SQL을 모두 포함한다. 독립 game HTTP/JaCoCo와 catalog check도
게시 전 hosted gate로 실행하며 root backend 커버리지와 합산하지 않는다.
수동 workflow_dispatch의 verify_now는 이미 가동한 테스트 worker에서 운영 창을 한 번 우회해 검증하는
용도다. push/workflow_run/schedule에서는 이 우회를 허용하지 않고 CI 계정에는 node resize 권한을 주지 않는다.

## 2026-12-08 예약 누락 복구 계약

실제 관측: GCP start는 09시에 성공했지만 GitHub 09:15 schedule run은 생성되지 않았고, active workflow와
기본 브랜치 main은 정상인데 release가 종일 pending이었다. GitHub 내부 누락 원인은 공개 실행 API로 확정할 수 없다.
수정 대상은 단일 best-effort 이벤트가 누락되면 재시도가 전혀 없는 구성이다.

| ID | 수락 기준 | 검사 |
| --- | --- | --- |
| CD-10 | 평일 KST 09:17,09:47,10:17,12:17,15:17,17:17에 재확인한다. 최초 시점을 놓쳐도 같은 날 후속 기회가 있고 모든 시점은 rollout window 안이다. 동일 release는 기존 UNCHANGED guard로 image patch 없이 종료한다. | scripts/gke/test_schedule.py, actionlint, hosted 계약 검사 |
| CD-11 | 현재 성공 develop artifact를 실제 GKE에 반영하고 readiness·GKE peer IP/TLS·core/game 공개 API·관리 경로 차단을 확인한 뒤 verified state와 실제 imageID를 대조한다. 데이터/PVC/Secret/Caddy·replica는 보존한다. | 실제 controller run과 정제된 검증 결과 |

예약 변경은 기본 브랜치의 CI-only PR로 반영하며 main 앱 source는 바꾸지 않는다. 변경된 cron 등록 이후
미래 자연 schedule run을 관측하기 전에는 예약의 실제 성공을 주장하지 않는다. 외부 예약 자체의 무누락을 보장하지 않는다.
GCP worker 평일 09–18시와 종료 30분 전 새 rollout 금지는 유지한다.

CD-11의 private HTTP 검사는 실제 Caddy가 차단하는 `/internal/practice/identity`와 `/actuator/health`를
사용한다. 존재하지 않는 `/internal/catalog`는 frontend SPA fallback200이며 내부 API가 노출된 증거가 아니다.
실제 배포에서 이 잘못된 health URL 때문에 정상 app의 rollback까지 실패로 기록된 회귀를 합성 HTTP 테스트로 고친다.

[WIF deployment pipelines](https://docs.cloud.google.com/iam/docs/workload-identity-federation-with-deployment-pipelines),
[GKE API authentication](https://docs.cloud.google.com/kubernetes-engine/docs/how-to/api-server-authentication),
[get-gke-credentials](https://github.com/google-github-actions/get-gke-credentials)를 따른다.
