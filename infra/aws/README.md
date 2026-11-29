# AWS EKS 이전 구현·검증 진입점

현재 전체 실행 기준은 [GCP에서 AWS로 전환한 기준](../../docs/CLOUD_TRANSITION.md)을 따른다.
[테스트 앱 EC2 후보](envs/ec2-test/README.md)는 아래 EKS와 독립된 Terraform root다.
기존 준비 브랜치의 커밋을 백엔드 검증 작업과 통합했으며 원래 AWS worktree는 변경하지 않았다.
현재 EC2 앱과 아래 EKS 후보는 별개이고 실제 EKS, RDS 생성과 cloud apply는 미실행이다.
아래 날짜별 준비, 실패, 회복 기록은 그 시점 근거로 보존한다.

## 현재 상태

2026-11-17 [수락한 노드2대 구성](../../docs/AWS_EKS_MIGRATION_PLAN.md)을
`origin/develop`의 `998698006a08ca4ba11beb804cb9c44f5d3122fa`에서 분리한
`daven-park/aws-eks-low-cost`에 구현 중이다. 기존 Phase7 로컬 구현 커밋과 UI 변경을 병합하지 않았다.
계획 문서만 이관했으며 기존 GCP 선언은 변경하지 않았다.

**현재 후보는 원격 회귀를 통과했지만 실제 배포 가능한 것으로 판정하지 않았다.**
기존 Ubuntu EC2에서 Terraform init/validate와 mock4개, preflight helper6개,
AWS Helm6개, Ansible 구문을 통과했다. 재적용 changed0과 provider6.73.0 lock 고정 후
mock4개 재검증도 통과했다. [최초 실패와 회복, 실제 근거](../../docs/evidence/aws-eks/20261117/README.md)를 따른다.
실제 cloud plan/apply, 앱 배포, GitHub Actions, GitGuardian은 미실행이다.

## 파일과 역할

| 경로 | 역할 |
| --- | --- |
| [bootstrap](bootstrap/main.tf) | 별도 private/versioned/encrypted S3 state bucket, TLS 강제, 파괴 방지 |
| [dev Terraform](envs/dev/versions.tf) | S3 lockfile 사용, GCP state와 분리, 계정 allowlist |
| [네트워크](envs/dev/network.tf) | 2 AZ public node subnet + isolated DB subnet, NAT 없음 |
| [EKS/노드](envs/dev/cluster.tf) | t3.small 2대, AZ별1대, Standard CPU credit, IMDSv2/hop1, node update MINIMAL |
| [애드온](envs/dev/addons.tf) | 명시 버전 CNI/proxy/DNS/Pod Identity/EBS CSI, node role과 Pod role 분리 |
| [DB/이미지](envs/dev/data.tf) | private PostgreSQL16 Single-AZ, write-only 비밀번호, immutable ECR |
| [mock gate](envs/dev/tests/safety.tftest.hcl) | 노드 수·사양·surge/DB/API/root/AZ 안전 경계 후보 |
| [AWS chart](../../deploy/helm/virtual-room-aws/Chart.yaml) | GCP chart와 독립, backend1/Recreate, digest 필수, Redis AOF/PVC |
| [Argo 자원 후보](../../deploy/argocd/values-aws-dev.yaml) | 직접 설치, 외부 관리 UI 미공개, 작게 제한한 자원 |
| [Ansible](../ansible/aws-runner.yml) | Ubuntu/Debian x86 검증 VM baseline, 검증된 checksum의 고정 Terraform/Helm |
| [preflight](../../scripts/aws/preflight.py) | 인증/플랜 읽기와 VPC DryRun, 고정 오류·시간/코드만 출력 |
| [원격 검증기](../../scripts/aws/validate.py) | Linux에서 backend 없는 init/validate/mock·안전한 단위/Helm 회귀·Ansible 구문 |
| [원격 실행 권한 후보](iam/validation-runner-policy.template.json) | 특정 EC2와 AWS-RunShellScript만 허용하는 미적용 템플릿 |

### 관측/실패 이력

