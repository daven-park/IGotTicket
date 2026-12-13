package com.ticketing.backend.domain.pet;

import com.ticketing.backend.domain.real.RealModeTestSupport;
import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.ResultActions;
import org.testcontainers.postgresql.PostgreSQLContainer;

import java.time.Clock;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.hamcrest.Matchers.contains;
import static org.hamcrest.Matchers.nullValue;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@DisplayName("UIR-PET-01, UIR-PET-02, UIR-PET-03, UIR-PET-04")
@TestPropertySource(properties = {"real.public.enabled=false", "real.bet.enabled=false"})
class PetIntegrationTest extends RealModeTestSupport {

    private static final String PET = "/api/pet";
    private static final Instant MIDNIGHT = Instant.parse("2026-12-12T15:00:00Z");
    private static final Instant START = MIDNIGHT.minus(23, ChronoUnit.HOURS).plusNanos(123_456_000);

    @MockitoBean(name = "pointsClock")
    Clock clock;

    @BeforeEach
    void setTime() {
        time(START);
    }

    @Test
    @DisplayName("UIR-PET-01 requires authentication and adopts one free pet per user")
    void adopt_authenticatedOwner_getsOneFreePet() throws Exception {
        mvc.perform(get(PET)).andExpect(status().isUnauthorized());
        for (String path : List.of("/adopt", "/feed", "/collect")) {
            mvc.perform(post(PET + path)).andExpect(status().isUnauthorized());
        }
        long owner = createUser("owner@example.test");
        long other = createUser("other@example.test");
        seed(owner, 25);
        mvc.perform(as(get(PET), owner)).andExpect(status().isOk())
                .andExpect(jsonPath("$.data.pet").value(nullValue()))
                .andExpect(jsonPath("$.data.balance").value(25))
                .andExpect(jsonPath("$.data.species").value(contains("CAT", "RABBIT", "SLIME")));
        reward(collect(owner), 0, 0, 0).andExpect(jsonPath("$.data.state.pet").value(nullValue()));
        adopt(owner, "CAT").andExpect(status().isCreated())
                .andExpect(jsonPath("$.data.pet.species").value("CAT"))
                .andExpect(jsonPath("$.data.pet.level").value(1))
                .andExpect(jsonPath("$.data.pet.xp").value(0))
                .andExpect(jsonPath("$.data.pet.xpToNextLevel").value(100))
                .andExpect(jsonPath("$.data.pet.decorationId").value(nullValue()))
                .andExpect(jsonPath("$.data.balance").value(25));
        assertThat(lastSeen(owner)).isEqualTo(START);
        time(START.plus(3, ChronoUnit.HOURS));
        adopt(owner, "CAT").andExpect(status().isOk()).andExpect(jsonPath("$.data.balance").value(25));
        error(adopt(owner, "RABBIT"), 409, "PET_ALREADY_ADOPTED");
        mvc.perform(as(get(PET), other)).andExpect(status().isOk())
                .andExpect(jsonPath("$.data.pet").value(nullValue()));
        mvc.perform(as(get(PET), owner)).andExpect(status().isOk()).andExpect(jsonPath("$.data.pet.xp").value(0));
        assertThat(lastSeen(owner)).isEqualTo(START);
        assertThat(count("pets", owner)).isEqualTo(1);
        assertThat(amounts(owner)).containsExactly(25);
    }

