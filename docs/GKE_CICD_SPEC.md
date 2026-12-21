# GKE develop 자동 배포와 main 검증 계약

## DEV-01, DEV-03, DEV-04 승인한 빌드만 기존 서버에 반영

2026-12-21 사용자가 기존 서버의 평일 예약을 유지하고 dev에서 검증한 develop 빌드를 수동 승인 후 승격하도록 실제 적용을 승인했다. 이 절이 아래 자동 반영과 시간 외 수동 우회 규칙에 우선한다. main 앱은 계속 검증만 한다.

- DEV-01 기존 서버의 test-pool에서 준비됐고 스케줄 가능한 노드만 센다. dev 또는 종료 중인 노드는 제외한다. scripts/gke/test_io.py의 `test_DEV_01_only_ready_test_workers`.
- DEV-03 현재 develop의 검증 manifest와 운영자 전용 gke-promotion의 approved가 완전히 같아야 한다. 승인 없음, 다른 실행, 형식 오류는 PROMOTION_REQUIRED로 보류한다. 중단된 배포 복구와 DB 변경 별도 승인을 유지한다. 배포기는 승인 하나만 읽을 수 있고 직접 승인하지 않는다. 수동 실행도 평일 09:10~17:30 KST 안에서만 새 배포가 가능하다. scripts/gke/test_promotion.py의 `test_DEV_03_controller_requires_approval`, `test_DEV_03_read_only_approval`.
- DEV-04 패치 전 승인 철회는 변경을 중단한다. 같은 파일의 `test_DEV_04_revoke_before_patch`. dev 운영자의 세션과 승인 명령은 develop 쪽에서 별도 구성한다.

2026-12-07 사용자가 develop/main 기준 GKE 자동화를 요청했고, **develop만 기존 테스트 GKE에 실제
자동 배포하며 main은 운영 환경 준비 전까지 검증만** 수행하도록 선택했다. 추가 production cluster,
namespace, 데이터 이전과 replica/HPA 확대는 하지 않는다.

## 대상과 동작

develop 대상은 project `igotticket-516502`, Seoul cluster/namespace `vr-test-gke`,
`https://igott.duckdns.org`다. core/game replica 각 1과 기존 PVC·TLS·Secret version을 보존한다.
main의 앱 소스는 승격하지 않고 별도 CI 설정 PR만 반영한다. develop에는 현재 미반영된 game/bridge와
배포 선언을 함께 검증해 PR로 통합한다. main push에는 cloud credential과 실제 배포 권한을 주지 않는다.

GitHub 기본 브랜치가 main이므로 develop의 성공한 build를 처리하는 workflow_run과 평일 09:15 KST
재확인 workflow 정의는 main에 둔다. 이 controller의 source는 검증된 develop commit만 허용한다.
main 앱 소스를 GKE에 배포하는 경로는 없다. 운영 시간 밖 또는 종료 30분 전부터 새 rollout은 대기하고,
다음 운영 시간의 controller가 최신 develop release를 반영한다. 대기를 실제 rollout 성공으로 기록하지 않는다.
DNS API kubeconfig는 native gcloud의 exec plugin으로 생성하고 token/client key/구형 auth-provider가 없음을
검사한다. 구형 gcp auth-provider를 만드는 action 옵션은 사용하지 않는다.

## 수락 기준

