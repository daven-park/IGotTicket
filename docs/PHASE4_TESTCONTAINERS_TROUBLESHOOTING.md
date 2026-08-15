# Phase 4 Queue 통합 테스트 트러블슈팅 — Testcontainers 생명주기와 Spring Context Cache

> 작성일: 2026-08-15  
> 범위: `backend/src/test/java/com/ticketing/backend/domain/queue/**`  
> 상태: 공유 컨테이너와 테스트 데이터 cleanup을 `IntegrationTestSupport`로 중앙화했고, 전체 테스트 스위트 통과를 확인했다.

## 1. 증상

`QueueLifecycleIntegrationTest`를 단독 실행하면 통과했지만, 여러 Queue 통합 테스트 클래스를 한 Gradle test JVM에서 연속 실행하면 다음 테스트에서 PostgreSQL 연결을 얻지 못하고 대기했다.

```text
QueueLifecycleIntegrationTest 종료
→ QueueControllerIntegrationTest 실행
→ createConcert()에서 HikariPool.getConnection() 대기
→ 테스트가 긴 시간 종료되지 않음
```

단일 테스트 성공만으로는 전체 테스트 스위트에서의 컨테이너 생명주기가 안전하다고 판단할 수 없었다.

## 2. 재현 및 관찰 기록

### 2.1 단일 테스트 클래스

```bash
cd backend
./gradlew test \
  --tests com.ticketing.backend.domain.queue.QueueLifecycleIntegrationTest \
  --rerun-tasks
```

실행 결과 XML:

```text
tests="9" skipped="0" failures="0" errors="0"
time="10.16"
```

`QueueLifecycleIntegrationTest`의 lifecycle, 만료, admission rate, 최대 활성 인원, 남은 슬롯 테스트는 모두 통과했다.

### 2.2 여러 통합 테스트를 기본 탐색으로 실행

```bash
cd backend
./gradlew cleanTest test --no-daemon --rerun-tasks
```

테스트 worker의 스레드 덤프를 확인했다.

```bash
jcmd <test-worker-pid> Thread.print
```

핵심 관찰 결과:

```text
"Test worker"
java.lang.Thread.State: TIMED_WAITING
  at com.zaxxer.hikari.pool.HikariPool.getConnection(...)
  ...
  at com.ticketing.backend.domain.queue.QueueControllerIntegrationTest.createConcert(...)
  at com.ticketing.backend.domain.queue.QueueControllerIntegrationTest
      .issueTokenForWaitingSessionIsRejected(...)
```

즉, Queue 테스트 클래스가 Gradle 탐색에서 단순히 제외된 것이 아니라, 다음 클래스가 이미 종료된 컨테이너에 연결하려다 Hikari connection timeout을 기다리는 상태였다. 조사 중 여러 Gradle 실행을 동시에 시작하면 결과 XML이 서로 덮일 수 있으므로, 재현과 최종 검증은 반드시 **한 번의 Gradle 실행**으로 한다.

## 3. 문제 구조

### Before: JUnit이 컨테이너 생명주기를 관리

```java
@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
public abstract class IntegrationTestSupport {

    @Container
    static final PostgreSQLContainer postgres =
            new PostgreSQLContainer("postgres:16")
                    .withDatabaseName("ticketing")
                    .withUsername("ticketing")
                    .withPassword("ticketing");

    @Container
    static final GenericContainer<?> redis =
            new GenericContainer<>(DockerImageName.parse("redis:7"))
                    .withExposedPorts(6379)
                    .withCommand("redis-server", "--requirepass", "test-password");

    @DynamicPropertySource
    static void configureProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.data.redis.host", redis::getHost);
        // 생략
    }
}
```

`@Container`는 JUnit/Testcontainers Extension이 테스트 클래스 생명주기에 맞춰 시작·종료한다. `IntegrationTestSupport`를 상속한 여러 테스트 클래스가 있으면, 한 클래스가 끝날 때 컨테이너가 종료될 수 있다.

