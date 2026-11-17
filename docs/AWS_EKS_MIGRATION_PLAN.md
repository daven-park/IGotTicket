# AWS EKS 비용 절감 이전 계획

현재 AWS EC2 실행과 EKS 후보의 차이, 기존 GCP 수행 이력 보존과 작업 진입점은
[클라우드 전환 기준](CLOUD_TRANSITION.md)을 먼저 따른다.
아래 가격과 잔액, 권한, 서비스 가정은 해당 조회 시점의 기록이며 실제 생성 전 다시 확인한다.
현재 검증용 EC2 권한이 추가됐더라도 EKS, RDS, ALB provisioning 완료나 권한 확보를 뜻하지 않는다.

## 현재 결정과 상태 — 2026-11-17

사용자는 EKS 이전, 최소 노드 2대, 낮은 사양과 서비스 대체를 통한 비용 절감,
진행·실패·복구의 상세 기록을 요청했다. 이 문서는 구축 후보이며 AWS 배포 완료 기록이 아니다.
2026-11-17 사용자가 구체 구축안을 수락해 독립 AWS 워크트리에서 구현을 시작했다.
검토 가능한 plan과 필요한 권한·플랜 조건을 확인한 뒤 생성한다.
기존 GCP 환경·production·Phase 7 종료 기록과 UI 전용 워크트리는 변경하지 않는다.

CLI 프로파일 `buschanny`의 IAM 사용자 `buschanny-dev` 인증과 서울 EC2/EKS 읽기를 확인했다.
Free Tier API 조회에서 FREE/ACTIVE, 잔여 USD 146.09, 무료 플랜 종료 예정
2026-12-02T06:19:37Z를 확인했다. 이는 개별 크레딧 만료일 증명이 아니다.
서울 EC2는 실행 중 t3.small 1대와 중지된 3대이며 EKS 클러스터는 0개였다.
전체 리전·전체 서비스 비용 조사는 미완료다. 계정 ID·ARN·인증정보 원문은 기록하지 않는다.
EKS/선택 서비스의 무료 플랜 생성 허용 및 개별 크레딧 적용 대상은 아직 미확정이다.
사용자 요청의 16일 예산 계산은 실제 종료일까지의 사용 가능 시간을 보장하지 않는다.

## 제안 구성

| 구성요소 | 후보 | 선택 이유·제약 |
| --- | --- | --- |
| EKS | 서울, 표준 지원 버전, Auto Mode OFF | 클러스터 1개, 별도 유료 EKS Capabilities 없음 |
| 노드 | t3.small 2대, 각 2 vCPU/2GiB, 서로 다른 AZ | 각 AZ에 고정 1대인 소규모 node group 2개, min/desired/max=1, 총 정상 노드 2대. 업데이트 중 임시 증설도 별도 확인 |
| CPU credit | Standard 후보 | 초과 credit 결제 방지, credit 소진 시 CPU 제한 관측. 작은 사양의 성능 한계를 숨기지 않음 |
| 앱 | backend 1 Pod, frontend 1 Pod | 노드 2대는 앱 다중 Pod 안전성 gate 해제가 아님. HPA/CA OFF |
| DB | RDS PostgreSQL 16, db.t4g.micro, Single-AZ, gp3 20GiB | DB를 작은 노드 메모리와 분리. private DB, 자동 백업, PITR/보존 비용 확인 |
| Redis | EKS 내부 단일 Redis StatefulSet, gp3 10GiB | ElastiCache 고정비 절감. 기존 Redis/Lua/TTL/noeviction 의미를 먼저 유지. AOF·백업/복구를 검증 |
| 네트워크 | 별도 VPC, 2 AZ public node subnet, private DB subnet | NAT Gateway 없음. 노드 public IPv4 2개, DB/Redis 직접 인터넷 노출 금지. API private 접근과 제한된 admin CIDR |
| 외부 접속 | ALB 1개, AWS Load Balancer Controller | frontend/API 공유, 관리 도구는 외부 공개하지 않음 |
| GitOps | Helm + 자체 설치 Argo CD | 기존 GitOps 흐름 재사용, GCP 전용 리소스 조건 분리 |
| 이미지 | ECR private, digest 고정 | 이미지 lifecycle 정책으로 오래된 이미지 저장량 제한 |
| 비밀값 | Parameter Store Standard SecureString | 표준 throughput, AWS 관리 KMS key 후보. 자동 Secret 동기화는 별도 구현/권한 필요 |
| 관측 | 기본 지표·metrics-server·용량 제한 로그 | 대형 Prometheus/Grafana 상시 설치와 무제한 debug 로그 제외. 로그 예산과 보존 기간 명시 |
| 상태·백업 | 별도 S3 Terraform state와 정제 근거/백업 | GCP state와 분리. state/DB dump는 private, Git·공개 artifact 금지 |
| Ansible | 기존 실행 호스트의 도구·운영 환경 설정 | 전용 상시 제어 서버 없음. EKS 노드 OS를 직접 변경하지 않음 |

