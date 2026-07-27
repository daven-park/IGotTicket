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

이 대시보드는 컨테이너별 CPU/메모리/네트워크, k6 요청률·실패율·p95 응답시간, 애플리케이션·의존성 오류 로그를 함께 보여준다. 대시보드는 Grafana provisioning으로 관리하므로, Grafana 컨테이너를 재시작해도 Git에 저장된 쿼리가 다시 적용된다. 수동 UI 편집은 저장하지 않는다.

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