한편 `@SpringBootTest`가 만든 ApplicationContext는 같은 설정을 쓰는 다음 테스트 클래스에서 캐시되어 재사용될 수 있다. 이때 Context가 보유한 DataSource/Redis 연결 설정은 이전 컨테이너의 host port를 가리킨다.

```text
JUnit/Testcontainers: 클래스 A 종료 → 컨테이너 종료
Spring TestContext Cache: 클래스 B에서도 기존 ApplicationContext 재사용
클래스 B: 종료된 PostgreSQL port에 연결 시도 → Hikari 대기/timeout
```

문제는 "컨테이너 수명"과 "Spring Context 수명"의 단위가 다르다는 점이다.

## 4. 해결 구조

### After: 테스트 JVM에서 한 번만 시작하는 공유 컨테이너

`@Testcontainers`, `@Container`를 제거하고, 공통 지원 클래스가 로드될 때 컨테이너를 직접 시작한다.

```java
@SpringBootTest
@AutoConfigureMockMvc
public abstract class IntegrationTestSupport {

    static final PostgreSQLContainer<?> POSTGRES =
            new PostgreSQLContainer<>("postgres:16")
                    .withDatabaseName("ticketing")
                    .withUsername("ticketing")
                    .withPassword("ticketing");

    static final GenericContainer<?> REDIS =
            new GenericContainer<>(DockerImageName.parse("redis:7"))
                    .withExposedPorts(6379)
                    .withCommand(
                            "redis-server",
                            "--requirepass", "test-password",
                            "--appendonly", "yes"
                    );

    static {
        POSTGRES.start();
        REDIS.start();
    }

    @Autowired
    private StringRedisTemplate redisTemplate;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @DynamicPropertySource
    static void configureProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
        registry.add("spring.data.redis.host", REDIS::getHost);
        registry.add("spring.data.redis.port", () -> REDIS.getMappedPort(6379));
        registry.add("spring.data.redis.password", () -> "test-password");
        // 나머지 테스트 전용 설정은 기존과 동일
    }

    @AfterEach
    void cleanTestData() {
        redisTemplate.execute((RedisCallback<Void>) connection -> {
            connection.serverCommands().flushDb();
            return null;
        });

        jdbcTemplate.execute(
                "TRUNCATE TABLE bookings, seats, concerts, users, inquiries "
                        + "RESTART IDENTITY CASCADE"
        );
    }
}
```

### 달라지는 점

| 구분 | Before (`@Container`) | After (직접 `start()`) |
|---|---|---|
| 컨테이너 시작·종료 주체 | JUnit/Testcontainers Extension | 공통 지원 클래스의 static 초기화 |
| 수명 단위 | 테스트 클래스 단위가 될 수 있음 | 테스트 JVM/class loader 단위 |
| Spring Context cache와의 관계 | Context가 살아도 컨테이너가 먼저 종료될 수 있음 | Context와 컨테이너가 같은 JVM 동안 함께 유지됨 |
| 여러 IntegrationTest 연속 실행 | 종료된 port 재사용 위험 | 같은 실행 중 동일 컨테이너 연결 정보를 공유 |
| Redis·DB 데이터 정리 | 각 클래스에 중복 cleanup, DB 정리 누락 | 공통 `@AfterEach`에서 Redis flush와 DB truncate 수행 |

여기서 말하는 "싱글턴"은 애플리케이션 Bean 싱글턴이 아니다. **Gradle test worker JVM 안에서 `IntegrationTestSupport` 클래스가 한 번 로드될 때 생성되는 컨테이너 인스턴스 하나**를 뜻한다.

`maxParallelForks` 또는 `forkEvery`로 Gradle이 test JVM을 여러 개 띄우면 JVM마다 컨테이너 하나씩 생성된다. 현재 목표는 한 JVM 안에서 여러 Queue 통합 테스트가 안정적으로 연속 실행되는 것이다.

## 5. 왜 `@DirtiesContext`만으로 해결하지 않는가

