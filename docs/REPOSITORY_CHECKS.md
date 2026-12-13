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

## 로컬 검증과 에이전트 hook

**GH-01.** 푸시할 커밋에서 `scripts/ci/verify-local.sh [--base origin/develop] [--e2e]`를 실행한다.
항상 커밋 diff 공백, 문서 링크, 신규 테스트 이름, Flyway 버전을 검사한다. Gitleaks가 있으면 `base..HEAD`를 마스킹해 검사한다.
경로별 검사 선택에는 `base...HEAD`의 변경과 스테이징, 미스테이징, 미추적 변경을 포함한다.

- `frontend/**` 변경 시 Vitest 커버리지, `tsc -b`, `npm run build`, baseline gate와 diff coverage 95%를 검사한다.
- `backend/**` 변경 시 `./gradlew test jacocoTestReport`, baseline gate와 diff coverage 95%를 검사한다.
- 백엔드 practice 도메인이나 `practice-game/**` 변경 시 practice-game의 `test bootJar`를 실행한다. 외부 콘서트 카탈로그 모듈이나 해당 `sourceSets`에 포함된 공유 소스 변경 시 카탈로그의 `check`를 실행한다.
- `QueueService.java`나 `scripts/load/**` 변경 시 Phase 7 runner 단위 테스트를 실행한다. `frontend/e2e/**`, `frontend/src/AppRoutes.tsx` 변경이나 `--e2e` 지정 시 UX 브라우저 테스트를 실행한다.

[PR CI](../.github/workflows/pr-ci.yml)의 coverage gate와 [저장소 CI](../.github/workflows/repository-checks.yml)의 Phase 7 실행기를 사용한다. Python 가상 환경과 결과 파일은 해당 워크트리의 Git 디렉터리에 둔다. 검사마다 결과를 출력하고, 모든 검사에 성공하고 작업 트리가 깨끗한 경우에만 Git 디렉터리의 `verify-local.ok`에 검증한 HEAD SHA를 기록한다.

**GH-02.** `check-spec-test-names.py`는 `--base <rev>`의 `base...HEAD` 또는 `--staged` diff에서 새로 추가된 Java `@DisplayName`, JS/TS `it`, `test`, `it.each`, Playwright `test`의 문자열 이름을 찾는다. `node_modules`와 빌드 출력은 제외하고, 작업 트리의 `docs/**/*.md`에 이름이 그대로 없는 경우 이름을 출력하고 실패한다. `check-migration-numbers.py --base <rev>`는 작업 트리의 백엔드와 practice-game Flyway 디렉터리에서 버전 중복을 찾고, 추가 버전이 기준 리비전의 최대 버전 이하이면 실패한다. 커밋 hook은 `--staged`로 인덱스의 migration을 검사한다.

**GH-03.** 프로젝트의 Claude Code Bash `PreToolUse` hook은 `git -C`, 선행 `cd` 또는 도구의 현재 디렉터리에서 대상 워크트리를 찾는다. `git commit` 전에 staged diff 공백, staged 테스트 이름, `origin/develop` 기준 migration 버전을 검사한다. `git push`에는 현재 HEAD와 일치하는 워크트리 stamp가 필요하다. 검사 실패는 수정 방법과 함께 차단한다. 대상 워크트리에 해당 스크립트가 아직 없으면 안내 메시지와 함께 허용한다. Git 외 명령은 그대로 허용한다.
같은 Bash 호출에서 커밋 후 푸시하려면 새 HEAD를 먼저 검증할 수 있도록 호출을 나눈다.

`scripts/ci/tests/test_verify_local.py`에서 임시 Git 저장소로 다음 수락 기준을 검사한다.

| 요구사항 | 테스트 |
| --- | --- |
| GH-01 | `test_verify_local_writes_stamp_only_on_full_pass` |
| GH-02 | `test_spec_names_reports_added_test_names_missing_from_docs` |
| GH-02 | `test_spec_names_passes_when_every_added_name_is_documented` |
| GH-02 | `test_migration_numbers_reject_duplicate_versions` |
| GH-02 | `test_migration_numbers_reject_a_new_version_not_above_the_base` |
| GH-03 | `test_hook_denies_commit_when_staged_checks_fail` |
| GH-03 | `test_hook_denies_push_without_a_matching_stamp` |
| GH-03 | `test_hook_allows_push_with_a_matching_stamp` |
| GH-03 | `test_hook_ignores_non_git_commands` |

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
