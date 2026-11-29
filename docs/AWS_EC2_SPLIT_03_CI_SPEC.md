# EC2-SPLIT-03 GitHub-hosted 검증 계약

이 브랜치는 첫 릴리스의 변경 범위를 검증하는 용도다. 실행 결과는 릴리스 후보 문서에 반영하며 이 브랜치에서 릴리스 PR을 만들거나 병합하지 않는다.

| ID | 수락 기준 | 검증 |
| --- | --- | --- |
| EC2-SPLIT-03-CI-01 | `validation/ec2-split-03-main-ci` push만 검증 entry를 실행한다. `contents: read`만 요청하고 AWS 인증·ECR 게시·SSM·운영 DB 작업을 호출하지 않는다. 고정한 `473f09dce9d9f609d0a4d96328ca154b6d227083`을 `pr-ci.yml`의 `workflow_call` `base_revision`으로 전달한다. 전체 저장소 검사를 재사용한다. 두 호출은 검증 브랜치의 backend/frontend Git tree가 각각 `bff068b39c328a6b88a5fced2d9f2721d038d270`, `a8e94f64a6edf8d781d357898d413cbd689d234d`일 때만 실행한다. | 고정 tree와 기준 commit 검증 job, GitHub 실행의 workflow·job 목록, coverage gate 원래 결론 |
| EC2-SPLIT-03-CI-02 | 별도 job은 원래 coverage 판정을 바꾸지 않고 로컬 runner Docker에 두 이미지를 빌드한다. backend Dockerfile에서 `bootJar`, frontend Dockerfile에서 운영용 compile flags 세 개 OFF를 적용한다. `https://release-ci.invalid`를 frontend에 주입하고 해당 주소가 빌드한 이미지의 JS에 들어 있는지 확인한다. `docker compose config --format json`에서 합성 데이터 서비스와 두 로컬 이미지, production 프로필, Hibernate validate, SQL init never, Flyway on/baseline off, 외부 수집 off, CORS와 사설 데이터 포트를 대조한다. 오설정을 거부하며 Compose 서비스는 기동하지 않는다. | `test_ec2_split_03_compose.py`의 정상·거부 테스트, GitHub runner의 실제 렌더링 및 이미지 빌드 |

Compose override는 검증 fixture다. 운영 대상의 설정과 운영 DB 상태·seed 차단을 입증하는 데 사용하지 않는다. 외부 수집 OFF는 개발 seed 실행을 막지 않는다. `main` 기준 coverage gate 실패와 원본 job 결과를 유지한다.

## 2026-11-30 실행 결과

