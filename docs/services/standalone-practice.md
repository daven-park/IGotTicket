# Standalone practice candidate

The game process owns only the three existing practice routes. Core continues to serve the current routes until a separately reviewed cutover. Venue and poster reads, login/logout, inventory, booking, queue and catalog stay on core.

| ID | Observable contract | Verification |
| --- | --- | --- |
| GAME-01 | A Java 21 Boot jar and linux/amd64 image launch the practice application with only practice controllers and practice persistence. No collector, auth database, JWT key or Redis client belongs in the image. | candidate packaging and image inspection, StandaloneContract.test_package |
| GAME-02 | A fresh PostgreSQL 16 game database runs the same V5/V6 game DDL in its own Flyway history. Only the result and best tables plus Flyway metadata exist. | StandaloneContract.test_migrations |
| GAME-03 | Protected records and submissions accept the caller's actual access token. Core applies the existing JWT filter and current revocation state on every request. Missing, invalid, expired, refresh and logged-out tokens receive 401. Revocation unavailability receives 503 and Retry-After. Caller identity headers have no authority. | protected route integration and private core authentication tests |
| GAME-04 | Opt-in private HTTPS POST endpoints accept only a separately authenticated game client. Direct TLS and a dedicated high-entropy service credential are required. Disabled channel, missing or wrong service authentication, timeouts and malformed replies fail closed. No redirects, user-supplied destinations or credential logging. | core service-channel rejection and game client tests |
| GAME-05 | Caller lookup returns only a positive numeric ID. Name lookup accepts up to 50 positive user IDs and returns only matched IDs and public ranking names. Empty rankings skip lookup. A successful lookup with a missing user preserves the existing fallback. A failed lookup fails the request. Public ranking retains period, UTC boundary, ordering, limit and response envelope. | public ranking, name fallback and identity tests |
| GAME-06 | Preserve the existing submission validation, 201 envelope, record keys, per-user lock, rate-limit response and ranking tie order. | existing practice assertions and HTTP parity tests |

## Reconciliation gate

Rehearse only with synthetic data in isolated PostgreSQL databases. Start from an empty game database and apply its own migrations. Never copy core Flyway history. Freeze fixture writes, copy explicit IDs and timestamps for both tables from the same snapshot, and move both identity sequences above their imported maxima. Preserve null venue uniqueness and the original JVM storage time zone. Compare counts, both directions of row differences, best keys and values, tie ordering and period boundaries. Rehearse a new insert and rerun comparison against the frozen snapshot before enabling a single writer. Keep core as the writer until the private route, reconciliation, rollback and coverage gates have independent evidence. Any later switch back requires reconciling writes accepted by the game first.
