# AWS 검증 VM 도구 준비

대상은 사용자가 승인한 기존 Ubuntu24.04 x86_64 EC2다. EKS 노드나 Mac에서 실행하지 않는다.
[설치 실패와 실제 검증](../../docs/evidence/aws-eks/20261117/README.md)을 기준으로 한다.

## 순서

처음에는 venv 모듈 디렉터리가 있었지만 ensurepip가 없어 생성에 실패했다.
Ansible을 설치할 Python 가상환경보다 먼저 python3-venv 패키지를 준비해야 한다.
SSM root 세션에서 다음을 실행하되 raw 출력을 공유하거나 저장하지 않는다.

```sh
DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=l apt-get update
DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=l apt-get install -y --no-install-recommends python3-venv
python3 -m venv /opt/virtual-room-tools/ansible-python
/opt/virtual-room-tools/ansible-python/bin/python -m pip install --disable-pip-version-check ansible-core==2.19.3
```

기존 임의 가상환경을 삭제하지 않는다. 실패 후 재생성한 대상은 이번 작업이 처음 만든
`/opt/virtual-room-tools/ansible-python`뿐이었다. apt는 OS 패키지를 변경할 수 있으므로
사용자 승인 호스트에서만 수행하며 needrestart list 모드로 자동 서비스 재시작을 억제한다.

private local inventory의 `aws_runner` 그룹에 localhost와 `ansible_connection=local`,
해당 venv의 Python interpreter를 지정하고 [playbook](aws-runner.yml)을 적용한다.
SSH inventory 후보는 [예제](inventory.example.yml)이며 실제 접속 정보를 Git에 넣지 않는다.
이 playbook은 패키지, private 검증 디렉터리, checksum이 고정된 Terraform/Helm과
전용 bin 링크만 설정하고 Docker, 앱, EKS 또는 클라우드 자격 증명을 설정하지 않는다.

## 검증

- 설치: Terraform1.15.3, Helm3.18.3, Ansible2.19.3.
- 재적용: ok8, changed0, unreachable0, failed0 확인.
- [Linux 검증기](../../scripts/aws/validate.py): Terraform mock4개, preflight6개, Helm6개와 Ansible 구문.
- 시스템 실행 파일을 덮어쓰지 않고 전용 PATH를 사용한다.
- 새 실험은 먼저 서비스별 상태와 main 시작 시각, 여유 메모리, 디스크를 정규화해 기록한다.
  전체 출력 해시만으로 변경된 서비스나 재시작 여부를 확정하지 않는다.

도구 설치 성공은 실제 EKS 생성, 앱 배포나 1000VU 수용 성공이 아니다.
