# GCP 테스트 VM 배포 결과 — 2026-12-05

사용자의 실제 테스트 배포 요청에 따라 `igotticket-516502`의 `vr-test-app`에 배포했다.
최종 상태는 운영 시간 밖 수동 중지인 **TERMINATED**다. 삭제한 상태가 아니다.
2026-12-05 한국시간 13:31:32에 중지했으며 디스크·고정 IP·데이터·일정은 보존했다.
접속 주소는 **https://34-47-64-232.sslip.io**이며 VM 중지 중에는 접속할 수 없다.
다음 예정 기동은 **2026-12-07 월요일 09시(Asia/Seoul)**다.

## 실제 배치와 소유권

| 항목 | 확인한 결과 |
| --- | --- |
| VM | asia-northeast3-a, e2-standard-2, 2 vCPU/8 GiB, Ubuntu 24.04 amd64 v20261130 |
| 디스크·주소 | 50 GiB pd-balanced, 10.20.0.10, 예약 IPv4 34.47.64.232, 삭제 방지 ON |
| 네트워크 | vr-test VPC/subnet, public 443, IAP 소스의 22, test.vr.internal 사설 DNS |
| 운영 일정 | vr-test-hours 연결, 한국시간 평일 09시 시작·18시 중지 |
| 앱 | core/catalog/game/frontend/edge/postgres/redis 일곱 컨테이너, 모두 unless-stopped |
| 이미지 | [실제 digest manifest](manifest.json)의 일곱 이미지와 VM 설정 7/7 일치 |
| 상태 저장 | 비공개·uniform access·버전 관리·public access prevention을 적용한 테스트 GCS bucket, placement prefix |
| 데이터 | 이 VM에서 처음 생성한 DB 세 개와 Redis 영속 볼륨. 기존 실데이터 이전 없음 |

앱 root Terraform은 네트워크·VM·주소·방화벽·DNS·일정 9개를 생성했다. 삭제·교체는 없었다.
적용 후 실제 plan은 exit 0, 변경 없음이었다. API 9개, state bucket, 테스트 runtime/publisher SA,
registry, exact runtime secret 5개, WIF와 최소 예약 역할은 별도 bootstrap 작업으로 준비했다.
bootstrap 자원은 앱 root의 destroy 범위에 포함되지 않는다.

## 소스와 검증

이미지는 후보 브랜치의 `fed35a985087a10c15753f5559e9f5b8f9b30be7`에서 빌드·게시했다.
관리 스크립트는 `1bc230a935b370b8030b1554a4cd95cb822943cd`다.
develop 매핑의 테스트 환경에 후보 소스를 배포했으며 develop/main에 merge/push하지 않았다.
production root와 기존 AWS, 과거 GCP 프로젝트는 변경하지 않았다.

