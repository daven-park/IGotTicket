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
