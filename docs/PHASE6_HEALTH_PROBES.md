# Phase 6 — 생존 검사와 의존성 상태 검사 분리

## 개념과 정책

기존 startup/readiness/liveness는 모두 `/actuator/health`를 사용했다. Redis 장애로 health가
실패하면 살아 있는 앱까지 재시작될 수 있다. 지난 격리 실험에서도 liveness timeout 이벤트를 관측했다.

| 검사 | 새 경로 | 확인 대상 | 실패 시 동작 |
| --- | --- | --- | --- |
| startup | `/actuator/health/liveness` | 앱 내부 생존 상태 | 시작 예산 30회 × 10초 내 기동 실패 시 재시작 |
| liveness | `/actuator/health/liveness` | `livenessState`만 포함 | 연속 실패 시 재시작 |
| readiness | `/actuator/health/readiness` | `readinessState,db,redis` | Pod를 정상 트래픽 대상에서 제외 |
| GCE LB health check | `/actuator/health/readiness` | readiness와 동일 | 정상 backend endpoint에서 제외 |

예매 서비스의 인증·대기열·예약은 Redis/DB에 의존하므로 readiness에 두 의존성을 포함한다.
공유 저장소 장애 시 전체 backend가 트래픽 대상에서 빠질 수 있는 정책이다. 부분 서비스 제공이 필요하면
후속 단계에서 endpoint별 장애 처리와 circuit breaker를 설계해야 한다.

readiness의 timeout은 Redis command timeout(3초)을 관측할 수 있도록 5초로 설정했다.
startup/liveness는 외부 저장소를 확인하지 않는다. 다만 Flyway/JPA가 DB 연결 실패로
애플리케이션 초기화 자체를 실패시키는 상황까지 이 변경이 해결하는 것은 아니다.

## 파일과 예시

- `backend/.../global/config/WebSecurityConfig.java`: probe 두 경로만 인증 없이 허용.
  `/actuator/health/**` 전체를 공개하지 않으며 상세 health와 다른 비공개 API는 인증을 유지한다.
- `backend/.../global/config/ProbeSecurityTest.java`(test 디렉터리): 익명 probe 접근과 비공개 경로 차단 회귀 검사.
- `deploy/helm/virtual-room/templates/backend.yaml`: probe 경로·health group 환경변수·BackendConfig 변경.
- dev/experiment values: `backend.separatedProbes: true`와 검증된 새 이미지 태그를 함께 지정한다.
  chart 기본값은 false로 유지해 이전 이미지 사용 환경을 보호한다.
- `scripts/test/phase6-redis-fault.py --verify-probes`: Redis 차단 동안 80초 이상 liveness를 반복 확인.
- `deploy/cloudbuild/phase6-backend.yaml`: Dockerfile의 cache mount를 지원하는 BuildKit backend 전용 빌드.

```yaml
backend:
  separatedProbes: true
  # probe 두 경로를 허용하는 이미지와 함께 변경한다.
```

## 작업 및 검증 순서

1. 보안 회귀·JWT 오류 처리 테스트, Helm dev/experiment lint를 수행한다.
2. backend 이미지를 빌드한다. `gcloud builds submit --tag` 기본 빌더는 cache mount를 지원하지
   않아 실패했으므로 backend 전용 Cloud Build 설정을 사용한다.
3. `PHASE6_REDIS_FAULT.md`의 격리 namespace/Secret을 생성하고 실험 values만 새 이미지와 probe로 바꾼다.
4. port-forward 후 검사 스크립트를 `--verify-probes`로 실행한다.
5. 격리 Redis 정책만 GitOps로 차단하고 기존 연결을 종료한다. readiness 503, liveness 200,
   Pod Ready=False·restart 증가 없음, 기존 dev health UP을 확인한다.
6. fault commit만 revert/push하고 probe·기존 queue session 복구/종료를 검증한다.
7. 실험 Application/namespace를 삭제한 뒤 dev values의 이미지와 probe 설정을 함께 승격한다.
8. Argo Synced/Healthy, LB health, 공개 smoke, 내부 probe 익명 접근, 상세 정보 비공개를 확인한다.