| 단계 | 관측 | 판정·후속 |
| --- | --- | --- |
| 사용자 인증 | IAM 사용자 인증과 EC2/EKS 읽기 성공 | root가 아닌 신원 확인. 자원 ID/ARN/자격 증명 원문 미보관 |
| 무료 플랜 | FREE/ACTIVE, 잔액146.09USD, 종료2026-12-02T06:19:37Z | 서비스 생성 허용·개별 EKS 크레딧 적용은 UNKNOWN |
| 생성 권한 | VPC create DryRun의 UnauthorizedOperation | 실제 생성0. ReadOnlyAccess를 생성 권한으로 해석하지 않음 |
| 원격 경로 | 기존 GCP runner 접근 미확인, AWS SSM Online Ubuntu24.04 EC21개 | 사용자가 해당 AWS VM 검증 사용을 수락. 최초 SendCommand는 AccessDeniedException으로 거부. 정책 추가 후 후속 명령 실행과 결과 조회 PASS, 명령 exit0. 이후 도구 준비와 원격 회귀는 아래 후속 완료 기록 참조 |
| 최초 HCL 정적 검사 | bootstrap 중첩 블록을 한 줄로 작성해 parser 거부 | 블록 줄바꿈 수정 후 fmt/파싱 PASS. provider validate와 구분 |
| 원격 회귀/CI | 원격 단위/mock16개 PASS, skip0. CI는 미실행 | [실제 근거](../../docs/evidence/aws-eks/20261117/README.md). 첫 설치 FAIL과 복구 PASS를 구분 |

preflight 최초 실제 조회는2026-11-17T03:42:28Z에 시작했고 identity0.813초,
account plan1.427초, VPC DryRun0.795초였다. 최종 exit2/apply_ready=false를 보존한다.
원시 stderr/응답/ARN/계정 ID는 저장하지 않았고, 조회 성공을 배포 성공으로 바꾸지 않았다.

추가 읽기에서 EKS1.35 STANDARD_SUPPORT, AL2023 릴리스와 애드온 기본 호환 버전,
db.t4g.micro에서 주문 가능한 PostgreSQL16 버전, 서울4개 AZ와 Standard On-Demand
vCPU quota64를 확인했다. [소프트웨어 버전 후보](envs/dev/release-pins.json)는
조회 근거이며 실제 생성/Pod 호환성 검증이 아니다. 기존 실행 EC2의2vCPU와 신규 노드4vCPU
외의 전체 리소스를 산정한 결과가 아니며, 다른 quota와 서비스 허용 조건도 남아 있다.
최초 병렬 AZ 조회1건은 실패했고 단독 조회와 동일 filter 재조회는 PASS했다.
최초 오류의 원문을 보관하지 않아 하위 원인은 UNKNOWN이며 quota 문제로 단정하지 않는다.

## 배치·비용 gate

노드별2GiB에는 OS/kubelet 예약량이 포함된다. 두 노드에서 아래 요청량 외에도
VPC CNI/kube-proxy/Pod Identity/EBS node DaemonSet, CoreDNS/CSI controller,
LB controller, metrics-server와 rollout 여유가 필요하다.

| 후보 요청량 | CPU | memory |
| --- | ---: | ---: |
| backend1 | 250m | 512Mi |
| frontend1 | 25m | 32Mi |
| 앱 Redis1 | 50m | 128Mi |
| Argo controller/repo/server/전용Redis | 275m | 480Mi |
| 위 소계 | 600m | 1152Mi |

이 소계는 전체 자원 합계나 배치 성공 판정이 아니다. 실제 node allocatable/Pod 상한,
노드별 배치와 limit overcommit, CPUCreditBalance·throttle, 가용 메모리를 측정한다.
초기 노드가 Standard credit0으로 시작할 수 있어 배포 지연을 관측한다.
필수 Pod Pending/OOM/restart 또는 여유 부족이면 앱 부하를 시작하지 않는다.
backend Recreate이므로 잠깐 중단 가능하며, Redis PVC가 한 AZ에 묶여 HA가 아니다.
MINIMAL node update는 증설 대신 기존 노드를 먼저 종료하므로 교체 중에는 노드가1대로
줄 수 있다. 정상 수량2대와 상시2대 보장을 구분하고 node group 두 개를 동시에 갱신하지 않는다.

Redis maxmemory는128mb, noeviction, 컨테이너 limit256Mi 후보로 이전 GCP1GB와 다르다.
AOF rewrite/재생 시 추가 메모리, maxmemory 도달 시 write 거부와 데이터 복구를 검증한다.
따라서 GCP 성능/용량 결과를 그대로 AWS 성과로 재사용하지 않는다.
RDS Hikari minimumIdle2도 기존값5와 다르며 maximumPoolSize10은 유지한다.
JVM heap128~384Mi·컨테이너768Mi 후보 역시 실제 non-heap 여유를 검증한다.

