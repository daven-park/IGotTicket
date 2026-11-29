# EC2-SPLIT-03 첫 main 릴리스 후보

2026-11-30 기준으로 검토한 소스를 별도 로컬 릴리스 후보에 정리했다. 운영 승인과 EC2-SPLIT-04 진입은 보류다. Free 계정 만료 예정은 2026-12-02 15:19 KST이며 사용자는 그 전에 계정을 닫을 예정이다. 지속 운영 계정·대상과 데이터 처리는 미확정이며, 아래 수락 기준은 지속 운영 대상이 정해진 뒤 적용한다. [EC2 분리 계획](AWS_EC2_ENVIRONMENT_SPLIT_PLAN.md) · [당시 Free 플랜 확인 기록](../infra/aws/envs/ec2-test-ssm/README.md)

## 고정 소스와 변경 범위

| 대상 | 고정값과 확인 결과 |
| --- | --- |
| 릴리스 PR 기준 | `origin/main` `473f09dce9d9f609d0a4d96328ca154b6d227083` |
| 소스 검증 후보 | `origin/develop` `25075c7f7604c3107c4792f9aa020bdf0bd2c569`. 로컬 `release-candidate/ec2-split-03`이 이 SHA를 가리킨다. |
| 검토한 로컬 릴리스 후보 | `release-candidate/ec2-split-03-reviewed` `7adfbed22f1e0933b8ffb73cf0073ccb51cb688a`. `25075c7` 기반으로 레거시 owner 원자 채택, 백엔드 테스트, 관련 스펙 및 Phase 7 fixture pin을 반영했다. |
| CI에서 검증한 소스 | `e3f0a8c47248fb72cc2ec1f7b7060cc55ec2a32d`. 릴리스 후보와 전체 backend 트리 `3947efbd4578f21a88364a489f37173157f309cf`, frontend 트리 `a8e94f64a6edf8d781d357898d413cbd689d234d`, `scripts/load/tests/test_phase7_redis_fixture_proxy.py` blob `f53b3fcecdfcdceaed0248309fe978eb8ac4ce5b`가 일치한다. 검증 전용 workflow와 Compose 검증 도구, 일회성 SSM workflow, 임시 IaC, 실행 로그·클라우드 값은 후보 변경에서 제외했다. |
| 분리 검증 이력 | 작업 시작 SHA `67f32a89c60b45205d8a79716d1c88431bfb7756`. SPLIT-01/02의 임시 호스트·운영용 정제 기록과 일회성 SSM workflow를 담은 브랜치이므로 release PR head로 사용하지 않는다. |
| 비교 | `main...develop`의 고유 커밋 수는 0 / 654다. Backend 트리 `bff068b39c328a6b88a5fced2d9f2721d038d270`, frontend 트리 `a8e94f64a6edf8d781d357898d413cbd689d234d`는 `ea2d189`와 작업 시작 SHA에서도 같다. 비교 차이에는 기존 GCP/Phase 7 이력, 인프라 검증 및 실험 증거도 포함된다. PR 전 파일별로 운영에 들어갈 범위를 검토한다. |