    @Test
    @DisplayName("UIR-PET-02 debits the ledger once and carries food XP across levels")
    void feed_meal_debitsOnceAndCarriesXp() throws Exception {
        long owner = createUser("owner@example.test");
        long other = createUser("other@example.test");
        adopt(owner, "CAT").andExpect(status().isCreated());
        adopt(other, "SLIME").andExpect(status().isCreated());
        seed(owner, 25);
        seed(other, 55);
        meal(feed(owner, "MEAL", 1), 1, 70);
        for (int key = 1; key <= 3; key++) {
            feed(other, "SNACK", key).andExpect(status().isOk());
        }
        meal(feed(other, "MEAL", 4), 2, 45)
                .andExpect(jsonPath("$.data.state.pet.xpToNextLevel").value(200));
        meal(feed(owner, "MEAL", 1), 1, 70);
        assertThat(amounts(owner)).containsExactly(25, -25);
        assertThat(amounts(other)).containsExactly(55, -10, -10, -10, -25);
        assertThat(count("pet_purchases", owner)).isEqualTo(1);
        assertThat(db.queryForObject("SELECT source_key FROM point_ledger WHERE user_id = ? AND amount < 0",
                String.class, owner)).isEqualTo("pet-spend:" + db.queryForObject(
                        "SELECT id FROM pet_purchases WHERE user_id = ?", Long.class, owner));
        mvc.perform(as(get("/api/points/history"), owner)).andExpect(status().isOk())
                .andExpect(jsonPath("$.data.content[0].sourceType").value("PET_SPEND"))
                .andExpect(jsonPath("$.data.content[0].amount").value(-25));
        mvc.perform(as(get("/api/points/me"), owner)).andExpect(status().isOk())
                .andExpect(jsonPath("$.data.balance").value(0))
                .andExpect(jsonPath("$.data.today.challengeGranted").value(25));
        time(START.plus(1, ChronoUnit.HOURS));
        reward(collect(owner), 1, 2, 5);
        feed(owner, "MEAL", 1).andExpect(status().isOk())
                .andExpect(jsonPath("$.data.purchase.xpGained").value(70))
                .andExpect(jsonPath("$.data.state.pet.xp").value(75))
                .andExpect(jsonPath("$.data.state.balance").value(2));
    }

    @Test
    @DisplayName("UIR-PET-02 rejects overspending and rolls back a failed purchase")
    void feed_concurrentSpendingAndFailure_preservesBalance() throws Exception {
        long owner = createUser("owner@example.test");
        adopt(owner, "CAT").andExpect(status().isCreated());
        seed(owner, 25);
        List<Integer> results = concurrently(() -> statusOf(feed(owner, "MEAL", 1)),
                () -> statusOf(feed(owner, "MEAL", 2)));
        assertThat(results).containsExactlyInAnyOrder(200, 409);
        error(feed(owner, "SNACK", 3), 409, "PET_INSUFFICIENT_POINTS");
        assertThat(amounts(owner)).containsExactly(25, -25);
        assertThat(count("pet_purchases", owner)).isEqualTo(1);
        mvc.perform(as(get(PET), owner)).andExpect(jsonPath("$.data.pet.xp").value(70));

        long other = createUser("other@example.test");
        adopt(other, "RABBIT").andExpect(status().isCreated());
        seed(other, 25);
        rejectSource("PET_SPEND");
        try {
            feed(other, "MEAL", 1).andExpect(status().isInternalServerError());
            assertThat(count("pet_purchases", other)).isZero();
            assertThat(amounts(other)).containsExactly(25);
            mvc.perform(as(get(PET), other)).andExpect(jsonPath("$.data.pet.xp").value(0));
        } finally {
            allowSources();
        }
        meal(feed(other, "MEAL", 1), 1, 70);
    }

