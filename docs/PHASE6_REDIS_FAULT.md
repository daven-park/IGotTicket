# Phase 6 — 격리 Redis 연결 장애와 GitOps 복구

## 개념

NetworkPolicy는 Pod 통신을 제한한다. Redis Pod의 ingress를 비우면 Redis 프로세스나 데이터를
지우지 않고 backend의 Redis 연결 실패를 재현할 수 있다. 기존 TCP 연결의 처리에 따라 결과가
달라질 수 있어, 정책 적용을 확인한 뒤 **격리 Redis에만** `CLIENT KILL`을 실행했다.

이 실험은 GKE 네트워크에서 Redis 의존성 실패를 검증한 것으로, 실제 Memorystore 장애나
failover를 검증한 것은 아니다. 실제 앱과 같은 backend 이미지를 사용하지만 데이터는 별도
PostgreSQL/Redis의 emptyDir에만 저장한다. Cloud SQL/Memorystore 데이터는 대상이 아니다.

## 작업 경로

| 파일 | 역할 |
| --- | --- |
| `deploy/argocd/redis-fault.yaml` | 동일 repo의 Helm chart와 실험 manifest를 묶은 multi-source Application |
| `deploy/envs/experiments/redis-fault-values.yaml` | 격리 DB/Redis 주소, frontend 0개, Ingress 없음, backend 1개 |
| `deploy/experiments/redis-fault/data.yaml` | disposable PostgreSQL/Redis Deployment·Service |
| `deploy/experiments/redis-fault/network-policy.yaml` | 정상 허용 정책; 장애 commit에서는 ingress를 빈 배열로 변경 |
| `scripts/test/phase6-redis-fault.py` | 정상→장애→복구 측정, credential/JWT/UUID는 메모리에만 보관 |

## 작업 순서

1. GKE context와 기존 앱 health를 확인한다. 실험 namespace 이름은 `virtual-room-redis-fault`로 고정한다.
2. namespace와 **별도 무작위** `virtual-room-runtime` Secret을 생성한다. 기존 앱 Secret은 복사하지 않는다.

```bash
kubectl create namespace virtual-room-redis-fault
python3 - <<'PY'
import json, secrets, subprocess
obj = {
    "apiVersion": "v1", "kind": "Secret", "type": "Opaque",
    "metadata": {"name": "virtual-room-runtime", "namespace": "virtual-room-redis-fault"},
    "stringData": {key: secrets.token_hex(32) for key in ("DB_PASSWORD", "REDIS_PASSWORD", "JWT_SECRET")},
}
subprocess.run(["kubectl", "create", "-f", "-"], input=json.dumps(obj), text=True, check=True)
PY
kubectl apply -f deploy/argocd/project-dev.yaml -f deploy/argocd/redis-fault.yaml
```

3. Argo CD `Synced/Healthy` 및 PostgreSQL/Redis/backend Ready를 확인한다. PodMonitoring도 실험
   namespace에 따로 생성된다. dev 대시보드는 dev namespace로 제한되어 있어 실험 수치는 별도 조회한다.
4. 터미널을 분리해 port-forward와 검사 스크립트를 실행한다.

```bash
kubectl -n virtual-room-redis-fault port-forward svc/redis-fault-backend 18081:8080 --address 127.0.0.1
python3 scripts/test/phase6-redis-fault.py
```

5. `BASELINE_READY` 뒤 `network-policy.yaml`의 `spec.ingress`를 `[]`로 변경하고 commit/push한다.
   필요하면 Application에 `argocd.argoproj.io/refresh=hard`를 annotate한다. 실제 policy에서 허용 규칙이
   사라진 것을 확인한 다음 아래 명령으로 격리 Redis의 기존 연결을 종료하고 스크립트에 Enter를 입력한다.

```bash
kubectl -n virtual-room-redis-fault exec deploy/fault-redis -- \
  sh -c 'REDISCLI_AUTH="$REDIS_PASSWORD" redis-cli CLIENT KILL TYPE normal SKIPME yes'
```

6. 장애 응답 2개를 얻으면 **즉시 해당 fault commit만 `git revert` 후 push**한다. 현재 probe 구성에서는
   장애를 오래 유지하면 backend가 재시작될 수 있다. 기대와 다른 응답/스크립트 오류가 나도 먼저 revert한다.
