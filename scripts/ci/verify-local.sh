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

ci_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P) || exit 1
root=$(git rev-parse --show-toplevel) && cd "$root" || exit 1
git_dir=$(git rev-parse --absolute-git-dir) || exit 1
stamp="$git_dir/verify-local.ok"
rm -f -- "$stamp" || exit 1
head=$(git rev-parse --verify HEAD) || exit 1
base_revision=$(git rev-parse --verify --end-of-options "$base^{commit}") || exit 1
initial_status=$(git status --porcelain --untracked-files=all --ignore-submodules=none) || exit 1

cache="$git_dir/verify-local-cache"
system=$(uname -s) || exit 1
machine=$(uname -m) || exit 1
platform="$system-$machine"
mkdir -p "$cache" || exit 1
reports=$(mktemp -d "$cache/run.XXXXXX") || exit 1
unit_reports=
cleanup() {
  rm -rf -- "$reports"
  if [[ -n "$unit_reports" ]]; then
    rm -rf -- "$unit_reports"
  fi
}
trap cleanup EXIT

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
ci_helpers=false
rollout=false
infra=false
gke=false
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
    .github/workflows/pr-ci.yml) frontend=true; backend=true; e2e=true ;;
  esac
  case "$path" in
    practice-game/*|backend/src/*/java/*/domain/practice/*|backend/src/main/java/com/ticketing/game/*|\
    backend/src/main/java/com/ticketing/backend/global/response/ApiResponse.java|\
    backend/src/main/java/com/ticketing/backend/global/exception/UnauthorizedException.java|\
    backend/src/main/resources/db/migration/*|.dockerignore)
      practice=true ;;
    backend/external-concert-catalog/*|.github/workflows/gke-app-verification.yml|backend/gradlew|backend/gradle/*)
      practice=true; catalog=true ;;
  esac
  case "$path" in
    */QueueService.java|scripts/load/*|.github/workflows/repository-checks.yml) phase7=true ;;
  esac
  case "$path" in
    scripts/ci/*|.github/workflows/repository-checks.yml|scripts/aws/*|observability/aws/*|infra/aws/*|\
    .github/workflows/aws-images.yml|backend/src/main/resources/application.yml) ci_helpers=true ;;
  esac
  case "$path" in
    infra/*|deploy/*|scripts/ci/check-infra.sh|.github/workflows/repository-checks.yml) infra=true ;;
  esac
  case "$path" in
    deploy/*|scripts/load/*|docs/evidence/phase7-single-pod/*|scripts/ci/check-phase7-rollout.py|\
    scripts/ci/phase7-rollout-policy.json|scripts/ci/requirements-rollout.txt|.github/workflows/repository-checks.yml)
      rollout=true ;;
  esac
  case "$path" in
    scripts/gke/*|.github/workflows/gke-*.yml) gke=true ;;
  esac
  case "$path" in
    frontend/e2e/*|frontend/src/AppRoutes.tsx) e2e=true ;;
  esac
  case "$path" in
    backend/src/main/java/*)
      for pattern in ${catalog_patterns[@]+"${catalog_patterns[@]}"}; do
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

require_tools() {
  local instructions=$1 tool missing=0
  shift
  for tool in "$@"; do
    if ! command -v "$tool" >/dev/null; then
      printf 'Missing %s. %s\n' "$tool" "$instructions" >&2
      missing=1
    fi
  done
  return "$missing"
}

require_docker() {
  require_tools 'Install Docker Desktop or Docker Engine and start Docker.' docker || return 1
  if ! docker info >/dev/null 2>&1; then
    printf 'Start Docker Desktop or Docker Engine and check that docker info succeeds.\n' >&2
    return 1
  fi
}

prepare_venv() {
  local requirements=$1 key python_version
  key=$(git hash-object -- "$requirements") || return 1
  python_version=$(python3 -c 'import sys; print(sys.implementation.cache_tag)') || return 1
  venv="$cache/$python_version-$key"
  if [[ ! -x "$venv/bin/python" || ! -f "$venv/installed" ]]; then
    python3 -m venv "$venv" &&
      "$venv/bin/python" -m pip install --disable-pip-version-check -r "$requirements" &&
      touch "$venv/installed" || {
        printf 'Install Python 3 with venv and pip support, then retry installing %s.\n' "$requirements" >&2
        return 1
      }
  fi
}

safe_unit_tests() {
  "$rollout_venv/bin/python" "$ci_dir/run-safe-unit-tests.py" \
    --start-directory "$1" --pattern "$2" --output "$unit_reports/$3.json"
}

# The safe runner requires reports outside the checkout, including its .git.
create_unit_report_directory() {
  unit_reports=$(mktemp -d /tmp/verify-local-tests.XXXXXX)
}

normalize_frontend_lcov() {
  sed 's|^SF:src/|SF:frontend/src/|' frontend/coverage/lcov.info > "$reports/frontend-lcov.info"
}

coverage() {
  local module=$1 report=$2 branch_report=$3
  shift 3
  check "$module coverage baseline" python3 "$ci_dir/coverage-gate.py" \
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

if ! command -v python3 >/dev/null; then
  check 'Python 3' require_tools 'Install Python 3 with venv and pip support.' python3
  exit 1
fi
check 'Committed diff whitespace' git diff --check "$base_revision...$head"
check 'Documentation links' python3 "$ci_dir/check-doc-links.py"
check 'Spec test names' python3 "$ci_dir/check-spec-test-names.py" --base "$base_revision"
check 'Flyway migration numbers' python3 "$ci_dir/check-migration-numbers.py" --base "$base_revision"
if command -v gitleaks >/dev/null; then
  check 'Gitleaks branch history' gitleaks detect --log-opts="$base_revision..$head" \
    --redact=100 --no-banner --ignore-gitleaks-allow
else
  skip 'Gitleaks branch history' 'gitleaks is unavailable; install with brew install gitleaks or see the CI secrets job'
fi

coverage_ready=false
if "$frontend" || "$backend"; then
  if check 'Coverage dependencies' prepare_venv "$ci_dir/requirements-coverage.txt"; then
    coverage_venv=$venv
    coverage_ready=true
  fi
fi

frontend_ready=true
if { "$frontend" || "$e2e"; } &&
   ! check 'Node.js tools' require_tools 'Install Node.js 24, which includes npm.' node npm; then
  frontend_ready=false
elif { "$frontend" && [[ ! -x frontend/node_modules/.bin/vitest || ! -x frontend/node_modules/.bin/tsc ]]; } ||
     { "$e2e" && [[ ! -x frontend/node_modules/.bin/playwright ]]; }; then
  if ! check 'Frontend dependencies' in_directory frontend npm ci; then
    frontend_ready=false
  fi
fi

docker_ready=false
if "$frontend" || "$backend" || "$practice"; then
  if check 'Docker availability' require_docker; then
    docker_ready=true
  fi
fi

if "$frontend"; then
  if "$frontend_ready"; then
    if check 'Frontend Vitest coverage' python3 "$ci_dir/run-frontend-tests.py" \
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
  if "$docker_ready"; then
    check 'Frontend Docker image build' docker build \
      --build-arg VITE_API_BASE_URL=http://localhost:8080 \
      -t virtual-room-frontend:ci-local ./frontend
  fi
else
  skip 'Frontend tests, coverage, TypeScript, build and image' 'no frontend or PR CI workflow changes'
fi

java_ready=false
if "$backend" || "$practice" || "$catalog"; then
  if check 'Java tools' require_tools 'Install JDK 21 and set JAVA_HOME and PATH to use it.' java; then
    java_ready=true
  fi
fi

if "$backend"; then
  if "$java_ready" && check 'Backend Gradle check and JaCoCo' in_directory backend ./gradlew check; then
    jacoco=backend/build/reports/jacoco/test/jacocoTestReport.xml
    coverage backend "$jacoco" "$jacoco" \
      --src-roots backend/src/main/java --include 'backend/src/main/java/**'
  fi
  if "$docker_ready"; then
    check 'Backend Docker image build' docker build -t virtual-room-backend:ci-local ./backend
  fi
else
  skip 'Backend tests, coverage and image' 'no backend or PR CI workflow changes'
fi

if "$practice"; then
  if "$java_ready" && check 'Practice-game tests and bootJar' bash backend/gradlew -p practice-game test bootJar &&
     "$docker_ready" &&
     check 'Practice-game fixture tools' require_tools 'Install OpenSSL, curl, JDK 21 (keytool), and Python 3 (python3).' \
       openssl curl keytool python3; then
    if [ "$platform" = "Linux-x86_64" ]; then
      if check 'Practice-game HTTP and image fixtures' bash practice-game/tests/verify.sh; then
        check 'Practice-game evidence' python3 practice-game/tests/evidence.py practice-game
      fi
    else
      # Docker host networking does not reach the host outside Linux; CI runs these fixtures.
      skip 'Practice-game HTTP and image fixtures' "platform $platform has no Docker host networking; CI runs them on Linux"
    fi
  fi
else
  skip 'Practice-game tests, bootJar and HTTP fixtures' 'no practice sources or standalone verification paths changed'
fi

if "$catalog"; then
  if "$java_ready"; then
    check 'External concert catalog' bash backend/gradlew -p "$catalog_project" check --no-daemon
  fi
else
  skip 'External concert catalog' 'no catalog sources or standalone verification paths changed'
fi

rollout_ready=false
if "$ci_helpers" || "$phase7" || "$rollout" || "$infra"; then
  if check 'Rollout Python dependencies' prepare_venv "$ci_dir/requirements-rollout.txt"; then
    rollout_venv=$venv
    if check 'Private unittest report directory' create_unit_report_directory; then
      rollout_ready=true
    fi
  fi
fi

if "$ci_helpers"; then
  if "$rollout_ready"; then
    if [ "$platform" = "Linux-x86_64" ]; then
      check 'CI helper tests' safe_unit_tests scripts/ci/tests 'test_*.py' ci-helpers
    else
      # ponytail: the AWS fixture and Phase 7 helper tests need Linux x86-64 and fail on develop too; CI runs the full suite.
      check 'Verify-local helper tests' safe_unit_tests scripts/ci/tests 'test_verify_local.py' ci-helpers
      skip 'Other CI helper tests' "platform $platform; repository-checks runs them on Linux x86-64"
    fi
  fi
else
  skip 'CI helper tests' 'no CI helper or helper input changes'
fi

helm_ready=false
if "$rollout" || "$infra" || "$phase7"; then
  if check 'Helm availability' require_tools 'Install Helm 3.18.3 (https://helm.sh/docs/intro/install/).' helm; then
    helm_ready=true
  fi
fi

if "$phase7"; then
  if "$rollout_ready" && "$helm_ready"; then
    if [ "$platform" = "Linux-x86_64" ]; then
      check 'Phase 7 runner tests' safe_unit_tests scripts/load/tests 'test_*.py' phase7-runner
    else
      # Trace preservation and retention tests need Linux x86-64 (they fail on develop too); the queue Lua pins run everywhere.
      check 'Phase 7 queue pin tests' safe_unit_tests scripts/load/tests 'test_phase7_redis_*.py' phase7-redis
      check 'Phase 7 bounded capacity tests' safe_unit_tests scripts/load/tests test_phase7_bounded_capacity_local.py phase7-capacity
      skip 'Other Phase 7 runner tests' "platform $platform; repository-checks runs them on Linux x86-64"
    fi
  fi
else
  skip 'Phase 7 runner tests' 'no QueueService.java, scripts/load or repository-checks workflow changes'
  if { "$rollout" || "$infra"; } && "$rollout_ready" && "$helm_ready"; then
    check 'Phase 7 tracing Helm tests' safe_unit_tests scripts/load/tests test_phase7_tracing_helm.py tracing-helm
    check 'Phase 7 numeric-values tests' safe_unit_tests scripts/load/tests test_phase7_numeric_values.py numeric-values
    if [ "$platform" = "Linux-x86_64" ]; then
      check 'Phase 7 rollout guard tests' safe_unit_tests scripts/load/tests test_phase7_rollout_guard.py rollout-guard
    else
      # 13 failures and 2 errors on develop on macOS too; repository-checks runs it on Linux.
      skip 'Phase 7 rollout guard tests' "platform $platform; repository-checks runs them on Linux x86-64"
    fi
  fi
fi

if "$rollout"; then
  if "$rollout_ready" && "$helm_ready"; then
    PHASE7_ROLLOUT_BASE_REVISION="$base_revision" check 'Phase 7 rollout' \
      "$rollout_venv/bin/python" "$ci_dir/check-phase7-rollout.py"
  fi
else
  skip 'Phase 7 rollout' 'no rollout inputs or repository-checks workflow changes'
fi

if "$infra"; then
  if check 'Terraform availability' require_tools \
      'Install Terraform 1.15.3 (https://developer.hashicorp.com/terraform/install).' terraform && "$helm_ready"; then
    check 'Infrastructure' bash "$ci_dir/check-infra.sh"
  fi
else
  skip 'Infrastructure' 'no infrastructure, deployment, checker or repository-checks workflow changes'
fi

if "$gke"; then
  check 'GKE pipeline contracts' python3 -B "$ci_dir/../gke/checks.py"
else
  skip 'GKE pipeline contracts' 'no scripts/gke or GKE workflow changes'
fi

if "$e2e" && "$frontend_ready"; then
  if ! check 'UX browser tests' python3 "$ci_dir/run-ux-e2e.py"; then
    printf 'If Chromium is missing, run npx playwright install chromium from frontend.\n' >&2
  fi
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