| ID | 관찰 결과·오류 경계 | 테스트/실제 근거 |
| --- | --- | --- |
| CD-01 | first-party repository ID/owner ID, develop ref, 정확한 workflow와 event를 검사한다. fork·PR·다른 ref·잘못된 source SHA·stale head는 인증/쓰기 전에 거부한다. main push는 검증/build만 한다. | `scripts/gke/test_cicd.py` context/artifact cases, workflow lint/PR CI |
| CD-02 | build publisher와 deployer를 분리하고 짧은 WIF 인증만 사용한다. publisher는 지정 GAR repository writer, deployer는 cluster get/connect·GAR reader와 namespace 내 지정 Deployment/ConfigMap 권한을 가진다. worker 0과 앱 readiness 장애를 구분하기 위해 Node 목록 읽기만 추가한다. Secret/exec/DB/PVC/scale subresource/cluster resize 권한은 없다. Deployment patch의 필드 제한은 controller의 image-only 구현으로 검사한다. | Terraform mock와 실제 WIF/RBAC positive/negative 검사 |
| CD-03 | full PR tests와 isolated core/game rehearsal 후 core/game/frontend를 immutable digest로 게시한다. frontend는 same origin, 미승인 UI/수집 off를 유지한다. manifest는 source SHA·run ID·DB migration fingerprint와 고정 이미지 참조만 담는다. | hosted test/build/publish와 manifest guard |
| CD-04 | controller는 성공한 develop build의 run/repository/event/workflow path/head SHA와 artifact를 검증한다. artifact zip은 정확한 JSON 한 개·작은 크기만 허용하고 내용은 실행하지 않는다. deploy 직전 branch head를 재확인한다. | artifact/fork/stale/zip negative cases |
| CD-05 | 현재 검증된 상태와 image가 일치할 때만 지정 app container image/annotation을 변경한다. replicas·env·Secret·data image·PVC·Service/TLS 설정은 그대로 유지한다. 단일 concurrency와 ConfigMap resourceVersion으로 상태 충돌을 거부한다. | image patch/state conflict/preservation cases, 실제 rollout |
| CD-06 | DB migration fingerprint가 바뀌고 CD-12 승인 조건을 충족하지 못하면 기존 runtime을 유지하고 `DB_REVIEW_REQUIRED`를 보고한다. readiness, GKE peer IP/TLS, public/private 경로 검사 실패 시 이전 검증 image로 복귀하고 복귀 확인 전 성공 처리하지 않는다. | failure/rollback/fingerprint cases와 실제 안전한 실패 rehearsal |
| CD-07 | 한국시간 평일 09:10–17:30의 rollout window와 가동 상태를 확인한다. off-hours에는 worker를 깨우거나 app image를 바꾸지 않고 pending release를 기록한다. 09:15 재확인 또는 수동 controller가 최신 성공 build를 선택한다. | clock/deferred/no-write cases와 실제 node 0 대기/다음 검증 |
| CD-08 | GKE DNS 기반 API endpoint를 IAM 인증으로 사용하고 기존 operator IP 제한은 유지한다. 정적 SA key, 로컬 cloud credential 복사, Secret/사용자 행/원시 stderr/token artifact는 금지한다. | endpoint Terraform/identity tests, 정제된 결과와 비밀 검사 |
| CD-09 | 현재 후보 → develop PR, main에는 CI/controller 파일만의 별도 PR로 반영한다. 기존 AWS 배포와 legacy GCP 경로는 꺼 두며 원본 서버/DB는 보존한다. 실제 IAM·repo flag·PR/CI·최종 실행을 각각 기록한다. | 정확한 PR diff/commit과 check 결과, 실제 develop 자동 게시/배포 또는 off-hours pending |

## 구현·검증 순서

SDD commit → 합성/infra red → 구현 → hosted green → 좁은 IAM/RBAC와 DNS endpoint 적용 → CI-only main PR과
develop 통합 PR → 활성화 → 실제 build/publish/controller 확인 순서다. 워크플로/운영 코드라 앱 coverage gate
제외지만 함께 승격되는 backend 변경은 기존 PR의 baseline/diff 95% gate와 독립 검증 규칙을 따른다.
무거운 테스트·Docker build는 disposable GitHub runner에서 수행하며 로컬에서는 편집/정적 검사만 한다.

이미 worker 0이면 pending 경로를 성공한 runtime 배포로 보고하지 않는다. 실제 기동 검증이 필요하면 기존
승인된 GKE에서 한시적으로 수행하고 운영 시간 밖 최종 worker 0과 평일 예약을 복구한다.
새로운 DB migration, main의 앱/운영 승격과 production 자원 생성은 별도 범위다.
Fingerprint는 core와 독립 game의 Flyway SQL을 모두 포함한다. 독립 game HTTP/JaCoCo와 catalog check도
게시 전 hosted gate로 실행하며 root backend 커버리지와 합산하지 않는다.
수동 workflow_dispatch의 verify_now는 이미 가동한 테스트 worker에서 운영 창 안에서 승인한 실패 후보를 재시도하는
용도다. push/workflow_run/schedule에서는 이 재시도를 허용하지 않고 CI 계정에는 node resize 권한을 주지 않는다.

