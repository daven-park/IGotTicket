# Phase 6 — GKE 기준 부하 테스트 기록

> 실행일: 2026-09-21 (KST)  
> 대상: 개발 GKE `virtual-room-dev` / 외부 Ingress `http://136.69.111.25`  
> 도구: k6 v2.0.0, 로컬 Mac에서 공개 Load Balancer를 경유해 실행

## 1. 목적과 범위

이번 기록은 **GKE에 배포된 현재 구조가 외부 요청을 정상 처리하는지 확인하는 baseline**이다.
백엔드 1 Pod, 프런트엔드 1 Pod, 노드 1대, Cloud SQL 개발 인스턴스와 Memorystore Basic으로 구성된
학습용 개발 환경이므로, 이 결과를 서비스의 최대 동시 처리 용량으로 해석하면 안 된다.

- 포함: Actuator health, 콘서트 목록·좌석 조회, 로그인, 대기열 입장·상태 조회·퇴장
- 제외: 예약 생성·결제·좌석 점유. 실제 재고를 바꾸는 요청이므로 별도 격리 데이터에서 수행한다.
- 관측 위치: 외부 클라이언트 → GKE Ingress → Service/NEG → Pod. 따라서 클라이언트 인터넷 지연도 포함된다.

## 2. 실행 전 상태

| 항목 | 상태 |
| --- | --- |
| Argo CD Application `virtual-room-dev` | `Synced`, `Healthy` |
| backend / frontend | 각각 1/1 Pod Running, restart 0 |
| backend 유휴 리소스 | CPU 10m, 메모리 360Mi |
| node 유휴 리소스 | CPU 6%, 메모리 40% |

명령어:

```bash
kubectl -n argocd get applications.argoproj.io virtual-room-dev
kubectl -n virtual-room-dev get deploy,pods
kubectl -n virtual-room-dev top pods
kubectl top nodes
```

## 3. 결과

### L0 — 공개 읽기 smoke

조건: 5 VU, 25초, `health → concerts → seats` 반복.

```bash
BASE_URL=http://136.69.111.25 VUS=5 DURATION=25s \
  k6 run scripts/load/phase1-smoke.js
```

| 지표 | 결과 | 기준 |
| --- | ---: | --- |
| HTTP 요청 | 360 (14.20 req/s) | 참고값 |
| HTTP 실패율 | 0.00% | < 5% |
| HTTP 응답 p95 | 23.95ms | < 2초 |
| 검증(check) | 720 / 720 성공 | 모두 성공 |
| backend (직후) | CPU 11m, 메모리 370Mi | Pod 재시작·오류 로그 없음 |
| node (직후) | CPU 9%, 메모리 40% | 안정 |

판정: **통과.** 다만 낮은 동시성의 연결·기능 baseline일 뿐, 백엔드 1 Pod의 상한을 의미하지 않는다.

### L3a — 대기열 생명주기 baseline

조건: 매 VU 전용 계정 1개, 5 VU, 로그인 → availability → queue enter → snapshot → READY → exit.
테스트 계정 비밀번호는 실행 순간 생성했고, 저장소·명령 결과·문서에 기록하지 않았다.

```bash
run_id=gke-YYYYMMDD-01
load_credential=$(openssl rand -base64 36 | tr -d '\n' | tr '+/' 'AZ')
export BASE_URL=http://136.69.111.25 RUN_ID="$run_id" USER_COUNT=5
export LOAD_TEST_CREDENTIAL="$load_credential"

# 이 파일은 현재 실행 비트가 없으므로 bash로 실행한다.
bash scripts/load/seed-phase4-queue-users.sh
VUS=5 MAX_WAIT_SECONDS=60 POLL_INTERVAL_SECONDS=2 \
  k6 run scripts/load/phase4-queue-enter.js
```

| 지표 | 결과 |
| --- | ---: |
| HTTP 요청 | 31 |
| HTTP 실패율 | 0.00% |
| 모든 check | 31 / 31 성공 |
| 대기열 입장 / READY / 퇴장 | 5 / 5 / 5 |
| READY까지 p95 | 1.29초 |
| availability 429 | 4회 (동시 요청에 대한 의도된 보호 제한) |
| 예기치 않은 대기열 결과 | 0 |

판정: **통과.** 보호 제한(429)을 정상 결과로 처리하면서 각 세션이 종료되어 다음 실행에 대기열을 남기지 않았다.
시드 계정 `queue-load-gke-20260921-02-*@load.test` 5개는 개발 DB에 남아 있으므로, 다음 실행 전에
같은 `RUN_ID`를 재사용하지 않거나 테스트 데이터 정리 절차를 수행한다.