ECR lifecycle은 untagged7일만 정리하며, tagged 이미지가 늘면2GB 예산을 넘을 수 있다.
추가 삭제 정책은 rollback에 필요한 digest 보존 검토 후 적용한다.
CloudWatch3일 보존도 로그량 상한이 아니다. 수집량/일일 비용을 보고 verbosity를 조절한다.
S3 state·Retain Redis 볼륨·DB 최종 snapshot은 철거 후 비용이 남을 수 있으므로 별도 점검한다.

## 원격 검증 순서

1. 기존 SSM Online VM 사용 범위와 좁은 SSM 실행 권한을 확인한다.
   권한 템플릿은 임의 계정 전체 EC2를 대상으로 만들지 않는다. 이 권한은 대상 VM에서
   root shell 실행이 가능하므로 해당 검증 호스트만 지정한다. 템플릿 자체는 적용하지 않았다.
2. 기존 서비스/포트/디스크를 읽고 baseline을 남긴다. 검토한 Ansible을 적용하기 전에
   사용자 도구 설치 범위를 확인한다. 시스템 기존 terraform/helm을 덮어쓰지 않는다.
3. 새로운 commit의 추적 파일만 archive로 전달하고 private 임시 디렉터리에 푼다.
   `.aws`/`.config/gcloud`/kubeconfig/실제 tfvars/state/토큰은 복사하지 않는다.
4. 검증 VM에서 PATH에 `/opt/virtual-room-tools/bin`을 추가하고 실행한다.

   ```sh
   python3 scripts/aws/validate.py
   ```

   Terraform backend는 비활성화하고 mock_provider만 사용한다. 실제 AWS plan/apply는 없다.
   helper6개, Helm6개, Terraform mock4개와 Ansible 구문을 각각 판정한다.
   raw 출력은 버리고 단계·exit·시간·byte 수와 안전한 단위 결과만 남긴다.
   테스트 실패 시 세부 원인을 확인할 진단은 입력이 합성 값뿐인 동일 검증 경계에서 조사하고,
   실제 자격 증명/plan/SQL을 포함한 raw 파일을 fallback으로 보관하지 않는다.
5. 최초 실패·원인·수정·동일 조건 재검증을 기록하고 Linux provider lock/checksum을 회수한다.
   현재 provider lock은6.73.0으로 고정했고 원격 회귀 결과는 최신 검증 근거를 따른다. CI는 아직 미실행이다.

## 생성 전에 반드시 채울 항목

- 무료 플랜에서 EKS·노드·RDS·ALB의 생성 허용, 크레딧 적용 서비스, 정확한 운영 종료 시각.
  과거16일 계산을 근거로 무료 플랜 종료 이후 자원 접근을 보장하지 않는다.
- 검증된 EKS minor, AL2023 release, addon 버전과 실제 지원 AZ2개.
  기본값으로 latest/extended 지원 버전을 선택하지 않는다.
- Terraform provisioning 권한: 현재 ReadOnlyAccess에 없는 생성·PassRole 권한을
  이번 자원 prefix/태그·역할만 대상으로 별도 설계한다. AdministratorAccess를 자동 부여하지 않는다.
- ALB controller 고정 chart/이미지·전용 Pod IAM 정책/association과 metrics-server 설치.
  Controller IAM/Pod Identity와 고정 chart 후보는 추가했다. 실제 Controller/ALB 설치는 없고 app chart Ingress는 기본 OFF다.
- Parameter Store→Kubernetes Secret 안전 주입, RDS CA bundle 검증/ConfigMap과
  DB 비밀번호 안전 주입/보관. Terraform ephemeral password_wo는 값 자체를 state에 저장하지 않지만
  실행 환경/로그 보안까지 보장하지 않는다. 비밀번호는 명령 인자로 전달하지 않는다.
- 새 AWS 이미지 게시/스캔/digest, frontend 빌드 시 same-origin API 경로 확인,
  신규 Argo AppProject/Application의 source revision·수동 첫 Sync·rollback 범위.
- public HTTPS를 위한 사용자 도메인/DNS·ACM certificate. 도메인 없는 후보는
  포트포워딩 smoke까지만 진행하고 로그인 토큰을 공개 HTTP로 전송하지 않는다.
- 기존 데이터 이전 또는 신규 테스트 데이터 여부와 백업/복구·정합성 검증.
- 예산/종료 알림, 사용자 확인 가능한 실제 전체 plan/생성 목록, baseline와 복구 gate.