    @Test
    @DisplayName("UIR-PET-03 awards whole idle hours up to eight hours and the daily KST cap")
    void collect_wholeHours_capsPointsByKstDay() throws Exception {
        long owner = createUser("owner@example.test");
        adopt(owner, "CAT").andExpect(status().isCreated());
        Instant heartbeat = START.plusSeconds(3599);
        time(heartbeat);
        reward(collect(owner), 0, 0, 0);
        assertThat(lastSeen(owner)).isEqualTo(heartbeat);
        time(heartbeat.plusSeconds(3 * 3600 + 59));
        reward(collect(owner), 3, 6, 15);
        Instant afterThree = lastSeen(owner);
        assertThat(sourceKeys(owner)).containsExactly(idleKey(owner, heartbeat));
        seed(owner, 25);
        feed(owner, "MEAL", 1).andExpect(status().isOk());
        time(afterThree.plus(10, ChronoUnit.HOURS));
        reward(collect(owner), 8, 6, 40)
                .andExpect(jsonPath("$.data.state.idle.pointsEarnedToday").value(12))
                .andExpect(jsonPath("$.data.state.idle.dailyPointCap").value(12));
        time(MIDNIGHT.minusSeconds(30 * 60));
        reward(collect(owner), 8, 0, 40);
        time(MIDNIGHT);
        reward(collect(owner), 0, 0, 0)
                .andExpect(jsonPath("$.data.state.idle.pointsEarnedToday").value(0));
        time(MIDNIGHT.plus(1, ChronoUnit.HOURS));
        reward(collect(owner), 1, 2, 5);
        assertThat(amounts(owner)).containsExactly(6, 25, -25, 6, 2);

        long spanningMidnight = createUser("midnight@example.test");
        time(MIDNIGHT.minus(2, ChronoUnit.HOURS));
        adopt(spanningMidnight, "SLIME").andExpect(status().isCreated());
        insertGrant(db, spanningMidnight, 12, "PET_IDLE", "earlier", MIDNIGHT.minusSeconds(1));
        time(MIDNIGHT);
        reward(collect(spanningMidnight), 2, 4, 10)
                .andExpect(jsonPath("$.data.state.idle.pointsEarnedToday").value(4));
    }

    @Test
    @DisplayName("UIR-PET-03 prevents duplicate points and XP on concurrent collections")
    void collect_concurrentAndRepeated_paysOnce() throws Exception {
        long owner = createUser("owner@example.test");
        adopt(owner, "CAT").andExpect(status().isCreated());
        Instant returned = START.plus(3, ChronoUnit.HOURS);
        time(returned);
        assertThat(concurrently(() -> collectPoints(owner), () -> collectPoints(owner)))
                .containsExactlyInAnyOrder(6, 0);
        reward(collect(owner), 0, 0, 0)
                .andExpect(jsonPath("$.data.state.pet.xp").value(15));
        assertThat(lastSeen(owner)).isEqualTo(returned);
        assertThat(amounts(owner)).containsExactly(6);
        assertThat(sourceKeys(owner)).containsExactly(idleKey(owner, START));
    }

    @Test
    @DisplayName("UIR-PET-04 preserves ledger history and enforces pet source signs")
    void migrate_v11Ledger_preservesHistoryAndEnforcesSigns() {
        try (var postgres = new PostgreSQLContainer("postgres:16").withUrlParam("sslmode", "disable")) {
            postgres.start();
            var source = new DriverManagerDataSource(postgres.getJdbcUrl(), postgres.getUsername(), postgres.getPassword());
            var db = new JdbcTemplate(source);
            Flyway.configure().dataSource(source).target("11").load().migrate();
            var oldSources = List.of("CHALLENGE", "REAL_PERSONAL", "REAL_PUBLIC_SUCCESS", "REAL_PUBLIC_JOIN");
            for (String type : oldSources) {
                insertGrant(db, 1, 10, type, type, START);
            }
            Flyway.configure().dataSource(source).load().migrate();
            insertGrant(db, 1, 2, "PET_IDLE", "idle", START);
            insertGrant(db, 1, -10, "PET_SPEND", "spend", START);
            for (String type : oldSources) {
                rejectsGrant(db, 1, 0, type, "zero");
                rejectsGrant(db, 1, -1, type, "negative");
            }
            rejectsGrant(db, 1, 0, "PET_IDLE", "zero");
            rejectsGrant(db, 1, 0, "PET_SPEND", "zero");
            rejectsGrant(db, 1, -1, "PET_IDLE", "wrong-sign");
            rejectsGrant(db, 1, 1, "PET_SPEND", "wrong-sign");
            rejectsGrant(db, 1, 1, "OTHER", "unknown");
            rejectsGrant(db, 1, 1, "PET_IDLE", "idle");
            rejectsGrant(db, -1, -1, "PET_SPEND", "missing-user");
            assertThat(db.queryForList("SELECT source_type FROM point_ledger ORDER BY id", String.class))
                    .containsExactly("CHALLENGE", "REAL_PERSONAL", "REAL_PUBLIC_SUCCESS", "REAL_PUBLIC_JOIN",
                            "PET_IDLE", "PET_SPEND");
            assertThat(db.queryForList("SELECT amount FROM point_ledger ORDER BY id", Integer.class))
                    .containsExactly(10, 10, 10, 10, 2, -10);
        }
    }

