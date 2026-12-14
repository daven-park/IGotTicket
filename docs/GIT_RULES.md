# Git 규칙

2026-12-07 사용자 선택이 아래 과거 AWS 매핑보다 우선한다. [GKE CI/CD](GKE_CICD_RUNBOOK.md): develop 실제 테스트 배포, main 앱 검증만, main CI/controller 설정만 별도 PR로 반영한다. 기능→develop 검증과 커밋·PR·보안 규칙은 계속 적용한다.

---

## 브랜치 전략

현재 환경별 실행 경로는 [배포 브랜치 기준](DEPLOYMENT_BRANCHES.md)을 따른다.
이전에는 GCP의 GKE dev와 VM production 경로를 운영했고 현재는 AWS 기준이다.
현재 AWS 실행과 준비 후보, 과거 GCP 자료의 보존은 [전환 기준](CLOUD_TRANSITION.md)을 따른다.

- `main`은 선택한 AWS 대상에 대해 배포 가능성을 검증한 안정 브랜치로 유지한다.
- `develop`은 로컬/테스트 환경 통합 브랜치로 사용한다.
- 기능 단위로 `feature/*`, `fix/*`, `chore/*` 브랜치를 생성하고, 먼저 `develop`에 병합한다.
- `develop`에서 빌드/로컬 테스트/필요 시 dev 배포를 검증한 뒤 `main`으로 반영한다.
- 백엔드 기능 개발은 기본적으로 **worktree 생성 후 작업**을 사용한다.
- 네이밍: `{type}/{기능명}`

### 브랜치 역할

| 브랜치 | 역할 | 포함 가능 항목 | 배포 대상 |
|--------|------|----------------|----------|
| `main` | 운영/포트폴리오 기준 안정 브랜치 | 배포 가능한 backend/frontend 소스, Dockerfile, 운영 compose/Terraform, 운영 문서 | 검토된 AWS 대상 |
| `develop` | 로컬/테스트 통합 브랜치 | 실험 기능, 로컬 helper, k6 스크립트, dev Terraform/GitOps 설정, dummy/feature-flagged 기능 | local 개발, AWS dev 검증과 후보 |
| `feature/*` | 기능 개발 | 기능 단위 변경 | 없음 |
| `fix/*` | 버그 수정 | 결함 수정과 회귀 테스트 | 없음 |
| `chore/*` | 설정/문서/정리 | 빌드, IaC, 문서, 저장소 정리 | 없음 |

| 타입 | 용도 | 예시 |
|------|------|------|
| `feat` | 새 기능 | `feat/concert-list` |
| `fix` | 버그 수정 | `fix/booking-duplicate` |
| `chore` | 설정/기타 | `chore/vite-config` |
| `style` | UI 스타일 | `style/waiting-room-ui` |
| `refactor` | 리팩토링 | `refactor/auth-hook` |

### 환경 매핑


현재 환경은 [AWS 전환 기준](CLOUD_TRANSITION.md)을 따른다. local은 compose, dev 검증은 AWS 원격,
EKS 후보 IaC는 `infra/aws/envs/dev`, chart는 `deploy/helm/virtual-room-aws`다.
후보 선언을 production 적용 완료로 취급하지 않는다.

<details>
<summary>이전 GCP 시기의 환경 매핑, 실행 이력 보존용</summary>

| 환경 | Git 기준 | Terraform | GitOps/배포 선언 |
|------|----------|-----------|------------------|
| local | `develop` | 필요 시 로컬 compose | `docker-compose.yml`, develop-only helper |
| dev/test | `develop` | `infra/envs/dev` 또는 VM baseline dev vars | `deploy/envs/dev` 또는 dev values |
| prod-like | `main` | `infra/envs/prod` 또는 `infra/vm-baseline` | `deploy/envs/prod` 또는 prod values |

