# GKE core/game 테스트 배포와 DuckDNS 전환

2026-12-06 사용자가 core/game을 GKE 앱 Pod 두 개로 준비하고 실제 GCP 배포와 DuckDNS 연결을
요청했다. 기존 `igott.duckdns.org`를 GKE로 전환하는 것을 선택했다. AWS 서버·DB 삭제는 범위 밖이다.
새 쪽의 검증 후 DNS를 바꾸고 기존 대상은 복귀 경로로 보존한다. 사용자는 기존 AWS 서비스 데이터
이전을 선택했고 DuckDNS 로그인 완료를 알렸다. AWS 원본은 cutover 때까지 유지한다.

## 아키텍처

프로젝트 igotticket-516502, 서울의 zonal Standard cluster vr-test-gke와 worker 한 대를 사용한다.
core Deployment 한 Pod에 core Java, frontend와 Caddy를 배치하고 game Deployment 한 Pod는 독립
game Java를 실행한다. 인증·예매·대기열은 core에 유지한다. 앱 Pod는 두 개이며 PostgreSQL/Redis용
StatefulSet 데이터 Pod 한 개와 GKE 시스템 Pod는 별도다. HPA와 core replica 증가는 하지 않는다.
외부 진입점은 고정 IPv4를 쓰는 443 LoadBalancer 하나이며 Caddy가 TLS를 종료한다.

새 VPC/subnet·Pod/Service secondary range·private DNS와 전용 state bucket을 사용한다.
core/game private TLS 이름은 test.vr.internal 아래 Service ClusterIP에 연결한다. core Pod 내부
Caddy→core 연결은 같은 인증서 이름의 loopback alias를 사용한다. DB/Redis도 사설 인증서와
검증된 TLS로 연결하고 private key는 데이터 Pod에만 mount한다. core/game에는 CA/공개 trust만 준다.
테스트 node는 외부 패키지/이미지 접근에 public egress를 사용하며 Cloud NAT는 추가하지 않는다.
관리 API는 operator CIDR과 IAM으로 제한하고 앱에는 GCP credential/key를 배포하지 않는다.

## 수락 기준

| ID | 관찰 가능한 결과와 오류 경계 | 테스트/근거 |
| --- | --- | --- |
| GKE-01 | 새 Terraform root는 기존 GCE root/state와 분리한다. cluster, VPC-native ranges, Dataplane V2, Workload Identity, 최소 node SA, 고정 ingress IP와 사설 DNS를 선언한다. zonal worker 1대, core/game replica 각 1, Recreate, HPA 없음. | infra mock/validate, `deploy/gke-test/test_gke.py` |
| GKE-02 | manifest는 digest 고정 이미지와 Secret 참조만 출력하며 값은 출력하지 않는다. 명시적 project/cluster/namespace/domain/version guard를 통과해야 한다. core/game의 분리된 Service·TLS·probe와 자원 제한을 선언한다. | render/negative input 검사, 실제 server dry-run/rollout |
| GKE-03 | core/game 외에 데이터 Pod 하나와 Retain PVC를 사용한다. PostgreSQL은 서비스별 DB owner와 교차 DB 거부, TLS 검증을 유지한다. Redis는 TLS·암호·AOF를 사용한다. core의 legacy game DML을 fence하고 game만 공개 writer로 쓴다. | 합성 검증 및 실제 DB/Redis·writer 검사 |
| GKE-04 | default deny 정책에서 DNS·필요한 서비스 포트·core의 공개 ACME HTTPS만 허용한다. 외부에는 443만 노출하고 internal/actuator/metrics를 차단한다. data TLS private key는 앱에 주지 않는다. | NetworkPolicy/Secret mount 검사, HTTPS·음성 TLS/네트워크 검사 |
| GKE-05 | runtime은 Secret Manager의 고정 version에서 메모리로 읽어 K8s Secret에 주입한다. Secret/kubeconfig token/state/DB dump/명령 원문은 Git·CI artifact·채팅에 저장하지 않는다. source credential과 live token을 복사하지 않고 기존 인증을 사용한다. | 입력 guard·비밀 패턴 검사, 정제된 secret version/권한 근거 |
| GKE-06 | Cloud Scheduler OAuth가 대상 node pool을 한국시간 평일 09시 1대·18시 0대로 조정한다. 권한은 대상 GKE resource의 container.clusters.update로 제한하며 런타임 Pod에는 주지 않는다. 노드 0에서도 PVC/IP/DNS는 보존된다. | scheduler Terraform/mock, 실제 수동 trigger와 0→1 복구 검사 |
| GKE-07 | AWS 원본 writer와 자동 배포를 최종 전환 시 fence하고 원본/복귀 설정을 보존한다. 새 앱은 replica 0으로 대기한다. 공개 진입점 없이 game의 V5/V6만 초기화한 뒤 중지하는 migration 단계는 허용한다. core 전체 DB와 Redis를 암호화된 전송 경로로 옮기고, game 데이터는 전용 DB에 복원하되 core Flyway 이력을 복사하지 않는다. 역할·행·sequence·권한을 비교한 뒤 하나씩 기동한다. 재실행이 기존 PVC/DB를 초기화하지 않는다. 이전 VM 종료 일정과 AWS 자동 배포는 성공한 전환 후 중복 writer를 만들지 않도록 정리한다. | source/target 정제 비교와 재기동 근거 |
| GKE-08 | 임시 고정 IP 도메인에서 기능 검증 후 igott.duckdns.org를 새 LB IP로 전환한다. 소유 계정 로그인/토큰이 없으면 DNS 변경을 수행하지 않는다. 이전 IP를 보존하고 DNS·인증서·브라우저·로그인·예매/취소·SSE·game 검증을 완료한다. | DuckDNS 응답·DNS/TLS/HTTP 상태 근거 |

