# Flyway migration 운영 가이드

## 현재 정책

- Hibernate는 `ddl-auto=validate`만 수행한다. schema를 생성·수정하지 않는다.
- `backend/src/main/resources/db/migration/V1__initial_schema.sql`은 초기 PostgreSQL schema를 생성한다.
- `V2__seed_development_data.sql`은 개발·부하 테스트용 계정, 콘서트, 좌석을 한 번만 생성한다.
- 적용된 migration 파일은 수정하지 않는다. schema 변경은 다음 버전 파일로 추가한다.

## 새 migration 추가

파일명은 `V<증가하는_정수>__<설명>.sql` 형식으로 만든다.

```text
V3__add_booking_payment_status.sql
V4__add_concert_search_index.sql
```

애플리케이션 기동 시 Flyway가 아직 적용하지 않은 파일만 순서대로 실행한다. 이후 Hibernate validate가 엔티티와 실제 schema가 일치하는지 확인한다.

## Dev VM 최초 전환

기존 `ddl-auto=create`/`update` DB에는 Flyway 이력이 없으므로, 이 전환 PR을 배포하기 전에 VM PostgreSQL volume을 한 번 초기화한다. 이는 users, concerts, seats, bookings, inquiries와 기존 k6 seed를 모두 삭제한다.

```bash
cd /opt/virtual_room
sudo docker compose -f docker-compose.deploy.yml down
sudo docker volume rm virtual_room_postgres_data
```

그 다음 이 변경이 포함된 이미지를 배포한다. PostgreSQL volume이 새로 생성되며 backend가 `V1`, `V2`를 적용한다.

초기화 뒤 점검:

```bash
curl -fsS http://localhost:8080/actuator/health
sudo docker exec ticketing-postgres psql -U ticketing -d ticketing \
  -c 'SELECT version, description, success FROM flyway_schema_history ORDER BY installed_rank;'
sudo docker exec ticketing-postgres psql -U ticketing -d ticketing \
  -c 'SELECT id, email FROM users ORDER BY id;'
```

`flyway_schema_history`에는 성공한 `V1`, `V2` 두 행이 보여야 한다.

## 주의

- `down -v`는 Redis volume까지 함께 제거할 수 있으므로 사용하지 않는다. PostgreSQL volume만 명시적으로 제거한다.
- 이 절차는 Dev VM의 테스트 데이터만 대상으로 한다. 운영 데이터가 있는 환경에는 적용하지 않으며, Phase 5에서 backup·rollback을 포함한 운영 절차를 별도 정의한다.
