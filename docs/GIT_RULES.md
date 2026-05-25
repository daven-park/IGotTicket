# Git 규칙

---

## 브랜치 전략

- 기능 단위로 브랜치 생성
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
1. 브랜치 생성
   git checkout -b feat/{기능명}

2. 함수/로직 단위로 짧게 커밋
   git commit -m "feat: add ..."

3. PR 생성 (아래 PR 생성 규칙 참고)

4. PR 머지 후 브랜치 삭제
   git branch -d feat/{기능명}
```

---

## PR 생성 규칙

### 1. 커밋 기능별 분리
- 하나의 PR에 여러 기능이 포함된 경우 기능 단위로 커밋을 나눌 것
- 커밋 메시지는 위의 커밋 규칙을 따를 것

### 2. PR 생성 후 main 최신화 확인 (필수)

PR 생성 직후 아래 절차를 반드시 수행한다.

```bash
# 원격 main 최신 상태 가져오기
git fetch origin main

# 현재 브랜치와 main 사이의 충돌 여부 확인
git merge-tree $(git merge-base HEAD origin/main) HEAD origin/main
# 또는
git diff HEAD...origin/main --name-only
```

#### 충돌 없는 경우
- 별도 작업 없이 PR 유지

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