## DEV-04 반영 순서와 복구

머지 전에 운영자가 기존 namespace에 빈 gke-promotion을 생성하고 기존 rollout Role에 해당 객체의 get만 추가한 뒤 읽기 권한을 확인한다. 이미 있는 승인은 초기화하지 않는다. 첫 패치 직전 철회는 기존 상태로 되돌려 PROMOTION_REQUIRED를 반환한다. DB 복원 경보 없이 다시 승인할 수 있다(test_DEV_04_cancel_before_migration). 실제로 롤백한 후보는 재검증 입력과 운영 창을 모두 요구한다(test_DEV_03_controller_requires_approval).

## 2026-12-08 예약 누락 복구 계약

실제 관측: GCP start는 09시에 성공했지만 GitHub 09:15 schedule run은 생성되지 않았고, active workflow와
기본 브랜치 main은 정상인데 release가 종일 pending이었다. GitHub 내부 누락 원인은 공개 실행 API로 확정할 수 없다.
수정 대상은 단일 best-effort 이벤트가 누락되면 재시도가 전혀 없는 구성이다.

| ID | 수락 기준 | 검사 |
| --- | --- | --- |
| CD-10 | 평일 KST 09:17,09:47,10:17,12:17,15:17,17:17에 재확인한다. 최초 시점을 놓쳐도 같은 날 후속 기회가 있고 모든 시점은 rollout window 안이다. 동일 release는 기존 UNCHANGED guard로 image patch 없이 종료한다. | scripts/gke/test_schedule.py, actionlint, hosted 계약 검사 |
| CD-11 | 현재 성공 develop artifact를 실제 GKE에 반영하고 readiness·GKE peer IP/TLS·core/game 공개 API·관리 경로 차단을 확인한 뒤 verified state와 실제 imageID를 대조한다. 데이터/PVC/Secret/Caddy·replica는 보존한다. | 실제 controller run과 정제된 검증 결과 |

예약 변경은 기본 브랜치의 CI-only PR로 반영하며 main 앱 source는 바꾸지 않는다. 변경된 cron 등록 이후
미래 자연 schedule run을 관측하기 전에는 예약의 실제 성공을 주장하지 않는다. 외부 예약 자체의 무누락을 보장하지 않는다.
GCP worker 평일 09–18시와 종료 30분 전 새 rollout 금지는 유지한다.

CD-11의 private HTTP 검사는 실제 Caddy가 차단하는 `/internal/practice/identity`와 `/actuator/health`를
사용한다. 존재하지 않는 `/internal/catalog`는 frontend SPA fallback200이며 내부 API가 노출된 증거가 아니다.
실제 배포에서 이 잘못된 health URL 때문에 정상 app의 rollback까지 실패로 기록된 회귀를 합성 HTTP 테스트로 고친다.

