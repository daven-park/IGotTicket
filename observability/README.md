# Local Observability Stack

## AWS EC2 격리 검증

AWS 구성과 수락 기준은 [AWS EC2 관측성 구축 명세](../docs/AWS_OBSERVABILITY_SPEC.md)를 따른다.
승인된 격리 검증 VM의 저장소 루트에서 Docker Engine과 Compose, Python 3를 사용해 실행한다.

Grafana의 **Virtual Room** 폴더는 다음 대시보드를 프로비저닝한다.

| 대시보드 | 현재 패널 |
| --- | --- |
| [서비스 개요](grafana/dashboards/application-sli.json) | HTTP, 백엔드 수집, 인증·계정, 공연 읽기·관리자 쓰기, 예매·대기열 요약, DB 연결 풀 |
| [예매·대기열](grafana/dashboards/booking-queue.json) | 진입 경합, 세션 교체·인계, 토큰·만료, 예매 시도·확정·취소·충돌, SSE·snapshot HTTP 상태 |
| [티켓팅 연습 게임](grafana/dashboards/practice.json) | 결과 제출, 내 기록과 공개 랭킹 API의 요청량·p95·HTTP 상태 |
| [외부 공연](grafana/dashboards/external-concerts.json) | 조회 API의 요청량·p95·HTTP 상태 |

