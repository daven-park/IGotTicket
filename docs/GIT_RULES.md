# Git 규칙

---

## 브랜치 전략

- 기능 단위로 브랜치 생성
- 백엔드 기능 개발은 기본적으로 **worktree 생성 후 작업**을 사용한다.
- 네이밍: `{type}/{기능명}`

| 타입 | 용도 | 예시 |
|------|------|------|
| `feat` | 새 기능 | `feat/concert-list` |
| `fix` | 버그 수정 | `fix/booking-duplicate` |
| `chore` | 설정/기타 | `chore/vite-config` |
| `style` | UI 스타일 | `style/waiting-room-ui` |
| `refactor` | 리팩토링 | `refactor/auth-hook` |

---

## 커밋 규칙

- **함수/로직 단위로 짧게** 커밋 (한 커밋에 여러 기능 묶지 않기)
- 형식: `type: 설명`
- 이슈 완료 처리는 이슈 번호 기반으로 자동화한다.
  - 커밋 메시지/PR 본문에 `Closes #이슈번호`, `Fixes #이슈번호`, `Resolves #이슈번호` 중 하나를 반드시 포함
  - 여러 이슈를 함께 처리할 경우 각각 번호를 명시
    - 예: `Closes #12, Fixes #14`
  - 자동 완료는 **PR이 main에 merge될 때** 실행됨
  - merge 전 즉시 완료가 필요하면 `gh issue close <번호>`로 수동 처리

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

```
1. main 최신화
   git checkout main
   git pull origin main

2. worktree 생성 + 기능 브랜치 생성
   git worktree add ../virtual_room-{기능명} -b feat/{기능명} main

3. 새 worktree에서 작업
   cd ../virtual_room-{기능명}

4. 함수/로직 단위로 짧게 커밋
   git commit -m "feat: add ..."

5. PR 생성 전 main 충돌 체크/해결 (필수)
   git fetch origin main
   git merge origin/main
   # 충돌 시 해결 후 커밋

6. 원격 푸시
   git push -u origin feat/{기능명}

7. PR 생성 (main 대상)
   gh pr create --base main --head feat/{기능명}

8. PR 머지 후 정리
   git worktree remove ../virtual_room-{기능명}
   git branch -d feat/{기능명}
```

### 백엔드 기본 원칙
- 백엔드 기능 구현은 기본적으로 `worktree` 기반으로 진행한다.
- 각 기능은 독립 worktree 디렉토리에서 개발하고 PR 단위로 merge한다.
- 이슈 자동 종료가 필요하면 커밋 메시지 또는 PR 본문에 `Closes #번호`를 명시한다.

---

## PR 생성 규칙

### 1. 커밋 기능별 분리
- 하나의 PR에 여러 기능이 포함된 경우 기능 단위로 커밋을 나눌 것
- 커밋 메시지는 위의 커밋 규칙을 따를 것

### 2. PR 생성 전 main 최신화 확인 (필수)

PR 생성 전에 아래 절차를 반드시 수행한다.

```bash
# 원격 main 최신 상태 가져오기
git fetch origin main

# 현재 브랜치와 main 사이의 충돌 여부 확인
git merge-tree $(git merge-base HEAD origin/main) HEAD origin/main
# 또는
git diff HEAD...origin/main --name-only
```

#### 충돌 없는 경우
- 이후 PR 생성 진행

#### 충돌 있는 경우
```bash
# main을 현재 브랜치에 merge
git merge origin/main

# 충돌 파일 직접 확인 후 해결
# 해결 완료 후 커밋
git add {충돌 해결 파일}
git commit -m "chore: resolve merge conflicts with main"

git push
```

> ⚠️ 충돌 해결 시 `--force`, `git reset --hard` 등 파괴적 명령 사용 금지.
> 충돌 내용을 직접 확인하고 수동으로 해결할 것.

### 3. PR 본문 포함 항목

```
## Summary
- 구현한 기능 bullet point

## 커밋 구성 (선택)
| 커밋 | 내용 |

## Test plan
- [ ] 체크리스트
```

---

## 코드 리뷰 후 이슈 생성 규칙

> 리뷰 완료 후 발견된 지적 사항은 **반드시 GitHub 이슈로 등록**하고 해당 PR에 연결한다.
> 이 규칙은 선택이 아니라 필수다.

### 이슈 분류 기준

| 레이블 | 기준 | 머지 전 처리 |
|--------|------|-------------|
| `bug` | 잘못된 동작, 데이터 불일치, 런타임 오류 가능성 | **필수** |
| `enhancement` | UX 개선, 구조 개선, 테스트 추가, 문서 보완 | 추후 반영 가능 |

### 이슈 등록 절차

```
1. 리뷰 항목 분류
   - 🔴 bug     → 머지 전 수정 권장
   - 🟡 enhancement → 추후 반영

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