`@DirtiesContext`로 매 클래스마다 Spring Context를 폐기할 수도 있다. 그러나 이 문제의 본질은 Context 캐시 자체가 아니라 컨테이너와 Context의 수명 불일치다.

- Context를 매번 재생성하면 테스트가 느려진다.
- 컨테이너 시작/종료 시점에 계속 의존한다.
- 공통 PostgreSQL/Redis를 사용해도 되는 현재 통합 테스트 목적에 비해 비용이 크다.

따라서 먼저 JVM 공유 컨테이너로 수명을 맞춘다. 테스트 간 데이터 격리는 각 테스트의 `@AfterEach` Redis flush와 DB 정리 정책으로 별도 관리한다.

## 6. 테스트 데이터 정리의 중앙화

공유 컨테이너는 속도를 높이지만, 데이터도 공유한다. 따라서 Queue 테스트 클래스별로 있던 `clearRedis()`를 제거하고 `IntegrationTestSupport.cleanTestData()`로 옮겼다.

- `StringRedisTemplate.execute(...)`로 Redis 연결을 템플릿이 관리하게 하며 `FLUSHDB`를 수행한다.
- PostgreSQL은 `TRUNCATE ... RESTART IDENTITY CASCADE`로 `bookings`, `seats`, `concerts`, `users`, `inquiries`를 비운다.
- `CASCADE`는 `bookings → seats/concerts/users`, `seats → concerts` 외래 키 관계 때문에 발생할 수 있는 삭제 순서 문제를 막는다.
- `RESTART IDENTITY`로 자동 증가 ID도 초기화한다. 테스트가 이전 실행의 ID 값에 우연히 의존하지 않게 한다.

이 정리는 Testcontainers가 생성한 전용 DB에서만 실행해야 한다. 운영 또는 개발 DB를 대상으로 사용하면 안 된다.

## 7. 적용 후 검증

컨테이너 지원 코드를 After 구조로 변경한 다음, Docker Desktop을 실행한 상태에서 아래 순서로 검증한다.

```bash
cd backend

# 1) 공통 컨테이너를 쓰는 Queue 통합 테스트 전체
./gradlew cleanTest test \
  --tests 'com.ticketing.backend.domain.queue.*' \
  --no-daemon \
  --rerun-tasks

# 2) 프로젝트의 기본 테스트 탐색까지 포함한 회귀 테스트
./gradlew cleanTest test --no-daemon --rerun-tasks
```

실제 실행 결과:

```text
QueueLifecycleIntegrationTest          PASSED
QueueControllerIntegrationTest         PASSED
QueueAvailabilityIntegrationTest       PASSED
QueueAdmissionFilterIntegrationTest    PASSED
BackendApplicationTests                PASSED
BUILD SUCCESSFUL
```

필터 없는 전체 테스트 실행은 `1m 49s`에 성공했다. 총 10개 test suite, 42개 테스트가 `failures=0`, `errors=0`으로 통과했다. 그중 Queue 통합 테스트는 4개 suite, 26개 테스트다.

검증 시에는 Gradle 명령을 동시에 여러 개 실행하지 않는다. Testcontainers와 `build/test-results/test` 결과 파일을 공유하므로, 동시에 실행하면 포트·결과 파일·Docker lifecycle 관찰이 서로 섞여 원인 판단이 어려워진다.

## 8. 재발 방지 체크리스트

- [ ] 공통 `IntegrationTestSupport`의 컨테이너 수명 단위와 Spring Context 수명 단위를 맞춘다.
- [ ] 단일 테스트뿐 아니라 통합 테스트 클래스 묶음으로 실행한다.
- [ ] Gradle 테스트 명령은 한 번에 하나만 실행한다.
- [ ] 컨테이너 공유 시 Redis/DB 테스트 데이터를 테스트 종료 후 정리한다.
- [ ] `maxParallelForks`를 도입하면 JVM별 컨테이너 생성 비용과 포트 충돌 여부를 다시 검토한다.
