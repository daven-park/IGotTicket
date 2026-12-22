# Standalone practice candidate

game의 지급 작업, 폴링 및 상태 조회 변경 계약은 [game-core 정산 계약](../GAME_CORE_TRANSACTION_PLAN.md#구현-계약)을 따른다.

The game process owns only the three existing practice routes. Core continues to serve the current routes until a separately reviewed cutover. Venue and poster reads, login/logout, inventory, booking, queue and catalog stay on core.

| ID | Observable contract | Verification |
| --- | --- | --- |
| GAME-01 | A Java 21 Boot jar and linux/amd64 image launch the practice application with only practice controllers and practice persistence. No collector, auth database, JWT key or Redis client belongs in the image. | candidate packaging and image inspection, StandaloneContract.test_package |
| GAME-02 | A fresh PostgreSQL 16 game database runs the shared V5/V6 DDL and game-only V7 in its own Flyway history. The result, best and challenge grant outbox tables plus Flyway metadata exist. | StandaloneContract.test_migrations |
| GAME-03 | Protected records and submissions accept the caller's actual access token. Core applies the existing JWT filter and current revocation state on every request. Missing, invalid, expired, refresh and logged-out tokens receive 401. Revocation unavailability receives 503 and Retry-After. Caller identity headers have no authority. | protected route integration and private core authentication tests |
| GAME-04 | Opt-in private HTTPS POST endpoints accept only a separately authenticated game client. Direct TLS and a dedicated high-entropy service credential are required. Disabled channel, missing or wrong service authentication, timeouts and malformed replies fail closed. No redirects, user-supplied destinations or credential logging. | core service-channel rejection and game client tests |
| GAME-05 | Caller lookup returns only a positive numeric ID. Name lookup accepts up to 50 positive user IDs and returns only matched IDs and public ranking names. Empty rankings skip lookup. A successful lookup with a missing user preserves the existing fallback. A failed lookup fails the request. Public ranking retains period, UTC boundary, ordering, limit and response envelope. | public ranking, name fallback and identity tests |
| GAME-05a | The public ranking route resolves identity only when an Authorization header is present. Guests and callers whose credentials are rejected receive the public ranking with `me: null`; authenticated callers also receive their own full-scope rank (UIR-MK-21). Responses carry `Cache-Control: no-store` and `Vary: Authorization`. | `practice-game/tests/test_candidate.py` authenticated, guest and rejected-token ranking checks |
| GAME-06 | Preserve the configured browser origin allowlist and authenticated preflight behavior. Preserve the existing submission validation, 201 envelope, record keys, per-user lock, rate-limit response and ranking tie order. | existing practice assertions and HTTP parity tests |

## Build and runtime contract

Use the repository Gradle wrapper with Java 21: `bash backend/gradlew -p practice-game bootJar`. Build the image from the repository root with `docker build -f practice-game/Dockerfile .`. The image starts the same executable jar as an unprivileged user on port 8080. CI builds and exercises it on an ephemeral amd64 runner.

Give the game its own PostgreSQL database and role using `PRACTICE_DB_URL`, `PRACTICE_DB_USER` and `PRACTICE_DB_PASSWORD`. The URL must target the dedicated game database. Its application tables store practice results, best records and challenge grant tasks. The role has no core database grants. Preserve PostgreSQL 16, timestamp semantics and the source time zone. V5 and V6 come from the backend with their original checksums. V7 belongs to game. Existing core migration history remains owned by core.

Configure `PRACTICE_CORE_ORIGIN` as a private HTTPS origin with a certificate trusted by the game JVM. Set `PRACTICE_BRIDGE_ENABLED=true` only on the intended core candidate and inject the same separately generated service credential through `PRACTICE_BRIDGE_SECRET` on both processes. Use 32 random bytes encoded as hex. Keep this credential separate from all user-token keys. The core connector must terminate TLS itself. Only the game may reach the private paths, and the public edge must deny `/internal/practice/**`. The original standalone audit covered the service boundary. The [combined offline rehearsal](integrated-rollout.md) adds the opt-in edge rules, generated trust material and writer transitions.

- `POST /internal/practice/identity` receives the original bearer header and the game service credential. The existing JWT filter validates token type, expiry and revocation before the handler returns the numeric user ID.
- `POST /internal/practice/names` receives the service credential and a bounded list of numeric IDs in `X-Practice-Ids`. Only ID and public name are projected from core. A missing account or legacy stored name outside the current nonblank, 50 UTF-16 unit write contract produces the existing fallback after a successful lookup. An explicit invalid name in a peer reply fails the game request with 503.
- The client uses a fixed origin, disables redirects, limits connect/read waits to 1.5/2 seconds and caps replies at 32 KiB. Keep credentials, request headers, names, identifiers and raw response bodies out of access/debug logs.

## Reconciliation gate

Rehearse only with synthetic data in isolated PostgreSQL databases. Start from an empty game database and apply its own migrations. Never copy core Flyway history. Freeze fixture writes, copy explicit IDs and timestamps for both tables from the same snapshot, and move both identity sequences above their imported maxima. Preserve null venue uniqueness and the original JVM storage time zone. Compare counts, both directions of row differences, best keys and values, tie ordering and period boundaries. Rehearse a new insert and rerun comparison against the frozen snapshot before enabling a single writer. Keep core as the writer until the private route, reconciliation, rollback and coverage gates have independent evidence. Any later switch back requires reconciling writes accepted by the game first.
