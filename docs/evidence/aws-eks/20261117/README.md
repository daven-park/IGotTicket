# AWS 검증 VM 도구 준비와 첫 원격 회귀

## 범위와 결과

사용자가 기존 서울 Ubuntu24.04 EC2를 검증에 사용하고 필요한 도구를 설치하는 범위를 수락했다.
특정 인스턴스의 SSM 실행 정책 적용을 확인한 뒤 실제 설치와 검증을 수행했다.
Mac은 Git, 파일 편집, 원격 제어, 제어 스크립트 AST 검사만 수행했다.
AWS 자격 증명, GCP 자격 증명, kubeconfig는 VM에 복사하지 않았다.

검증 소스는 `e7ce804fa97e5f7054f30e14a29daa7ca1e56279`의 추적 파일 중 AWS 후보와
검증 helper만 archive로 전달했다. gzip archive25,737바이트의 SHA256은
`4efa0a16f1433d75878dadd2b9c8198c70ca76330ae434176d81e4de82900739`다.
private task source directory에만 추출하고 기존 서비스 코드는 덮어쓰지 않았다.

| 항목 | 결과 | 근거 |
| --- | --- | --- |
| VM baseline | Linux/x86_64, 메모리 약1.86GiB, available약984MiB, disk free약23.64GiB | [숫자 baseline](runner-baseline.json) |
| 최초 도구 설치 | ensurepip 부재로 가상환경 생성에서 exit1, 전체 command exit2 | [원래 실패](tool-bootstrap-failure.json) |
| 설치 복구 | python3-venv 보완, 전용 venv에 Ansible2.19.3, 검토한 role 적용 성공 | [복구](tool-bootstrap-recovery.json) |
| Terraform/Helm | Terraform1.15.3, Helm3.18.3, archive checksum 검증 후 격리 경로 설치 | [설치 단계](tool-bootstrap-recovery.json) |
| Terraform | bootstrap/dev의 backend 없는 init/validate, fmt PASS, mock4개 PASS | [실제 회귀](validation-e7ce804.json) |
| 사전 점검 helper | 6개 PASS, skip0 | [실제 회귀](validation-e7ce804.json) |
| AWS Helm | 6개 PASS, skip0 | [실제 회귀](validation-e7ce804.json) |
| Ansible 구문 | syntax-check PASS | [실제 회귀](validation-e7ce804.json) |

단위/mock은 총16개이며 fmt, init/validate, Ansible 구문을 단위 테스트 개수에 더하지 않는다.
첫 회귀는2026-11-17T04:39:19Z에 시작해약63.809초에 완료했다.
Terraform mock과 provider 검증은 실제 AWS 자원 생성, 무료 플랜 허용 또는 quota 충족을 증명하지 않는다.
Helm render 성공도 Kubernetes admission, 이미지 pull, 앱 health, node 배치 성공을 뜻하지 않는다.

## 실패, 해결, 기록 경계

[실패 이력](failure-history.json)은 원래 실패를 후속 PASS로 덮지 않는다.
최초 Mac 제어 스크립트 생성의 중첩 dictionary 문법 오류는 AST 검사에서 발견해
원격 전송 전에 수정했다. 실제 VM에서는 venv 모듈 경로 존재 여부만으로 설치 가능성을
판정할 수 없었고, ensurepip 부재가 가상환경 생성 실패의 직접 원인이었다.

복구는 승인된 도구 범위의 python3-venv 설치 후 해당 작업이 만든 가상환경만 재생성했다.
시스템 terraform/helm 대신 `/opt/virtual-room-tools`를 사용했다. apt 설치에는
noninteractive와 needrestart list 모드를 설정해 자동 서비스 재시작을 억제했다.
이는 OS 패키지 변경이 전혀 없었다는 의미가 아니다. 실제 서비스 상태 비교는 별도 후속 점검이다.

명령 stdout/stderr는 고정 오류 분류, 단계, exit, 시간과 byte 수만 추출했다.
unit helper의 안전한 testcase 결과 외에 raw 출력, 사용자 ARN, 인스턴스 ID,
비밀번호, 토큰, 실제 state/plan은 Git에 포함하지 않았다.
SSM 명령 영수증과 private 제어 스크립트는 저장소 밖 private 디렉터리에 보관했다.

실행 VM의 승인된 도구 설치 외에 새 AWS 자원 생성, EKS/RDS 배포, 기존 AWS/GCP 자원
중지/삭제, 부하, 계정 생성, backend replica/HPA 변경, PR/push는 수행하지 않았다.

## 다음 검증과 생성 경계

후속 [lock 고정과 설정 재적용](locked-validation-and-idempotence.json)은 PASS했다.
AWS provider6.73.0, bootstrap/dev lock SHA256 동일, 두 root validate와 mock4개
재검증 PASS다. 같은4개를 반복했으므로 총 고유 테스트 수는16개로 유지한다.
Ansible 재적용은 ok8/changed0/unreachable0/failed0이었다. 원격 source의
임시 provider 디렉터리는 finally에서 제거했고 도구와 private source는 유지했다.

전후 running service raw 출력 해시는 다르다. 최초 정규화된 unit별 baseline이 없어
달라진 항목의 배타적 원인은 UNKNOWN이다. 이 사실을 전체 서비스 무변경 PASS로 바꾸지 않는다.
[후속 점검](post-check.json)은 failed service0, SSM Agent/SSH/Docker/cron/resolver의
active/running과 도구 설치 전 main 시작 시각을 확인했다. 다른 앱 HTTP health는 점검하지 않았다.

같은 운영 방식의 후속 실험에서는 transient unit과 상시 unit을 분리하고, unit별 상태와
main 시작 시각을 정규화해 전후 비교한다. 비밀값이 포함될 수 있는 raw journal/환경변수/
서비스 명령 인자를 저장하는 방식으로 관측을 보완하지 않는다.

인프라 생성 권한, 무료 플랜에서의 서비스 허용, 크레딧 적용 대상, ALB IAM/설치,
Secret 주입, 도메인/DNS와 데이터 이전 범위는 별도 남은 gate다.
[검증 후 실제 사전 점검](deployment-preflight.json)에서도 VPC DryRun은
UnauthorizedOperation이며 apply_ready=false다. 원격 검증 성공과 생성 권한은 별개다.
[AWS 구현 진입점](../../../../infra/aws/README.md)을 따른다.