초기 GCE 단일 VM baseline 단계에서는 `infra/vm-baseline`을 `main` 배포 기준으로 사용할 수 있다. 이후 GKE/GitOps 단계로 넘어가면 `infra/envs/{dev,prod}`와 `deploy/envs/{dev,prod}`를 추가해 환경별 선언을 분리한다.

</details>

---

## main 유지 기준

`main`은 선택한 AWS 대상과 rollback 경로를 검증한 상태로 유지한다. GCP 자동 배포는 재활성화하지 않는다.

### main에 유지

| 항목 | 이유 |
|------|------|
| `backend/`, `frontend/` 실제 소스 | MVP 런타임 코드 |
| `backend/Dockerfile`, `frontend/Dockerfile` | 컨테이너 빌드 |
| `docker-compose.yml` | VM baseline 배포 |
| `infra/vm-baseline/**` | GCE 단일 VM IaC |
| `infra/**/.terraform.lock.hcl` | Terraform provider 버전 고정 |
| `package-lock.json`, Gradle wrapper | 재현 가능한 빌드 |
| `docs/` 운영/아키텍처 문서 | 포트폴리오와 운영 기록 |

### main에서 제외

| 항목 | 처리 |
|------|------|
| `.env`, `*.env`, `terraform.tfvars`, `*.tfstate`, `.terraform/` | `.gitignore`, 절대 커밋 금지 |
| `node_modules/`, `frontend/dist/`, `backend/build/`, `.gradle/` | 빌드 산출물/캐시, 커밋 금지 |
| IDE/OS/에이전트 설정 (`.idea/`, `.DS_Store`, `.codex/`, `.claude/`, `.omc/`) | 로컬 전용, 커밋 금지 |
| 로컬 helper (`scripts/dev.sh` 등) | develop 전용 |
| 미구현/dummy 기능 노출 | feature flag로 비활성화하거나 main 병합 제외 |

### Feature Flag

main에 코드가 존재하더라도 운영에서 아직 노출하면 안 되는 기능은 기본값 `false`인 feature flag 뒤에 둔다.

| 환경변수 | 기본값 | 용도 |
|----------|--------|------|
| `VITE_ENABLE_INQUIRY` | `false` | 문의 UI/API 노출 |
| `VITE_ENABLE_ADMIN_DASHBOARD` | `false` | 미구현 관리자 대기열 대시보드 노출 |
| `VITE_ENABLE_EXTERNAL_CONCERTS` | `false` | 다른 예매처 공연 화면 노출. 수집(`CONCERT_AGGREGATOR_ENABLED`)과 사이트 약관 확인 뒤 켠다 |

---

## 커밋 규칙

- **함수/로직 단위로 짧게** 커밋 (한 커밋에 여러 기능 묶지 않기)
- 형식: `type: 설명`
- 이슈 완료 처리는 이슈 번호 기반으로 자동화한다.
  - PR 생성 시 해결한 이슈마다 **PR 본문**에 `Closes #이슈번호`, `Fixes #이슈번호`, `Resolves #이슈번호`를 명시한다. 커밋 메시지만으로 대체하지 않는다.
  - 여러 이슈는 각각 닫기 키워드를 붙인다. 예: `Closes #12, Fixes #14`.
  - 기본 브랜치는 현재 `main`이다. 기본 브랜치가 아닌 `develop` 대상 PR은 닫기 키워드만으로 Development 연결/자동 종료가 되지 않는다. [GitHub 공식 동작](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/linking-a-pull-request-to-an-issue)을 따른다.
  - develop PR에서도 해결 이슈 번호를 본문에 적고, 이슈 본문의 해결 PR 또는 Development에 실제 PR을 연결한다.
  - **병합 후** 해당 head의 검사·해결 범위와 이슈 state를 확인한다. 해결이 검증됐는데 열려 있으면 `gh issue close <번호> --reason completed`로 닫고 Closed를 재조회한다. 사용자의 2026-10-15 후속 요청에 따른 기본 절차다.
  - 미해결/부분 해결·별도 후속 범위는 닫기 키워드에서 제외하고 열린 이슈로 보존한다. 이슈를 삭제하지 않는다.

