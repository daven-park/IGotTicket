# 새 GCP 데이터로 GKE·DuckDNS 서비스 전환

2026-12-07 KST 사용자가 AWS 데이터 이전을 생략하고 GCP를 바로 사용하도록 변경했다.
[이전의 기반 배포·인증 대기 기록](../gke-test-cutover-20261207/README.md)은 당시 상태로 보존한다.
현재 계약은 [GKE 명세](../../GKE_CORE_GAME_SPEC.md), 절차는 [배포 runbook](../../../deploy/gke-test/README.md)이다.

## 실제 전환 결과

- `https://igott.duckdns.org`를 새 GKE 고정 IPv4 `8.230.29.95`로 전환했다. DuckDNS 공식 HTTPS API의
  OK/UPDATED, IPv6 없음, public/local DNS와 실제 TLS socket의 GKE peer IP를 확인했다. 인증서는
  hostname과 공개 CA 검증을 통과했다. DuckDNS API token은 browser 안에서만 사용하고 출력·복사·보관하지 않았다.
- project `igotticket-516502`, Seoul zonal Standard cluster `vr-test-gke`, worker e2-standard-2 한 대다.
  core Deployment 한 Pod에 Java·frontend·Caddy, game Deployment 한 Pod에 game Java를 실행했다.
  PostgreSQL/Redis 데이터 Pod 한 개와 GKE system Pod는 별도다. core/game replica 각 1, Recreate, HPA 없음.
- 새 GCP DB를 사용한다. AWS 계정·업무 기록과 기존 GCE test 데이터를 복사하지 않았다. AWS 서버/DB/자동
  배포는 변경하지 않았다. 새 서비스에서는 회원가입부터 시작한다. 기존 원본은 보존했다.
- 공개 전 V2 seed email/hash와 정확히 같은 계정 2개를 제거하고, 공개 기본 credential 0개를 확인했다.
  core runtime 고정 version 3에 GKE 전용 JWT key를 발급했다. 기존 GCE의 pinned version 2는 유지했다.
  core legacy practice table 소유자를 관리 역할로 바꾸고 core_writer DML/sequence 권한을 회수했다.
  game 결과가 game DB에만 저장되고 core legacy 행은 0인 것을 확인했다.
- 20Gi 데이터 PVC와 10Gi Caddy PVC를 사용한다. PostgreSQL은 verify-full TLS와 역할별 DB, Redis는
  TLS·암호·AOF를 사용한다. 앱은 data private key나 GCP credential을 받지 않는다.
- 평일 09시 start·18시 stop, Asia/Seoul의 Cloud Scheduler OAuth job 두 개를 ENABLED로 적용했다.
  기존 GCE VM 예약은 분리·제거했고 VM/디스크는 보존했다. 실제 예약 시각의 미래 성공은 아직 관측 전이다.
  운영 시간 밖에는 worker 0대로 대기하며, core/game desired replica 1은 다음 node 기동 때 시작한다.

현재 시각의 worker 수와 설정, 고정 image/version은 [정제된 상태](summary.json)와 [release](release.json)를 따른다.
Production 후보와 main/develop은 변경하지 않았으며 legacy/WIF 이미지 게시 경로는 재활성화하지 않았다.

## 실제 검증

| 검사 | 결과 |
| --- | --- |
| 임시 HTTPS와 최종 DuckDNS HTTPS | 공개 CA/hostname 검증, GKE peer IP와 HTTP 200 확인 |
| 인증·접근 차단 | 새 회원가입/로그인, private/actuator/metrics 차단, 동일 origin 허용·다른 origin 거부 |
| game | private TLS core bridge, 기록 저장, 다른 사용자 소유권 분리, ranking, 전용 DB writer |
| 예매·대기열 | 공연/좌석 fixture, 예매·타인 취소 거부·정상 취소, 좌석 복구, queue snapshot/SSE/exit |
| 로그아웃 | core와 game에서 로그아웃 token 거부 |
| 브라우저 | 실제 frontend render·로그인·로그아웃, 최종 DuckDNS 페이지 render와 load error 없음 |
| 노드 1→0→1 | 두 앱 Ready 복구, 회원/game 기록·Redis logout revocation·Caddy 인증서 보존 |
| NetworkPolicy | 임시 unready Pod에서 core/game/다른 app의 허용·거부 흐름 실측, Service endpoint 오염 없이 제거 |
| 정리 | 검증 계정·game 행·공연/좌석/예매 fixture 제거, 원본 AWS 데이터 사용 없음 |

초기 CORS acceptance는 동일 origin 응답에도 ACAO header를 요구해 중단했다. 실제 동일 origin 처리를
허용하고 다른 origin의 403을 확인하도록 검사한 뒤 전체 흐름이 통과했다. 제품 코드는 변경하지 않았다.
Cold start에서 game은 DB 초기 기동과 겹쳐 1회 재시작한 뒤 Ready와 실제 기능 검증을 통과했다.
기존 GCE 예약의 첫 Terraform 제거는 policy in-use 오류로 중단됐다. VM에서 정책을 먼저 분리한 뒤
Terraform 정책 삭제와 drift 0을 확인했다. VM/디스크 삭제나 AWS 변경은 수행하지 않았다.

SDD 범위 변경을 먼저 커밋했으며 app source/image build 변경은 없다. 기존 GKE unit 10개·공통 Caddy 8개·
Terraform mock 3개·Caddy parser 2종은 [배포 코드 CI](https://github.com/daven-park/virtual_room_test/actions/runs/47668582082)에서 통과했다.
최종 문서의 링크·비밀정보 검사와 push 후 CI 결과는 저장소/보고서의 최종 확인을 따른다.

새 GCP와 AWS 데이터는 독립적이다. DNS 복귀는 새 데이터를 옮기지 않으므로 복귀 시 새 GCP 데이터도
보존하고 차이를 확인한다. 노드 0에서도 IP·LB·디스크·관리 자원은 보존된다.
