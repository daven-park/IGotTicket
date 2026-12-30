# 테스트할 때만 가동하는 GKE dev 환경

2026-12-19 사용자 결정은 기존 주소의 평일 09~18시 예약을 유지하고 별도 dev 환경을 테스트할 때만 가동하는 것이다. 구현과 실제 클라우드 적용을 구분한다. [기존 배포 계약](GKE_CICD_SPEC.md)과 [운영 절차](GKE_CICD_RUNBOOK.md)를 따른다.

## DEV-01 노드 풀 분리

기존 서울 단일 존 클러스터 안에서 기존 서버는 `test-pool`, dev는 `dev-pool`을 쓴다. 노드 풀과 네임스페이스를 분리해도 제어 영역은 공유한다. 기존 네임스페이스, DB, Secret, 볼륨, 고정 주소를 dev에 사용하지 않는다. 개발 환경을 위해 기존 서버를 깨우지 않는다.

| 기준 | 로컬 검증 |
| --- | --- |
| Terraform 기본 설정은 dev 자원을 만들지 않는다. 명시적으로 켜도 최초 노드 수는 0이고 자동 확장은 없다. 기존 예약과 권한은 바뀌지 않는다. | `infra/gcp-gke/test/tests/dev.tftest.hcl`의 `DEV_01_disabled`, `DEV_01_dormant` |
| 기존 배포기는 삭제 예정, 스케줄 중단, 미준비 노드와 다른 풀을 제외한다. dev 노드만 있어도 기존 서버는 0대로 판단한다. | `scripts/gke/test_io.py`의 `test_DEV_01_only_ready_test_workers` |
| 기존 core, game, data는 test-pool에 고정한다. dev-pool에는 전용 NoSchedule taint를 둔다. | `deploy/gke-test/test_gke.py`의 `test_DEV_01_existing_workloads_stay_on_test_pool`, `DEV_01_dormant` |

## 적용 전 확인

1. main의 실제 배포기에 노드 판별 변경을 별도로 반영한다. develop 파일만 변경해도 main의 실행 코드는 바뀌지 않는다.
2. 기존 워크로드의 풀 지정은 Pod 재생성을 유발할 수 있다. 운영 창에서 검증하고 기존 데이터, 인증서와 PVC를 보존한다.
3. dev 풀 생성 전 실제 Terraform plan에서 기존 자원 변경과 IAM 확대가 없는지 확인한다. dev만 가동할 때 시스템 Pod와 이름 해석이 가능한지도 검증한다. 실패하면 가동하지 않는다.
4. dev가 정지된 상태와 기존 서버만 가동된 상태를 각각 검증한다. 실환경 전환 전까지 기존 예약과 배포 방식이 유효하다.

## DEV-02 모바일 접속과 테스트 데이터

2026-12-19 사용자 결정은 휴대폰에서도 별도 도메인으로 접속하고, 기존 데이터를 복사하지 않고 매번 테스트 초기 상태에서 시작해 종료 시 버리는 것이다. 실제 적용은 비용과 권한 검토 후 결정한다.

- 작성자 제안 주소는 `igott-dev.duckdns.org`다. DNS 소유, 기기 인증서 발급 및 설치, HTTPS 서버 인증서 준비 전에는 외부 접속을 열지 않는다. dev 전용 장치 CA로 발급한 인증서를 가진 기기만 Caddy에서 허용하고 앱 로그인은 유지한다. 기기 개인키를 클러스터에 올리지 않는다.
- 고정 IPv4와 지역 전달 규칙은 주소 재사용 위험을 피하도록 유지하는 후보 구성이다. dev 서비스는 TCP 443만 사용한다. 앱과 데이터는 `vr-dev` 안에서만 실행하고 다른 네임스페이스, 인터넷으로의 앱 연결은 허용하지 않는다. 내부 통신에는 dev용 TLS 인증서와 고정 Service IP, Pod hostAliases를 사용한다.
- 초기 상태는 새 PostgreSQL, Redis와 앱의 Flyway 초기 데이터다. 실제 사용자 데이터와 자격 증명을 가져오지 않는다. 데이터 Pod가 교체되면 세션 중에도 데이터가 초기화될 수 있다. 기기 브라우저의 로컬 기록은 서버 정리와 별개다.