[WIF deployment pipelines](https://docs.cloud.google.com/iam/docs/workload-identity-federation-with-deployment-pipelines),
[GKE API authentication](https://docs.cloud.google.com/kubernetes-engine/docs/how-to/api-server-authentication),
[get-gke-credentials](https://github.com/google-github-actions/get-gke-credentials)를 따른다.

## 2026-12-14 DB migration 승인 계약

사용자 결정에 따라 운영자가 테스트 DB를 백업하고 해당 release를 명시적으로 승인하면 변경된 migration fingerprint로 배포할 수 있다.

| ID | 수락 기준 | 검사 |
| --- | --- | --- |
| CD-12 | controller는 같은 namespace의 `gke-db-approval`을 읽는다. `approval` JSON의 필드, 타입, 백업 목록을 엄격히 검증하고 현재 verified fingerprint, 배포 후보의 fingerprint와 source SHA가 모두 일치하는지 확인한다. 결정 시각 기준으로 승인 시각이 미래이거나 72시간을 넘었거나, 승인이 누락됐거나 유효하지 않으면 `DB_REVIEW_REQUIRED`를 보고한다. 수동 `verify_now`와 롤백한 후보의 재시도에도 먼저 승인을 확인한다. 승인된 후보도 운영 창, worker 가동 여부, readiness, smoke 검사를 거친다. 성공하면 verified fingerprint를 갱신한다. 실패하면 이전 앱 이미지로 복귀를 시도하고 `previous_release_restored_db_migrated` 또는 `rollback_not_verified`를 기록하며 워크플로 요약에 `DB_RESTORE_REVIEW`를 표시한다. DB 복원 여부는 운영자가 판단한다. deployer에는 이 ConfigMap의 `get`만 허용한다. `GITHUB_OUTPUT`이 없는 로컬 실행에서도 실패 상태를 JSON으로 출력한다. | `test_db_change_without_approval_still_requires_review`, `test_db_change_with_matching_fresh_approval_rolls_out`, `test_db_approval_rejects_mismatched_fingerprints_or_source`, `test_db_approval_rejects_stale_or_future_timestamps`, `test_failed_approved_migration_rolls_back_images_and_reports_restore_review`, `test_rbac_grants_only_get_on_the_db_approval_configmap`; 경계 테스트(작업자 추가): `test_db_approval_rejects_malformed_records`, `test_interrupted_db_migration_rollback_still_requires_restore_review`, `test_db_approval_adapter_handles_not_found_invalid_data_and_transport_errors`, `test_only_migration_rollback_exports_workflow_restore_review`, `test_db_approval_rejects_uppercase_hex`, `test_deploy_without_github_output_reports_without_keyerror`, `test_db_change_without_approval_blocks_verify_now`, `test_db_change_after_rollback_without_approval_still_requires_review` |
| CD-13 | 운영자 도구 `scripts/gke/db_release.py`는 운영자 자격 증명으로 테스트 GKE에 연결한다. `backup`은 `core`(`ticketing`), `game`(`practice`)의 custom dump를 `<core|game>-<UTC stamp>.dump`로 저장하고 DB 라벨, SHA-256, 바이트 수, 백업 시각 `backed_up_at`을 JSON 요약으로 출력한다. Git worktree 안에서는 Git이 무시하는 경로만 허용한다. `approve`는 live verified fingerprint, develop release JSON, 백업 요약과 승인자로 ConfigMap을 적용한다. 백업 시각이 승인 시각보다 미래이거나 72시간을 초과한 항목을 거부하며 각 백업의 `backed_up_at`을 승인에 기록한다. `restore`는 dump 파일명과 백업 요약에서 확인한 DB 라벨이 모두 `--database`와 일치하고 dump의 SHA-256이 요약과 `--confirm`에 일치할 때만 `pg_restore --clean --if-exists`를 실행한다. | `test_db_release_backup_streams_both_databases_and_records_sha256`, `test_db_release_approve_writes_the_configmap_from_live_state`, `test_db_release_restore_requires_the_matching_checksum`; 경계 테스트(작업자 추가): `test_db_release_refuses_unignored_worktree_backup`, `test_db_release_restore_refuses_a_dump_for_another_database`, `test_db_release_approve_rejects_a_stale_backup_summary` |

`approval` JSON 최상위 필드는 `schema`(정수 1), `from_fingerprint`, `to_fingerprint`(각 64자리 소문자 16진수),
`source_sha`(40자리 소문자 16진수), `backups`, `approved_by`(비어 있지 않은 문자열),
`approved_at`(RFC3339 UTC)이다. `backups`는 `core`, `game` 각각 한 항목을 가지며 항목의 필드는
`database`, `sha256`(64자리 소문자 16진수), `bytes`(양의 정수), `backed_up_at`(RFC3339 UTC)이다.

운영자는 `backup --out ~/.local/share/igotticket/db-backups`를 실행하고 출력된 JSON 요약을 worktree 밖에
보관한다. 승인할 develop release의 `release.json`과 백업 요약을
`approve --release <release.json> --backup-summary <summary.json> --approved-by <name>`에 전달한다.
다음 운영 창 또는 가동 중인 테스트 worker에서 수동 `verify_now` 실행 후 검증 결과를 확인한다.
`DB_RESTORE_REVIEW`가 표시되면 복원 여부를 판단한다. 복원하기로 결정하면 컨트롤러 실행과 앱의 DB 쓰기를
중지한다. 백업 파일명과 요약을 유지하고 해당 SHA-256으로
`restore --dump <file> --database <core|game> --backup-summary <summary.json> --confirm <sha256>`을 실행한다. 복원 후 Flyway 이력과 앱 동작을 확인한 뒤 배포를 재개한다.