## 기존 기록의 해석 보정

이전 Redis 검사 스크립트는 로그인 후 health 요청에도 Bearer JWT를 보냈다. 따라서 당시
health 503/Retry-After=1은 Actuator뿐 아니라 JWT revocation의 Redis 조회 실패를 포함한다.
이번 스크립트는 `/api/` 요청에만 JWT를 보내 kubelet과 같은 익명 health를 측정한다.
이전 liveness/readiness timeout Kubernetes 이벤트는 독립적으로 확인된 증거로 유효하다.

근거: [Spring Boot probe 정책](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

## 격리 실험 결과 — 2026-09-27 KST

backend 이미지 `phase6-gke-efae53c`, digest
`sha256:00c961746e7841101b70649991512a22ec791b6d2c835b5bcd8d44ccf7fb11cd`.
Cloud Build `894c0aef-e3b9-44b0-843e-2b09c00f77dd` 성공, 보안/JWT/예외 처리 테스트 7개 통과.

| 측정 | 결과 |
| --- | --- |
| 정상 익명 liveness / readiness | 200 / 200 |
| Redis 차단 aggregate health | 503, 3105.77ms, Retry-After 없음 |
| Redis 차단 인증 snapshot | 503, 3041.85ms, Retry-After=1 |
| Redis 차단 익명 readiness | 503, 3138.18ms |
| Redis 차단 중 익명 liveness | 80초 이상 유지, 8회 모두 200, 31.94~41.29ms |
| Kubernetes 상태 | backend Ready=False, Running, restart=0; readiness 503 이벤트 |
| Redis 복구 liveness / readiness | 200 / 200, 35.02ms / 34.44ms |
| 기존 session 복구 → exit → 삭제 확인 | 200 → 204 → 404 |

각 지연은 단일 요청 표본이며 p95가 아니다. fault commit `fff9d04`, recovery revert `b20d9aa`.
11:10:46 KST에 Redis 기존 연결 2개 종료 후 측정했다. 복구 전까지 재시작 0회였으며,
실제 dev 앱은 실험 중 UP을 유지했다. 초기 기동 중 connection refused 이벤트는 별도다.

후속 Redis key count 확인은 일시적인 kubelet `No agent available` 오류로 완료하지 못했다.
이번 세션 정리 근거는 API exit=204 및 동일 session 조회=404다. 이전 실험의 key count=0 값을
이번 실험 결과로 재사용하지 않는다. 실험 Application/namespace와 임시 데이터는 삭제 완료했다.

## dev 적용 결과 — 2026-10-03 KST

- 중단 후 재개 시 기존 dev는 이전 이미지로 Synced/Healthy였으며 실험 namespace는 없었다.
- `8117061`에서 검증된 이미지 `phase6-gke-efae53c`와 `backend.separatedProbes=true`를 함께 승격했다.
- Helm lint, API server dry-run 통과. Argo CD Synced/Healthy, backend rollout 완료.
- 새 Pod `virtual-room-dev-backend-6b95bc6677-dgckt`: Ready 1/1, restart=0.
- 익명 `/actuator/health/liveness` 및 `/actuator/health/readiness`는 200과 `{"status":"UP"}`만 반환.
- 익명 `/actuator/health/db`, `/actuator/env`는 401. Ingress는 기존 Exact `/actuator/health`만 backend에
  라우팅하며 새 probe 경로를 외부에 추가하지 않았다.
- BackendConfig health check 경로 `/actuator/health/readiness`, 외부 aggregate health UP.
- 공개 signup/login/availability/queue enter-exit smoke PASS. smoke 계정 1개는 기존 정책대로 dev DB에 남는다.
- 새 Pod의 Managed Prometheus `up=1`을 Cloud Monitoring API에서 확인했다.

후속 100 VU baseline과 dev 테스트 계정 보존·정리 정책도 2026-10-03 완료했다.
수치는 [부하 테스트 L8](PHASE6_GKE_LOAD_TEST.md), 보존 중인 계정과 정리 절차는
[데이터 정책](PHASE6_TEST_DATA_POLICY.md)을 참조한다.
