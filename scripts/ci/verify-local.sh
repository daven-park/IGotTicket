#!/usr/bin/env bash
set -uo pipefail

usage() {
  printf 'Usage: %s [--base <rev>] [--e2e]\n' "$0"
}

base=origin/develop
e2e=false
while (( $# )); do
  case "$1" in
    --base)
      if (( $# < 2 )) || [[ "$2" == -* ]]; then
        usage >&2
        exit 2
      fi
      base=$2
      shift
      ;;
    --e2e) e2e=true ;;
    -h|--help) usage; exit 0 ;;
    *) usage >&2; exit 2 ;;
  esac
  shift
done

root=$(git rev-parse --show-toplevel) && cd "$root" || exit 1
git_dir=$(git rev-parse --absolute-git-dir) || exit 1
stamp="$git_dir/verify-local.ok"
rm -f -- "$stamp" || exit 1
head=$(git rev-parse --verify HEAD) || exit 1
base_revision=$(git rev-parse --verify --end-of-options "$base^{commit}") || exit 1
initial_status=$(git status --porcelain --untracked-files=all --ignore-submodules=none) || exit 1

cache="$git_dir/verify-local-cache"
mkdir -p "$cache" || exit 1
reports=$(mktemp -d "$cache/run.XXXXXX") || exit 1
trap 'rm -rf -- "$reports"' EXIT

# Use NUL-separated paths so Git never quotes or splits a filename.
{
  git diff --name-only --no-renames -z "$base_revision...$head" -- &&
  git diff --name-only --no-renames -z HEAD -- &&
  git diff --cached --name-only --no-renames -z HEAD -- &&
  git ls-files --others --exclude-standard -z
} > "$reports/changed" || exit 1

frontend=false
backend=false
practice=false
catalog=false
phase7=false
catalog_project=backend/external-concert-catalog
catalog_patterns=()
while IFS= read -r pattern; do
  catalog_patterns+=("$pattern")
