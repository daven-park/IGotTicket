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

3. 기능 완료 후 main 병합
   git checkout main
   git merge feat/{기능명}

4. 브랜치 삭제
   git branch -d feat/{기능명}
```