| 타입 | 용도 |
|------|------|
| `feat:` | 새 기능 추가 |
| `fix:` | 버그 수정 |
| `style:` | UI/스타일 변경 |
| `refactor:` | 리팩토링 |
| `chore:` | 설정/빌드/기타 |
| `docs:` | 문서 업데이트 |

### 커밋 예시
```
feat: add useAuth hook with JWT token storage
feat: add axios instance with refresh token interceptor
feat: add ConcertCard component
feat: add concert list search API call
fix: fix seat status not updating after booking
docs: update auth service implementation notes
```

---

## 작업 흐름

### 일반 기능 개발

```
1. develop 최신화
   git checkout develop
   git pull origin develop

2. worktree 생성 + 기능 브랜치 생성
   git worktree add ../virtual_room-{기능명} -b feat/{기능명} develop

3. 새 worktree에서 작업
   cd ../virtual_room-{기능명}

4. 함수/로직 단위로 짧게 커밋
   git commit -m "feat: add ..."

5. PR 생성 전 develop 충돌 체크/해결 (필수)
   git fetch origin develop
   git merge origin/develop
   # 충돌 시 해결 후 커밋

6. 원격 푸시
   git push -u origin feat/{기능명}

   - [테스트 정책](TEST_POLICY.md): 스펙 커밋 → 테스트 커밋(red) → 구현 커밋(green) 순서를 지킨다.

7. 구현 변경이 완료됐을 때만 PR 생성 (develop 대상)
   - PR 본문에 요구사항 ID, red/green 실행 요약, 커버리지(라인·분기, 변경 코드)를 적는다. 측정하지 않았으면 "미측정"으로 적는다.
   - 문서 또는 테스트만 변경한 커밋으로는 독립 PR을 만들지 않는다.
   - 문서·테스트 커밋은 해당 문제를 실제로 해결하거나 검증하는 코드/설정 변경과 같은 브랜치에 포함한다.
   gh pr create --base develop --head feat/{기능명}

8. PR 머지 후 정리
   git worktree remove ../virtual_room-{기능명}
   git branch -d feat/{기능명}
```

### develop에서 main 반영

`develop`을 `main`에 반영할 때는 배포 가능한 변경만 포함한다.

```bash
git checkout main
git pull origin main
git fetch origin develop
git merge origin/develop
```

반영 전 확인:
- `main`에 로컬 helper, 시크릿, 빌드 산출물이 포함되지 않았는지 확인
- dummy 기능이 운영 메뉴에 노출되지 않는지 확인
- feature flag 기본값이 운영 안전값인지 확인
- Terraform/GitOps 파일이 prod-like 환경 기준을 가리키는지 확인

필수 검증:

```bash
cd backend
./gradlew bootJar -x test

cd ../frontend
npm run build

cd ..
docker compose config
terraform -chdir=infra/vm-baseline validate
```

> 현재 Testcontainers PostgreSQL/Redis 통합 테스트가 있으며 Docker 실행 환경이 필요하다.
> 실제 PR 테스트·환경 설정은 [PR CI](../.github/workflows/pr-ci.yml)를 기준으로 확인한다.
> 위 bootJar 예시는 테스트를 대체하지 않는다.

### 백엔드 기본 원칙
- 백엔드 기능 구현은 기본적으로 `worktree` 기반으로 진행한다.
- 각 기능은 독립 worktree 디렉토리에서 개발하고 PR 단위로 merge한다.
- 이슈 자동 종료가 필요하면 커밋 메시지 또는 PR 본문에 `Closes #번호`를 명시한다.

---

## PR 생성 규칙

### 1. PR을 만드는 변경 단위