| 기준 | 테스트 |
| --- | --- |
| dev 주소 예약도 기본 비활성, 모의 활성화 시 서울의 독립 외부 주소 한 개 | `infra/gcp-gke/test/tests/dev.tftest.hcl`의 `DEV_02_address` |
| 출력은 dev 전용 대상, 노드, 인증서, 고정 IP, 0 replica, PVC 없는 데이터. 기존 release와 가변 태그 거부 | `deploy/gke-test/test_dev.py`의 `test_dev_isolation`, `test_reject_other_targets` |
| 기기 인증과 관리 경로 차단, 기존 DB 호스트와 공개 egress 없음 | 같은 파일의 `test_mobile_edge` 및 로컬 Caddy 검증 |

## DEV-03 테스트 세션과 승격

사용자 결정은 검증된 develop 빌드를 수동 승인한 후에만 기존 서버에 승격하는 것이다. main 앱 소스는 승격하지 않는다. 아래는 전환 후보이며 실환경에 반영하기 전까지 기존 controller 동작을 유지한다.

| 기준 | tests in scripts/gke/test_dev_session.py |
| --- | --- |
| 검증된 현재 develop manifest로 한 세션만 시작한다. 종료 예약에 실패하면 기동하지 않는다. 정상 종료와 실패 모두 앱, 데이터, 노드 순으로 정리하고 정리 실패는 검증 성공으로 남기지 않는다. | `test_order_and_cleanup`, `test_start_or_cleanup_failure`, `test_reject_overlap_and_invalid_build` |
| 현재 빌드와 검증, 수동 승인 기록의 SHA, run ID, 세 이미지 digest, DB fingerprint가 모두 일치해야 한다. 누락, 훼손, 다른 빌드와 승인 전 수동 실행은 새 배포를 막고 중단된 배포 복구는 유지한다. | `test_exact_approval`, `test_controller_requires_approval`, `test_read_only_approval` |
| dev만 고정 대상으로 사용한다. 종료 시 실제 Pod 소멸을 기다리고 노드 수 0을 요청한다. 외부 인증 거부와 인증된 HTTPS 응답을 검사한다. | `test_fixed_targets`, `test_mobile_probe` |

작성자 제안은 동시 세션 한 개, 시작 요청부터 최대 1시간, 사용자가 일찍 종료할 때 즉시 정리하는 방식이다. 노드 종료는 비동기라 실제 청구가 더 길어질 수 있다. 기존 서버의 배포 시간과 DB 백업 승인, 이미지 복귀 조건은 별도로 유지한다.

## DEV-04 중단 대응과 운영 권한

- `infra/gcp-gke/test/tests/dev.tftest.hcl`의 `DEV_04_stop_queue`는 dev 활성화 후보에만 서울 리전 Cloud Tasks 큐와 전용 종료 계정을 선언하는지 확인한다. IAM 바인딩은 자동 생성하지 않는다.
- `scripts/gke/test_dev_session.py`의 `test_lock_checks_namespace_and_pool`은 잘못된 풀, 영구 저장소, 다른 세션이 남아 있으면 기동하지 않고 정상 상태에서만 ConfigMap의 resourceVersion을 사용해 잠그는지 검증한다. `test_session_manifests`는 초기 잠금이 idle이고 운영 승인 기록이 비었는지, `test_no_stale_evidence`는 실패 후 PASS가 남지 않는지 확인한다.
- `test_verify_rollout_identity`는 기기 확인 후 실제 dev 앱 이미지와 배포 완료 상태가 선택한 빌드와 일치해야 결과를 남기도록 한다. 사용자가 승격 직전에 승인한 digest가 바뀌면 기존 서버 패치를 거부한다(`test_revoke_before_patch`).
- 종료 예약은 dev 풀 하나에 노드 0대를 요청하는 보조 수단이다. 작업자 강제 종료 시 서버 측 예약만으로 Kubernetes의 희망 replica나 잠금은 해제되지 않는다. 이때 dev 세션은 잠긴 상태로 두고 이전 예약, 실제 노드와 Pod 종료, replica 0을 확인한 후에만 수동 복구한다. 새 세션을 시작하려고 실행 중인 잠금을 덮어쓰지 않는다.

