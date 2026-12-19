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