PR은 `develop` 병합과 dev 배포가 필요한 **실제 구현 단위**에만 생성한다. 여기서 실제 구현 단위는
기능 추가, 버그 수정, 성능/안정성 개선을 위한 코드·설정·인프라 변경, 또는 가설을 검증하기 위해
동작을 바꾸는 구현 시도를 뜻한다.

| 변경 종류 | 독립 PR | 처리 방식 |
|---|---|---|
| 기능, 버그 수정, 성능/안정성 개선 코드 | 생성 | 구현·회귀 테스트·문서를 같은 PR에 포함 |
| CI/CD, IaC, 의존성 변경처럼 배포/실행 동작을 바꾸는 변경 | 생성 | 영향 범위와 검증 결과를 PR 본문에 명시 |
| 테스트 코드만 추가·정리 | 생성하지 않음 | 다음 실제 해결 PR의 별도 테스트 커밋으로 포함 |
| 문서, 테스트 결과, 트러블슈팅 기록만 변경 | 생성하지 않음 | 로컬/브랜치 커밋으로 보관하고 다음 실제 해결 PR에 포함 |
| 코드 변경 없는 조사·측정 | 생성하지 않음 | 이슈 또는 작업 로그/트러블슈팅 문서에 기록 |

이 규칙의 목적은 문서·테스트만 merge되어 이미지 build와 dev VM 배포가 반복되는 것을 막는 것이다.
단, 문서/테스트 변경이 이미 열린 실제 해결 PR의 근거 또는 회귀 방지라면 반드시 그 PR에 포함한다.

### 2. 커밋 기능별 분리
- 하나의 PR에 여러 기능이 포함된 경우 기능 단위로 커밋을 나눌 것
- 커밋 메시지는 위의 커밋 규칙을 따를 것
- 구현, 테스트, 문서는 각각 짧은 커밋으로 나눌 수 있다. 단, 테스트/문서 커밋만 남긴 독립 PR은 만들지 않는다.

### 3. PR 생성 전 대상 브랜치 최신화 확인 (필수)

PR 생성 전에 아래 절차를 반드시 수행한다.

```bash
# 원격 대상 브랜치 최신 상태 가져오기
git fetch origin develop

# 현재 브랜치와 대상 브랜치 사이의 충돌 여부 확인
git merge-tree $(git merge-base HEAD origin/develop) HEAD origin/develop
# 또는
git diff HEAD...origin/develop --name-only
```

#### 충돌 없는 경우
- 이후 PR 생성 진행

#### 충돌 있는 경우
```bash
# 대상 브랜치를 현재 브랜치에 merge
git merge origin/develop

# 충돌 파일 직접 확인 후 해결
# 해결 완료 후 커밋
git add {충돌 해결 파일}
git commit -m "chore: resolve merge conflicts with develop"

git push
```

> ⚠️ 충돌 해결 시 `--force`, `git reset --hard` 등 파괴적 명령 사용 금지.
> 충돌 내용을 직접 확인하고 수동으로 해결할 것.

`main` 대상 PR은 release/promote 성격으로만 생성한다. 이때 PR 본문에는 develop 검증 결과와 배포 대상 환경을 포함한다.

### 4. PR 본문 포함 항목

```
## Summary
- 구현한 기능 bullet point

## 커밋 구성 (선택)
| 커밋 | 내용 |

## Test plan
- [ ] 체크리스트
```

---

## PR 점검과 자동 머지 (2026-12-12 사용자 지시)

에이전트가 만든 PR은 생성 뒤 아래 점검을 하고, 🔴·🟡 항목이 없으면 사용자 확인 없이 머지한다.
🔴·🟡 항목이 하나라도 있으면 머지하지 않고 사용자에게 넘긴다.

### 검수자 (2026-12-12 사용자 지시)

코드 검수는 PR을 만든 세션이 아니라 **다른 회사의 에이전트가 새 세션에서** 한다.

| PR 작성 | 검수 |
| --- | --- |
| Claude | Codex |
| Codex | Claude |

