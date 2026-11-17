# AWS EC2 데모 운영 수락 기준

2026-11-17 사용자가 다음 목표인 EC2 데모 완성을 요청했다. 기존 AWS 앱과 데이터 볼륨을 유지하고,
도메인과 HTTPS, 관리자 온보딩, 데모 공연, 단일 사용자 흐름과 복구 절차를 준비한다.
GCP 수행 이력은 [클라우드 전환 기준](CLOUD_TRANSITION.md)에 따라 그대로 보존한다.
EKS, RDS, ALB 생성과 서버 증설, 다중 backend와 실제 부하 실험은 이번 범위가 아니다.

| ID | 수락 기준 | 검증 위치 |
| --- | --- | --- |
| DEMO-01 | 합성 공연 2개와 각 16좌석을 추가한다. 기존 데이터를 수정하지 않고 재실행해도 중복 생성하지 않는다. 좌석 집계는 실제 좌석과 일치한다. | `scripts/aws/demo/seed.sql`, `scripts/ci/tests/test_aws_demo.py`, CI PostgreSQL 검증 |
| DEMO-02 | 운영자가 본인이 가입한 USER의 ID와 이메일 SHA256을 확인한 뒤 명시적으로 1명만 ADMIN으로 승격한다. 비밀번호, JWT, 이메일 원문을 출력하지 않으며 기본 관리자 계정을 만들지 않는다. 기본 실행은 변경 없는 점검이다. | `scripts/aws/demo/operations.py`, helper 회귀와 CI PostgreSQL 검증 |
| DEMO-03 | DB 백업은 EC2 root 전용 경로에 보관한다. 별도 UUID 이름의 임시 DB에 복원해 5개 업무 테이블의 행 수와 내용 일치를 검증하고 소유한 임시 DB만 제거한다. 앱 DB에는 restore/drop을 실행하지 않는다. | `scripts/aws/demo/operations.py`, 실제 복구 리허설과 CI 격리 DB 검증 |
| DEMO-04 | 단일 합성 계정으로 가입, 로그인, 대기열 진입과 READY, 토큰 발급, 예매, 내역 확인과 취소를 순서대로 확인한다. 초기 좌석 수로 복구되며 세션과 계정을 정리한다. 비밀값과 API 본문은 보고서에 보관하지 않는다. | `scripts/aws/demo/journey.py`, CI mock 회귀와 실제 순차 기능 확인 |
| DEMO-05 | 소유자가 정한 도메인에 HTTPS로 접속하고 HTTP는 HTTPS로 전환한다. `/api/*` 경로는 prefix를 보존해 backend로, 나머지는 frontend로 보낸다. SSE를 버퍼링하지 않고 query token을 access log에 남기지 않는다. | `deploy/aws-demo/Caddyfile`, config 검증과 외부 HTTPS 확인 |
| DEMO-06 | frontend의 API origin은 같은 HTTPS 도메인으로 빌드한다. TLS 인증 성공, 화면/API/SSE 경로 확인 후 이전 public 앱 포트 노출을 닫는다. 전환 실패 시 기존 앱 경로를 보존한다. | edge 배포 절차, CORS와 실제 브라우저 확인 |
| DEMO-07 | 고정 digest 배포와 이전 앱 이미지 복구 절차를 명시한다. 복구 검증은 데이터 복원과 구분하고 실제 실행한 범위만 PASS로 기록한다. | [배포 계약](AWS_EC2_RELEASE.md), 데모 실행 근거 |
| DEMO-08 | 취소 이력을 보존하면서 같은 좌석을 다시 예매할 수 있다. CONFIRMED 예매는 같은 좌석당 최대 1개이며 DB에도 강제한다. 기존 Hibernate/Flyway 제약 이름 모두 migration을 통과해야 한다. | `BookingApiIntegrationTest`, V4 migration, 반복 API journey |

실제 서비스에서 DEMO-04는 부하 검사가 아닌 합성 계정 1개의 순차 기능 확인이다. 반복 부하나 다중 사용자 증량은 하지 않는다.
대기열 API 경로와 브라우저에서 여유가 있을 때의 직접 예매 경로는 구분해 기록한다.
운영 계정을 전환할 때는 새 로그인으로 ADMIN claim을 발급받는다. 승격 전에 발급된 JWT가 자동 갱신된다고 가정하지 않는다.
도메인은 Route 53에서 발견되지 않아 사용자에게 사용할 이름과 DNS 관리 서비스를 요청했다.
소유 도메인 정보와 DNS 반영이 없으면 실제 인증서와 HTTPS 완료를 주장하지 않는다.

복원 리허설은 작은 데모 DB에 한해 기존 EC2에서 수행하는 운영 절차다. 최대 dump 크기와 실행 시간 제한을 적용하고
임시 DB 이름은 실행기가 생성하며 사용자 입력 DB를 drop 대상으로 사용하지 않는다. raw dump와 TLS key는 Git, CI artifact로 가져오지 않는다.
실제 계정이나 운영 데이터는 정리 대상으로 삼지 않고, 합성 계정 삭제도 해당 실행이 생성한 ID와 marker가 일치할 때만 허용한다.