7. Argo 동기화 및 정상 허용 정책 복구를 확인하고 Enter를 입력한다. health 200, 기존 session 조회 200,
   exit 204, 삭제된 session 조회 404를 검증한다. Redis waiting/active/session count도 0인지 확인한다.
8. 기록 후 실험 Application을 먼저 삭제해 selfHeal을 중단하고 실험 namespace를 삭제한다.
   namespace 삭제는 **실험 계정·DB·Redis·Secret을 복구 불가능하게 제거**한다. 코드/기록은 Git에 남는다.

```bash
kubectl -n argocd delete application virtual-room-redis-fault
kubectl delete namespace virtual-room-redis-fault
```

## 실제 결과 — 2026-09-25 KST

경로: 로컬 Mac → localhost port-forward → 격리 backend → 격리 Redis.
각 응답은 **단일 요청 표본**이며 p95 또는 서비스 처리량이 아니다.

| 단계 | HTTP | 지연 | 관측 |
| --- | ---: | ---: | --- |
| 정상 health | 200 | 239.59ms | 로그인 및 세션 생성도 성공 |
| 정상 snapshot | 200 | 168.66ms | 생성한 세션 조회 성공 |
| Redis 차단 health | 503 | 3263.08ms | `Retry-After: 1` |
| Redis 차단 snapshot | 503 | 3209.02ms | `Retry-After: 1` |
| 복구 health | 200 | 156.70ms | 정상 복귀 |
| 복구 snapshot | 200 | 161.49ms | 장애 전 세션 유지 |
| queue exit | 204 | 268.79ms | 세션 종료 |
| 종료 후 snapshot | 404 | 168.86ms | 세션 삭제 확인 |

- baseline: `f358f7c`, CPU 요청/검사 스크립트: `9b7c3d2`, sandbox Recreate: `ea6d0cd`.
- fault: `8754d45`, Git revert recovery: `df80656`.
- 10:00:58 KST에 격리 Redis 연결 2개 종료. 10:01:36 KST까지 복구·세션 정리 검증 완료.
  이 시각 차이는 작업 구간이며 자동 복구 RTO 측정값은 아니다.
- 로그: `RedisCommandTimeoutException: Command timed out after 3 second(s)`.
- 검사 결과 PASS, Redis waiting=0 / active=0 / session_count=0. DBSIZE=1은 sequence 같은
  부가 키가 남을 수 있으므로 세션 누수 판단에 단독 사용하지 않는다.
- 장애 실험 전후 sandbox 3개 Pod restart=0. 준비 단계의 폐기된 초기 backend 실패는 별도였다.
- 기존 dev 앱의 공개 health는 실험 전·중·후 UP. 실험 후 세 Application 모두 Synced/Healthy.
- 재개 전 대기 시간 동안 격리 환경이 유지됐다. 장시간 중단할 경우 Application/namespace를 정리하고
  다시 생성해 불필요한 자원 점유를 피한다.

## 발견한 문제와 다음 개선

1. **스케줄링 예약량:** node CPU requests가 1926m/1930m이어서 PostgreSQL 50m 요청이 Pending이었다.
   sandbox backend request를 100m으로 낮추되 limit=750m을 유지했다. 기존 앱은 변경하지 않았다.
2. **rollout 여유:** 새 backend를 추가하는 RollingUpdate도 예약량 부족으로 막혔다.
   disposable sandbox에만 `Recreate`를 지정해 구 Pod를 종료한 뒤 배치했다. dev는 기본 RollingUpdate 유지.
3. **liveness 외부 의존성:** liveness/readiness가 모두 `/actuator/health`를 사용해 Redis 차단 시 두 probe에서
   timeout 경고가 발생했다. 이번에는 재시작 전에 복구했지만 장애가 길면 불필요한 재시작으로 이어질 수 있다.
   다음 개선은 startup/liveness를 내부 생존 상태 endpoint로 분리하고, readiness에 Redis를 포함할지
   트래픽 정책에 맞춰 결정하는 것이다. 현재 코드의 보안 허용 경로도 함께 검증해야 한다.

Spring Boot도 liveness에 외부 데이터 저장소 상태를 포함하지 않도록 안내한다.
[공식 probe 설명](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

후속 개선은 [생존/의존성 검사 분리 기록](PHASE6_HEALTH_PROBES.md)에서 완료했다.
2026-09-27 격리 장애 재검증 후 2026-10-03 dev에 반영했다. 이전 스크립트의 health 요청에
JWT가 포함됐던 측정 조건도 해당 문서에 보정했다.
