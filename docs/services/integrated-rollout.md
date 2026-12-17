# Offline integrated rollout acceptance

Run on an ephemeral GitHub-hosted amd64 runner with generated credentials and isolated PostgreSQL and Redis. Keep the default public origin and core routing. Opt in to exact catalog listing and the three existing game routes. Deny private practice and its preflight at the public edge. Booking, queue and authentication retain their core handlers.

1. Exercise filtered and unfiltered legacy and standalone catalog paging at offset 2147483647 and above, including empty content, page, size and filter-specific totals. For ROLL-01 and UIR-MK-28, every page also carries the complete lastSeenBySource map from catalog-fixture.sql, even for the YES24 filter. MELON_TICKET and YES24 share the fixture timestamp, NOL_TICKET and INTERPARK are null. In scripts/gke/test_rollout_catalog.py, `test_ROLL_01_catalog_metadata` checks all four requests and `test_ROLL_01_rejects_incomplete_metadata` checks missing or incorrect fields.
2. Run the three release images as separate processes. Exercise game-to-core identity and names over certificate-verified TLS, two owners with distinct scores, owner-only records, tied ranking and logout revocation. Stop peers and check isolation and failure status.
3. Preserve valid names unchanged (nonblank, at most 50 Java UTF-16 units). Core omits legacy stored names outside its current write contract, using the existing missing-name fallback. Game treats an explicit invalid peer value as unavailable.
4. Freeze writers, restore both practice tables under a dedicated database role, compare full rows in both directions and test ownership, cross-database denial, generated IDs, ranking and period boundaries. Freeze again, reconcile all accepted target writes before returning the writer to core.
5. Require executable red evidence before fixes, standalone regressions and changed-production coverage. Keep provisioning, real data, deployment, image publication and traffic outside this rehearsal.

| ID | Executable acceptance |
| --- | --- |
| ROLL-01 | `ExternalConcertApiIntegrationTest.largeOffsetPreservesMetadata`, `CatalogHttpTest` and `Rehearsal.catalog` compare filtered and unfiltered boundary responses. |
| ROLL-02 | `EdgeContract.test_ROLL_02_split_is_opt_in` and `Rehearsal.run` verify route ownership, outages, positive booking and queue requests, and private preflight denial. |
| ROLL-03 | `PracticeBridgeTest.omitsLegacyNamesOutsideCurrentWriteContract` and `StandaloneContract.test_untrusted_names` exercise stored and peer names. `Rehearsal.run` asserts ownership, TLS and logout. |
| ROLL-04 | `copy_frozen`, `compare` and `Rehearsal.run` verify the two writer transitions and database contracts. |
| ROLL-05 | `CatalogHttpTest.catalogBrowserOrigins` and `Rehearsal.run` require credentialed GET/preflight for a configured browser origin, denied preflight for other origins and existing game preflight behavior. |

The [hosted workflow](../../.github/workflows/offline-rollout.yml) runs the [image rehearsal](../../scripts/rollout/rehearse.py). In the [edge renderer](../../scripts/aws/demo/edge-config.py), omission of `--split-services` preserves the existing upstream. Opt-in requires the catalog and game DNS aliases, direct TLS on core, a certificate valid for its private DNS name and a trusted CA in both the game JVM and edge. Configure the same browser allowlist as core. Mount a read-only JVM trust store and set `javax.net.ssl.trustStore` and its type; for a private CA supply the edge trust bundle through `SSL_CERT_FILE`. The fixture binds a single HTTPS origin to loopback and uses generated trust material. Public paths and origin stay fixed across both writer transitions.

Before GCP placement, select a service and data topology, approve cost and service identities, prepare reviewed images, secrets, private DNS, certificates, network restrictions, database backups and observability. Verify restore and writer fencing with representative data volume and appoint cutover and rollback owners. This runner uses dedicated database owners for migration and ordinary DML. A production operator must control privileged access during a freeze and keep a recoverable snapshot before switching.

## Hosted execution history

The pre-integration test revision produced two legacy catalog suite failures and one core legacy-name failure. Four malformed game name replies returned 200 where 503 was required. The edge contract then failed because the split option did not exist. [Core and game regressions](https://github.com/daven-park/IGotTicket/actions/runs/46829653307) · [Edge regression](https://github.com/daven-park/IGotTicket/actions/runs/46829946928)

The first combined image run stopped during PostgreSQL initialization. Waiting for the final TCP listener allowed a fresh fixture to complete all twelve groups, including both writer transitions, real TLS, a booking and cancellation and a queue session during a catalog outage. [Initial runner failure](https://github.com/daven-park/IGotTicket/actions/runs/46830776215) · [First complete image run](https://github.com/daven-park/IGotTicket/actions/runs/46831418172)

The configured-origin catalog read failed its response-header assertion, and the edge run stopped at catalog preflight. The catalog now applies the configured allowlist to its public listing. [Catalog red](https://github.com/daven-park/IGotTicket/actions/runs/46832041398) and [edge red](https://github.com/daven-park/IGotTicket/actions/runs/46832041363).