- 스펙 `14e2f19` 뒤 계약 테스트 `9662de4`를 원격 실행했다. 검사기 파일이 구현되기 전 `setUpClass`에서 `FileNotFoundError`가 발생해 0건 실행, 오류 1건으로 실패했다. [Red 46283125000](https://github.com/daven-park/virtual_room_test/actions/runs/46283125000)
- `61e9ffc608e001711be973b1495e36355e0311a5`에서 소스 tree 검사와 합성 Compose 계약 테스트 3건을 통과했다. 두 PR CI job 모두 `base_revision`과 `BASE_REVISION`에 고정한 전체 `main` SHA를 사용했다. Frontend 테스트·coverage gate·이미지, UX 브라우저, 저장소 검사 6개 job이 성공했다. Terraform 검사는 `infra/vm-baseline`의 backend 비활성 init과 validate를 포함했다. [실행 46283262669](https://github.com/daven-park/virtual_room_test/actions/runs/46283262669)
- Backend `./gradlew check`와 전체 baseline 비교는 통과했다. 같은 CI의 `backend-baseline-gate.json`에서 `main` 대비 변경 파일 98개, 변경 분기 **529/609 (86.86%)**를 확인했다. 95% 변경 분기 조건에서 exit 1이 나 `diff-cover` 변경 라인 검사와 이 job의 이미지 빌드는 건너뛰었다. 전체 run은 **실패**로 유지했다. 이 결과는 CI의 원본 판정이며 새 독립 커버리지 달성 판정은 미실행이다. [Backend job](https://github.com/daven-park/virtual_room_test/actions/runs/46283262669/job/141410066999)
- 별도 build-only job은 backend `bootJar` 및 컨테이너, frontend 운영 플래그 컨테이너, 소스 revision label, 이미지 JS의 `https://release-ci.invalid`를 확인했다. 합성 Compose에서 `production`, `validate`, SQL init `never`, Flyway 활성/baseline OFF, 외부 수집 OFF, CORS, 데이터 포트 loopback을 확인했다. AWS 인증·ECR·SSM·배포를 호출하지 않았고 원격 `main`과 `develop`은 고정 SHA를 유지했다. [Build-only job](https://github.com/daven-park/virtual_room_test/actions/runs/46283262669/job/141410105654)

운영 전환 전에 변경 분기 gate를 해소하고 변경 라인 gate까지 재실행한다. 지속 운영 계정·대상·HTTPS origin을 확정하고 운영 DB 이력·checksum 및 최신 백업 복원 또는 seed 없는 신규 초기화, 실제 이전 이미지의 PostgreSQL·Redis 호환 복귀, 관측성 이전을 검증한다. 이번 합성 Compose는 서비스 기동과 대상 운영 설정을 검증하지 않았다.

## 백엔드 특성 테스트 보완 계약

`46283262669`의 JaCoCo XML을 기존 gate의 변경 줄 집합과 교차 확인했다. 변경 분기 누락 80개 중 `Phase7GcStream` 25개, `QueueService` 22개, `QueueAdmissionScheduler` 9개, `Phase7RedisLatency` 6개가 우선 범위다. 진단 분류와 수명주기는 같은 변경 줄에서 확인한다. 이 실행의 529/609 분기 gate 실패를 보완 전 기준으로 유지하며, 이미 있는 동작을 테스트하는 작업의 red로 사용한다.

| ID | 입력과 결과 | 수락 테스트 |
| --- | --- | --- |
| EC2-SPLIT-03-BE-01 | JFR을 사용할 수 없거나 다른 소유자의 recording이 있거나 저장소가 비정상이면 시작을 거부한다. 허용된 구성에서는 고정 이벤트·flush·실패를 숫자 버퍼에 반영하고 닫힌 후에도 첫 실패를 보존한다. 저장소 파일 크기, symlink와 한도 거부를 대조한다. 활성 녹화와 raw 저장 대신 JFR 경계 fixture와 테스트 전용 디렉터리를 사용한다. | `Phase7GcStreamTest` |
| EC2-SPLIT-03-BE-02 | Redis 상태 스냅샷과 원자 연산의 실패는 토큰, 새 owner, 성공 응답을 만들어내지 않는다. 오래되거나 손상된 index는 Redis 재검사 후 새 세션을 반환하며, 정상 기존 세션의 owner 권한과 격리되어야 한다. Redis 스케줄러는 잘못된 만료 멤버를 지우고 정상 membership을 보존한다. | `QueueReleaseCharacterizationTest`, `QueueLifecycleIntegrationTest` |
| EC2-SPLIT-03-BE-03 | Redis 지연 계측은 잘못된 표본을 거부하고 close 뒤 Netty 소유권을 침범하지 않는다. 위임 실패의 예외 신원을 보존한다. 혼합·과도하게 깊은 예외는 안전한 고정 코드로 보고한다. | `Phase7NumericReleaseTest` |
| EC2-SPLIT-03-BE-04 | 원본 후보 backend 전체 tree는 source SHA에서 계속 확인한다. 검증 head에서만 `backend/src/test/java`를 변경할 수 있다. 생산 subtree, frontend tree, gate 구현 및 baseline, 비교 `main` SHA와 95% 기준을 유지한 채 같은 reusable CI를 실행한다. | 검증 브랜치 `source` job과 PR CI의 JaCoCo/diff-cover 보고서 |

### 백엔드 보완 원격 판정

- `81e78b5`에 스펙을 먼저 고정하고 `1a99d2d`에서 특성 테스트를 추가했다. `bc19809`는 검증 workflow의 backend tree 확인을 후보 전체 tree와 검증 head의 `backend/src/main` tree `fa38ae3087352b783bdfb5ada8eebf460f9999a6`로 나눴다. 후보 SHA·frontend tree·비교 `main`·gate 구현·분모·baseline·95% 기준을 유지했다.
- 첫 [46284319430](https://github.com/daven-park/virtual_room_test/actions/runs/46284319430)은 백엔드 477건 중 새 테스트 1건이 실패했다. 존재하지 않는 Redis ZSET 멤버의 순위는 `null`이지만 테스트 더블이 기본 `0`을 돌려줘 다른 경로를 탔다. `bcd4db1`에서 해당 키의 누락 결과를 명시했다.
- [46284753843](https://github.com/daven-park/virtual_room_test/actions/runs/46284753843)은 전체와 백엔드 모든 step이 성공했다. 고정 `main` 대비 변경 분기는 JaCoCo 기준 **584/609 (95.89%)**, 변경 라인은 diff-cover 기준 **1623/1647** (미포함 24, 도구 표기 **98%**)로 각각 95% gate를 통과했다. 변경 파일은 98개로 유지했다. Backend 테스트·기존 baseline·이미지, 저장소 검사, frontend, UX, 별도 build-only와 Compose도 통과했다. 독립 검증은 대기 중이다. [Backend job과 원본 실행](https://github.com/daven-park/virtual_room_test/actions/runs/46284753843/job/141414788338)
- 새 테스트 21건의 개별 통과를 GitHub job에서 확인했다. 테스트는 Redis 응답 오류의 예외와 성공 계측 부재, 순차 legacy owner 보존과 다른 탭의 owner 거부, 손상 만료 인덱스 삭제와 정상 세션 READY 보존을 확인했다. JFR fixture에서 숫자 종류·필드·크기·실패 기록을 대조했고 Redis 관측 close 이후 무출력과 위임 예외의 동일 객체 전달 및 과도한 진단 cause 분류를 확인했다.
- 남은 분기는 25개다. JFR 실제 스트림의 외부 종료·레코더 경합, Redis 지연의 희귀 수치·시간 경계, 스케줄러의 비정상 script 응답과 SSE·HTTP·인증 경계 등에 남았다. 이번 보완은 격리된 경계 테스트와 실제 테스트 Redis의 상태 전이를 우선했다. 소스 검토에서 legacy owner가 없는 세션은 읽기와 쓰기가 분리돼 동시 요청에 두 탭이 각각 자신을 owner로 응답할 여지가 있다. 이번 통합 케이스는 순차 요청만 검증했다. 동시 재현 및 원자적 채택 필요성은 별도 운영 검토 항목이다.

### 레거시 owner 원자 채택 후보 검증

`validation/ec2-split-03-owner-fix`는 `5709e98`의 스펙·테스트를 보존한 별도 검증 브랜치다. [대기열의 단일 owner 및 만료 계약](services/queue.md#레거시-세션-소유자-채택)에 따른다. 검증 workflow는 원래 source와 `main` 기준을 고정하며 해당 브랜치에서는 `QueueService.java`만 production 변경을 허용한다. 배포 없이 동일 PR CI, 저장소 검사와 build-only를 실행하고 원본 95% 비교를 유지한다. 이전 독립 CI [46286639330](https://github.com/daven-park/virtual_room_test/actions/runs/46286639330)은 `bcd4db1` 대상의 근거이며, 원자 채택 후보의 독립 판정은 별도 실행을 요구한다.