AWS CLI 로그인 세션을 Terraform SDK가 직접 읽지 못하면 **동일 로컬 호스트에서만**
별도 credential_process 프로파일이 기존 로그인 프로파일을 참조하도록 한다.
`aws configure export-credentials`를 터미널에 직접 출력하거나 VM에 복사하지 않는다.
원격 실제 provisioning을 택하면 해당 VM 전용 IAM role과 범위부터 별도 검토한다.

이 목록 완료 전에는 apply_ready가 아니다. PR/push·UI 변경·GCP 환경 전환/철거·실제 부하·
backend 다중 replica·HPA는 자동 수행하지 않는다.

## 2026-11-17 SSM 권한 적용 후 확인

사용자가 `VirtualRoomValidationRunner` 인라인 정책을 추가한 뒤 정책 읽기,
`ssm:SendCommand`, `ssm:GetCommandInvocation`을 실제 검증했다.
read-only baseline 명령은 Success/exit0, stderr0바이트였다. Linux/x86_64와 Python은
확인됐고 Terraform, Helm, Ansible은 PATH에서 발견되지 않았다. 최초 AccessDenied를
보존하며 후속 접근 복구와 실제 테스트 성공을 구분한다. 이번 점검은 조회만 수행했고
이 권한 점검 당시 패키지 설치, 자원 생성, 서비스 변경, 원격 회귀는 미실행이었다.
그 뒤 수행한 도구 준비와 원격 검증은 다음 완료 기록으로 구분한다. 노드 생성 권한과 무료 플랜 서비스 허용은 별도 미확정이다.

## 2026-11-17 도구 준비와 원격 회귀 완료

승인한 EC2에서 python3-venv 부재를 보완하고 격리된 Ansible2.19.3, Terraform1.15.3,
Helm3.18.3을 설치했다. [원래 실패, 복구와16개 회귀](../../docs/evidence/aws-eks/20261117/README.md)를 기록했다.
Ansible 두 번째 적용은 ok8/changed0/unreachable0/failed0이었다. bootstrap/dev의
AWS provider6.73.0 lock SHA256을 회수하고 같은 lock으로 validate와 mock4개를 다시 통과했다.
검증 source의 임시 provider 디렉터리는 제거했다. 추적 소스와 승인한 도구는 재사용을 위해 유지한다.

전체 running service 출력의 전후 해시는 달라졌다. 처음에 정규화된 per-service baseline을
보관하지 않아 달라진 항목의 배타적 원인은 UNKNOWN이며 전체 서비스 무변경을 인증하지 않는다.
후속 점검에서 failed service0, SSM Agent/SSH/Docker/cron/resolver의 active 상태와
도구 준비 이전 main 시작 시각을 확인했다. 실제 앱 HTTP health는 이번 검증 범위가 아니다.
다음은 ALB controller IAM, Secret 주입과 생성 권한의 검토 가능한 구성을 채우고
무료 플랜 허용, 크레딧 적용, 도메인과 데이터 이전 조건을 확인하는 단계다. 실제 생성과 부하는 아직 없다.

## 2026-11-17 Controller 권한과 runtime Secret 후보 검증

[Controller 계약](../../deploy/controllers/README.md), [Secret 주입 계약](../../scripts/aws/RUNTIME_SECRET.md)을 추가했다.
Controller는 dedicated Pod Identity와 upstream 파생 IAM 정책을 사용하고 선택하지 않은
WAF/Shield/용량 예약 변경 권한을 제외했다. runtime-read 정책은 정확한 SSM parameter
한 개의 GetParameter만 허용하며 기존 사용자나 backend/node에 자동 연결하지 않는다.
Secret 주입은 기본 check, 명시한 apply만 쓰기, 버전 고정과 resourceVersion 비교를 사용한다.
실제 비밀값은 파일/인자/보고서에 넣지 않고, write 응답 유실은 UNKNOWN으로 남긴다.

[실제 원격 회귀와 최초 실패/수정](../../docs/evidence/aws-eks/controller-secret-20261117/README.md)을 기록했다.
mock ARN 시점, chart의 webhook 제어 지점에 맞게 fixture를 수정했고 failed helper 보고서를
정리 전에 보존하도록 검증기도 보완했다. 실제 IAM 생성, Controller 설치, parameter 읽기와
Secret 쓰기는 미실행이다. source tree/archive 근거와 미확정 live 조건을 분리한다.
다음은 metrics/Argo 선언과 이미지 준비, provisioning 권한/플랜 조건과 실제 plan 검토다.
