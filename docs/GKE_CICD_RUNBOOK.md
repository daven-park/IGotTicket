# GKE develop 자동 배포 운영

2026-12-21 [별도 dev 서버와 수동 승격](GKE_ON_DEMAND_DEV.md)을 적용할 때는 아래 과거 자동 배포 절차보다 DEV-03, DEV-05, DEV-06을 우선한다.

2026-12-07 사용자 선택: develop은 기존 `vr-test-gke` 테스트 환경에 실제 배포하고 main 앱 소스는 검증만 한다.
기준은 [배포 계약](GKE_CICD_SPEC.md)이다. 기존 AWS 앱·데이터는 보존하며 AWS와 legacy GCP 자동 배포는 끈다.

## 흐름

1. develop push에서 애플리케이션, 저장소, 파이프라인, standalone의 네 재사용 검사를 실행한다. `docs/**`, 루트 Markdown(`*.md`), `.github/ISSUE_TEMPLATE/**`만 바뀐 push에서는 네 검사와 `publish`를 모두 생략한다.
2. 네 검사가 성공하고 게시가 활성화되면 `publish`가 합성 core/game 복귀 rehearsal과 이미지 빌드를 수행한 뒤 WIF publisher로 core, game, frontend 이미지를 지정 GAR에 게시한다. SQL 이력과 source SHA,
   run ID, digest만 담은 `gke-develop-release` artifact를 올린다.
3. 기본 브랜치 main의 controller가 성공한 현재 develop head artifact만 선택하고 별도 WIF deployer로 연결한다.
4. 기존 app image와 상태가 일치하고 core/game SQL fingerprint가 같을 때 image/annotation만 바꾼다.
5. readiness·실제 GKE IP와 신뢰하는 HTTPS·공개 API·관리 경로 차단을 확인한다. 실패 시 이전 app image로
   돌아가 같은 검증을 통과해야 복귀를 기록한다. DB 변경·복구나 Secret/PVC 재생성은 수행하지 않는다.

