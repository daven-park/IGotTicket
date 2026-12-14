# 저장소 검증과 스킬의 역할

## 경계

개인 스킬 `virtual-room-experiment`는 개념 설명·작업 순서·검증 선택·결과 기록만 안내한다.
검사 구현은 저장소 scripts/ci와 workflow가 담당한다. 스킬은 사용자 홈에 설치되므로 Git clone에
자동 포함되지 않는다. 스킬이 없어도 아래 검사를 직접 실행할 수 있다.

## 로컬과 PR 검사

검사는 Git index(스테이징된 내용)를 대상으로 한다. 검토한 파일을 경로별로 add한 후 실행한다.

```bash
python3 scripts/ci/check-doc-links.py
python3 -m unittest discover -s scripts/ci/tests
bash scripts/ci/check-secrets.sh staged
bash scripts/ci/check-secrets.sh history
bash scripts/ci/check-infra.sh
```

- 링크 검사: inline 상대 파일/디렉터리 링크의 추적 여부. 외부 URL·heading anchor·reference-style 링크는 제외.
- Gitleaks 8.30.1: staged diff와 전체 reachable history를 구분. redaction 활성화, 탐지 시 실패.
  탐지 없음은 무유출 보증이 아니며 민감 파일·이미지·artifact 수동 점검은 SECURITY.md를 따른다.
- IaC: index를 임시 경로에 내보내 fmt, backend 비활성 init/validate, mock plan test, Helm lint/render 실행.
  실제 tfvars/state·GCP backend를 사용하지 않으며 apply나 클러스터 변경을 하지 않는다.
  provider 다운로드에는 네트워크가 필요하다. mock 성공은 quota/API 권한·서버 admission 검증이 아니다.
- [CI](../.github/workflows/repository-checks.yml)는 develop/main PR과 수동 실행에 동작한다.
  required status 등록·branch protection은 별도 저장소 설정이며 이번 작업에서 변경하지 않는다.

선택적 로컬 hook은 [.githooks/pre-commit](../.githooks/pre-commit)에 있다.
기존 hook 설정과 다른 worktree 영향을 확인한 뒤 `git config --local core.hooksPath .githooks`로 활성화한다.
이번 작업은 사용자 hook 설정을 자동 덮어쓰지 않는다. hook 우회가 가능하므로 CI도 유지한다.

### Actions 사용량 최소화

G-M (2026-12-13 사용자 결정). PR의 변경 경로로 실행할 검사를 선택한다.

| Workflow | PR 대상과 검사 입력 |
| --- | --- |
| Repository safety checks | develop/main의 모든 PR에서 문서, 비밀정보, Phase 7 runner, 인프라를 검사한다. |
| PR CI | develop/main PR에서 backend, frontend, practice-game, 해당 workflow, 커버리지 및 프런트엔드 테스트 도구와 `scripts/test/**`를 검사한다. |
| GKE standalone application gates | develop PR에서 practice-game, 외부 공연 카탈로그, 두 모듈이 공유하는 backend 소스, `backend/src/main/resources/db/migration/**`, Gradle wrapper, 루트 `.dockerignore`, 해당 workflow를 검사한다. |
| GKE pipeline contracts | develop/main PR에서 deploy, scripts/gke, scripts/rollout, infra, actionlint 설정을 포함한 `.github/**` 변경을 검사한다. |
| AWS checks | develop/main PR에서 AWS 스크립트, 인프라, 관측성, workflow, 배포 설정과 공용 Caddy 도구, 검사 도구, 데모 SQL 입력을 검사한다. 수동 실행도 지원한다. |

`docs/**`나 루트 Markdown만 바뀐 PR은 Repository safety checks만 실행한다. 소스나 인프라 경로 아래 Markdown에는 해당 경로의 PR 필터가 적용된다. 경로 필터로 생략된 workflow는 검사 상태를 보고하지 않으며, 현재 플랜에는 필수 상태 검사가 없다. 새 PR 실행은 같은 workflow의 해당 PR 이전 실행을 취소한다.

GKE 이미지 workflow는 `docs/**`, 루트 Markdown(`*.md`), `.github/ISSUE_TEMPLATE/**`만 바뀐 develop push에서 애플리케이션, 저장소, 파이프라인, standalone의 네 재사용 검사와 `publish` 잡을 모두 생략한다. `frontend/public`이나 `backend/src/main/resources` 아래의 Markdown 변경도 develop 검증을 시작한다. 실행되는 GKE, AWS 이미지 workflow와 저장소 검사 수동 실행은 공통 저장소 검사를 통해 AWS 검사도 실행한다. GKE 배포 후보는 현재 develop SHA와 일치해야 하므로, 아직 배포되지 않은 빌드 뒤에 문서 전용 push가 들어오면 다음 이미지 빌드까지 새 배포가 대기할 수 있다.