    @Test
    @DisplayName("UIR-PET-04 keeps species and decorations cosmetic with public and bet features off")
    void feed_cosmeticChoices_haveEqualRewardsAndGrowth() throws Exception {
        long cat = createUser("cat@example.test");
        long rabbit = createUser("rabbit@example.test");
        long slime = createUser("slime@example.test");
        adopt(cat, "CAT").andExpect(status().isCreated());
        adopt(rabbit, "RABBIT").andExpect(status().isCreated());
        adopt(slime, "SLIME").andExpect(status().isCreated());
        seed(cat, 65);
        seed(rabbit, 35);
        seed(slime, 35);
        feed(cat, "RIBBON", 1).andExpect(status().isOk())
                .andExpect(jsonPath("$.data.state.pet.decorationId").value("RIBBON"))
                .andExpect(jsonPath("$.data.state.pet.xp").value(0))
                .andExpect(jsonPath("$.data.purchase.pointsSpent").value(30))
                .andExpect(jsonPath("$.data.purchase.xpGained").value(0));
        feed(cat, "RIBBON", 1).andExpect(status().isOk());
        error(feed(cat, "RIBBON", 2), 409, "PET_ITEM_ALREADY_OWNED");
        error(feed(cat, "MEAL", 1), 409, "PET_REQUEST_CONFLICT");
        time(START.plus(7, ChronoUnit.HOURS));
        for (long user : List.of(cat, rabbit, slime)) {
            reward(collect(user), 7, 12, 35);
            feed(user, "MEAL", 3).andExpect(status().isOk())
                    .andExpect(jsonPath("$.data.state.pet.level").value(2))
                    .andExpect(jsonPath("$.data.state.pet.xp").value(5))
                    .andExpect(jsonPath("$.data.state.balance").value(22));
        }
        assertThat(amounts(cat)).containsExactly(65, -30, 12, -25);
    }

    @Test
    @DisplayName("UIR-PET rejects BOT users and invalid requests without changing state")
    void api_botsAndInvalidRequests_leaveNoChanges() throws Exception {
        long owner = createUser("owner@example.test");
        long bot = createUser("bot@example.test");
        db.update("UPDATE users SET role = 'BOT' WHERE id = ?", bot);
        mvc.perform(authenticatedAs(get(PET), bot, "BOT")).andExpect(status().isForbidden())
                .andExpect(jsonPath("$.code").doesNotHaveJsonPath());
        for (String path : List.of("/adopt", "/feed", "/collect")) {
            mvc.perform(authenticatedAs(post(PET + path).contentType("application/json").content("{}"), bot, "BOT"))
                    .andExpect(status().isForbidden());
        }
        mvc.perform(authenticatedAs(post(PET + "/adopt").contentType("application/json").content("{"), bot, "BOT"))
                .andExpect(status().isForbidden());
        error(feed(owner, "MEAL", 1), 404, "PET_NOT_FOUND");
        for (String body : List.of("{}", "null", "[]", "{", "{\"species\":null}", "{\"species\":7}",
                "{\"species\":\"DOG\"}", "{\"species\":\"CAT\",\"userId\":123}")) {
            error(send(owner, "/adopt", body), 400, "INVALID_PET_REQUEST");
        }
        adopt(owner, "CAT").andExpect(status().isCreated());
        for (String body : List.of("{}", "{\"itemId\":\"BERRY\",\"requestId\":\"%s\"}".formatted(requestId(1)),
                "{\"itemId\":\"MEAL\",\"requestId\":\"not-a-uuid\"}",
                "{\"itemId\":\"MEAL\",\"requestId\":\"1-1-1-1-1\"}",
                "{\"itemId\":\"MEAL\",\"requestId\":\"%s\",\"quantity\":2}".formatted(requestId(1)))) {
            error(send(owner, "/feed", body), 400, "INVALID_PET_REQUEST");
        }
        error(send(owner, "/collect", "{\"now\":100}"), 400, "INVALID_PET_REQUEST");
        assertThat(count("pets", bot)).isZero();
        assertThat(count("pet_purchases", owner)).isZero();
        assertThat(amounts(owner)).isEmpty();
    }