main push에는 `Main validation only`가 실행된다. main 앱 소스를 게시하거나 GKE로 배포하지 않는다.
main에 놓인 `GKE develop deploy controller`는 develop의 성공 build, 평일 예약, 수동 실행에서만 작동한다.
PR workflow의 실행 범위는 [저장소 검사 경로 필터](REPOSITORY_CHECKS.md#actions-사용량-최소화)를 따른다.

## 운영 시간과 결과

worker 예약은 평일 09–18시 KST다. 새 rollout은 평일 09:10–17:30에만 시작한다.
평일 09:15 KST controller가 현재 develop의 성공 artifact를 다시 확인한다. 예약 실행은 GitHub 지연 영향을 받는다.
worker가 없으면 CI는 기동하지 않고 기다린다. 수동 `verify_now`는 운영 창에 가동한 테스트 worker에서 승인한 실패 후보를 재시도한다. CI 계정에는 worker resize 권한이 없다.

| 결과 | 의미·다음 조치 |
| --- | --- |
| VERIFIED / RECOVERED | 새 이미지 또는 중단된 transaction의 readiness와 HTTPS 확인 완료 |
| UNCHANGED | 이미 검증된 source/image. 추가 rollout 없음 |
| DEFERRED | 시간 밖 또는 worker 없음. 다음 운영 창까지 대기, 실제 배포 성공과 구분 |
| NO_CURRENT_SUCCESSFUL_BUILD / STALE_SOURCE_SKIPPED | 최신 develop의 성공 artifact 없음. 기존 transaction 복구만 허용 |
| DB_REVIEW_REQUIRED | core/game SQL 이력 변경. 유효한 `gke-db-approval`이 없으면 자동 적용 보류. 아래 [DB 변경 배포](#db-변경-배포) 절차를 따른다 |
| DB_RESTORE_REVIEW | 승인된 DB 변경 배포가 실패해 앱 이미지는 이전 검증본으로 돌아갔지만 DB는 새 스키마일 수 있음. 자동 복원 없음. 운영자가 백업 복원 여부를 결정 |
| PREVIOUSLY_FAILED | 같은 source가 실패·복귀함. 자동 반복 금지, 원인 수정 또는 검토한 수동 검증 필요 |
| FAILED | 이전 image 복귀 여부는 ConfigMap phase와 후속 검증으로 확인. 성공으로 취급하지 않음 |

GitHub Actions 요약에는 고정 상태만 남긴다. 로그·artifact에 토큰, 인증 파일, Secret, DB 행이나 원시 stderr를 넣지 않는다.
ConfigMap `gke-release-state`는 image/source/fingerprint만 보관하며 resourceVersion으로 충돌을 거부한다.
수동으로 앱 image를 바꾸면 자동 배포가 drift를 거부하므로 운영자가 검증 후 기준을 조정해야 한다.

## DB 변경 배포

2026-12-14 사용자 결정: SQL 이력이 바뀐 develop 빌드는 운영자의 백업과 승인 뒤에만 controller가 전개한다([CD-12, CD-13](GKE_CICD_SPEC.md)).
운영자 도구 `scripts/gke/db_release.py`는 운영자 본인 자격 증명(kubectl DNS endpoint)으로만 실행하고 CI에서 실행하지 않는다.
deployer는 `gke-db-approval`을 읽기만 한다(`get`). exec·Secret 권한은 없다.

1. 운영 창(평일 09:10–17:30 KST)과 worker 가동을 확인한다. 이번 migration이 바꾸는 객체와 Flyway 실행 역할(core는 `core_writer`)의 권한을 대조한다. core의 레거시 연습 테이블(`practice_result`, `practice_best`)은 [GKE 전환 절차](../deploy/gke-test/README.md)에 따라 관리 역할(`postgres`) 소유이고 `core_writer`는 SELECT만 가진다. migration이 이 테이블을 바꾸면 Flyway가 `must be owner`로 멈춘다. 이때는 백업과 승인을 마친 뒤 전개 직전에만, 운영자 승인 아래 두 테이블의 소유자를 `core_writer`로 임시 이전한다. 배포가 어떻게 끝나든(`VERIFIED`, `DB_RESTORE_REVIEW`, 실패·중단) 그리고 백업 복원을 했다면 복원 직후에도 격리를 되돌린다. 완료 기준은 세 가지다: ① 두 테이블과 `practice_result_id_seq`·`practice_best_id_seq`의 소유자가 `postgres`(`pg_class.relowner`), ② 두 테이블의 `pg_class.relacl`에서 `core_writer` 항목이 `core_writer=r/postgres`(SELECT만) 하나뿐이고, `has_table_privilege`의 INSERT·UPDATE·DELETE·TRUNCATE·REFERENCES·TRIGGER가 모두 false, ③ 두 sequence에 `core_writer` 권한 없음(`has_sequence_privilege`의 USAGE·SELECT·UPDATE가 false). 하나라도 다르면 즉시 바로잡고 다시 확인한다(2026-12-15 사례, [#238](https://github.com/daven-park/IGotTicket/issues/238)). `kubectl auth can-i`로 deployer 권한이 `get`만인지 확인한다.
2. 백업: `python3 scripts/gke/db_release.py backup --out ~/.local/share/igotticket/db-backups` 로 core(`ticketing`)·game(`practice`)을 `pg_dump --format=custom`으로 받는다. 저장소 안의 무시되지 않은 경로는 거부한다. 출력 JSON(파일, SHA-256, 크기, `backed_up_at`)을 보관한다.
3. 대상 release: 성공한 `GKE develop images` 실행의 `gke-develop-release` artifact(`gh run download <run> -n gke-develop-release`)를 받는다.
4. 승인: `python3 scripts/gke/db_release.py approve --release <release.json> --backup-summary <backup.json> --approved-by <이름>` 은 live `gke-release-state`의 verified fingerprint를 from으로 `gke-db-approval`을 쓴다. 72시간 안에만 유효하고 대상 source SHA·fingerprint가 정확히 맞아야 한다.
5. 전개: 다음 예약 실행을 기다리거나 `GKE develop deploy controller`를 수동 실행한다. 결과가 VERIFIED면 verified fingerprint가 바뀌어 승인은 다시 쓰이지 않는다.
6. 확인: readiness·HTTPS·공개 API·화면을 점검하고 결과를 PROGRESS에 남긴다.
7. `DB_RESTORE_REVIEW`이면 앱은 이전 이미지로 돌아간 상태다. 이전 앱이 새 스키마로 정상 동작하는지 먼저 확인하고, 필요할 때만 core·game의 쓰기를 먼저 멈춘 뒤(예: 두 Deployment를 replica 0으로, 복원 후 원래 수로 되돌림) `restore --dump <파일> --database core|game --backup-summary <json> --confirm <SHA-256>`로 복원한다. 다른 DB용 덤프와 체크섬 불일치는 거부한다.

## 권한과 변경 경계

publisher: develop push·지정 workflow·`gke-test-images` 환경만 허용하고 GAR writer만 가진다.
deployer: main controller·허용 event·`gke-test-deploy` 환경만 허용한다. GKE get/connect와 GAR reader,
core/game Deployment get/patch, 지정 ConfigMap get/update, worker 확인을 위한 Node list만 허용한다.
Secret 조회·exec·PVC API·scale subresource·cluster resize 권한은 부여하지 않는다.
Deployment patch는 RBAC만으로 필드를 제한하지 못한다. 검토된 controller가 image/annotation만 구성하고
replica·Caddy·env·data 선언은 보존한다. 관리자가 workflow를 변경하는 신뢰 경계까지 막는 admission 정책은 아니다.
GKE DNS API endpoint와 단기 인증을 쓰며 operator IP allowlist는 보존한다.

| 설정 | 값 |
| --- | --- |
| CLOUD_PLATFORM | gcp |
| AWS_DEVELOP_DEPLOY_ENABLED / AWS_OBSERVABILITY_DEPLOY_ENABLED | false |
| LEGACY_GCP_EXECUTION_ENABLED | false |
| GKE_DEVELOP_DEPLOY_ENABLED | 모든 gate와 controller 준비 후 true. false로 게시·배포를 중지할 수 있음 |

실제 Terraform 입력·state·plan·kubeconfig는 ignored 로컬 경로에 두며 커밋하지 않는다.
IaC 변경은 [test root](../infra/gcp-gke/test/main.tf), 최초 서비스 배포와 데이터 보존은
[GKE 절차](../deploy/gke-test/README.md)를 따른다. main 운영 자원과 데이터 이전은 이번 범위에 없다.

## 검증 기준

Python 계약 검사 `python -B scripts/gke/checks.py`, workflow actionlint, Terraform mock는 가벼운 정적·합성 검사다.
ROLL-01의 공연 페이지 응답 비교는 `scripts/gke/test_rollout_catalog.py`로 같은 Python 계약 검사에 포함한다. `scripts/rollout/**` 변경 PR에서도 실행하며 컨테이너와 클라우드 인증은 사용하지 않는다.
무거운 앱 check/build, game HTTP/JaCoCo, catalog class gate와 복귀 rehearsal은 disposable GitHub runner에서 실행한다.
root backend 커버리지는 독립 game/catalog 커버리지를 포함하지 않는다. 독립 검증은 원본 JaCoCo counter,
production class 분모, source tree와 실제 assertion을 대조한다.
실제 GCP 인증·권한·off-hours 보류와 실제 runtime rollout은 각각 별도 근거로 기록한다.