기존 호출자 동시 실행 그룹 `gke-develop-build`와 `aws-images`에서는 새 push 실행이 앞서 대기 중인 push 실행을 교체할 수 있다.

경로 필터는 `test_pr_workflows_cover_only_their_inputs`, `test_aws_checks_run_only_on_aws_paths`, `test_gke_develop_skips_documentation_only_pushes`, `test_verify_local_selects_practice_for_shared_build_inputs`에서 검증한다.

- [`test_pr_workflows_cover_only_their_inputs`](../scripts/ci/tests/test_cloud_transition.py#L27)
- [`test_pr_workflows_cancel_superseded_runs_per_pull_request`](../scripts/ci/tests/test_cloud_transition.py#L68)
- [`test_aws_checks_run_only_on_aws_paths`](../scripts/ci/tests/test_cloud_transition.py#L79)
- [`test_image_workflows_keep_aws_checks_through_repository_checks`](../scripts/ci/tests/test_cloud_transition.py#L103)
- [`test_gke_develop_skips_documentation_only_pushes`](../scripts/ci/tests/test_cloud_transition.py#L118)

GKE standalone gates의 `game-http`는 practice-game `bootJar`가 실패하면 빌드 로그(stdout·stderr를 원래 순서로 합친 것) 마지막 80줄만 출력한다(`test_game_gate_keeps_the_last_error_after_many_warnings`). HTTP와 fixture 검사의 출력은 계속 숨긴다(`test_game_gate_prints_the_build_log_when_the_jar_fails`).

Gradle을 실행하는 job(PR CI `backend`, GKE standalone `game-http`·`catalog`)은 `gradle/actions/setup-gradle`로 의존성 cache를 복원한다. cache 저장은 PR CI `backend`가 `main`·`develop` push에서, standalone 두 job이 `develop` push에서 한다(main 검증은 standalone을 호출하지 않는다). PR은 읽기만 한다. Docker 안의 Gradle 빌드(이미지 게시·rehearsal)는 러너 cache를 쓰지 못하므로, 세 모듈(`backend`, `practice-game`, `backend/external-concert-catalog`)의 의존성과 plugin을 Google의 Maven Central mirror(`maven-central.storage-download.googleapis.com`)에서 먼저 받고 `mavenCentral()`·`gradlePluginPortal()`로 fallback한다(`test_gradle_builds_resolve_from_the_maven_central_mirror_first`). mirror의 checksum은 Maven Central과 같다. 남은 위험(사용자 수용 2026-12-14): Docker 빌드는 러너 cache를 쓰지 못해 mirror에 없는 모듈이나 mirror 장애 시 Maven Central·Plugin Portal로 가거나 실패할 수 있다. 개선은 [Docker 빌드 cache 연결](https://github.com/daven-park/IGotTicket/issues/236)로 추적한다. cache 없이 매번 Maven Central에서 받으면 429(Too Many Requests)로 간헐 실패한다(2026-12-14 develop run 49248738951, `test_gradle_jobs_restore_and_save_the_dependency_cache_on_develop`, #233).

## 로컬 검증과 에이전트 hook

**GH-01.** 푸시할 커밋에서 `scripts/ci/verify-local.sh [--base origin/develop] [--e2e]`를 실행한다.
항상 커밋 diff 공백, 문서 링크, 신규 테스트 이름, Flyway 버전을 검사한다. Gitleaks가 있으면 `base..HEAD`를 마스킹해 검사한다.
경로별 검사 선택에는 `base...HEAD`의 변경과 스테이징, 미스테이징, 미추적 변경을 포함한다.

- `frontend/**` 변경 시 Vitest 커버리지, `tsc -b`, `npm run build`, baseline gate, diff coverage 95%, Docker 이미지 빌드를 실행한다.
- `backend/**` 변경 시 CI와 같은 `./gradlew check`(JaCoCo 줄 80%, 분기 60% 포함), baseline gate, diff coverage 95%, Docker 이미지 빌드를 실행한다. PR CI workflow 변경 시 두 앱 검사와 UX 브라우저 검사도 실행한다.
- 백엔드의 practice 도메인, practice-game의 공유 소스, `backend/src/main/resources/db/migration/**`, 루트 `.dockerignore`, `practice-game/**` 변경 시 practice-game의 `test bootJar`와 `bash practice-game/tests/verify.sh`, 후속 증거 검사를 실행한다. 외부 콘서트 카탈로그 모듈이나 해당 `sourceSets`에 포함된 공유 소스 변경 시 카탈로그의 `check`를 실행한다. 공용 Gradle wrapper나 GKE 앱 검증 workflow 변경 시 두 standalone 앱 검사를 실행한다.
- `scripts/ci/**`, 저장소 검사 workflow, `scripts/aws/**`, `observability/aws/**`, `infra/aws/**`, `.github/workflows/aws-images.yml`, `backend/src/main/resources/application.yml` 변경 시 CI helper unittest discovery를 실행한다. `QueueService.java`, `scripts/load/**`나 저장소 검사 workflow 변경 시 Phase 7 runner 단위 테스트를 실행한다.
- `infra/**`, `deploy/**`, 저장소 검사 workflow, `scripts/ci/check-infra.sh` 변경 시 `bash scripts/ci/check-infra.sh`를 실행한다. `deploy/**`, `scripts/load/**`, Phase 7 증거, rollout 검사 스크립트, 정책, 의존성 또는 저장소 검사 workflow 변경 시 `check-phase7-rollout.py`를 실행한다. 이 경로들에서는 관련 tracing, numeric-values, rollout guard 테스트도 실행한다.
- `scripts/gke/**`나 GKE workflow 변경 시 `python3 -B scripts/gke/checks.py`를 실행한다. `frontend/e2e/**`, `frontend/src/AppRoutes.tsx` 변경이나 `--e2e` 지정 시 UX 브라우저 테스트를 실행한다.

[PR CI](../.github/workflows/pr-ci.yml)의 coverage gate와 [저장소 CI](../.github/workflows/repository-checks.yml)의 Phase 7 실행기를 사용한다. Python 가상 환경과 커버리지 결과는 해당 워크트리의 Git 디렉터리에 둔다. safe unittest 결과는 체크아웃 밖의 비공개 임시 디렉터리에 기록하고 실행 후 삭제한다. 검사마다 결과를 출력하고, 모든 검사에 성공하고 작업 트리가 깨끗한 경우에만 Git 디렉터리의 `verify-local.ok`에 검증한 HEAD SHA를 기록한다.
practice-game 검증 스크립트는 macOS와 CI에 모두 있는 `python3`를 호출한다. Docker host networking이 호스트에 닿지 않는 Linux x86-64 밖의 환경에서는 practice-game HTTP·이미지 fixture(`practice-game/tests/verify.sh`)와 증거 검사를 사유와 함께 SKIP하고 CI가 실행한다(`test_verify_local_skips_practice_host_network_fixtures_off_linux`). 플랫폼은 항상 `uname -s`와 `uname -m`으로 결정한다. `VERIFY_LOCAL_PLATFORM`이 설정된 Linux x86-64에서도 선택된 Linux 검사를 모두 실행한다(`test_verify_local_ignores_a_platform_override_env`). Linux x86-64 밖에서는 Phase 7 실행기 테스트 중 대기열 Lua 고정값 검사(`test_phase7_redis_*.py`, `test_phase7_bounded_capacity_local.py`)만 실행하고 나머지는 SKIP한다(`test_verify_local_runs_only_queue_pin_tests_off_linux`). 나머지 중 trace 보존과 retention 등 54건은 develop에서도 macOS에서 실패한다. 배포·rollout 변경에서 선택되는 `test_phase7_rollout_guard.py`도 develop에서 macOS 실패(13 failures, 2 errors)라 Linux x86-64 밖에서는 SKIP한다(`test_verify_local_runs_the_rollout_guard_only_on_linux`). tracing Helm과 numeric-values 검사는 계속 실행한다. practice 증거 검사에서 생성하는 `practice-game/evidence.json`, `practice-game/inventory.json`, `backend/evidence.json`, `backend/inventory.json`은 Git에서 무시한다.
프런트엔드와 백엔드 Docker 빌드는 이미지별로 고정 로컬 태그 `ci-local`을 재사용한다.

PR에서는 위 Actions 경로 필터에 따라 workflow를 실행한다. 로컬 검사에 해당하는 변경 경로가 없으면 사유와 함께 `SKIP`으로 표시한다. 해당 경로에 필요한 도구가 없으면 설치 방법을 출력하고 `FAIL`로 처리한다. AWS 전용 잡, GCP 인증이 필요한 잡, 원격 검증과 artifact 업로드는 CI에서 처리한다.

**GH-02.** `check-spec-test-names.py`는 `--base <rev>`의 `base...HEAD` 또는 `--staged` diff에서 새로 추가된 Java `@DisplayName`, JS/TS `it`, `test`, `it.each`, Playwright `test`의 문자열 이름을 찾는다. JS/TS의 `.only`, `.skip` 및 보간 없는 태그 미지정 템플릿 리터럴 제목도 포함한다. `node_modules`와 빌드 출력은 제외하고, 작업 트리의 `docs/**/*.md`에 이름이 그대로 없는 경우 이름을 출력하고 실패한다. 이름이 공백으로 구분된 하나 이상의 요구사항 ID(`[A-Z][A-Z0-9]*(-[A-Z0-9]+)+`)로 시작하면, 같은 문서에 각 ID와 접두어 뒤의 이름이 그대로 있을 때도 통과한다. `check-migration-numbers.py --base <rev>`는 백엔드, practice-game(해당 경로가 있을 때), 외부 콘서트 카탈로그의 Flyway 디렉터리를 각각 검사한다. 같은 위치의 버전 중복 또는 해당 위치의 기준 리비전 최대 버전 이하인 추가 버전은 실패한다. 커밋 hook은 `--staged`로 인덱스의 migration을 검사한다.

**GH-03.** 프로젝트의 Claude Code Bash `PreToolUse` hook은 `git -C`, 선행 `cd` 또는 도구의 현재 디렉터리에서 대상 워크트리를 찾는다. `git commit` 전에 staged diff 공백, staged 테스트 이름, `origin/develop` 기준 migration 버전을 검사한다. `git push`에는 현재 HEAD와 일치하는 워크트리 stamp가 필요하다. 검사 실패는 수정 방법과 함께 차단한다. 대상 워크트리에 해당 스크립트가 아직 없으면 안내 메시지와 함께 허용한다. Git 외 명령은 그대로 허용한다.
같은 Bash 호출에서 커밋 후 푸시하려면 새 HEAD를 먼저 검증할 수 있도록 호출을 나눈다.

대상 경로가 아직 없으면 가장 가까운 기존 상위 디렉터리에서 Git 저장소를 찾는다. Git 저장소 밖의 경로에서는 hook이 조용히 허용한다. hook은 괄호 그룹, 중괄호 그룹, `then`, `do`, `else`, `time`, `exec`, `sudo`, `nohup`, `env`(`-u NAME`, `-i`, `NAME=value`), `bash -c`, `sh -c` 안의 직접 Git 명령도 확인한다. Git 전역 옵션 `--work-tree`, `--git-dir`와 뒤따르는 값을 넘긴 뒤 명령을 확인한다.

### 한계

- 커밋 검사는 호출 시점의 인덱스를 읽는다. `git add && git commit`에서 나중에 스테이징하는 내용과 `git commit -a`, `git commit -am`에서 자동 스테이징하는 내용은 커밋 검사에 포함되지 않는다.
- push stamp는 현재 HEAD를 확인한다. 다른 브랜치나 SHA를 가리키는 refspec의 커밋은 별도로 검증한다.
- 로컬에 Gitleaks가 없으면 설치 안내와 함께 `SKIP`으로 기록한다. 전체 이력의 비밀값 검사는 CI의 `secrets` 잡에서 판정한다.

`scripts/ci/tests/test_verify_local.py`에서 임시 Git 저장소로 다음 수락 기준을 검사한다.

| 요구사항 | 테스트 |
| --- | --- |
| GH-01 | `test_verify_local_writes_stamp_only_on_full_pass` |
| GH-01 | `test_verify_local_backend_runs_the_ci_gradle_check` |
| GH-01 | `test_verify_local_runs_ci_helper_tests_when_scripts_ci_changes` |
| GH-01 | `test_verify_local_writes_the_stamp_after_practice_evidence_runs` |
| GH-01 | `test_verify_local_reuses_the_local_docker_tag` |
| GH-01 | `test_verify_local_runs_ci_helper_tests_when_their_inputs_change` |
| GH-02 | `test_spec_names_reports_added_test_names_missing_from_docs` |
| GH-02 | `test_spec_names_passes_when_every_added_name_is_documented` |
| GH-02 | `test_migration_numbers_reject_duplicate_versions` |
| GH-02 | `test_migration_numbers_reject_a_new_version_not_above_the_base` |
| GH-02 | `test_migration_numbers_check_each_location_separately` |
| GH-02 | `test_migration_numbers_reject_duplicates_in_the_catalog_location` |
| GH-03 | `test_hook_denies_commit_when_staged_checks_fail` |
| GH-03 | `test_hook_denies_push_without_a_matching_stamp` |
| GH-03 | `test_hook_allows_push_with_a_matching_stamp` |
| GH-03 | `test_hook_ignores_non_git_commands` |
| GH-03 | `test_hook_allows_git_in_a_directory_that_does_not_exist_yet` |
| GH-03 | `test_hook_gates_push_behind_sudo_nohup_and_env_options` |
| GH-03 | `test_hook_gates_push_into_a_new_subdirectory_of_a_repository` |

- macOS 등 Linux x86-64가 아닌 환경에서는 `scripts/ci/tests` 중 `test_verify_local.py`만 실행하고 나머지는 SKIP한다. AWS fixture 경로와 Phase 7 helper 테스트 12개가 develop에서도 해당 플랫폼에서 실패하기 때문이며, 전체 실행은 CI `repository-checks`가 판정한다.

## 좁은 탐지 예외

전체 history 검사에서 과거 `.github/workflows/pr-ci.yml`의 고정 JWT 테스트 문자열이 탐지됐다.
해당 값은 임시 CI 서비스의 테스트용이며 GKE runtime Secret을 참조하지 않는다.
현재 workflow는 실행마다 무작위 JWT_SECRET을 생성하도록 바꿨다.
`.gitleaksignore`는 commit `796dbabe60cc29e6e2ab48a058907ecdf30e5082`의
`generic-api-key`, 해당 파일 52행 fingerprint 한 건만 제외한다. 경로·규칙 전체 제외는 하지 않는다.
GitGuardian 등 다른 검사 도구의 경고를 닫았다는 뜻이 아니며 실제 자격 증명은 예외 처리하지 않는다.

도구 사용 기준: [Gitleaks 공식 문서](https://github.com/gitleaks/gitleaks).

## 2026-10-03 로컬 검증 결과

- 스킬 quick_validate 통과. 역할·승인 경계를 수동 검토했다. 실제 부하 실행을 통한 스킬 행동 검증은 미실행.
- 문서 링크 160개 대상 파일 확인, 링크 검사 회귀 테스트 4개 통과.
- Gitleaks 8.30.1 staged 및 192개 commit history 검사 통과(위 fingerprint 1건 제외).
  무작위 합성 토큰 stdin 검사에서 exit 1을 확인했다. 값·원본 탐지 출력은 보관하지 않았다.
- Terraform fmt 및 6개 root/module validate, mock plan test 4개 통과. Helm chart 2개 lint/render 통과.
- workflow/스킬 YAML 파싱 및 shell 문법 검사 통과. 실제 GitHub Actions 실행은 아직 하지 않았다.
- 기존 누락 Terraform 소스·테스트·README·lock 파일을 검토해 Git 반영 대상으로 포함했다.
  실제 tfvars/backend.hcl/state/plan은 제외했다. 기존 클라우드 리소스는 변경하지 않았다.

## 다음 실행

[Phase 7 계획](PHASE7_SINGLE_POD_CAPACITY.md)에 따라 지속 부하 runner를 구현·검증한다.
현재 검사는 부하를 생성하지 않으며 클라우드 비용 상한·복구 gate를 대신하지 않는다.

## 안전한 unittest 진단

Frontend와 UX의 테스트별 허용 필드·비밀 패턴 대체·고정 실패 분류는
[CI-EVIDENCE 계약](../scripts/ci/SAFE_UNITTEST.md#frontend--ux-per-test-evidence-ci-evidence)을 따른다.
`documents` job의 `scripts/ci/tests/test_*.py` discovery가 해당 합성 fixture 회귀도 실행한다.

[실행기와 필드 계약](../scripts/ci/SAFE_UNITTEST.md)을 따른다. 현재 checkout source를 실행하므로 index 검사와 구분하며, 실제 테스트는 기존 VM/CI에서 수행한다. CI는 parser 의존성을 [고정 목록](../scripts/ci/requirements-rollout.txt)으로 job 전용 venv에 설치한다. 원시 테스트·subprocess 출력은 보관하지 않고 안전한 결과만 실패 시에도 artifact로 남긴다.

기본 skip 판정은 기존 unittest와 같으며 skip 수/식별자를 명시한다. Collector/Helm을 모두 준비한 VM 완전 회귀는 `--fail-on-skip`을 선택한다. 0개 discovery·출력 실패·진단 budget 초과는 exit2이며 원래 test exit는 별도 보존한다. 이 helper의 정상 동작이 실제 app 부하/guard PASS를 뜻하지 않는다.
