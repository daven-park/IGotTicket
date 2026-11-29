# Flyway migration 운영 가이드

EC2 분리에서 첫 main 릴리스의 V1–V7 checksum, 기존 baseline 승계와 빈 운영 DB의 seed 차단, 복원 수락 기준은 [릴리스 후보](AWS_EC2_MAIN_RELEASE_CANDIDATE.md#운영-설정과-flyway-대조)를 따른다.

## 현재 정책

- Hibernate는 `ddl-auto=validate`만 수행한다. schema를 생성·수정하지 않는다.
- `backend/src/main/resources/db/migration/V1__initial_schema.sql`은 초기 PostgreSQL schema를 생성한다.
- `V2__seed_development_data.sql`은 개발·부하 테스트용 계정, 콘서트, 좌석을 한 번만 생성한다.
- `V3__reconcile_concert_inventory.sql`은 실제 seat 상태를 기준으로 concert 집계를 보정하고 범위 제약을 추가한다.
- 적용된 migration 파일은 수정하지 않는다. schema 변경은 다음 버전 파일로 추가한다.

## 새 migration 추가

파일명은 `V<증가하는_정수>__<설명>.sql` 형식으로 만든다.

```text
V3__add_booking_payment_status.sql
V4__add_concert_search_index.sql
```

애플리케이션 기동 시 Flyway가 아직 적용하지 않은 파일만 순서대로 실행한다. 이후 Hibernate validate가 엔티티와 실제 schema가 일치하는지 확인한다.

## Dev VM clean reset

부하 테스트처럼 DB와 Redis가 함께 빈 상태여야 하면 deploy workflow의 `reset_dev_data=true`를 사용한다. PostgreSQL·Redis volume을 함께 재생성하므로 users, concerts, seats, bookings, inquiries, 기존 k6 seed와 Redis reservation/queue key가 모두 삭제된다.

```bash
GitHub Actions → Deploy to Dev VM 실행
  image_tag=<검증할 image revision>
  reset_dev_data=true
```

배포 뒤 PostgreSQL·Redis volume이 새로 생성되며 backend가 `V1`~`V3`를 적용한다.

초기화 뒤 점검:

```bash
curl -fsS http://localhost:8080/actuator/health
sudo docker exec ticketing-postgres psql -U ticketing -d ticketing \
  -c 'SELECT version, description, success FROM flyway_schema_history ORDER BY installed_rank;'
sudo docker exec ticketing-postgres psql -U ticketing -d ticketing \
  -c 'SELECT id, email FROM users ORDER BY id;'
```

`flyway_schema_history`에는 성공한 `V1`~`V3` 세 행이 보여야 한다. Redis도 인증 정보를 사용해 `DBSIZE=0`인지 확인한다.

## 주의

- `reset_postgres_data=true`는 PostgreSQL만 초기화하는 호환 옵션이다. 부하 검증에는 Redis 잔여 key를 막기 위해 `reset_dev_data=true`를 우선 사용한다.
- 이 절차는 Dev VM의 테스트 데이터만 대상으로 한다. 운영 데이터가 있는 환경의 backup·rollback·변경 승인은 Cloud SQL을 도입하는 Phase 6 cutover 절차로 관리한다.
