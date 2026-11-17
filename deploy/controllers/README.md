# AWS Load Balancer Controller 후보

Controller v3.6.3, chart3.6.3을 [lock](aws-load-balancer-lock.json)으로 고정했다.
공식 index의 archive SHA256, upstream IAM policy SHA256을 확인하고
원본을 Terraform IAM 디렉터리에 보존한다. 실제 설치와 ALB 생성은 아직 수행하지 않았다.
[upstream 라이선스](../../infra/aws/iam/aws-load-balancer-controller-LICENSE.txt)를 함께 보존한다.

## 소유권과 설정

Terraform이 dedicated role, policy, Pod Identity association을 관리한다.
Helm이 kube-system의 `aws-load-balancer-controller` ServiceAccount/Deployment를 관리한다.
노드 role에 Controller 정책을 붙이거나 eksctl로 같은 IAM 리소스를 중복 생성하지 않는다.
Pod Identity trust는 cluster ARN, namespace, ServiceAccount로 제한한다.

[values](aws-load-balancer-values.yaml)는 Controller1개, 작게 제한한 자원,
WAF/Shield OFF, Service mutator OFF와 ALB/NLB Gateway feature OFF 후보다.
Gateway API 대신 기존 Ingress 경로를 먼저 검증해 추가 CRD 운영 범위를 줄인다.
별도 EC2나 EKS Auto Mode/관리형 Argo 기능을 추가하지 않는다.
실제 작은 노드에서 memory, CPU credit, webhook 가용성과 Pending/OOM을 측정해야 한다.

Pod IMDS 접근이 제한되어 있으므로 clusterName, region, vpcId를 검토한 Terraform
출력에서 명시적으로 전달해야 한다. 값이 없는 상태로 자동 설치하지 않는다.
노드 자원 배치와 namespace/ServiceAccount, Pod Identity agent 확인 후 설치한다.
다운로드는 HTTPS와 lock checksum을 검증하고 mutable latest를 사용하지 않는다.

## IAM 범위와 남은 한계

upstream policy를 그대로 사용자에게 붙이지 않는다. Terraform 파생 정책은
WAF, Shield, Cognito, legacy server certificate와 capacity reservation/IP pool 변경 권한을
제외하고, resource ARN의 region/account wildcard를 대상 서울 계정으로 바꾼다.
기존 request/resource cluster tag 조건에는 정확한 cluster 이름을 추가한다.
기존 조건이 없는 statement에 비어 있는 Condition을 만들지 않는다.

Describe, 일부 Create 및 security-group/listener 변경에는 upstream의 Resource `*`가
여전히 남아 있다. 모든 동작이 이름 prefix만으로 제한됐다고 주장하지 않는다.
Controller role 이외의 provisioning 사용자에게 이 정책을 부여하지 않는다.
optional 기능 OFF는 ALB 기본비, LCU, IPv4 비용까지 없앤다는 뜻이 아니다.

## 검증과 적용 경계

원격 테스트는 pinned chart를 checksum 검증 후 render하고, 리소스와 인자만 메모리에서
점검한다. chart가 생성하는 webhook TLS Secret/private key를 포함한 raw manifest는
Git, 로그 또는 CI artifact에 저장하지 않는다. live Admission/webhook, Pod Identity
인증과 실제 target health는 설치 이후 별도 검증이다.

chart archive의 고정과 컨테이너 image digest 고정은 별개다. 현재 render는 chart의
version tag를 사용하며 실제 설치 전 image digest 확인과 고정이 남아 있다.
[원격 검증과 실패 이력](../../docs/evidence/aws-eks/controller-secret-20261117/README.md)을 따른다.

- [AWS 설치 안내](https://docs.aws.amazon.com/eks/latest/userguide/lbc-helm.html)
- [고정 Controller release](https://github.com/kubernetes-sigs/aws-load-balancer-controller/releases/tag/v3.6.3)
- [AWS 이전 진입점](../../infra/aws/README.md)
