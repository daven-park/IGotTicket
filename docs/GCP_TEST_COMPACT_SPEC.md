# GCP 테스트 환경 비용 절감 구성

2026-12-05 요청에 따른 배포 후보 변경이다. 이후 사용자가 실제 테스트 배포를 요청해
[실행 계약](GCP_TEST_DEPLOYMENT.md)에 따라 적용했다. [현재 상태·수락 결과](evidence/gcp-test-release-20261205/README.md)를 따른다.
아래 offline 검증 기록의 미배포 표시는 당시 실행 범위다. Production은 적용하지 않았다.
[기존 배치 계약](GCP_VM_PLACEMENT.md)의 테스트 환경을 아래 구성으로 대체한다.

## 요구사항과 수락 기준

| ID | 동작과 오류 경계 | 검증 |
| --- | --- | --- |
| COST-01 | develop은 `core` 진입점으로 `vr-test-app` 한 대와 전체 Compose 프로젝트를 선택한다. catalog/game 단독 develop 호출은 거부한다. main의 세 VM과 기존 역할별 출력은 보존한다. | `test_compact.py`의 target/rejected_targets/production, Terraform compact/production mock |
| COST-02 | 테스트 VM은 e2-standard-2, 50GiB pd-balanced, 고정 공인 IPv4 하나를 사용한다. 방화벽은 공개 443과 IAP 소스의 22만 허용한다. production에 compact 옵션을 주면 거부한다. | Terraform compact/production/reject_production_compact mock |
| COST-03 | core/catalog/game은 개별 이미지·런타임 파일·TLS 인증서와 컨테이너 DNS 별칭을 유지한다. 호스트에 게시하는 포트는 edge의 443 하나다. 기본 코어 경로와 opt-in split 경로, private API 차단을 유지한다. | `test_compact.py`의 containers/routing, Compose parser |
| COST-04 | PostgreSQL/Redis는 같은 테스트 VM의 별도 컨테이너와 영속 볼륨을 사용한다. PostgreSQL 초기화는 서비스별 LOGIN과 소유 DB 3개를 만들고 PUBLIC CONNECT와 교차 DB 접근을 거부한다. 인증정보는 외부 런타임 파일에서만 읽는다. Redis도 런타임 인증을 요구한다. | `test_compact.py`의 data; hosted synthetic DB bootstrap rehearsal |
| COST-05 | 컨테이너별 메모리/JVM heap을 제한한다. 테스트의 런타임 SA는 vr-test-app이며 production의 이미지·시크릿·state를 참조하지 않는다. Ansible은 한 호스트 확인 후 모든 테스트 디렉터리와 초기화 스크립트를 배치한다. | `test_compact.py`의 isolation, Ansible syntax |
| COST-06 | CI는 후보 브랜치의 GitHub-hosted ubuntu-24.04에서 backend-disabled validate, mock plan, Compose parser, Ansible syntax와 합성 PostgreSQL/Redis 검증을 수행한다. 실제 클라우드·실데이터·이미지 게시는 실행하지 않는다. | 후보 workflow 및 실행 기록 |

## 선택한 구성과 제약

테스트 한 호스트에 세 Java 서비스, frontend, Caddy, PostgreSQL 16, Redis 7을 배치한다.
공인 IP의 443에서 Caddy가 TLS를 종료하고 앱 간 기존 사설 TLS를 사용한다. 80은 열지 않는다.
인증서는 DNS 검증 또는 사전 발급·갱신 경로를 준비한다. 이미지·OS 패키지는 이 VM의 외부 경로로 받는다.
테스트에서는 관리형 SQL/Redis, 로드밸런서와 NAT gateway를 추가하지 않는다.

이 테스트 구성은 기능 확인·합성 데이터용이다. 세 서비스와 DB가 CPU·메모리·디스크와
VM 장애 경계를 공유한다. 로컬 데이터 연결은 Docker 네트워크를 사용한다. VM의 runtime SA도
테스트 역할들을 묶으므로 호스트 내 역할 간 IAM 격리는 제공하지 않는다. 운영은 기존 역할별 SA와
VM 경계를 사용한다. 부하 용량·운영 가용성의 근거로 이 테스트 구성을 사용하지 않는다.

