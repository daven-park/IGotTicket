# Local Observability Stack

로컬/dev VM Docker Compose 환경에서 `ticketing-*` 컨테이너 로그를 Grafana 대시보드로 확인하기 위한 dev/pre-GKE 구성이다.

## 구성

- Grafana: http://localhost:3000 (host localhost bind, VM에서는 IAP/SSH 터널 전제)
- Loki: http://localhost:3100 (host localhost bind)
- Promtail: Docker socket 기반 컨테이너 로그 수집(dev-only 위험 수용, GKE 전환 시 대체)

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