## 검증과 실행 경계

SDD → 실패 테스트 → 구현 순서를 지킨다. 운영 선언/스크립트 변경이며 앱 커버리지 gate 대상이
아니다. 무거운 이미지/컨테이너 검증은 pinned GitHub-hosted disposable runner에서 수행한다.
실제 배포에서는 사용자 승인된 새 GKE와 전환 대상에 한정해 plan/apply·권한·Secret·트래픽을 조작한다.
production 후보와 기존 legacy pipeline을 재활성화하지 않고 main/develop merge·push도 하지 않는다.

AWS 사용자 계정·암호 hash·권한과 업무 기록을 보존한다. 이미 변경된 실제 계정을 seed라는 이유로
초기화하지 않는다. 공개 기본 seed hash가 그대로인 계정만 별도 판정하며 실제 값은 출력하지 않는다.
대상은 새 JWT 키를 사용해 전환 후 재로그인이 필요할 수 있다. 원본이 새 쓰기를 수락한 뒤의 무조건적
DNS rollback은 금지하고, 장애 시 먼저 writer를 fence하고 새 데이터의 역방향 정합성을 확인한다.

기동/중지는 노드 생성·drain 시간만큼 늦을 수 있다. 노드 0에서도 cluster 관리·LB·IP·디스크 보관
비용은 남는다. GKE free tier는 자격이 맞는 billing account에 적용되며 체험 잔액을 보장하지 않는다.
실제 예약 시각의 성공과 수동 API 시험을 구분한다. 테스트 단일 node의 HA·부하 용량을 보장하지 않는다.

game readiness는 실제 ranking 계약의 필수 query(`mode=challenge&siteId=basic`)를 포함한다.
필수 query가 없는 요청의 400을 앱 장애로 판단하지 않는다. Scheduler 수동 검증 때에는 해당 job만
잠시 resume/run하고 finally에서 pause로 복구할 수 있다. 상시 예약 활성화는 최종 전환 후에 수행한다.

[GKE LoadBalancer](https://docs.cloud.google.com/kubernetes-engine/docs/concepts/service-load-balancer-parameters),
[node pool setSize](https://docs.cloud.google.com/kubernetes-engine/docs/reference/rest/v1/projects.locations.clusters.nodePools/setSize),
[Scheduler 인증](https://docs.cloud.google.com/scheduler/docs/http-target-auth),
[GKE 네트워크 정책](https://docs.cloud.google.com/kubernetes-engine/docs/how-to/network-policy),
[DuckDNS API](https://www.duckdns.org/spec.jsp)를 따른다.