PostgreSQL 앱 역할은 각자 DB의 소유자이며 Flyway용 DDL을 수행한다. 초기화는 빈 볼륨에서 한 번만
실행한다. 기존 볼륨의 암호 변경·삭제·데이터 재초기화는 자동화하지 않는다. 배포 전에 합성 fixture로
시작하고, 기존 데이터가 있다면 백업·별도 복원·쓰기 전환 계약을 따른다.

## 배포 준비 입력

test 환경의 core/catalog/game/frontend/postgres/redis SHA256, 검증된 Caddy mirror, 공개 DNS와 TLS,
각 Java 서비스의 runtime.env와 TLS 파일, data/postgres.env와 data/redis.env, data/redis.conf를 준비한다.
postgres.env에는 POSTGRES_PASSWORD와 CORE_DB_PASSWORD/CATALOG_DB_PASSWORD/GAME_DB_PASSWORD가 필요하다.
앱 runtime.env의 DB 암호와 bootstrap 암호를 일치시킨다. redis.env의 REDISCLI_AUTH, redis.conf의
requirepass, core runtime.env의 REDIS_PASSWORD도 일치시킨다. 값은 Git·채팅·CI 로그에 저장하지 않는다.
외부 스크립트·시크릿 주입과 서비스 기동은 현재 Ansible staging 이후의 실행 단계다.

## 검증 기록

### 예약 가동 계약 — 2026-12-05

| ID | 수락 기준 | 검증 |
| --- | --- | --- |
| TIME-01 | test 루트는 기본 한국시간 평일 09시 시작·18시 중지 일정을 전달한다. 모듈은 같은 리전의 Compute Engine instance schedule policy를 만들고 vr-test-app에 연결한다. 사용자가 시간을 고르면 해당 입력에 반영한다. | `test_schedule.py`, `schedule.tftest.hcl`의 scheduled_test |
| TIME-02 | 공용 모듈의 일정 기본값은 null이다. production 루트에는 일정을 전달하지 않는다. production 일정과 잘못된 시간(소수·0~23 밖·종료가 시작 이하)은 거부한다. 같은 날의 시간 단위 일정으로 범위를 정한다. | root/production static checks, disabled/production/invalid-hours mock |
| TIME-03 | compact test 준비 시 Docker 서비스를 부팅 자동 시작으로 설정한다. 승인된 최초 Compose 배포를 마친 컨테이너는 기존 unless-stopped 정책으로 재시작한다. | Ansible syntax, 기존 컨테이너 restart 설정 회귀 |
| TIME-04 | GCP IAM·API·자원 조작은 현재 실행 범위에 포함하지 않는다. 실제 배포 시 Compute Engine Service Agent의 대상 VM start/stop 권한, 정책 연결, 부팅과 앱 health, 예약 실행 audit log를 확인한다. | 실행 경계 및 배포 체크리스트 |

시간대는 `Asia/Seoul`, 시작/종료 cron은 분 0과 선택한 시, 요일 MON-FRI 또는 매일로 만든다.
Google 예약 작업은 예정 시각에서 최대 15분 늦게 시작할 수 있다. 이는 start/stop 이벤트이며
수동 기동을 차단하거나 최초 생성 직후의 상태를 운영 시간에 맞춰 바꾸는 기능은 아니다.
운영 시간 밖에서 최초 배포·수동 작업을 했다면 종료 후 VM을 중지하고 다음 예약을 확인한다.
주말 및 한국 공휴일은 cron 요일 기준이며 공휴일 달력은 추가하지 않는다.

실제 활성화 전에 프로젝트 Compute Engine Service Agent의 `compute.instances.start`와
`compute.instances.stop` 유효 권한을 검토한다. 대상 테스트 VM에 한정한 역할을 bootstrap 담당자가
설정한다. 이 변경은 IAM grant와 서비스 계정 키를 만들지 않는다. 정책을 만든 뒤 대상 VM에
연결해야 작동하며 예약 시간이 지났다면 다음 이벤트 또는 명시적 수동 기동을 기다린다.
Docker 부팅 자동 시작과 초기 Compose 배포가 필요하다. 직접 stop한 컨테이너는
unless-stopped 정책에 따라 재시작 대상에서 제외되므로 다음 사용 전에 Compose up으로 복구한다.
중지 중에는 웹·대기열·테스트가 중단되고 디스크·고정 IP·DNS·보관 자료는 유지된다.

