# GKE 테스트 배포

2026-12-19 [별도 dev 서버와 수동 승격 후보](../../docs/GKE_ON_DEMAND_DEV.md)는 로컬에서 검증했다. 아래 절차는 현재 배포 경로에 적용한다.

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
6. 비활성 앱 선언을 server dry-run 후 적용하고 data StatefulSet/PVC와 TLS를 확인한다. 새 GKE용 JWT key를
   core runtime의 별도 고정 version으로 발급한다. 기존 GCE pinned version은 바꾸거나 비활성화하지 않는다.
   `--activate`만 사용해 core/game을 비공개로 기동하고 각 DB의 Flyway 초기화를 확인한다.

## 새 GCP 데이터로 시작하고 주소 전환

2026-12-07 사용자가 AWS 데이터 이전을 취소했다. AWS 로그인과 source 확인 없이 새 GCP DB를 사용한다.
이전 대기 시점의 근거는 [당시 상태](../../docs/evidence/gke-test-cutover-20261207/README.md)에 보존한다.
AWS 계정·업무 기록을 복사하지 않으며 AWS 서버/DB/자동 배포는 건드리지 않는다.

1. 공개 진입점 없이 새 core DB를 초기화한다. V2 migration의 seed email/hash와 정확히 같은 계정만
   제거하고 변경된 계정은 유지한다. 값은 출력하지 않고 제거 수·남은 기본 계정 수만 확인한다.
2. core legacy practice table의 소유자를 별도 관리 역할로 바꾸고 core_writer의 INSERT/UPDATE/DELETE와
   sequence 권한을 회수한다. SELECT는 schema 검증을 위해 유지한다. game DB는 자체 V5/V6와 game_writer를
   사용한다. 실제 DML 거부와 DB 격리를 확인하고, 재실행 때 PVC/DB를 초기화하지 않는다.
3. 새 고정 IP의 `A-B-C-D.sslip.io`를 쓰는 선언에 `--activate --public`을 명시해 외부 진입점을 만든다.
   임시 계정으로 로그인·예매/취소·SSE·game 사용자 소유권·writer 격리·재시작 보존을 확인한다.
4. 검증 후 Caddy host를 `igott.duckdns.org`로 바꾸고 DuckDNS 관리 화면에서 IPv4를 새 LB로 전환한다.
   기존 AAAA가 있으면 새 endpoint와 일치하도록 함께 처리한다. DNS 응답·공개 인증서·브라우저/API를
   재확인한다. 기존 AWS 계정은 옮기지 않았으므로 GCP에서 새 회원가입을 한다.
5. 수동 Scheduler OAuth API와 node 0→1 복구를 확인한 후 `schedule_enabled=true`로 적용한다.
   기존 GCE VM 예약은 해제하고 서버·DB는 삭제하지 않는다. 운영 시간 밖에는 검증 후 노드를 0대로 한다.

DuckDNS 인증을 기다리는 동안에도 3단계 임시 주소의 기능·복구 검증이 끝나면 5단계 예약을 활성화할 수
있다. 주소 전환은 이후 독립적으로 마무리한다. 기존 GCE 예약 정책은 VM에서 먼저 분리한 다음 Terraform으로
정책을 제거한다. 정책이 연결된 채 삭제되어 in-use 오류가 나면 VM/디스크를 바꾸지 않고 이 순서를 적용한다.

새 GCP와 AWS의 데이터는 독립적이다. DNS 복귀가 새 데이터를 옮기지 않으므로 장애 복귀 때에도 새 GCP
데이터를 보존하고 차이를 확인한다. 노드 0은 PVC/IP/DNS와 LB/관리 비용을 없애지 않는다.

## 검증 구분

후보 CI는 cloud account 없이 원래 red 9건과 readiness red 1건을 재현하고 현재 unit 10건, 공통 Caddy unit 8건,
Terraform mock 3건과 Caddy 설정 2종을 검사한다. 실제 GKE admission·PVC·image pull·TLS·네트워크·데이터
이전·DNS·예약 실행은 별도 실제 근거가 필요하다. 이 문서 자체는 배포/이전 완료 증거가 아니다.

SQL 이력이 바뀌는 배포의 DB 백업·승인·복원은 [DB 변경 배포](../../docs/GKE_CICD_RUNBOOK.md#db-변경-배포)를 따른다.