두 노드의 합계 메모리 4GiB를 모두 앱이 사용할 수 없다. kubelet/OS/VPC CNI/CoreDNS,
EBS CSI, Pod Identity 또는 IRSA, LB controller, Argo CD의 요청량과 노드별 allocatable,
Pod IP 상한, PVC AZ 제약, 배포 교체 여유를 포함한 배치 검증 전에는 적합 판정을 내리지 않는다.
Redis EBS는 AZ에 종속되므로 다른 AZ 즉시 복구와 데이터 HA를 보장하지 않는다.
backend 1개·Redis 1개·Single-AZ DB이므로 전체 서비스 HA라고 표현하지 않는다.
2GiB 노드가 부족하면 Pending/OOM 원인을 기록하고 구성 조정을 제안하며 자동 증설하지 않는다.
기존 진단 도구에 linux/amd64 고정 경로가 있어 노드는 x86부터 검토한다.
ARM 전환·Valkey 전환은 이미지/명령 호환성 검증 전 비용만으로 적용하지 않는다.

## 비용 가정과 계산

2026-11-17 AWS Pricing API에서 regionCode=ap-northeast-2, OnDemand를 조회했다.
EC2는 Linux/Shared/preInstalledSw=NA/capacitystatus=Used 조건이다.
RDS는 PostgreSQL/Single-AZ의 실행 요금이며 예약 미사용 용량 항목은 중복 합산하지 않았다.
Redis extended support 요금도 기본 node 요금과 구분했다.
월 730시간, 16일 384시간, USD, 세금·크레딧 차감 전 견적이다.

| 항목 | 단가/가정 | 월 | 16일 |
| --- | --- | ---: | ---: |
| EKS control plane | $0.10/h | 73.00 | 38.40 |
| EC2 t3.small 2대 | 2 × $0.026/h | 37.96 | 19.97 |
| 노드 gp3 40GB | $0.0912/GB-month | 3.65 | 1.92 |
| 노드 public IPv4 2개 | 2 × $0.005/h | 7.30 | 3.84 |
| RDS db.t4g.micro | $0.025/h | 18.25 | 9.60 |
| RDS gp3 20GB | $0.131/GB-month | 2.62 | 1.38 |
| Redis gp3 10GB | $0.0912/GB-month | 0.91 | 0.48 |
| ALB 1개 | $0.0225/h | 16.43 | 8.64 |
| ALB public IPv4 최소 2개 | 2 × $0.005/h | 7.30 | 3.84 |
| ALB LCU | 평균 0~1 × $0.008/h | 0~5.84 | 0~3.07 |
| ECR | 이미지 2GB × $0.10 | 0.20 | 약 0.11 |
| S3 | 소량 state 저장 예산, 백업 별도 | 약 0.05 | 약 0.03 |
| CloudWatch | 사용량 실측 전 예산 가정 | 1~5 | 약 0.53~2.63 |
| **합계** | 반올림 전 합산 | **약 169~179** | **약 89~94** |

표준 Parameter Store 저장/API는 표준 throughput 조건에서 추가 요금이 없지만,
KMS 호출·백업·전송은 별도다. NAT Gateway 1개와 IPv4는 기본 약 $46.72/월이어서 제외한다.
자체 Redis 대신 cache.t4g.small Redis($0.047/h)를 쓰면 Redis 디스크 차액 반영 후
약 $33.40/월이 추가된다. t3.medium으로 노드 2대를 모두 바꾸면 약 $37.96/월 추가된다.

계정의 기존 running EC2, 중지 EC2의 EBS/잔존 EIP, 다른 리전 자원, GCP 비용,
이전 중 중복 운영·데이터 반출, 별도 부하 VM, CPU/KMS/백업/대량 로그/추가 IPv4,
세금과 환율은 합계에 포함하지 않았다. 140달러 전체를 신규 환경만의 가용 예산으로 보지 않는다.
비용 알림은 실시간 강제 상한이 아니다. 실제 생성 직전 가격·잔액·기한을 새로 조회한다.