    @Test
    @DisplayName("UIR-PET keeps last seen on clock rollback and rolls back a failed collection")
    void collect_clockRollbackAndLedgerFailure_preservesState() throws Exception {
        long owner = createUser("owner@example.test");
        adopt(owner, "CAT").andExpect(status().isCreated());
        time(START.minus(2, ChronoUnit.HOURS));
        reward(collect(owner), 0, 0, 0);
        assertThat(lastSeen(owner)).isEqualTo(START);
        time(START.plus(2, ChronoUnit.HOURS));
        rejectSource("PET_IDLE");
        try {
            collect(owner).andExpect(status().isInternalServerError());
            assertThat(lastSeen(owner)).isEqualTo(START);
            mvc.perform(as(get(PET), owner)).andExpect(jsonPath("$.data.pet.xp").value(0));
            assertThat(amounts(owner)).isEmpty();
        } finally {
            allowSources();
        }
        String duplicateKey = idleKey(owner, START);
        insertGrant(db, owner, 1, "PET_IDLE", duplicateKey, START);
        collect(owner).andExpect(status().isInternalServerError());
        assertThat(lastSeen(owner)).isEqualTo(START);
        mvc.perform(as(get(PET), owner)).andExpect(jsonPath("$.data.pet.xp").value(0));
        assertThat(amounts(owner)).containsExactly(1);
        db.update("DELETE FROM point_ledger WHERE user_id = ? AND source_key = ?", owner, duplicateKey);
        reward(collect(owner), 2, 4, 10);
    }

    private void time(Instant now) {
        when(clock.instant()).thenReturn(now);
    }

    private ResultActions send(long user, String path, String body) throws Exception {
        return mvc.perform(as(post(PET + path), user).contentType("application/json").content(body));
    }

    private ResultActions adopt(long user, String species) throws Exception {
        return send(user, "/adopt", "{\"species\":\"%s\"}".formatted(species));
    }

    private ResultActions feed(long user, String item, int key) throws Exception {
        return send(user, "/feed", "{\"itemId\":\"%s\",\"requestId\":\"%s\"}".formatted(item, requestId(key)));
    }

    private ResultActions collect(long user) throws Exception {
        return send(user, "/collect", "{}");
    }

    private int collectPoints(long user) throws Exception {
        var result = collect(user).andExpect(status().isOk()).andReturn();
        return com.jayway.jsonpath.JsonPath.read(result.getResponse().getContentAsString(),
                "$.data.reward.pointsGranted");
    }

    private static String requestId(int key) {
        return "00000000-0000-4000-8000-%012d".formatted(key);
    }