- 작성 에이전트는 커밋의 `Co-Authored-By` 줄과 PR 본문 끝 서명으로 구분한다. 작성 세션은 PR 본문에 작성 에이전트를 적는다.
- 검수자는 PR 작성·테스트 작성에 참여하지 않은 새 세션이다. 작성 세션의 대화 맥락을 넘기지 않고 PR 번호, 이 절의 등급 기준, [테스트 정책](TEST_POLICY.md)만 넘긴다.
- 검수 세션을 띄우는 방법:
  - 작성 세션이 Orca 터미널 안에 있으면 상대 에이전트를 Orca worker로 띄운다.
  - 아니면 상대 에이전트의 CLI를 읽기 전용으로 실행한다. 검수 요청은 파일로 만들어 넘기고 마지막 답을 파일로 받는다.

    ```bash
    # Claude가 작성한 PR → Codex 검수
    codex exec -s read-only -C <저장소> -o <결과.md> - < <검수요청.md>

    # Codex가 작성한 PR → Claude 검수 (읽기·조회 도구만 허용)
    claude -p "$(cat <검수요청.md>)" \
      --allowedTools "Read,Grep,Glob,Bash(git show:*),Bash(git log:*),Bash(gh pr view:*),Bash(gh pr diff:*),Bash(gh pr checks:*)" \
      > <결과.md>
    ```

  - 읽기 전용 실행은 네트워크가 막힐 수 있다. 실행 전에 `gh pr view`, `gh pr diff`, `gh pr checks` 결과와 PR 커밋 목록을 파일로 저장하고 `git fetch`로 PR 브랜치를 받아 둔 뒤, 검수 요청에 그 경로를 적는다.
- 검수자는 코드를 고치지 않고 등급별 항목과 판정만 돌려준다. 수정은 작성 세션이 하고, 수정 뒤에는 같은 검수자 계열이 다시 검수한다.
- 상대 에이전트를 띄울 수 없으면 자동 머지하지 않는다. 같은 회사 에이전트로 대신 검수하지 않고 🟡으로 사용자에게 넘긴다.

### 등급