done < <(awk -F "'" '
  /sourceSets\.main\.java[[:space:]]*\{/ { sources = 1; next }
  sources && /^[[:space:]]*}/ { exit }
  sources && /^[[:space:]]*include[[:space:]]/ { print $2 }
' "$catalog_project/build.gradle" 2>/dev/null)
while IFS= read -r -d '' path; do
  case "$path" in
    frontend/*) frontend=true ;;
    backend/*) backend=true ;;
  esac
  case "$path" in
    backend/src/*/java/*/domain/practice/*|practice-game/*) practice=true ;;
  esac
  case "$path" in
    */QueueService.java|scripts/load/*) phase7=true ;;
  esac
  case "$path" in
    frontend/e2e/*|frontend/src/AppRoutes.tsx) e2e=true ;;
  esac
  case "$path" in
    "$catalog_project"/*) catalog=true ;;
    backend/src/main/java/*)
      for pattern in "${catalog_patterns[@]}"; do
        if [[ "${path#backend/src/main/java/}" == $pattern ]]; then
          catalog=true
          break
        fi
      done
      ;;
  esac
done < "$reports/changed"

passed=0
failed=0
skipped=0
check() {
  local label=$1
  shift
  if "$@"; then
    printf 'PASS %s\n' "$label"
    passed=$((passed + 1))
    return 0
  fi
  printf 'FAIL %s\n' "$label"
  failed=$((failed + 1))
  return 1
}

skip() {
  printf 'SKIP %s (%s)\n' "$1" "$2"
  skipped=$((skipped + 1))
}

in_directory() (
  cd "$1" || exit 1
  shift
  "$@"
)

prepare_venv() {
  local requirements=$1 key python_version
  key=$(git hash-object -- "$requirements") || return 1
  python_version=$(python3 -c 'import sys; print(sys.implementation.cache_tag)') || return 1
  venv="$cache/$python_version-$key"
  if [[ ! -x "$venv/bin/python" || ! -f "$venv/installed" ]]; then
    python3 -m venv "$venv" &&
      "$venv/bin/python" -m pip install --disable-pip-version-check -r "$requirements" &&
      touch "$venv/installed"
  fi
}

normalize_frontend_lcov() {
  sed 's|^SF:src/|SF:frontend/src/|' frontend/coverage/lcov.info > "$reports/frontend-lcov.info"
}

coverage() {
  local module=$1 report=$2 branch_report=$3
  shift 3
  check "$module coverage baseline" python3 scripts/ci/coverage-gate.py \
    --module "$module" --report "$report" --branch-report "$branch_report" \
    --baseline scripts/test/coverage-baseline.json --base-revision "$base_revision" \
    --output "$reports/$module-baseline-gate.json"
  if "$coverage_ready"; then
    check "$module diff coverage (95%)" "$coverage_venv/bin/diff-cover" "$branch_report" \
      --compare-branch "$base_revision" "$@" --fail-under 95 \
      --json-report "$reports/$module-diff-coverage.json"
  else
    skip "$module diff coverage (95%)" "coverage dependencies unavailable"
  fi
}

check 'Committed diff whitespace' git diff --check "$base_revision...$head"
check 'Documentation links' python3 scripts/ci/check-doc-links.py
check 'Spec test names' python3 scripts/ci/check-spec-test-names.py --base "$base_revision"
check 'Flyway migration numbers' python3 scripts/ci/check-migration-numbers.py --base "$base_revision"
if command -v gitleaks >/dev/null; then
  check 'Gitleaks branch history' gitleaks detect --log-opts="$base_revision..$head" \
    --redact=100 --no-banner --ignore-gitleaks-allow
else
  skip 'Gitleaks branch history' 'gitleaks is unavailable'
fi

coverage_ready=false
if "$frontend" || "$backend"; then
  if check 'Coverage dependencies' prepare_venv scripts/ci/requirements-coverage.txt; then
    coverage_venv=$venv
    coverage_ready=true
  fi
fi

frontend_ready=true
if { "$frontend" && [[ ! -x frontend/node_modules/.bin/vitest || ! -x frontend/node_modules/.bin/tsc ]]; } ||
   { "$e2e" && [[ ! -x frontend/node_modules/.bin/playwright ]]; }; then
  if ! check 'Frontend dependencies' in_directory frontend npm ci; then
    frontend_ready=false
  fi
fi

if "$frontend"; then
  if "$frontend_ready"; then
    if check 'Frontend Vitest coverage' python3 scripts/ci/run-frontend-tests.py \
      --output "$reports/frontend-test-counts.json" &&
      check 'Frontend LCOV paths' normalize_frontend_lcov; then
      coverage frontend frontend/coverage/coverage-summary.json "$reports/frontend-lcov.info" \
        --include 'frontend/src/**'
    fi
    check 'Frontend TypeScript' in_directory frontend npm exec -- tsc -b
    check 'Frontend build' in_directory frontend npm run build
  else
    skip 'Frontend tests, coverage, TypeScript and build' 'frontend dependencies unavailable'
  fi
else
  skip 'Frontend tests, coverage, TypeScript and build' 'no frontend changes'
fi

if "$backend"; then
  if check 'Backend Gradle tests and JaCoCo' in_directory backend ./gradlew test jacocoTestReport; then
    jacoco=backend/build/reports/jacoco/test/jacocoTestReport.xml
    coverage backend "$jacoco" "$jacoco" \
      --src-roots backend/src/main/java --include 'backend/src/main/java/**'
  fi
else
  skip 'Backend tests and coverage' 'no backend changes'
fi

if "$practice"; then
  check 'Practice-game tests and bootJar' bash backend/gradlew -p practice-game test bootJar
else
  skip 'Practice-game tests and bootJar' 'no practice changes'
fi

if "$catalog"; then
  check 'External concert catalog' bash backend/gradlew -p "$catalog_project" check
else
  skip 'External concert catalog' 'no catalog source changes'
fi

if "$phase7"; then
  if check 'Phase 7 dependencies' prepare_venv scripts/ci/requirements-rollout.txt; then
    check 'Phase 7 runner tests' "$venv/bin/python" scripts/ci/run-safe-unit-tests.py \
      --start-directory scripts/load/tests --pattern 'test_*.py' --output "$reports/phase7-runner.json"
  fi
else
  skip 'Phase 7 runner tests' 'no QueueService.java or scripts/load changes'
fi

if "$e2e" && "$frontend_ready"; then
  check 'UX browser tests' python3 scripts/ci/run-ux-e2e.py
elif "$e2e"; then
  skip 'UX browser tests' 'frontend dependencies unavailable'
else
  skip 'UX browser tests' 'no E2E or route changes and no --e2e'
fi

clean_head() {
  local current_status current_head
  current_status=$(git status --porcelain --untracked-files=all --ignore-submodules=none) || return 1
  current_head=$(git rev-parse --verify HEAD) || return 1
  if [[ -n "$initial_status" || -n "$current_status" || "$current_head" != "$head" ]]; then
    printf 'The worktree must be clean and HEAD must stay fixed to write a verification stamp.\n' >&2
    return 1
  fi
}

check 'Clean worktree and unchanged HEAD' clean_head
if (( failed == 0 )); then
  write_stamp() {
    printf '%s\n' "$head" > "$reports/verify-local.ok" &&
      mv -f -- "$reports/verify-local.ok" "$stamp"
  }
  check 'Verification stamp' write_stamp
fi

if (( failed )); then
  printf 'FAIL summary: %s passed, %s failed, %s skipped\n' "$passed" "$failed" "$skipped"
  exit 1
fi
printf 'PASS summary: %s passed, %s failed, %s skipped\n' "$passed" "$failed" "$skipped"
