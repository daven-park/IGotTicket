# GCP 테스트 VM 실제 배포 — 2026-12-05

사용자가 테스트 VM의 실제 배포를 요청했다. 이전 offline 전용 승인은 이 테스트 배포에 한해
갱신됐다. 대상은 `igotticket-516502`, `asia-northeast3-a`, `vr-test-app` 한 대이며
[compact 구성](GCP_TEST_COMPACT_SPEC.md)과 한국시간 평일 09–18시 일정을 사용한다.
AWS, 과거 GCP 프로젝트, production 루트, main/develop 및 기존 workflow gate는 변경하지 않는다.
이 후보 브랜치의 정확한 소스 SHA를 테스트 릴리스로 기록하며 develop 병합으로 표현하지 않는다.

## 실제 배포 수락 계약

| ID | 동작과 오류 경계 | 검증 |
| --- | --- | --- |
| LIVE-01 | 활성 프로젝트·결제·서울 리전 quota·동일 이름 자원을 먼저 조회한다. 테스트 API, 버전 관리·비공개 state bucket, 키 없는 runtime SA, 전용 registry/secrets만 bootstrap한다. 기존 자원 충돌과 Terraform 삭제·교체 계획은 중단한다. | 정제된 조회 결과, 테스트 root의 저장 plan action 검토, apply 후 재조회 |
| LIVE-02 | 이미지 build는 GitHub-hosted disposable runner에서만 실행한다. 별도 테스트 publisher는 registry 범위 writer만 가지며 WIF는 repository ID, 후보 ref, 승인된 정확한 SHA로 제한한다. 실제 digest manifest로 배포하고 다른 SHA의 자동 게시는 거부한다. | `test_live.py`의 publisher guard 및 workflow contract; hosted build/publish 결과 |
| LIVE-03 | 선택적 자동 HTTPS는 compact test에만 허용한다. HTTP challenge와 HTTP redirect를 끄고 공개 443 TLS-ALPN으로 인증서를 발급·갱신하며 Caddy data/config를 보존한다. 기본 renderer와 production 출력은 유지한다. 임시 주소는 고정 IP 기반 DNS를 사용하며 AWS 주소를 변경하지 않는다. | `test_live.py`의 automatic HTTPS, production rejection, default preservation; Compose/Caddy parser와 공개 인증서 검증 |
| LIVE-04 | runtime bootstrap은 정확한 VM hostname과 metadata의 프로젝트·SA를 확인한다. 비밀값은 VM에서 생성해 exact test secret들에 저장하고, 배포는 고정 version을 읽는다. 원시 명령 출력·인증정보를 로그에 남기지 않는다. 초기화는 기존 DB/secret을 덮어쓰지 않는다. 임시 version-adder 권한은 bootstrap 후 제거한다. | `test_live.py`의 runtime guard, secret binding, existing-secret refusal; 실제 secret version 수/권한 및 비밀값 없는 기동 검사 |
| LIVE-05 | Ansible로 준비하고 Docker/Compose로 일곱 컨테이너를 시작한다. fresh synthetic-only DB에서 split routes를 선택한다. 공개 internal/management 경로 차단, 사설 CA 검증, DB/Redis 인증, 로그인·연습 API를 확인한다. 재부팅 뒤 동일 서비스 복구와 일정 연결을 확인한다. | 실제 기동/HTTP 상태와 수치만 기록; 현재 health와 미래 예약 이벤트 성공을 구분 |
| LIVE-06 | 기존 Flyway 학습용 계정의 기본 암호는 공개 VM에 유지하지 않는다. seed 계정만 암호를 무작위 값의 bcrypt hash로 교체하고 USER로 제한한다. core JWT 키를 새 secret version으로 교체하고 이전 version을 disable한다. 다른 역할의 secret version은 유지하므로 materialize는 역할별 고정 version map도 지원하며 누락·다른 역할·latest·잘못된 version은 쓰기 전에 거부한다. | `test_live.py`의 mixed pinned versions 및 잘못된 map 거부; 기본 계정 변경 수·ADMIN 수·이전 JWT 401/새 로그인 성공 확인 |

운영 스크립트·Terraform 변경은 앱 커버리지 gate 대상이 아니다. 소스 변경은 스펙 → 실패 테스트 →
구현 순서를 지키며 새로운 운영 스크립트의 guard와 오류 경계는 가벼운 합성 unit test로 확인한다.
Docker build와 컨테이너 통합 검증은 disposable hosted runner에서 수행한다.

## 실행과 복구 경계

bootstrap과 앱 root state는 구분한다. 최초 private GCS bucket과 IAM/registry/API는 bootstrap
운영자가 관리하며 앱 root는 기존 선언의 네트워크·주소·VM·DNS·일정만 소유한다. 실제 state/plan,
SSH 키와 도구는 ignored 경로에만 저장한다. 자격 증명을 GitHub나 VM에 복사하지 않는다.
게시에는 키 없는 별도 WIF principal을 사용한다. 런타임 SA는 해당 repository reader와 exact
test secret accessor만 유지한다. 예약용 Compute service agent에는 대상 VM의 start/stop만 허용한다.

새 DB는 synthetic-only 빈 데이터로 시작한다. 수집기와 외부 공연 UI, 미구현 문의·관리 UI는 끈다.
기존 실데이터 이전·대규모 부하·production 전환은 범위 밖이다. 기동 실패 때 기존 데이터를
삭제하지 않으며 앱을 중단하고 원인을 기록한다. 최초 배포 이전 이미지로 되돌릴 서비스는 없다.
이후 쓰기가 발생한 릴리스의 rollback은 [데이터 전환 계약](GCP_VM_PLACEMENT.md#data-cutover-and-recovery)을 따른다.

최초 검증은 운영 시간 밖에도 수동으로 진행할 수 있다. 완료 후 운영 시간 밖이면 VM을 중지하고
다음 평일 예약을 안내한다. 디스크·IP·state·registry·secret 비용은 정지 중에도 남는다.
예약 이벤트는 실제 도래 전에는 검증 완료로 기록하지 않는다.

## 현재 실행 근거

2026-12-05 읽기 전용 확인에서 대상 프로젝트 ACTIVE, 결제 연결 enabled, 기존 vr-test 자원 0개,
state bucket 없음, 서울 E2 CPU quota 8개 중 사용 0개를 확인했다. 테스트 사전 API 9개를 활성화했다.
선택 OS는 `projects/ubuntu-os-cloud/global/images/ubuntu-2404-noble-amd64-v20261130`이다.
이후 테스트 root의 9개 자원 생성과 앱 배포·HTTPS·기능·stop/start 복구를 확인했다.
최종 상태는 운영 시간 밖 중지다. 실제 근거와 고정 digest/secret version, bootstrap 소유권,
seed credential 마감 및 미검증 범위는 [배포 결과](evidence/gcp-test-release-20261205/README.md)를 따른다.
미래 예약 이벤트의 실제 성공은 아직 확인하지 않았다.

[GCP 일정 권한](https://docs.cloud.google.com/compute/docs/instances/schedule-instance-start-stop),
[Caddy TLS-ALPN](https://caddyserver.com/docs/automatic-https),
[Caddy ACME 설정](https://caddyserver.com/docs/caddyfile/directives/tls)을 따른다.
