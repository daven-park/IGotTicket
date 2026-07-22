# Local Observability Stack

로컬/dev VM Docker Compose 환경에서 `ticketing-*` 컨테이너 로그를 Grafana 대시보드로 확인하기 위한 dev/pre-GKE 구성이다.

## 구성

- Grafana: http://localhost:3000 (host localhost bind, VM에서는 IAP/SSH 터널 전제)
- Loki: http://localhost:3100 (host localhost bind)
- Prometheus: http://localhost:9090 (host localhost bind, cAdvisor 컨테이너 메트릭 및 k6 결과 수집)
- Promtail: Docker socket 기반 컨테이너 로그 수집(dev-only 위험 수용, GKE 전환 시 대체)
- cAdvisor: Docker 컨테이너 CPU, 메모리, 네트워크 사용량 수집(dev-only 권한 수용)

## 실행

애플리케이션과 관측성 스택을 함께 실행한다.

```bash
docker compose -f docker-compose.deploy.yml -f docker-compose.observability.yml up -d
```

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

이 대시보드는 컨테이너별 CPU/메모리/네트워크, k6 요청률·실패율·p95 응답시간, 애플리케이션·의존성 오류 로그를 함께 보여준다.

## 로컬 k6 결과를 Grafana에 보내기

VM의 Prometheus도 IAP로 로컬에 터널링한다.

```bash
gcloud compute start-iap-tunnel ticketing-vm-baseline-app 9090 \
  --zone asia-northeast3-a \
  --project pick-px-496409 \
  --local-host-port=localhost:9090
```

API 터널(`localhost:8080`)을 열어 둔 별도 터미널에서 k6를 실행한다.

```bash
K6_PROMETHEUS_RW_SERVER_URL=http://localhost:9090/api/v1/write \
K6_PROMETHEUS_RW_TREND_AS_NATIVE_HISTOGRAM=true \
VUS=5 DURATION=30s \
k6 run -o experimental-prometheus-rw scripts/load/phase1-smoke.js
```

Prometheus 원격 쓰기 수신기는 dev VM의 localhost에만 바인딩되며, IAP 터널을 통해서만 로컬 k6 결과를 수신한다.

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