## 적용 결정 자료

2026-12-19 현재 로컬 후보만 검증했다. 사용자가 비용과 권한을 확인하기 전까지 Terraform apply, IAM 변경, DNS 등록, 워크플로 활성화, 외부 배포를 실행하지 않는다.

### 비용 추정

기존 GKE 클러스터의 비용을 제외한 **추가 금액**이다. 미국 달러, 월 730시간, 할인과 세금 제외 기준이며 실제 결제 계정의 SKU와 네트워크 사용량에 따라 달라진다.

| 항목 | 가정과 대략적인 비용 |
| --- | --- |
| dev VM 1대와 부팅 디스크 | [서울 리전 참고 단가](https://vmprices.com/gcp/asia-northeast3/) 기준 e2-standard-2 월 64.05달러에서 포함된 10GB 비용을 제외하고 30GB pd-balanced로 바꾸면 시간당 약 0.091달러다. 노드 외부 IPv4가 과금되면 시간당 약 0.005달러를 더한다. |
| 도메인 접속 | [Google Cloud 네트워크 요금](https://cloud.google.com/vpc/network-pricing)에 따르면 같은 프로젝트와 리전의 첫 5개 전달 규칙은 묶어서 과금된다. 조회 시 서울 지역 규칙은 1개였다. 같은 과금 묶음에 들어가면 규칙 1개 추가분은 0달러로 추정한다. 별도 묶음이면 시간당 0.025달러 기준 월 18.25달러가 될 수 있다. 전달 규칙에 연결한 IP는 주소 요금이 없고, 예약만 하고 연결하지 않은 IPv4는 시간당 0.01달러다. |
| 비상 종료 | [Cloud Tasks 가격](https://cloud.google.com/tasks/pricing)의 계정당 월 100만 작업 무료 구간이 남아 있다면 소규모 예약 비용은 0달러다. |
| 월 20회, 실제 노드 가동 합계 20시간 | 같은 전달 규칙 묶음이면 약 1.93달러다. 별도 규칙 기본료가 발생하면 약 20.18달러다. 트래픽, 부하 분산 처리, 로그, Secret, DNS와 인증서 관리 비용은 별도다. |

### 변경 권한

- 최초 구성 담당자는 실제 IaC 차이를 검토하고 dev 노드 풀, 서울 지역 외부 IP, Cloud Tasks API, 전용 큐와 종료 계정, dev 네임스페이스를 준비한다. [GKE setSize 요구 권한](https://docs.cloud.google.com/kubernetes-engine/docs/reference/rest/v1/projects.locations.clusters.nodePools/setSize)은 `container.clusters.update`다. 이 권한은 노드 수 변경보다 넓다. dev 풀만 허용되는지 별도 검증하고 클러스터 전체 권한이 필요하면 적용을 보류한다.
- 종료 계정 `vr-dev-stop`은 dev 풀 축소용이다. 작업자는 [예약 작업 생성](https://docs.cloud.google.com/tasks/docs/creating-http-target-tasks)을 위해 전용 큐 조회, 작업 생성과 삭제, 해당 계정 사용 권한과 dev 노드 조정 권한이 필요하다. 작업자에게 임의의 서비스 계정을 사용할 권한을 부여하지 않는다. CI에는 노드 조정 권한을 주지 않는다.
- 세션 작업자는 노드 목록 조회, dev Pod 조회와 대기, 지정한 dev 앱 배포 및 데이터 StatefulSet 조회, 앱 이미지 변경과 0대 또는 1대 조정, dev-session ConfigMap 조회와 갱신만 사용한다. 기존 주소 승인 담당자는 dev-session을 읽고 기존 네임스페이스의 gke-promotion 하나만 갱신한다. 기존 배포기의 신규 권한은 gke-promotion 조회 하나다. 기존 DB 승인 절차는 독립적으로 유지한다.
- 앱용 계정에 Kubernetes API 토큰을 마운트하지 않는다. 노드는 기존 이미지 읽기용 계정을 사용한다. 앱과 DB의 Secret은 운영자만 따로 준비한다. 키 파일이나 kubeconfig를 Git에 저장하지 않는다.

### 적용 후 사용 절차

1. 기존 배포기의 main 전용 변경을 먼저 검증한다. 이 변경은 `scripts/gke`의 노드 판별과 승인 검사에 해당한다. main에 develop 앱을 일괄 병합하지 않는다. 전환 후 승인 없는 새 배포는 `PROMOTION_REQUIRED`로 대기한다. 수동 실행도 시간과 승인을 우회하지 못한다. 기존 controller의 `verify_now` 시간 우회 안내는 이 후보 전환 시 함께 정리해야 한다.
2. 실제 적용 전 기존 서버의 `test-pool` 고정 여부를 확인한다. `dev_pool_enabled`는 기본 false다. dev 활성화 시 기존 자원 변경이 없는 plan, 종료 전용 계정의 dev 범위 제한, Cloud Tasks API와 큐 작동을 확인한다. dev만 가동한 테스트에서도 DNS, 네트워크, 내부 TLS, 종료 요청을 확인한다.
3. `render.py RELEASE --dev` 입력은 기존 GKE release 구조에서 environment를 `dev`, namespace를 `vr-dev`로 두고 dev 전용 버전과 승인한 digest를 지정한다. Secret 값은 입력하지 않는다. dev 전용 버전 Secret은 `dev-core-runtime-vN`, `dev-game-runtime-vN`, `dev-postgres-runtime-vN`, `dev-redis-runtime-vN`, `dev-data-tls-vN`이다. 운영 Secret 동기화 도구를 재사용하지 않는다. 내부 인증서 SAN은 각각 `core.dev.vr.internal`, `game.dev.vr.internal`, `data.dev.vr.internal`과 일치해야 한다. 서비스 IP 10.42.0.30~32의 충돌 여부와 dev 전용 JWT, DB 비밀번호, TLS 신뢰 구성을 확인한다.
4. 도메인 소유와 HTTPS 인증서를 확인한다. `dev-mobile-tls`에는 서버 인증서 public.crt, 서버 키 public.key, 기기 CA 공개 인증서 devices.pem만 설치한다. [Caddy 기기 인증](https://caddyserver.com/docs/caddyfile/directives/tls)은 휴대폰과 작업자 Mac에 각각 별도의 클라이언트 인증서를 요구한다. 인증서 없는 요청을 실제 기기에서 거부하는지 확인한다. `python3 -B scripts/gke/dev_session.py initial-records` 출력은 두 ConfigMap을 처음 만들 때만 사용한다. 기존 잠금이나 승인을 덮어쓰지 않는다.
5. 승인된 작업자는 별도 KUBECONFIG와 GitHub Actions 읽기용 GH_TOKEN을 안전하게 주입한다. `python3 -B scripts/gke/dev_session.py test --cert <기기인증서경로> --key <기기키경로>`를 실행하면 최신 develop 성공 빌드가 선택된다. 안내 이후 휴대폰으로 확인하고 PASS를 입력하면 정리 후에 검증 기록을 남긴다. Enter 또는 시간 만료 시 승인 근거를 남기지 않는다. 준비와 정리 시간도 1시간에 포함하며 5분을 정리용으로 남긴다.
6. 승인 담당자가 검증한 전체 SHA와 빌드 번호로 `python3 -B scripts/gke/dev_session.py approve --sha <전체SHA> --run-id <빌드번호>`를 별도 실행한다. 이 명령은 앱을 직접 변경하지 않는다. 기존 main controller의 다음 운영 창 실행 시 승인과 현재 develop이 일치하는지 확인한다. 사이에 develop이 바뀌면 다시 검증한다. DB 변경은 기존 백업과 별도 승인이 필요하다.

### 로컬 검증 기록

- 후보 `7d61267`에서 저장소 검사 16개 통과, 범위 밖 8개 생략. GKE 파이프라인 68개, 배포 렌더러 14개, Terraform mock 9개 통과. Mac에서 Terraform 1.9.8과 임시 복사본에 서명된 Google provider 6.50.0을 사용했다. 기존 lock 파일을 변경하지 않았다.
- main `84fec67`의 임시 복사본에 컨트롤러 변경을 적용해 테스트 72개 통과. 실제 main 변경은 없다. develop `deb545e5`의 [성공한 빌드](https://github.com/daven-park/IGotTicket/actions/runs/50463637742)를 읽어 dev 선언 18개와 모든 workload의 초기 replica 0을 확인했다. 기존 비앱 이미지와 버전은 로컬 fixture다.
- 로컬 Caddy 2.11.9와 일회용 인증서로 미인증 연결 실패, 인증된 관리 경로 404를 확인했다. 실제 휴대폰, DNS, GKE 기동, 초기 데이터와 세션 종료, 운영 승격은 실행 전이다.

## DEV-05 실제 적용과 비상 종료의 대상 제한

2026-12-21 사용자가 비용과 실제 적용을 승인했다. dev-pool만 대상으로 한 setSize(0) 권한 검사를 수행하니 GKE는 상위 클러스터 리소스에서 container.clusters.update 권한을 요구했다. 사용자가 별도로 현재 클러스터 한정 권한과 고정된 dev 종료 큐, 실제 축소 검증을 승인했다. 이 절이 앞의 적용 전 보류 조건에 우선한다.

- 전용 큐에서 HTTPS, POST, container.googleapis.com과 dev-pool의 setSize 경로를 강제한다. OAuth 계정을 큐에 고정하고 요청별 계정 선택을 제거한다. IAM은 기존 단일 권한 역할을 해당 클러스터 이름에만 연결한다. 종료 계정이 직접 보유하는 권한은 클러스터 변경 권한이므로 토큰 생성 권한이나 키를 다른 작업자에게 제공하지 않는다. 큐의 작업 생성 권한도 신뢰한 운영자만 보유한다. 큐는 경로를 제한하며 본문은 작업자가 생성하므로 임의 사용자에게 위임하지 않는다.
- Terraform 검증은 infra/gcp-gke/test/tests/dev.tftest.hcl의 `DEV_05_fixed_stop`으로 한다. scripts/gke/test_dev_session.py의 `test_fixed_queue_required`는 동작 중인 큐라도 경로, 서비스 계정, 방식, 강제 모드가 다르면 기동을 거부한다. `test_fixed_targets`는 작업 자체에 계정을 지정하지 않고 0대로 요청하는지 검사한다.
- 실제 dev 노드가 1대에서 0대로 줄고 기존 풀과 예약이 유지되는지 별도로 확인한다. 기존 릴리스와 다른 승격 요청은 테스트하지 않는다.

## DEV-06 실제 주소의 인증서와 재승인

- 개인 CA로 발급한 서버 인증서라면 test 명령에 `--server-ca <공개 CA 경로>`를 지정한다. dev HTTPS 연결에만 적용하고 호스트 이름 검증을 유지한다. GitHub와 GCP의 신뢰 설정은 바꾸지 않는다. 휴대폰에도 발급한 서버 CA와 암호화된 개인용 기기 인증서가 필요하다. 개인키와 암호를 공유하거나 저장소에 넣지 않는다. test_DEV_06_server_ca로 확인한다.
- main 컨트롤러와 동일하게 패치 전 철회 시 이전 상태를 복구한다. DB 경보 없이 재승인할 수 있다. 실제 롤백한 후보의 수동 재시도는 승인과 운영 창을 모두 요구한다. test_DEV_04_cancel_before_migration과 test_controller_requires_approval로 확인한다.

DEV-06의 test_DEV_06_single_prefix는 두 앱이 공유하는 data-ca 볼륨에도 dev 접두사가 한 번만 붙고 데이터 Pod와 같은 Secret을 참조해야 함을 검사한다.

DEV-06에서 Caddy는 같은 Pod의 frontend가 사용하는 80 포트에 리디렉션 리스너를 열지 않는다. test_mobile_edge에서 확인한다.

DEV-06에서 rollout 직후 부하 분산기가 연결을 거부하거나 연결 시간이 만료되면 최대 12회 재시도한다. 기기 미인증 통과나 잘못된 응답은 즉시 실패한다. test_DEV_06_edge_ready에서 확인한다.

### 2026-12-21 실제 적용 기록

서울의 dev 전용 풀, 종료 계정과 큐, 주소, 443 서비스, dev 전용 Secret과 세션 레코드를 준비했다. Terraform 후속 계획은 기존 활성 설정과 함께 dev_pool_enabled=true를 명시한다. 생략 시 삭제 계획이 생기므로 적용하지 않는다. 기존 서버는 dev 풀의 NoSchedule과 기존 워크로드의 toleration 부재로 격리했다. 명시적인 test-pool 지정은 다음 기존 선언 재적용 때 반영하며, 가동 중인 기존 앱이나 데이터 Pod를 재시작하지 않는다.

develop deb545e5로 새 데이터 Pod와 두 앱을 시작했다. Mac에서 실제 도메인으로 기기 인증서 없는 TLS 거부, 인증 후 홈, 공연, 랭킹 200과 관리, 내부 경로 404를 확인했다. 두 Deployment의 이미지와 SHA를 확인했다. 이 점검은 휴대폰 검증을 대신하지 않으며 해당 빌드를 승인하지 않았다. 서버와 기기 인증서는 만료 전에 교체한다.

## DEV-07 에이전트의 자동 기동과 종료

2026-12-21 사용자는 일반 테스트에서 에이전트가 dev 서버 기동부터 정리까지 맡도록 요청했다. 사용자가 별도로 켜 달라고 요청할 필요가 없다.

- 앱의 API 통합, 화면 흐름, 서비스 간 연동, develop 앱 변경 머지 후 점검은 기존 dev 환경을 기본으로 한다. 같은 빌드의 관련 검사를 한 세션에 묶는다. 단위 테스트, 정적 검사, 문서, mock, PR CI만으로 끝나는 검사는 기동하지 않는다. 부하, 장애 실험과 운영 승격은 별도다.
- 아직 develop에 없는 코드는 로컬과 PR CI에서 검사한다. 머지 후 새 develop 빌드가 성공하면 해당 SHA로 원격 점검한다. 다른 버전으로 대신하지 않는다. 기존 세션을 가로채거나 운영 서버를 대체 대상으로 쓰지 않는다.
- 신뢰한 작업 트리에서 기존 작업자 인증을 사용한다. 아래는 Mac 명령이며 Windows는 [DEV-08](#dev-08-windows와-mac-작업자)을 따른다. EXPECTED_SHA는 검사 대상 develop 커밋 전체 SHA로 지정한다. KUBECONFIG는 기존 경로를 명시하고 GH_TOKEN은 현재 인증에서 프로세스에만 주입한다. 토큰과 키를 출력하지 않는다.

```sh
A="$HOME/.local/share/igotticket/dev-access"
KUBECONFIG="${KUBECONFIG:-$HOME/.kube/config}" GH_TOKEN="$(gh auth token)" \
  python3 -B scripts/gke/dev_session.py auto --sha "$EXPECTED_SHA" \
  --cert "$A/mac.crt" --key "$A/mac.key" --server-ca "$A/dev-root.pem"
```

- auto는 입력 없이 현재 develop 성공 빌드와 지정 SHA를 대조한다. 동일하면 DEV-03의 잠금, 종료 예약, 기동, 기기 인증, 홈과 API, 관리 경로, 배포 이미지 검사를 수행한다. 성공과 실패 모두 기존 정리 절차를 거친다. 종료까지 성공해야 AUTO_CHECK_PASSED를 출력한다. 자동 점검은 PASS를 입력하거나 승격 근거를 만들지 않는다. 기존 정책대로 새 세션은 이전 세션 검증 기록을 초기화한다. 수동 검증 후 승인 대기 중인 빌드는 자동 점검을 중복 실행하지 않는다.
- 추가 API나 브라우저 검사가 필요하면 auto 대신 기존 test 명령을 에이전트가 터미널에서 실행한다. 대상 SHA 확인 후 준비 안내가 나오면 기기 인증으로 해당 검사를 수행하고, 실패해도 Enter를 보내 정상 종료를 기다린다. 자동으로 PASS를 보내지 않는다. 각 요청의 실제 검사 결과와 정리 여부를 별도로 보고한다. 강제 종료 시 DEV-04 복구 절차를 따른다.
- scripts/gke/test_dev_session.py의 test_DEV_07_auto_cleanup, test_DEV_07_auto_failure, test_DEV_07_auto_cli, test_DEV_07_manual_stays_interactive로 검증한다.

## DEV-08 Windows와 Mac 작업자

2026-12-30 사용자는 세션 도구가 Windows와 Mac을 모두 지원하도록 요청했다. 잠금, 종료 예약, 점검, 정리 순서와 대상은 두 환경에서 같다. Mac과 Linux의 기존 명령은 그대로 쓴다.

| 기준 | tests in scripts/gke/test_dev_session.py |
| --- | --- |
| Windows에서는 Cloud SDK의 번들 Python으로 gcloud를 직접 실행한다. `gcloud.cmd`를 거치면 명령 해석기가 종료 예약의 JSON 본문을 바꿀 수 있다. SDK 위치는 PATH, 없으면 사용자 기본 설치 경로에서 찾는다. 둘 다 없으면 `gcloud.cmd`로 대신하지 않고 클라우드 명령 전에 중단한다. 종료 예약의 JSON 본문은 실제 자식 프로세스 인자까지 그대로 전달한다. | `test_DEV_08_gcloud_command`, `test_DEV_08_windows_sdk_required`, `test_DEV_08_stop_body_preserved` |
| 앱 이미지 패치는 `/dev/stdin` 대신 인자로 전달해 두 환경에서 같은 명령을 쓴다. 이미지 digest와 SHA만 담으며 비밀값은 없다. | `test_DEV_08_patch_argument` |
| `--key`를 생략하면 Windows 인증서 저장소의 기기 인증서를 쓴다. `--cert`에는 공개 인증서 파일을 준다. 현재 사용자 저장소에 같은 인증서가 없거나 그 개인 키를 확인 창 없이 열 수 없거나(로컬 컴퓨터 저장소와 키 연결 정보만 남은 인증서는 인정하지 않는다) Windows가 아니면 클라우드 명령 전에 중단한다. 개인 키는 내보내지 않는다. | `test_DEV_08_windows_store_certificate`, `test_DEV_08_current_user_store_only`, `test_DEV_08_key_required_elsewhere` |
| 저장소 인증서 요청은 Windows 기본 curl로 보낸다. 서버 CA와 호스트 이름 검증을 유지하고 사용자 curl 설정은 읽지 않는다. 인증서 없는 접속 거부는 기존 Python TLS로 확인한다. curl 요청 전에 Python으로 연결해 Mac과 같은 오류 종류로 구분하며, 연결 거부와 시간 초과만 재시도한다. 네트워크 경로 없음, 주소 조회 실패와 그 밖의 curl 오류는 바로 실패한다. | `test_DEV_08_windows_request`, `test_DEV_08_windows_retry_scope` |
| 인증서 없는 요청은 서버가 TLS 1.3의 `certificate_required` 알림으로 끊은 경우에만 기기 인증 거부로 인정한다. 서버 인증서 검증 실패, 연결 끊김과 다른 TLS 오류는 점검 실패다. 두 환경에 모두 적용하며 TLS 1.3을 지원하는 Python이 필요하다. | `test_DEV_08_only_certificate_required` |
| Windows 터미널에서도 test 명령의 PASS 입력, Enter 종료, 시간 만료가 같게 동작한다. | `test_DEV_08_windows_confirm` |

`--ssl-no-revoke`는 해지 목록을 제공하지 않는 개인 CA 때문에 쓴다. `--server-ca`를 지정한 경우에만 해지 조회를 생략하며, 인증서 체인과 호스트 이름 검증은 끄지 않는다.

PowerShell 예시. gcloud의 활성 구성을 바꾸지 않고 이 프로세스에만 지정한다. 구성 이름과 파일 이름은 작업자 PC에 맞춘다.

```powershell
$A = "$env:LOCALAPPDATA\igotticket\dev-access"
$env:CLOUDSDK_ACTIVE_CONFIG_NAME = 'igotticket'
$env:KUBECONFIG = "$env:USERPROFILE\.kube\igotticket-dev"
$env:GH_TOKEN = gh auth token
python -B scripts/gke/dev_session.py auto --sha $EXPECTED_SHA `
  --cert "$A\igott-dev-windows.cer" --server-ca "$A\dev-root.pem"
```

KUBECONFIG 파일이 없으면 같은 환경에서 `gcloud container clusters get-credentials vr-test-gke --zone=asia-northeast3-a --project=igotticket-516502`로 만든다. 저장소 안에는 두지 않는다. 새 도구의 실제 dev 실행 결과는 [진행 현황](PROGRESS.md)에 기록한다.

2026-12-30 로컬 Caddy 2.11과 일회용 인증서로 인증서 없는 요청을 확인했다. Windows의 Python(OpenSSL 3.0)과 Linux의 Python(OpenSSL 3.5) 모두 TLS 1.3에서 40회 전부 `TLSV13_ALERT_CERTIFICATE_REQUIRED`를 받았다. Mac의 Python에서는 확인하지 않았다. 다른 이름으로 보고되면 점검은 실패로 끝나고 정리 절차를 거친다.

## DEV-09 마지막 점검 기록

2026-12-31 사용자는 세션이 끝난 뒤에도 점검 결과를 확인할 수 있게 기록을 남기도록 요청했다. 실패한 세션도 성공과 똑같이 정리하므로 종료 상태만으로는 결과를 구분할 수 없다.

`dev-session` ConfigMap의 `last_check`에 마지막 세션 한 건을 저장한다. 항목은 결과, 방식(auto, test), develop SHA, 빌드 번호, 작업자 운영체제, 시작과 종료 시각(UTC), 마지막 단계, 실패 코드다.

| 결과 | 의미 |
| --- | --- |
| PASSED | auto는 접속 점검과 배포 이미지 대조까지, test는 PASS 입력과 이미지 대조까지 마쳤고 정리도 끝났다 |
| NOT_CONFIRMED | test에서 접속 점검은 통과했지만 PASS를 입력하지 않았다 |
| FAILED | 표시된 단계에서 실패했고 정리는 끝났다 |

| 기준 | tests in scripts/gke/test_dev_session.py |
| --- | --- |
| 정리까지 끝난 뒤 잠금 해제와 함께 한 번에 저장한다. 정리에 실패하면 저장하지 않고 잠금을 유지한다. | `test_DEV_09_result_after_cleanup`, `test_DEV_09_cleanup_failure_keeps_lock` |
| 실패한 단계와 도구가 목록으로 정의한 실패 코드만 남긴다. 목록에 없으면 형식이 비슷해도 예외 종류만 남긴다. 명령 출력, 예외 메시지, 주소와 인증 정보는 남기지 않는다. | `test_DEV_09_failure_code_is_safe` |
| 운영 승격 승인에는 쓰지 않는다. `last_check`만 있으면 approve는 실패하고, 기존 `verified` 기록 조건은 바뀌지 않는다. | `test_DEV_09_never_approves` |
| `status` 명령은 세션 상태, 마지막 점검, 수동 검증 기록 여부만 출력한다. ConfigMap 조회 한 번 외에는 아무 명령도 실행하지 않는다. 터미널이 아니어도 실행할 수 있다. | `test_DEV_09_status_is_read_only` |

새 세션을 시작하면 이전 기록은 지워지고 `running`만 남는다. 강제 종료된 세션의 이전 결과를 현재 결과로 오해하지 않기 위해서다. 이 기록은 같은 이름의 ConfigMap을 바꿀 수 있는 작업자가 쓴 값이며 위조를 막는 감사 기록이 아니다.

```sh
python3 -B scripts/gke/dev_session.py status
```

KUBECONFIG만 필요하고 인증서와 GH_TOKEN은 필요 없다. Windows에서는 `python -B`를 쓰며 `CLOUDSDK_ACTIVE_CONFIG_NAME`을 [DEV-08](#dev-08-windows와-mac-작업자)처럼 지정한다.