공식 자료:
- [EKS](https://aws.amazon.com/eks/pricing/)
- [EC2 온디맨드](https://aws.amazon.com/ec2/pricing/on-demand/)
- [EBS](https://aws.amazon.com/ebs/pricing/)
- [RDS PostgreSQL](https://aws.amazon.com/rds/postgresql/pricing/)
- [ElastiCache](https://aws.amazon.com/elasticache/pricing/)
- [ALB](https://aws.amazon.com/elasticloadbalancing/pricing/)
- [VPC](https://aws.amazon.com/vpc/pricing/)
- [Parameter Store](https://aws.amazon.com/systems-manager/pricing/)
- [무료 플랜](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier-plans.html)
- [CPU credit](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/burstable-credits-baseline-concepts.html)

## 구현·검증 순서

1. 구축안 수락, 무료 플랜 서비스 허용/크레딧 적용 대상·최종 종료 시각 확인.
   현재 읽기 권한과 생성에 필요한 IAM 권한을 구분하고 최소 권한 차이를 검토한다.
   Organizations 생성/유료 전환은 자동 실행하지 않는다.
2. UI 워크트리와 독립된 최신 develop 기반 AWS 워크트리에서 구현한다.
   Terraform AWS state/bootstrap·네트워크·노드 2대·DB, Ansible 실행 환경,
   AWS Helm values/Argo Application을 작은 작업 단위로 나눈다. 기존 Phase7 로컬 커밋을 혼합하지 않는다.
3. 노드별 메모리/CPU/Pod IP와 전체 manifest 배치 표를 작성한다.
   실제 빌드·테스트는 기존 VM 우선 정책을 따른다. Mac에서 무거운 테스트로 대체하지 않는다.
4. Helm에서 GCE Ingress/NEG/BackendConfig/PodMonitoring의 AWS 조건을 분리하고
   GCP 회귀를 확인한다. tracing/과거 보존 nonce·Pod UID·Secret을 새 환경에 그대로 복사하지 않는다.
5. Terraform 정적 검사/VM mock·Helm 렌더링·시크릿 검사, plan의 전체 생성 목록과 견적 검토 후 적용한다.
   초기 앱 replica 1, HPA/CA OFF와 GCP 무변경을 검증한다.
6. RDS/Redis 연결·백업·복구·보안·GitOps 동기화·노드별 자원을 확인한다.
   데이터 이전 범위는 기존 데이터 복사 또는 새 테스트 데이터 중 사용자 결정을 받는다.
   Redis 임시 대기열의 live 상태를 무작정 복사하거나 전체 DB를 초기화하지 않는다.
7. 먼저 idle/smoke를 검증하고 부하 실행은 별도 현재 조건·중단/복구 gate를 준비한다.
   Phase7 종료를 취소하거나 과거 1000VU 성과를 AWS 성과로 옮겨 쓰지 않는다.
8. 사용 기간 종료 전 백업/복구 가능성·근거 보존을 확인하고 실제 철거 목록을 검토한다.
   클러스터/ALB/볼륨/DB/백업/IPv4 등 잔존 비용을 따로 확인한다. 자동 철거는 미설정이다.

## 기록과 중단 기준

각 작업은 UTC 시각, source revision, 실행 위치, 자원 종류/수량, 변경 전후,
검증 결과(PASS/FAIL/UNKNOWN), 고정 오류 코드·경과 시간, 원인과 가설, 복구 결과,
관측 누락, 당시 비용/잔액, 다음 조치를 기록한다.
권한 부족·무료 플랜 거절·할당량·이미지 호환·Pending·OOM/restart·메모리/CPU credit·
DB/Redis 연결·로그 수집 실패를 별도 분류한다. 원시 오류 문자열·환경변수·SQL·JWT·
Secret·Terraform plan/state 원문은 Git/채팅에 남기지 않는다.
OOM/restart, 반복 Pending, 관측 누락, 백업/복구 실패 또는 승인 범위를 넘는 생성/비용이
발생하면 추가 배포/부하를 멈추고 실패 근거와 별도 복구 결과를 남긴다.
관측·저장 상한의 수치는 구현 전에 명시하며, 테스트 실패를 삭제하거나 성공으로 덮지 않는다.
PR/push·기존 AWS 자원 중지/삭제·GCP 전환/철거는 이 계획의 준비 작업에 포함하지 않는다.