    private static ResultActions meal(ResultActions result, int level, int xp) throws Exception {
        return result.andExpect(status().isOk())
                .andExpect(jsonPath("$.data.state.balance").value(0))
                .andExpect(jsonPath("$.data.state.pet.level").value(level))
                .andExpect(jsonPath("$.data.state.pet.xp").value(xp))
                .andExpect(jsonPath("$.data.purchase.itemId").value("MEAL"))
                .andExpect(jsonPath("$.data.purchase.pointsSpent").value(25))
                .andExpect(jsonPath("$.data.purchase.xpGained").value(70));
    }

    private static ResultActions reward(ResultActions result, int hours, int points, int xp) throws Exception {
        return result.andExpect(status().isOk())
                .andExpect(jsonPath("$.data.reward.hours").value(hours))
                .andExpect(jsonPath("$.data.reward.pointsGranted").value(points))
                .andExpect(jsonPath("$.data.reward.xpGained").value(xp));
    }

    private static void error(ResultActions result, int expectedStatus, String code) throws Exception {
        result.andExpect(status().is(expectedStatus))
                .andExpect(jsonPath("$.success").value(false))
                .andExpect(jsonPath("$.data").value(nullValue()))
                .andExpect(jsonPath("$.code").value(code));
    }

    private void seed(long user, int amount) {
        insertGrant(db, user, amount, "CHALLENGE", "seed:" + user, START);
    }

    private static void insertGrant(JdbcTemplate db, long user, int amount, String source, String key, Instant at) {
        db.update("""
                INSERT INTO point_ledger (user_id, amount, source_type, source_key, created_at)
                VALUES (?, ?, ?, ?, ?)
                """, user, amount, source, key, at.atOffset(ZoneOffset.UTC));
    }

    private static void rejectsGrant(JdbcTemplate db, long user, int amount, String type, String key) {
        assertThatThrownBy(() -> insertGrant(db, user, amount, type, key, START))
                .isInstanceOf(DataIntegrityViolationException.class);
    }

    private List<Integer> amounts(long user) {
        return db.queryForList("SELECT amount FROM point_ledger WHERE user_id = ? ORDER BY id", Integer.class, user);
    }

    private List<String> sourceKeys(long user) {
        return db.queryForList("SELECT source_key FROM point_ledger WHERE user_id = ? ORDER BY id", String.class, user);
    }

    private int count(String table, long user) {
        return db.queryForObject("SELECT count(*) FROM " + table + " WHERE user_id = ?", Integer.class, user);
    }

    private Instant lastSeen(long user) {
        return db.queryForObject("SELECT last_seen_at FROM pets WHERE user_id = ?", OffsetDateTime.class, user)
                .toInstant();
    }

    private static String idleKey(long user, Instant lastSeen) {
        return "pet-idle:" + user + ":" + ChronoUnit.MICROS.between(Instant.EPOCH, lastSeen);
    }

    private void rejectSource(String source) {
        db.execute("ALTER TABLE point_ledger ADD CONSTRAINT test_reject_pet_source CHECK (source_type <> '"
                + source + "') NOT VALID");
    }

    private void allowSources() {
        db.execute("ALTER TABLE point_ledger DROP CONSTRAINT test_reject_pet_source");
    }

    private static int statusOf(ResultActions result) {
        return result.andReturn().getResponse().getStatus();
    }

    private static List<Integer> concurrently(Callable<Integer> first, Callable<Integer> second) throws Exception {
        var ready = new CountDownLatch(2);
        var start = new CountDownLatch(1);
        try (var executor = Executors.newFixedThreadPool(2)) {
            var futures = List.of(first, second).stream().map(action -> executor.submit(() -> {
                ready.countDown();
                assertThat(start.await(15, TimeUnit.SECONDS)).isTrue();
                return action.call();
            })).toList();
            try {
                assertThat(ready.await(15, TimeUnit.SECONDS)).isTrue();
            } finally {
                start.countDown();
            }
            return List.of(futures.get(0).get(15, TimeUnit.SECONDS), futures.get(1).get(15, TimeUnit.SECONDS));
        }
    }
}
