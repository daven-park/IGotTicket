# 공통 VM 배포 명세

다른 클라우드의 Ubuntu 24.04 amd64 VM에서 기존 Compose 앱을 운영·테스트로 나누어 준비한다. 이번 작업의 범위는 OS 준비와 실행 설정이다. 새 제공자의 VM, 방화벽, 원격 state, 레지스트리 인증 및 실제 DNS는 대상이 정해진 뒤 연결한다.

| ID | 수락 기준 | 검증 |
| --- | --- | --- |
| PORTABLE-VM-01 | 기존 `docker-compose.deploy.yml`에 이식용 override를 합친다. 호스트 포트는 Caddy의 TCP 80/443만 열고 앱·PostgreSQL·Redis는 Compose 네트워크에서 접근한다. `-p virtual-room-test`와 `-p virtual-room-production`의 데이터 볼륨 이름은 다르다. | `scripts/ci/verify-portable-vm.py`의 `verify_compose` |
| PORTABLE-VM-02 | canonical HTTPS 호스트와 두 앱·Caddy 이미지, DB·Redis·JWT 값이 각각 필요하다. 운영용 앱은 `production`, Hibernate `validate`, SQL init `never`, Flyway baseline off, 외부 수집 off로 렌더링한다. Caddy는 `/api` 경로를 그대로 backend에 보내고 Actuator/metrics를 공개하지 않는다. | `verify_compose`, `verify_caddy` |
| PORTABLE-VM-03 | Ansible은 명시 승인, 기대 hostname, 운영·테스트 inventory 그룹 매칭, Ubuntu 24.04 amd64를 변경 전에 확인한다. Docker Compose를 확인하고 root 소유 경로에 공통 파일을 배치한다. 두 번째 실행은 변경 없이 끝나고 시크릿, 데이터 초기화, 앱 실행은 설정 작업에 포함하지 않는다. | 원격 workflow의 hostname·환경 거부, 첫 준비 및 재적용 확인 |

운영 DB 복원과 앱 실행은 별도의 릴리스 작업이다. 기존 PostgreSQL은 승인한 백업을 격리 환경에 복원해 Flyway와 업무 데이터 정합성을 확인한다. 빈 운영 DB는 V2 개발 seed가 실행되지 않는 초기화 경로를 검증한 뒤 사용한다. 현재 원격 `main`의 이미지는 운영 복원본에 연결하지 않는다. [릴리스 후보와 DB 계약](AWS_EC2_MAIN_RELEASE_CANDIDATE.md)