- [이미지 게시 47475864773](https://github.com/daven-park/virtual_room_test/actions/runs/47475864773): pinned GitHub-hosted runner에서 앱 네 개와 data 이미지 두 개를 준비했다. Caddy는 upstream manifest digest를 유지해 mirror하고 다시 검증했다.
- [배포 도구 검증 47478333922](https://github.com/daven-park/virtual_room_test/actions/runs/47478333922): placement unit 26개, Terraform fmt/세 디렉터리 init·validate/plan-only mock 10개, 기존 Compose parser 8개, 합성 PG/Redis 재시작·인증, Ansible syntax 통과.
- 실제 Ansible 실행은 ok 10, changed 6, unreachable 0, failed 0이었다. 실제 Compose config, Caddy validate, pull과 up도 통과했다.
- [정제한 수치와 판정](summary.json)에 실제 HTTP/기동 결과를 기록했다. 원시 응답·토큰·암호·인증 오류는 저장하지 않았다.

초기 LIVE 스펙 `0a703ea` → 테스트 `1e4fa0c`에서 새 기능 부재로 6 error → 구현 `5b4090a` 순서다.
Redis의 컨테이너 권한 전환 뒤 설정 파일 읽기를 검증한 테스트가 먼저 실패했고 수정 후 통과했다.
최초 게시 workflow `47475595946`은 job env의 runner context 위치 오류로 실행되지 않았다.
Actionlint 1.7.12로 기존 오류를 재현한 뒤 step env로 옮긴 fed35a9에서 게시를 완료했다.
LIVE-06 스펙 `d83e310` → 테스트 `2688ab8`의 7개 실패/subcase → 구현 `1bc230a`에서 26개 통과다.
앱 production 소스를 변경하지 않아 이번 작업의 앱 커버리지는 측정하지 않았다.

## 실제 수락 결과

공개 HTTPS 인증서 체인과 TLS 1.3을 검증했다. 인증서 유효기간은 2027-03-05 03:04:39 UTC까지이며
Caddy가 443 TLS-ALPN으로 갱신한다. HTTP 80을 열지 않았다. 콘서트 목록·연습 화면을 Orca 브라우저에서
확인했고, 최초 기동/재기동 중 일시적인 API 502 이후 준비 완료 시 API 200을 확인했다.

합성 계정으로 회원가입·로그인, game의 사설 TLS core bridge, 점수 저장·본인 기록·다른 사용자 기록
분리·랭킹을 확인했다. 합성 공연으로 대기열 진입·snapshot·SSE, 예매 생성·본인 취소·좌석 복구와
다른 사용자 취소 거부를 확인했다. 다른 사용자 취소는 현재 코드 계약의 HTTP 401이다.
첫 검증의 403 기대값을 바로잡아 재실행했으며, 중단된 첫 검증의 합성 예매 한 건도 취소했다.
로그아웃 후 동일 토큰으로 core identity/game 쓰기 접근이 거부됐다.

실제 VM stop/start 후 일곱 컨테이너와 HTTPS가 자동 복구됐고 PostgreSQL의 game 기록과 Redis의
로그아웃 취소 상태를 확인했다. catalog만 중지했을 때 catalog 502, core/game 200이었으며 다시 기동해
catalog 200 복구를 확인했다. VM 자체 장애는 모든 서비스를 함께 중단한다.

실제 앱과 같은 Docker service 주소에서 DB owner의 권한 제한 3건, 다른 DB 연결 거부 6건,
잘못된 암호 거부 3건을 확인했다. localhost trust 경로는 암호 검증 근거로 사용하지 않았다.
Redis 익명 접근 거부와 인증 PING을 확인했다. 사설 TLS 정상 3건, 신뢰하지 않는 CA 거부 3건,
잘못된 hostname 거부 3건을 확인했다. 공개 internal/management GET·OPTIONS 10건은 404였고
catalog 브라우저 CORS를 확인했다. 외부 TCP 22/80/8080/5432/6379는 접속되지 않았다.

core의 기존 game 테이블 두 개가 빈 상태임을 확인하고 core_writer의 DML 권한을 회수했다.
INSERT/UPDATE/DELETE 거부 6건을 확인했고, 독립 game_writer의 새 저장은 성공했다.
실데이터 cutover·기존 기록의 restore/reconciliation을 수행한 것은 아니다.

## 비밀값과 권한 마감

기본 Flyway V2가 학습용 계정도 생성하는 것을 실제 공개 기동 후 최종 점검에서 확인했다.
해당 seed 계정 두 개의 암호를 VM 안에서 생성한 무작위 값의 bcrypt hash로 교체하고 USER로 제한했다.
남은 ADMIN 계정은 0개다. 기본 계정 로그인 정보는 제공하지 않으며 새 사용자는 회원가입으로 시작한다.
노출됐을 수 있는 기존 토큰을 무효화하려고 core JWT 키를 교체했다. 교체 전 토큰의 401과 교체 후
새 로그인·game 저장 성공을 확인했다. 외부 접근 전수 감사나 침해 여부 판정은 수행하지 않았다.
앞으로 새 DB를 공개할 때는 edge 활성화 전에 seed credential 정리를 수행해야 한다.

현재 secret version은 **core=2, catalog/game/postgres/redis=1**이며 core의 이전 version 1은 DISABLED다.
VM manifest의 secret_versions가 기준이다. 재주입 시 다음처럼 역할별 고정 version을 사용한다.

```sh
sudo python3 /opt/vr-test-deploy/deploy/gcp-placement/runtime.py materialize \
  --approved --versions-file /etc/virtual-room/test/core/release-manifest.json
```

materialize는 파일을 준비하며 컨테이너를 자동 재생성하지 않는다. DB/Redis 암호 변경은 기존 데이터의
암호 변경과 함께 별도로 조정해야 한다. 기존 볼륨 재초기화·삭제나 secret 자동 회전은 하지 않는다.

runtime SA에는 repository reader와 exact 테스트 secret 5개의 accessor만 남겼다. 프로젝트 직접 역할은
없었으며 실제 core secret testIamPermissions도 versions.access 하나였다. 임시 version-adder는 모두
회수했다. publisher의 repository writer와 일회성 release SHA 변수를 제거하고 WIF provider를 disable했다.
발급한 SSH public key도 OS Login에서 회수하고 로컬 임시 private/public/PPK·명령 파일을 제거했다.
클라우드 계정 credential이나 서비스 계정 키를 GitHub/VM으로 복사하지 않았다.

## 남은 운영 범위

실제 월요일 예약 이벤트는 아직 도래하지 않았다. Compute service agent의 대상 VM start/stop 권한과
정책 연결을 확인했지만 미래 이벤트 성공을 단정하지 않는다. GCP 예약은 최대 15분 지연될 수 있으며
공휴일 달력은 적용하지 않는다. 예약 밖 수동 기동은 별도로 종료해야 한다.
디스크·예약 IP·DNS·이미지·state·secret 보관 비용은 중지 중에도 남는다.

부하 용량·운영 HA·실데이터 백업/격리 복원·조직 상속을 포함한 권한 전수 감사는 미실행이다.
외부 수집기·외부 공연 UI·미구현 문의/관리 UI는 비활성이다. 테스트 DB에는 저장소의 학습용 fixture와
이번 합성 검증 데이터만 있으며 production 적용/실데이터 이동은 수행하지 않았다.

Gitleaks 8.30.1로 이번 변경 범위와 최종 staged 내용을 검사했다. 원시 state/plan·암호·JWT·SSH/TLS
private key는 Git 근거에 포함하지 않았다. 검사 통과를 전체 이력·외부 접근의 무유출 보증으로 표현하지 않는다.

[실제 배포 계약](../../GCP_TEST_DEPLOYMENT.md), [배치 기준](../../GCP_VM_PLACEMENT.md),
[예약 제약](https://docs.cloud.google.com/compute/docs/instances/schedule-instance-start-stop)을 따른다.
