# GKE 테스트 배포

[계약](../../docs/GKE_CORE_GAME_SPEC.md)을 따른다. 기존 GCE Terraform state와 분리한
[GKE root](../../infra/gcp-gke/test/main.tf)를 사용한다. 새 앱은 기본 replica 0이며 외부 Service도 없다.
`core` Pod에는 Java·frontend·Caddy, `game` Pod에는 game Java가 들어간다. 데이터 Pod와 GKE 시스템
Pod는 앱 두 개와 별도다. core의 다중 replica/HPA를 활성화하지 않는다.

## 준비와 적용 순서

1. `test_gke.py`, Terraform fmt/validate/mock와 후보 CI의 Caddy parser를 확인한다. 실제 이미지는
   기존 [GCP 검증 release](../../docs/evidence/gcp-test-release-20261205/manifest.json)의 digest를 사용한다.
   release JSON에 project/environment 외에 cluster/namespace `vr-test-gke`와 명시적 `secret_versions`
   (`core`, `game`, `postgres`, `redis`, `data-tls`)를 넣는다. 실제 release·tfvars·kubeconfig는 `.terraform/`
   또는 ignore된 경로에 둔다. 이미지 source와 현재 선언 source를 혼동하지 않는다.
2. 현재 지원되는 GKE regular 버전과 operator `/32`를 실제 tfvars에 설정한다. backend bucket은
   `igotticket-516502-gke-test-tfstate`, prefix `gke`이며 uniform access·public access prevention·versioning을
   유지한다. 기존 GCE bucket/prefix를 재사용하지 않는다. plan의 대상/변경을 검토한 뒤 apply한다.
3. native `igotticket` gcloud profile로 정확한 cluster credentials를 별도 `KUBECONFIG`에 받는다.
   kubeconfig에는 exec auth plugin만 두고 access token·client key를 정적으로 저장하지 않는다.
4. `render.py RELEASE --host HOST`로 만든 선언에서 namespace/SA를 먼저 적용한다. 데이터 TLS는
   `vr-test-gke-data-tls`의 고정 version에 `{env:{}, files:{ca.pem,server.pem,server.key,core-trust.jks}}`
   base64 bundle로 보관한다. 인증서는 `data.test.vr.internal`을 검증하고 trust store는 기존 app CA와
   새 data CA를 포함한다. CA private key는 배포하지 않는다. core/game 기존 runtime bundle은 회전하지 않는다.
5. `secret_sync.py`에 release, SDK `gcloud.py`, `kubectl.exe` 경로를 넘긴다. 컨텍스트가 정확한지 검사한
   후 Secret Manager 고정 버전을 메모리로 읽어 immutable Secret으로 server-side apply한다.
   출력은 성공/개수뿐이다. `kubectl get secret -o yaml`, 환경 전체 출력, 원시 오류 로그 보관은 하지 않는다.
6. 비활성 앱 선언을 server dry-run 후 적용하고 data StatefulSet/PVC와 TLS를 확인한다. game의 전용 DB
   migration을 위한 제한된 private 기동은 허용한다. AWS 데이터를 확인하기 전 core는 활성화하지 않는다.

## AWS 데이터 이전과 주소 전환

사용자는 기존 AWS 업무 데이터를 선택했다. DuckDNS 로그인만으로 AWS native CLI 세션이 갱신되지는 않는다.
AWS 읽기 접근이 확인되기 전 원본 writer·자동 배포·DNS를 변경하지 않는다.

1. IAM 사용자/역할 native 인증으로 대상 EC2 태그·SSM online·실제 실행 이미지·PostgreSQL major와 Flyway
   이력을 확인한다. GCP 이미지보다 최신인 source migration이 있으면 호환성을 먼저 해결한다.
2. 기존 AWS 자동 배포 플래그, container 상태, DuckDNS 이전 IPv4/IPv6, 데이터 볼륨과 복귀 절차를
   비밀값 없이 기록한다. 실제 데이터 이동 직전에 자동 배포를 멈추고 core writer를 fence한다.
3. DB dump와 Redis AOF/RDB는 암호화된 SSH/SSM tunnel의 binary stream으로 이동한다. SSM RunCommand
   stdout, Git/CI artifact, 채팅, 일반 임시 dump 파일을 경유하지 않는다. 대상 복원 명령도 stdin으로 받는다.
   source credential을 새 Pod에 복사하지 않고 대상의 별도 DB credential을 사용한다.
4. core DB는 user hash/권한·업무 행·Flyway 이력을 보존해 복원한다. game DB는 V5/V6만 자체 초기화하고
   원본의 `practice_result`/`practice_best` 데이터와 sequence를 옮긴다. core Flyway history를 game DB로
   복사하지 않는다. core의 legacy practice DML을 fence하고 game writer만 활성화한다.
5. 역할/교차 DB 거부, TLS/음성 CA 검사, 테이블별 행·sequence와 Redis 상태를 메모리에서 비교한다.
   개인 데이터/덤프/토큰은 출력하지 않고 수치와 비교 결과만 기록한다. 재시도 때 PVC를 초기화하지 않는다.
6. 새 고정 IP의 `A-B-C-D.sslip.io`를 쓰는 선언에 `--activate --public`을 명시해 앱을 시작한다.
   임시 계정으로 로그인·예매/취소·SSE·game 사용자 소유권·writer 격리·재시작 보존을 확인한다.
7. 검증 후 Caddy host를 `igott.duckdns.org`로 바꾸고 DuckDNS 관리 화면에서 IPv4를 새 LB로 전환한다.
   기존 AAAA가 있으면 새 endpoint와 일치하도록 함께 처리한다. DNS 응답·공개 인증서·브라우저/API를
   재확인한다. target JWT 키가 다르므로 기존 사용자는 재로그인이 필요할 수 있다.
8. 수동 Scheduler OAuth API와 node 0→1 복구를 확인한 후 `schedule_enabled=true`로 적용한다.
   기존 GCE VM 예약과 AWS 자동 배포는 중복 writer를 만들지 않도록 정리하며 서버·DB는 삭제하지 않는다.

새 GKE가 실제 쓰기를 수락한 뒤에는 단순 DNS rollback을 하지 않는다. 먼저 양쪽 writer를 멈추고
새 데이터의 역방향 정합성을 확인한다. 노드 0은 PVC/IP/DNS와 LB/관리 비용을 없애지 않는다.

## 검증 구분

후보 CI는 cloud account 없이 원래 red 9건과 readiness red 1건을 재현하고 현재 unit 10건, 공통 Caddy unit 8건,
Terraform mock 3건과 Caddy 설정 2종을 검사한다. 실제 GKE admission·PVC·image pull·TLS·네트워크·데이터
이전·DNS·예약 실행은 별도 실제 근거가 필요하다. 이 문서 자체는 배포/이전 완료 증거가 아니다.