## 4. 발견 및 조치

1. 첫 대기열 실행은 시드 스크립트를 직접 실행하면서 `permission denied`가 발생했다. 계정이 준비되지 않아
   로그인 401/429가 뒤따랐으므로 **무효 결과**로 분류했다. 이후 `bash scripts/load/seed-phase4-queue-users.sh`로
   명시 실행한 유효 run만 위 표에 기록했다.
2. 공개 Ingress는 원래 `/api`와 `/`만 백엔드/프런트엔드로 나누고 있어, `/actuator/health`가 프런트엔드 SPA
   fallback HTML(HTTP 200)을 반환했다. GitOps 커밋 `d4b1b5c`에서 `/actuator/health`만 Exact 경로로
   백엔드에 추가했다. `/actuator/prometheus` 등은 외부에 노출하지 않는다.
   또한 Helm 배포 환경변수 `MANAGEMENT_ENDPOINT_HEALTH_SHOW_DETAILS=never`를 적용해 공개 health 응답은
   상세 DB·Redis·디스크 정보 없이 `{"status":"UP"}`만 반환하도록 했다.
3. Argo CD가 `Synced/Healthy`가 된 후에도 GKE Load Balancer URL map 전파에 시간이 필요했다. URL map update
   이벤트와 실제 `curl /actuator/health`의 JSON `status: UP`을 모두 확인한 다음 L0를 재실행했다.

## 5. Argo CD로 배포 상태 확인하기

Argo CD server는 현재 `ClusterIP`이므로 로컬 포트 포워딩으로 UI에 접속한다.

```bash
kubectl -n argocd port-forward svc/argocd-server 8081:443
```

브라우저에서 `https://localhost:8081`을 열고, 자체 서명 인증서 경고를 로컬 개발 접속으로만 승인한다.
계정은 `admin`이며, 최초 비밀번호가 아직 유효할 때만 별도 터미널에서 다음 명령으로 확인한다.

```bash
argocd admin initial-password -n argocd
```

UI에서 `virtual-room-dev` Application을 선택해 다음을 확인한다.

- `Sync Status: Synced`, `Health: Healthy`
- **App Details → Source**: repository `git@github.com:daven-park/virtual_room_test.git`, branch `phase6-gke`
- **Tree**: Ingress → Service/NEG → Deployment → Pod 연결과 각 리소스 상태
- **History and Rollback**: Git commit 단위의 배포 이력

CLI 또는 kubectl로도 비밀값을 출력하지 않고 상태를 볼 수 있다.

```bash
kubectl -n argocd get applications.argoproj.io virtual-room-dev
kubectl -n argocd get applications.argoproj.io virtual-room-dev \
  -o jsonpath='{.status.sync.revision}{"  "}{.status.sync.status}{"  "}{.status.health.status}{"\n"}'
kubectl -n virtual-room-dev get ingress,pods
```

이 앱은 `phase6-gke`의 Git 변경을 자동 동기화하며 `selfHeal: true`, `prune: false`다. 따라서 배포 변경은 UI에서
직접 고치기보다 Helm values/chart를 Git에 커밋·푸시하고, UI는 상태·차이·이력을 확인하는 용도로 사용한다.

## 6. 다음 실습 순서

1. **재현 가능한 20 VU 대기열**: 로그인 요청을 한 번에 터뜨리지 않도록 ramping 시나리오를 추가하고, 계정 20개를
   먼저 시드한다. login/availability 429는 별도 지표로 분리한다.
2. **관측 강화**: Cloud Monitoring 대시보드에 GKE Pod CPU·메모리·재시작, Cloud SQL 연결/CPU, Redis 메모리와
   애플리케이션 p95·429를 같은 시간축으로 기록한다.
3. **과부하와 복구**: 격리된 테스트 콘서트에서 Pod CPU limit, DB connection pool, Redis 지연을 한 가지씩
   의도적으로 제한하고, 증상 → 지표 → 원인 → 복구 → 재측정 순서로 기록한다.
4. **확장 정책**: 현재는 대기열 스케줄러·SSE·로그인 제한이 Pod 로컬 상태여서 backend replica를 1로 고정한다.
   상태를 Redis/공유 저장소로 분리한 뒤 HPA와 다중 replica 검증을 진행한다.
