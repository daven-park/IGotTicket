# 클라우드 공통 VM 배포

Terraform 또는 클라우드 콘솔에서 Ubuntu 24.04 amd64 VM을 운영과 테스트에 각각 준비한다. 기존 AWS Terraform state는 보존 자료다. 새 제공자용 네트워크, 디스크, 원격 state 및 SSH 접속 경로를 별도로 준비한다. Terraform output을 inventory로 전달할 때는 주소와 기대 hostname 등 필요한 필드만 사용한다. [범위와 검증 계약](../../docs/PORTABLE_VM_DEPLOYMENT_SPEC.md)

## 호스트 준비

1. 데이터 디스크를 Docker 데이터 경로에 연결하고 재부팅 후에도 마운트되는지 확인한다. 운영과 테스트의 디스크를 각각 사용한다. 기존 VM의 Docker 데이터 경로를 바꾸는 작업은 이 절차에 포함되지 않는다.
2. [inventory 예제](../../infra/ansible/portable-inventory.example.yml)를 Git 밖에 복사한다. SSH host key를 검증하고 연결 계정, 실제 주소, 기대 hostname을 넣는다. 준비를 승인한 대상에서만 `virtual_room_prepare: true`로 설정한다. 외부 80/443 접근과 ACME 검증 경로는 대상별로 정한다. SSH는 관리용 경로로 제한한다.
3. 테스트 호스트를 먼저 적용한다. Ubuntu의 `universe` 패키지 저장소가 필요하다. 기존 Docker Compose가 있는 경우 버전을 재사용하고 2.24.4 이상을 확인한다. 같은 플레이북을 두 번 실행해 두 번째 `changed=0`을 확인한다.

```sh
ansible-playbook -i /private/inventory.yml infra/ansible/portable-app-host.yml --limit virtual_room_test
```

플레이북은 `/opt/virtual-room-vm`의 Compose·Caddy 파일과 Docker 서비스까지만 준비한다. 실제 비밀값은 승인된 저장소에서 주입하고 대상 VM의 `/opt/virtual-room-vm/.env`를 root 소유 `0600`으로 배치한다. [환경변수 예제](deployment.env.example)

## 실행 순서

1. 승인한 backend/frontend/Caddy 전체 `@sha256:` 참조와 환경별 HTTPS 호스트를 채운다. frontend는 동일한 HTTPS API 주소로 빌드하고 검토한 UI 기능 플래그를 적용한다. `PORTABLE_HTTPS_HOST`에는 스킴·포트·경로 없는 도메인만 넣는다. 환경별 레지스트리 읽기 자격증명과 시크릿을 따로 사용한다.
2. 아래는 테스트 VM의 root 셸 예시다. 운영에서는 별도 VM에서 프로젝트 이름을 `virtual-room-production`으로 설정한다. `config --quiet`는 렌더링된 비밀값을 출력하지 않고 Compose를 검사한다.

```bash
cd /opt/virtual-room-vm
compose=(docker compose --env-file .env -p virtual-room-test -f docker-compose.deploy.yml -f deploy/vm/compose.portable.yml)
"${compose[@]}" config --quiet
"${compose[@]}" up -d --wait postgres redis
```

3. 테스트에서는 합성 데이터와 검증된 `develop` 이미지를 사용한다. 운영에서는 새 앱을 시작하기 전에 승인된 덤프의 실제 복원·Flyway 이력·업무 데이터 정합성과 이전 이미지 호환성을 검증한다. 빈 운영 DB를 사용할 때는 개발 seed를 차단한 초기화 경로가 먼저 필요하다. 현재 원격 `main` 이미지를 운영 복원본에 연결하지 않는다. [릴리스와 복원 수락 기준](../../docs/AWS_EC2_MAIN_RELEASE_CANDIDATE.md)
4. 설치 범위와 이미지를 확인한 뒤 `"${compose[@]}" up -d --wait backend frontend caddy`를 실행한다. 승인한 HTTPS 도메인에서 `/health`, `/api/concerts`, 로그인·대기열·예매와 CORS를 확인하고 `/actuator/health`는 404인지 확인한다. DNS와 인증서 발급은 새 환경에서 확인한다. 실패 시 이전 이미지 쌍을 복귀할 수 있는지 검증한다. Compose의 기존 데이터 볼륨을 삭제하는 명령은 앱 복귀에 사용하지 않는다.

GitHub Actions의 `develop` 테스트 자동 배포와 `main` 운영 승인 배포는 제공자별 레지스트리·인증·SSH 경로를 확정한 뒤 이 진입점에 연결한다.