- 앱은 기존 가입·로그인·공연·예매에 로그아웃 및 토큰 폐기, 로그인 제한, Redis 좌석 예약과 대기열/SSE, 취소 후 재예매 UX, 연습 게임·랭킹(#162), 외부 공연 조회·수집(#163), 앱 계측과 운영 대시보드(#165·#166)를 더한다. PostgreSQL schema와 Redis 대기열·예약·세션 상태를 함께 호환성 검토한다.
- `main`은 AWS 수동 이미지 빌드와 선택적 ECR 게시만 제공한다. 현재 `main` 앱은 Hibernate `create`, SQL init `always` 및 `data.sql`을 사용하며 Flyway가 없다. 해당 SHA의 backend를 운영 DB나 운영 백업 복원본에 연결하지 않고 복귀 이미지에서도 제외한다.
- `develop`은 PR CI와 저장소 검사, AWS `develop` push의 이미지 게시 → EC2 앱 교체 → 선택적 관측성 배포를 담는다. 현재 구조에는 검증된 운영용 AWS 배포 진입점이 없다. 기존 GCP 빌드·개발·운영 workflow는 GitHub에서 `disabled_manually`로 확인했다. 후보에 들어 있는 GCP 정의는 실행 조건을 재검토한다. SPLIT-01의 `main` 계획 경로는 작업 브랜치에 있으며 운영 게시·배포를 제공하지 않는다. [AWS 개발 CI 계약](AWS_DEVELOP_CI_SPEC.md)

## 운영 설정과 Flyway 대조

- 실제 배포 Compose에서 `SPRING_PROFILES_ACTIVE=production`, `SPRING_JPA_HIBERNATE_DDL_AUTO=validate`, `SPRING_SQL_INIT_MODE=never`, Flyway 활성 및 평상시 baseline OFF를 유효 설정으로 확인한다. 후보 Compose의 기본 프로필은 `vm-load`이고 `application-production.yml`은 로깅 설정을 제공한다. 운영 프로필만으로 V2를 차단할 수 없다. frontend에는 승인된 canonical HTTPS API origin을 빌드 시 넣고 backend CORS와 일치시킨다.
- 수집 런타임은 `CONCERT_AGGREGATOR_ENABLED=false`, 프런트 빌드는 `VITE_ENABLE_EXTERNAL_CONCERTS=false`, `VITE_ENABLE_INQUIRY=false`, `VITE_ENABLE_ADMIN_DASHBOARD=false`를 고정한다. 외부 공연 플래그는 수집 스케줄러와 UI를 막는다. 후보의 `GET /api/external-concerts`는 보안 설정상 공개 조회여서, API 비노출이 운영 요구라면 별도 차단 계약과 회귀가 필요하다. 조회를 유지하는 경우 데이터가 비어 있고 외부 발신이나 수집이 없음을 확인한다. [외부 공연 수집 승인 조건](CONCERT_AGGREGATOR_SPEC.md)
- 기존 baseline을 승계할 때는 승인된 최신 정제 이력의 `version`, `script`, `type`, `success`, `checksum`을 대조한다. 과거 경로와 같은 경우 V2는 `BASELINE` 1행이고 V1/V2 SQL은 0행이어야 한다. 이미 적용된 V3 이상은 파일명과 정수 checksum이 일치해야 한다. 누락·실패·예상 밖 baseline 또는 checksum 차이가 있으면 전환을 멈추고 원인을 확인한다. 역사상 사용한 `baseline-on-migrate=true`나 `repair`를 재실행해 맞추지 않는다.
- 신규 빈 DB에서는 후보의 기본 Flyway 위치에서 V2가 실행된다. 빈 DB 운영 신규 설치를 택하면 seed 없는 초기화 계약을 별도로 설계하고 스펙 → 원격 red → green으로 검증한다. 새 DB에서 전체 schema 및 Hibernate validate가 통과하고 V2 SQL 이력과 개발 계정이 없어야 한다. 적용된 SQL 파일의 checksum을 유지하며, 빈 DB에 baseline 2를 일괄 적용하면 V1 schema 생성도 건너뛴다. SPLIT-02F의 테스트 seed 생성 후 계정 제거는 이 수락 기준을 충족하지 않는다.

아래는 후보 Git blob에서 [격리 SSM 검증기](../scripts/aws/ec2-test-ssm-first-install.sh)와 같은 줄 단위 CRC32 방식으로 계산한 부호 있는 Flyway checksum이다. 운영 DB 관측값은 아래 이력만 확인됐다.

| 후보 migration | checksum | 영향 |
| --- | ---: | --- |
| V1 `initial_schema` | -1574228919 | 초기 업무 테이블 |
| V2 `seed_development_data` | -1191224240 | 개발 계정·공연·좌석 seed |
| V3 `reconcile_concert_seat_inventory` | 85723453 | 좌석 기준으로 집계와 공연 상태 보정, 범위 제약 추가 |
| V4 `allow_rebooking_cancelled_seats` | -1196292083 | `seat_id` 전역 유일 제약을 CONFIRMED에 한정된 부분 유일 인덱스로 전환 |
| V5 `practice_schema` | -985521314 | 연습 결과·최고 기록 테이블, PostgreSQL의 `NULLS NOT DISTINCT` 사용 |
| V6 `practice_ranking_index` | -1947118932 | 랭킹 인덱스 추가 |
| V7 `create_external_concerts_and_shedlock` | -245086813 | 외부 공연과 스케줄러 잠금 테이블 추가. 수집 OFF여도 schema 적용 대상 |

- 11-17 독립 정제 기록은 baseline 2, V1/V2 SQL 0건, V3 성공이다. 이후 11-17 데모 복구 기록은 V4 성공과 V2 SQL 0건을 확인했고, 11-18 develop 정제 결과는 migration version 4를 보고했다. [초기 독립 결과](evidence/aws-ec2-release-20261117/independent-validation.json) · [V4 복구 근거](evidence/aws-demo-readiness-20261117/README.md#후속-실제-배포와-복구-확인) · [11-18 배포 결과](evidence/aws-develop-ci-20261118/live-deployment.json)
- 승인된 최신 운영 Flyway trace나 복구용 백업 경로는 확인되지 않았다. **현재 운영 DB의 버전·체크섬, V5–V7 적용 여부 및 최신 백업의 복구 가능성은 미확인**이다. `develop`의 앱 배포 성공 및 테스트 DB의 V1–V7 검증을 해당 운영 DB의 이력으로 사용하지 않는다.

## 이후 릴리스 PR과 복귀 수락 기준

1. **지속 운영 대상을 결정한다.** 계정·리전·예산·담당자, 기존 데이터의 승인된 보존/이전 또는 신규 초기화, 도메인·TLS, 운영/테스트 대상과 운영자 승인을 먼저 확정한다. 기존 Free 계정의 이미지 저장소나 DB 백업, DNS·관측 설정이 종료 후에도 접근 가능하다고 가정하지 않는다. 보존이 필요하면 계정 종료 전에 보존할 범위·저장 위치·암호화·접근·보존 기한을 별도 승인한다. 운영 배포 보호와 게시·pull·호스트 경계를 계정별로 검토한다.
2. **정확한 PR diff로 CI를 검증한다.** PR 본문에 base/head 전체 SHA, 배포 대상, 포함/제외 파일 범위, 기존 실행과 새 실행, DB 예상 전후, 보존·중단·복귀 담당자와 판정을 기록한다. base가 바뀌거나 후보를 보완하면 diff와 merge 결과를 다시 검토한다. 기존 후보 diff의 공백 경고 두 곳도 검토한다. `main` base의 backend/frontend 전체 테스트와 라인·분기/변경 커버리지 gate, UX, 저장소 보안·문서·IaC 검사를 확인한다. GitHub-hosted에서 cloud 자격 증명 없는 별도 빌드로 backend bootJar/컨테이너와 frontend 운영 플래그 빌드/컨테이너, 합성 값의 `docker compose config` 및 `infra/vm-baseline` backend 비활성 검사를 검증한다. 대상 HTTPS origin을 승인하고 번들·CORS를 대조하기 전까지 이 빌드는 후보 검증이다. [Git 릴리스 규칙](GIT_RULES.md) · [테스트 정책](TEST_POLICY.md)
3. **승인된 백업을 격리 환경에 복원한다.** 운영 정책과 접근 통제를 적용한 별도 환경에서 최신 백업의 생성 시점·출처·무결성·복원 소요 시간과 PostgreSQL 버전/권한을 확인한다. Flyway history, schema/제약, 업무 테이블과 시퀀스, 재고 일치 및 seed 부재를 대조하고 이전 실행 이미지와 후보를 순서대로 검증한다. 이전의 실제 backend/frontend digest 쌍과 설정을 확보하고 pull 권한과 출처를 확인한다. 후보 적용 후 대기열/SSE·로그인·취소 후 재예매·연습 저장/조회, 예매/재고 불변식, Redis 예약·대기열·토큰 상태의 호환성을 점검한다. 전후 결과는 정제 필드만 보관한다.
4. **복귀 조건을 분리해 리허설한다.** 실패 시 쓰기 재개를 막고 처리 중인 DB/큐 작업 및 대기열·예약·세션 상태를 확인한다. 새 schema와 Redis 상태에서 이전 이미지가 실제 기능을 통과하면 두 digest와 이전 Compose/edge 설정을 복귀하고 Flyway 및 데이터 볼륨을 유지한다. V4 이후 같은 좌석의 취소·확정 이력이 있으면 이전 전역 유일 제약으로 자동 복귀할 수 없다. 이전 이미지의 Flyway가 새 이력을 읽을 수 없는 경우도 이미지 단독 복귀를 금지한다. 비호환이면 승인된 쓰기 중단·복원 절차를 적용한다. 백업 이후 쓰기 유실 범위(RPO), 복원과 재검증 시간(RTO), Redis 처리와 사용자 영향 및 쓰기 재개 승인자를 먼저 확정한다. restore 및 되돌림을 격리 환경에서 통과할 때까지 전환을 보류한다. [기존 EC2 릴리스 복구 계약](AWS_EC2_RELEASE.md)
5. **관측성 이전을 별도 승인한다.** 새 대상의 운영/테스트 지표·probe·대시보드·알림 소유자, 사설 TLS/CA와 SG 경계, 운영자 접근을 확인한다. 사설 메트릭 수집, 양쪽 HTTPS probe, 실제 API 지표와 경보 발화/해제 및 알림 전달, 공개 Actuator 차단, 설정 복귀를 검증한다. `25075c7`의 관측성 실패 분류는 `ValueError`이며 원인은 미확정이다. 그 실패를 해결하거나 재현한 새 대상의 사설 수집·복귀 결과로 해소해야 한다. 이후 단계에서 현재 `develop` 운영 쓰기 권한과 운영 역할 경계를 코디네이터가 확인한 뒤에만 첫 전환을 검토한다. [관측성 배포 순서와 검증](AWS_OBSERVABILITY_SPEC.md#aws-배포-실행-순서)

## 실행 근거

| 구분 | 결과 |
| --- | --- |
| 이번 읽기 전용 검증 | `git ls-remote`로 기준 SHA, merge-base와 커밋 범위, 코드/워크플로/SQL 차이, migration checksum을 확인했다. `git diff --check`의 후보 전체 비교에서는 기존 문서 `PHASE4_LOAD_TEST_TROUBLESHOOTING.md`, `PHASE6_GKE_LOAD_TEST.md`의 각 4행에 공백 경고가 있었다. GitHub Actions job 메타데이터를 재조회했다. |
| 동일 SHA의 기존 CI | [46211142118](https://github.com/daven-park/virtual_room_test/actions/runs/46211142118)은 backend, frontend, UX, 저장소 검사, 두 이미지 및 앱 배포 성공, 관측성 실패다. `develop` push의 비교 기준을 사용했다. 직전 [46208400490](https://github.com/daven-park/virtual_room_test/actions/runs/46208400490)은 앱·관측성 성공이다. |
| 기존 격리 리허설 | [46281632508](https://github.com/daven-park/virtual_room_test/actions/runs/46281632508)은 계약과 실제 SSM 교체/복귀 성공이다. 같은 앱 트리에서 별도 빌드한 이미지 쌍과 테스트 데이터 및 Flyway 이력을 검증했다. 공개 HTTPS, 실제 부하, 지속 CD 및 schema 변경 후의 이전 앱 호환성은 미실행이다. [SPLIT-02F/02G 근거](../infra/aws/envs/ec2-test-ssm/README.md#ec2-split-02g-앱-이미지-교체와-복귀) |
| 첫 `main` 기준 CI와 보완 | 초기 [46283262669](https://github.com/daven-park/virtual_room_test/actions/runs/46283262669)는 변경 분기 529/609로 실패했다. 특성 테스트 보완 [46284753843](https://github.com/daven-park/virtual_room_test/actions/runs/46284753843) 및 기존 독립 [46286639330](https://github.com/daven-park/virtual_room_test/actions/runs/46286639330)은 `bcd4db1`의 근거다. 레거시 owner 원자 채택 전 [red 46287397291](https://github.com/daven-park/virtual_room_test/actions/runs/46287397291)에서 회귀 8건이 실패했다. 첫 수정 실행 [46287774512](https://github.com/daven-park/virtual_room_test/actions/runs/46287774512)의 Phase 7 fixture pin 불일치는 create/delete/snapshot Lua 내용을 유지하고 테스트의 파일 SHA-256 pin만 갱신해 해소했다. |
| 최종 검증 SHA의 전체 CI | [46288004382](https://github.com/daven-park/virtual_room_test/actions/runs/46288004382)에서 `e3f0a8c`의 백엔드·프런트·UX·저장소 검사 및 별도 build-only/합성 Compose가 성공했다. `main` 기준 변경 분기 592/617(95.95%), 변경 라인 1,633/1,657(도구 표기 98%)이다. |
| 독립 원격 clean check | [46288797569](https://github.com/daven-park/virtual_room_test/actions/runs/46288797569)는 `e3f0a8c`를 체크아웃해 Gradle clean check, JaCoCo 및 비교 수치 대조를 통과했다. 정제 artifact `independent-backend-evidence`와 `independent-backend-diagnostics`에서 JUnit 485건 전부 통과, owner 회귀 8건, 변경 분기·라인 및 변경 파일 98개가 전체 CI와 일치함을 확인했다. |
| 로컬 검토 후보와 미실행 범위 | `7adfbed`의 전체 CI와 PR은 미실행이다. 앱·테스트 파일 일치는 위 검증을 이어 볼 근거이며, 실제 릴리스 PR head의 검사는 별도로 수행한다. 새 후보의 기존 AWS VM 기동·검증과 실제 HTTP 동시 owner 검증, 운영 DB 조회·복원, 운영 HTTPS, 계정 전환 및 관측성 이전도 미실행이다. |

EC2-SPLIT-04 진입 전 지속 운영 계정과 운영/테스트 대상을 승인하고, 실제 릴리스 PR 기준 CI를 통과해야 한다. 최신 운영 DB 이력·백업을 확인해 복원 및 PostgreSQL·Redis 호환 복귀를 검증하거나 신규 DB의 seed 없는 초기화를 검증한다. 실제 HTTPS·CORS, owner 동시 요청과 관측성 수락 조건 및 배포 권한 경계는 지속 운영 대상에서 확인한다.