패널은 Prometheus에서 실제로 수집한 series를 사용한다. HTTP histogram 또는 요청 표본이 없으면 해당 p95 패널은 비어 있다.
수집 스케줄러, 브라우저 단독 동작과 신규 계측은 [기능 관측성 개편안](../docs/AWS_OBSERVABILITY_SPEC.md#6-현재-기능-관측성-개편안)을 따른다.

### 공개 서비스 점검

공개 HTTPS 점검은 [Compose 오버레이](aws/compose.public-probes.json)를 추가할 때 기동한다. 프로젝트의 승인된 운영 주입 방식으로 `GRAFANA_ADMIN_PASSWORD`를 설정하고 사용한다.

```bash
docker compose -f observability/aws/compose.json -f observability/aws/compose.public-probes.json up -d
```

Exporter는 외부로 나가는 별도 네트워크에서 공용 홈페이지와 공연 목록의 HTTPS 상태·본문을 60초에 한 번 확인한다. 서비스 개요 패널은 이 점검의 UP, DOWN, 수집 불가를 표시한다. 운영 경보와 집계 기준은 [운영 우선 지표](../docs/AWS_OBSERVABILITY_SPEC.md#운영-우선-지표)를 따른다.

### 격리 검증 실행

```bash
python3 scripts/aws/observability/tests/smoke.py
```

스크립트는 별도 Compose 프로젝트에 합성 Actuator, Prometheus, Grafana를 올린다. 호스트의 `127.0.0.1:3000`은 검증 중 비어 있어야 한다.
합성 자격 증명으로 로컬 바인딩, 인증된 대시보드·데이터소스 조회, scrape timeout·HTTP 500·복구 및 promtool 규칙 테스트를 수행한다.
실행 시 소유한 컨테이너, 네트워크, 볼륨을 정리한다. VM 종료와 이미지·증거 확인은 검증 절차에서 수행한다.

같은 검증 VM에 프로젝트의 ECR backend 이미지를 digest로 pull하고 다음 스크립트로 실제 계측을 검증한다.

```bash
python3 scripts/aws/observability/tests/backend.py --image "$BACKEND_IMAGE_BY_DIGEST"
```

이 검증은 별도 PostgreSQL·Redis와 합성 공연·계정을 사용한다. 18080과 19090은 호스트 loopback에만 바인딩한다.
동일 이미지의 기본 설정과 HTTP histogram을 켠 설정을 비교하고, 예매 성공·충돌과 대기열 입장을 발생시킨 뒤 Prometheus p95를 조회한다.
SSM 터널과 실제 AWS 서비스 연결은 별도로 검증한다.

## 기존 로컬 및 GCP dev VM 구성

로컬/dev VM Docker Compose 환경에서 `ticketing-*` 컨테이너 로그를 Grafana 대시보드로 확인하기 위한 dev/pre-GKE 구성이다.

## 구성

- Grafana: http://localhost:3000 (host localhost bind, VM에서는 IAP/SSH 터널 전제)
- Loki: http://localhost:3100 (host localhost bind)
- Prometheus: http://localhost:9090 (host localhost bind, cAdvisor 컨테이너 메트릭 및 k6 결과 수집)
- Promtail: Docker socket 기반 컨테이너 로그 수집(dev-only 위험 수용, GKE 전환 시 대체)
- cAdvisor: Docker 컨테이너 CPU, 메모리, 네트워크 사용량 수집(dev-only 권한 수용)
- PostgreSQL exporter: PostgreSQL connection/activity/lock 메트릭 수집 (외부 포트 미노출)

## 실행

애플리케이션과 관측성 스택을 함께 실행한다.

```bash
docker compose -f docker-compose.deploy.yml -f docker-compose.observability.yml up -d
```

관측성 스택은 기본적으로 부하 테스트 window에만 실행한다. VM 용량을 보호하기 위해 Prometheus는 6시간/256MB, Loki는 24시간 retention과 컨테이너별 resource limit을 사용한다. 설정을 확인하려면 `docker compose ... config`를 먼저 실행한다.

`docker-compose.deploy.yml` 조합은 Nginx frontend image(`FRONTEND_IMAGE`)를 사용한다.

Grafana 로그인:

```text
admin / admin
```

외부에 노출되는 VM에서는 `.env`에 다음 값을 설정한다.

```env
GRAFANA_ADMIN_USER=admin
GRAFANA_ADMIN_PASSWORD=change-me
```

## 대시보드

Grafana 접속 후 다음 대시보드를 확인한다.

```text
Dashboards > Virtual Room > Virtual Room Local Container Logs
```

부하 테스트 중에는 다음 대시보드를 연다.

```text
Dashboards > Virtual Room > Dev VM Load & Container Health
```

이 대시보드는 컨테이너별 CPU/메모리/네트워크, k6 요청률·실패율·p95 응답시간, 애플리케이션·의존성 오류 로그를 함께 보여준다. 대시보드는 Grafana provisioning으로 관리하므로, Grafana 컨테이너를 재시작해도 Git에 저장된 쿼리가 다시 적용된다. 수동 UI 편집은 저장하지 않는다.

애플리케이션 metric 계약과 booking/queue SLI는 다음 대시보드에서 확인한다.

```text
Dashboards > Virtual Room > Virtual Room Application SLI
```

이 대시보드는 Spring HTTP p95/5xx, booking 성공·충돌·Redis reservation, queue waiting/active/admit/wait를 보여준다. Phase 비교 시에는 k6 결과와 같은 시간 범위와 image revision을 선택한다.

Prometheus rule은 `observability/prometheus/alerts.yml`에 관리한다. 현재는 backend scrape down, API 5xx, HikariCP 사용량, queue backlog/wait 조건만 정의하며, alert 발송 채널은 GKE/Cloud Monitoring 전환 때 연결한다.

## 로컬 k6 결과를 Grafana에 보내기

VM의 Prometheus도 IAP로 로컬에 터널링한다.

```bash
gcloud compute start-iap-tunnel ticketing-vm-baseline-app 9090 \
  --zone asia-northeast3-a \
  --project pick-px-496409 \
  --local-host-port=localhost:9090
```

API 터널(`localhost:8080`)을 열어 둔 별도 터미널에서 래퍼 스크립트로 k6를 실행한다. 이 스크립트는 Prometheus remote write, `p95`/`p99` Trend 통계, 실행별 `testid` 태그를 자동으로 설정한다.

```bash
BASE_URL=http://localhost:8080 VUS=5 DURATION=30s \
scripts/load/run-with-observability.sh scripts/load/phase1-smoke.js
```

Prometheus 원격 쓰기 수신기는 dev VM의 localhost에만 바인딩되며, IAP 터널을 통해서만 로컬 k6 결과를 수신한다. Native Histogram은 사용하지 않는다. 기본 Trend stats 방식은 `k6_http_req_duration_seconds_p95`와 `k6_http_req_failed_rate`를 생성하며, 대시보드도 이 메트릭을 사용한다.

## HikariCP와 PostgreSQL lock wait

`backend`의 Actuator Prometheus endpoint를 Prometheus가 내부 네트워크에서 scrape한다. Grafana의 **HikariCP connection pool** 패널에서 다음을 확인한다.

- `hikaricp_connections_active`: 사용 중인 DB connection 수
- `hikaricp_connections_idle`: 유휴 connection 수
- `hikaricp_connections_pending`: pool connection을 기다리는 요청 수
- `hikaricp_connections_max`: pool 상한

`postgres-exporter`의 **PostgreSQL lock waits and held locks** 패널은 다음을 제공한다.

- `pg_stat_activity_count{wait_event_type="Lock"}`: PostgreSQL에서 실제 lock event를 기다리는 세션 수
- `pg_locks_count`: 현재 보유 중인 lock 수. lock wait와 같지 않으므로 첫 번째 메트릭과 함께 해석한다.

예매 부하 중 `active=max`, `idle=0`, `pending>0`이면서 `pg_stat_activity_count{wait_event_type="Lock"}`가 증가하면, HikariCP 포화가 좌석 row lock 대기와 연결된 것으로 판단할 수 있다.

## 대시보드 변경 적용

대시보드 JSON 또는 provisioning 파일을 바꾼 뒤에는 VM에서 Grafana를 재생성한다. `grafana_data` 볼륨은 유지하므로 기존 계정과 다른 데이터는 삭제되지 않는다.

```bash
docker compose -f docker-compose.deploy.yml -f docker-compose.observability.yml \
  up -d --force-recreate grafana
```

Grafana가 다시 올라오면 `Dev VM Load & Container Health` 대시보드는 저장소의 쿼리로 자동 동기화된다.

## 자주 쓰는 LogQL

```logql
{container_name=~"ticketing-.+"}
```

```logql
{container_name="ticketing-backend"} |~ "ERROR|WARN|Exception|FATAL|failed|Connection|HikariPool|Hibernate"
```

```logql
{container_name="ticketing-postgres"} |~ "FATAL|ERROR|password|authentication|database system|ready"
```

## 종료

컨테이너만 중지한다. 로그/대시보드 볼륨은 유지된다.

```bash
docker compose -f docker-compose.deploy.yml -f docker-compose.observability.yml down
```

볼륨까지 초기화하려면 데이터 삭제 영향이 있으므로 필요한 경우에만 별도로 수행한다.
