# Docker Image Build Troubleshooting — GitHub Actions 빌드 시간 최적화

> 작성일: 2026-07-20
> 범위: `.github/workflows/build-images.yml`, `backend/Dockerfile`, `frontend/Dockerfile`

## 문제 상황

GitHub Actions에서 backend/frontend Docker image build가 오래 걸려 develop 배포 피드백 루프가 지연되었다.

기존 구조는 Dockerfile 내부 layer cache를 고려하고 있었지만, GitHub hosted runner는 실행마다 새 VM이므로 이전 Docker layer cache가 자동으로 보존되지 않았다. 그 결과 Gradle dependency, npm package, Docker build layer가 매 run마다 반복 계산/다운로드될 수 있었다.

## 기존 구조

```text
Build and Push Images job 1개
  → docker build backend
  → docker build frontend
  → docker push backend sha/latest
  → docker push frontend sha/latest
```

### 병목 원인

| 원인 | 영향 |
|------|------|
| backend/frontend image build가 단일 job에서 순차 실행 | 전체 빌드 시간이 두 이미지 빌드 시간의 합으로 증가 |
| GitHub Actions runner 간 Docker layer cache 미공유 | 매 workflow run마다 Gradle/npm dependency 단계가 재실행될 가능성 증가 |
| Dockerfile에 BuildKit cache mount 없음 | Gradle cache(`/root/.gradle`), npm cache(`/root/.npm`) 재사용 효과 제한 |

## baseline 측정 근거

GitHub Actions run 상세에서 확인한 변경 전 구조의 시간은 아래와 같다.

| Step | 시간 | 비고 |
|------|------|------|
| 전체 workflow | 3m07s | `gh run list` 기준 |
| 단일 job `Build and push Docker images` | 약 3m02s | 2026-07-15T08:03:35Z ~ 08:06:37Z |
| `Build backend image` | 1m32s | 08:04:15Z ~ 08:05:47Z |
| `Build frontend image` | 18s | 08:05:47Z ~ 08:06:05Z |
| `Push images` | 28s | 08:06:05Z ~ 08:06:33Z |

최근 baseline run은 2m54s~3m07s 범위였다.

| Run ID | 결과 | 전체 시간 | 시각 |
|--------|------|-----------|------|
| `29399435059` | success | 3m07s | 2026-07-15T08:03:31Z |
| `29399096422` | success | 2m54s | 2026-07-15T07:57:40Z |
| `29323082569` | success | 2m55s | 2026-07-14T09:54:29Z |

## 적용한 개선

### 1. backend/frontend image build 병렬화

`build-images.yml`을 `metadata`, `backend`, `frontend` job으로 분리했다.

```text
metadata
  ├─ backend image build/push
  └─ frontend image build/push
```

이제 backend와 frontend는 같은 metadata를 공유하되 서로 병렬 실행된다.

### 2. Docker Buildx + GitHub Actions cache 적용

`docker/build-push-action@v6`와 GitHub Actions cache backend를 사용한다.

```yaml
cache-from: type=gha,scope=backend-${{ needs.metadata.outputs.branch }}
cache-to: type=gha,mode=max,scope=backend-${{ needs.metadata.outputs.branch }}
```

frontend도 별도 scope를 사용한다.

```yaml
cache-from: type=gha,scope=frontend-${{ needs.metadata.outputs.branch }}
cache-to: type=gha,mode=max,scope=frontend-${{ needs.metadata.outputs.branch }}
```

branch별 scope를 분리해 `develop`과 `main`의 cache가 서로 예기치 않게 오염되지 않도록 했다.

### 3. Dockerfile BuildKit cache mount 적용

Backend Gradle cache:

```dockerfile
RUN --mount=type=cache,target=/root/.gradle \
    chmod +x gradlew && ./gradlew dependencies --no-daemon --quiet

RUN --mount=type=cache,target=/root/.gradle \
    ./gradlew bootJar -x test --no-daemon --quiet
```

Frontend npm cache:

```dockerfile
RUN --mount=type=cache,target=/root/.npm npm ci
```

## 빌드 시간 비교

> 아래 표는 GitHub Actions `Build and Push Images` workflow의 run duration을 기준으로 기록한다.
> baseline은 2026-07-15 `develop` run `29399435059` 기준으로 기록했다. 최적화 후 첫 실행은 cache seed 단계라 개선 폭이 작을 수 있으므로, 최소 2회 실행해 warm-cache 시간을 별도로 기록한다.

| 구분 | Commit/Run | Backend image job | Frontend image job | 전체 workflow duration | 비고 |
|------|------------|-------------------|--------------------|-------------------------|------|
| 변경 전 baseline | [`29399435059`](https://github.com/daven-park/virtual_room_test/actions/runs/29399435059), 2026-07-15 `develop` | 1m32s (`Build backend image`) | 18s (`Build frontend image`) + 28s push | 3m07s | 단일 job, 순차 docker build/push |
| 변경 후 cold cache | TODO: 적용 직후 첫 run 링크/sha | TODO | TODO | TODO | Buildx cache 최초 생성 |
| 변경 후 warm cache | TODO: 두 번째 이후 run 링크/sha | TODO | TODO | TODO | gha cache 재사용 기대 |

### 측정 방법

GitHub UI에서 확인:

```text
Actions > Build and Push Images > 대상 run > Summary duration
Actions > Build and Push Images > backend/frontend job duration
```

GitHub CLI 사용 시:

```bash
gh run list --workflow "Build and Push Images" --branch develop --limit 5
```

특정 run 상세:

```bash
gh run view RUN_ID --log
```

기록 시에는 아래 값을 함께 남긴다.

1. branch: `develop` 또는 `main`
2. commit SHA
3. workflow run URL
4. 전체 workflow duration
5. backend job duration
6. frontend job duration
7. cache 상태: cold-cache / warm-cache

## 기대 효과와 해석 기준

| 관찰 결과 | 해석 |
|-----------|------|
| 첫 run은 비슷하지만 두 번째 run부터 단축 | GitHub Actions cache가 정상 작동 |
| 전체 duration이 `max(backend, frontend)`에 가까워짐 | 병렬화 효과 발생 |
| backend dependency 단계가 빨라짐 | Gradle cache mount/cache-from 효과 |
| frontend `npm ci` 단계가 빨라짐 | npm cache mount/cache-from 효과 |
| 여전히 느림 | Docker context, test/build 자체 병목, Artifact Registry push 시간 추가 분석 필요 |

## 후속 개선 후보

| 개선 | 조건 |
|------|------|
| path filter로 변경된 image만 build | frontend-only/backend-only 변경이 자주 발생할 때 |
| Gradle build cache remote 저장소 | backend compilation 자체가 주요 병목일 때 |
| Artifact Registry remote cache 사용 | GitHub cache quota/eviction 문제가 생길 때 |
| self-hosted runner | hosted runner cold start와 network overhead가 주요 병목일 때 |

## 결론

이번 변경은 빌드 시간을 줄이기 위해 다음 세 가지를 동시에 적용했다.

1. backend/frontend image build 병렬화
2. Docker Buildx GitHub Actions cache 적용
3. Gradle/npm BuildKit cache mount 적용

최종 효과는 `변경 전 baseline`과 `변경 후 warm cache` run duration을 비교해 확정한다.