일정은 test 루트의 test_schedule 입력으로 변경하며 null로 분리할 수 있다. 기본 입력은 평일
09–18시(Asia/Seoul)다. 모듈은 production 일정과 잘못된 시간을 거부한다. 수동 유지보수 이후에는
예약 정책 연결 상태와 다음 실행 시각을 확인한다. 사용자 계정의 체험 크레딧·잔액은 조회하지 않았다.

스펙 c2bbe89와 테스트 b3c0bb8 순서로 작성했다. test_schedule 입력이 없는 기존 소스에서
TIME-01이 KeyError로 red였고, 구현 후 정적 placement 16개가 통과했다.
[e339c93의 CI 47471432182](https://github.com/daven-park/virtual_room_test/actions/runs/47471432182)에서
Terraform fmt·세 디렉터리 init/validate·plan-only mock 10개·placement 16개·Compose 8개·합성 데이터
재시작/접근 차단·Ansible syntax를 통과했다. 첫 CI의 테스트 파일 정렬을 수정했고, Terraform 1.9
plan 단계에서 unknown인 self_link/region 값 비교는 정책 이름·입력·VM 연결 개수 검사로 바꿨다.
모듈은 subnet region과 생성 정책 self_link를 직접 참조한다. 실제 GCP 정책 ID·서비스 에이전트
권한·예약 이벤트와 VM 부팅 복구는 배포 후 확인 대상이다. 문서 상대 링크 2,595개도 통과했다.

[GCP 예약 가동과 권한·시간 제약](https://docs.cloud.google.com/compute/docs/instances/schedule-instance-start-stop),
[Docker 재시작 정책](https://docs.docker.com/engine/containers/start-containers-automatically/)을 따른다.

스펙 bb6f300 → 테스트 d22657a에서 7개 중 4 fail/2 error로 기존 3-host 구성이 수락 기준에 미달하는 것을 확인했다. 구현 후 가벼운 정적 검사에서 13개 placement 테스트와 8개 Compose 정의가 통과했다. production의 역할/라우팅 6개 출력은 e5b6546과 전체 JSON equality로 동일함을 확인했다. 구현 989ebae의 [GitHub-hosted 실행 47372553161](https://github.com/daven-park/virtual_room_test/actions/runs/47372553161)이 통과했다. Terraform fmt, 세 디렉터리 read-only lock/backend-disabled init·validate, production/compact/rejected-production mock 세 건, placement 13개, Compose 8개, Ansible syntax와 합성 data rehearsal을 확인했다. 합성 PG의 역할별 쓰기·잘못된 암호 거부·교차 DB/관리 DB 거부, Redis 익명 접근 거부와 PG/Redis 재시작 후 보존을 통과했다. 해당 fixture는 애플리케이션 이미지 기동이나 VM 메모리 용량을 검증하지 않는다.

문서 링크는 index 전체 2,592개 대상에서 누락 0개였다. 후보 변경의 파일명 전용 위험 패턴 검사와 whitespace 검사를 통과했다. 전용 Gitleaks/GitGuardian 검사는 미실행이다. 애플리케이션 production 코드를 변경하지 않아 이 작업의 앱 커버리지는 측정하지 않았다. GCP API·계정·리소스·실데이터·이미지 게시·실서비스 배포는 실행하지 않았다.

## 비용 산정 기준

서울 리전의 일반 온디맨드, 월 730시간, 크레딧·약정·세금 제외로 산정한다. e2-standard-2 한 대 $62.75, 50GiB pd-balanced $6.50, 사용 중 IPv4 하나 $3.65, 사설 DNS 영역 $0.20으로 월 고정 약 $73.10이다. 작은 이미지/시크릿/state와 소량 전송을 $1~5 예산으로 더하면 약 $74~78이다. 계산용 환율 $1=1,450원으로 약 10.7~11.3만원이다. 도메인 구매와 부하 트래픽은 별도다. 호스트를 정지해도 보존한 디스크와 주소 등에는 비용이 발생할 수 있다.

[Compute 서울 단가](https://cloud.google.com/products/compute/pricing/general-purpose), [디스크 단가](https://cloud.google.com/compute/disks-image-pricing), [IPv4·DNS 단가](https://cloud.google.com/vpc/network-pricing)를 사용한다. 계정별 할인·잔액은 조회하지 않았다.