| 등급 | 기준 (하나라도 해당) | 처리 |
| --- | --- | --- |
| 🔴 필수 수정 | CI 실패. 잘못된 동작, 데이터 불일치, 런타임 오류 가능성. 보안 문제(비밀값 노출, 인증·권한 우회). [테스트 정책](TEST_POLICY.md) 위반(스펙 → 테스트 → 구현 순서, 커버리지 기준 미달). 기존 테스트 삭제·약화 | 자동 머지 중단. 고친 뒤 처음부터 다시 점검 |
| 🟡 검토 필요 | 요청 범위 밖의 동작 변경. 스펙이 모호해 에이전트가 정한 결정. 되돌리기 어려운 DB migration(삭제, 데이터 변환). 인프라·IAM·비용·replica/HPA 변경. 외부 공개 범위 변경. 원격 부하 실행. `main` 대상 PR | 자동 머지 중단. 사용자 확인 뒤 머지 |
| 🟢 개선 | 지금 동작하고 위험이 없는 구조·UX·테스트·문서 보완 | [이슈 등록](#코드-리뷰-후-이슈-생성-규칙)(enhancement) 뒤 머지 진행 |

### 순서

1. PR CI가 끝날 때까지 기다린다: `gh pr checks <번호> --watch`. 실패하면 🔴이다.
2. 위 검수자에게 검수를 맡긴다. 검수자는 PR diff 전체를 읽고 위 등급으로 분류한다. 백엔드 커버리지 달성 보고는 [독립 검증](BACKEND_TEST_COVERAGE.md#독립-검증-에이전트)을 따른다.
3. 작성 세션이 검수 결과를 PR 코멘트로 남긴다: 검수 에이전트, 등급별 항목 표, 판정(자동 머지 / 보류와 이유).
4. 검수 판정에 🔴·🟡이 없으면 대상 브랜치 최신화와 충돌을 다시 확인하고 `gh pr merge <번호> --merge`로 머지한다.
   merge commit을 써서 스펙 → 테스트 → 구현 커밋 순서를 develop 이력에 남긴다.
5. `develop` 머지는 GKE 빌드·배포를 시작한다. 배포 workflow 결과를 확인해 보고하고, 실패하면 원인과 함께 사용자에게 넘긴다.
6. 🔴은 고칠 수 있으면 같은 PR에서 고친 뒤 1부터 다시 한다. 🟡은 항목과 선택지를 사용자에게 묻는다.

사용자가 특정 PR을 "머지하지 말 것"이라고 하면 그 PR은 점검 결과만 남긴다. draft PR은 머지하지 않는다.

> 2026-12-14 저장소를 공개(`daven-park/IGotTicket`)로 전환해 무료 플랜에서도 branch ruleset과 native auto-merge를 쓸 수 있다(사용자 결정).
> 설정 전까지 이 절차는 에이전트가 지킨다. 필수 status check를 걸 때는 경로 필터로 건너뛸 수 있는 workflow를 필수로 지정하지 않는다([Actions 사용량 최소화](REPOSITORY_CHECKS.md#actions-사용량-최소화)). 건너뛴 workflow는 상태를 보고하지 않아 머지가 막힌다.

## 코드 리뷰 후 이슈 생성 규칙

> 리뷰 완료 후 발견된 지적 사항은 **반드시 GitHub 이슈로 등록**하고 해당 PR에 연결한다.
> 이 규칙은 선택이 아니라 필수다.

### 이슈 분류 기준

| 레이블 | 기준 | 머지 전 처리 |
|--------|------|-------------|
| `bug` | 잘못된 동작, 데이터 불일치, 런타임 오류 가능성 | **필수** (🔴, 자동 머지 중단) |
| `enhancement` | UX 개선, 구조 개선, 테스트 추가, 문서 보완 | 추후 반영 가능 |

### 이슈 등록 절차

```
1. 리뷰 항목 분류
   - 🔴 bug     → 머지 전 수정 필수
   - 🟡 검토 필요 → 사용자 확인 뒤 머지 ([자동 머지 등급](#등급))
   - 🟢 enhancement → 추후 반영

2. 이슈 생성 (항목별 1개)
   gh issue create \
     --title "[bug|improvement] 한 줄 요약" \
     --body "## 관련 PR\n#번호\n\n## 문제\n...\n\n## 개선안\n...\n\n## 영향 범위\n..." \
     --label "bug|enhancement"

3. PR에 이슈 목록 코멘트 등록
   gh pr comment {PR번호} --body "..."
   - 버그 / 개선 항목을 표로 정리
   - 각 이슈 번호 링크 포함
```

### 이슈 본문 필수 항목

```markdown
## 관련 PR
#번호

## 문제
현재 코드의 문제점 설명

## 해결이 필요한 근거
이 이슈를 방치했을 때 발생하는 실제 위험 또는 영향을 구체적으로 기술한다.
- 어떤 상황에서 문제가 터지는가 (시나리오)
- 어떤 피해가 생기는가 (데이터 불일치 / 런타임 오류 / 보안 / 성능 / UX 등)
- bug 레이블이면 재현 조건까지 명시

## 개선안
구체적인 수정 방향 또는 코드 예시

## 영향 범위
수정이 필요한 파일 목록
```

> **근거 작성 기준**
> - `bug`: 재현 시나리오 + 발생 가능한 데이터/동작 오류를 명시
> - `enhancement`: 현재는 동작하지만 방치 시 어떤 품질 문제로 이어지는지 설명
> - "코드가 이상해 보인다"는 근거가 아님 — 실제 영향을 구체적으로 써야 함

### 이슈 → 커밋 연결

이슈를 수정하는 커밋/PR에는 반드시 닫기 키워드를 포함한다.

```
fix: normalize section value to uppercase on seat creation

Closes #14
```
