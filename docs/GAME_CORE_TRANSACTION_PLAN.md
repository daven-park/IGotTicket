# game 챌린지 결과와 core 포인트 지급 정합성 계획

2026-12-21 구현 계획. 대상은 독립 DB를 쓰는 game의 챌린지 제출과 core의 챌린지 지급이다. 기술 방식은 아래 비교를 바탕으로 정했다. 사용자는 2026-12-23에 화면과 KST 일일 한도, 처리 순서를 승인했다. 현재 계약은 [포인트 서비스](services/points.md#트랜잭션과-응답)를 따른다.

## 현재 실패 경계

- GKE 선언에서 game은 `practice` DB에 접속하고 core는 `ticketing` DB에 접속한다. game은 [PracticeService.submit](../backend/src/main/java/com/ticketing/backend/domain/practice/service/PracticeService.java)에서 결과와 최고 기록을 쓰고, 같은 트랜잭션이 열린 상태로 [CorePracticeClient](../practice-game/src/main/java/com/ticketing/game/CorePracticeClient.java)를 통해 core 지급 API를 호출한다. core는 자체 트랜잭션에서 원장을 커밋한다. 이 직후 응답 유실, game 프로세스 종료, game 커밋 실패가 발생하면 지급만 남는다. [GKE 앱 설정](../deploy/gke-test/render.py)
- 기존 사용자의 제출 UUID는 같은 양수 지급을 재사용한다. game의 [결과 엔티티](../backend/src/main/java/com/ticketing/backend/domain/practice/entity/PracticeResult.java)는 UUID를 저장하지 않으므로 응답을 잃은 클라이언트가 다시 제출하면 새로운 결과가 생길 수 있다. [PointsService](../backend/src/main/java/com/ticketing/backend/domain/point/service/PointsService.java)는 0P 결정을 저장하지 않아 응답 유실 후 자정을 넘겨 재호출하면 금액이 달라질 수 있다.
- 이 작업은 신규 제출의 장애 복구가 목적이다. core 내부의 실전, 배수 도전, 펫, core 자체 챌린지 쓰기 경로는 범위 밖이다. 기존 지급만 남은 건의 조사와 데이터 변경은 실행을 분리한다.

## 대안 비교와 적용 방향

| 방식 | 장애 시 복구 방식 | 이 워크트리에서의 판단 |
| --- | --- | --- |
| **Transactional Outbox, PostgreSQL 폴링, core 멱등 처리** | game DB가 결과와 미처리 지급 요청을 함께 보존하고, game 작업자가 기존 브리지로 재전송한다. core는 최초 결정 금액을 재사용한다. | **채택.** 현재 생산자와 정산 소비자가 각각 하나여서 기존 DB와 HTTPS로 구현할 수 있다. 폴링 지연과 대기열 상태는 운영에서 관측한다. |
| 커밋 후 HTTP와 결과 대조 | game 결과를 먼저 커밋하고 지급에 실패한 건은 대조 작업으로 찾는다. | 커밋 직후 game이 종료되는 경우도 찾으려면 원본에 안정적인 지급 키와 처리 상태를 저장해야 한다. 별도 상태가 없으면 과거 미지급과 확정 0P를 구분하기 어렵다. |
| Outbox, CDC, 메시지 브로커 | 논리 디코딩으로 outbox 변경을 전달하고 브로커가 전달 지연을 흡수한다. 소비자는 멱등하게 처리한다. | 여러 소비자에게 전파하거나 폴링 부하가 병목이 될 때 재검토한다. 현재는 커넥터, 복제 슬롯과 WAL 보존, 브로커의 운영이 추가된다. [Debezium Outbox](https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html), [PostgreSQL 커넥터](https://debezium.io/documentation/reference/stable/connectors/postgresql.html) |
| 보상 트랜잭션 | 지급 후 결과 저장 실패를 감지하면 별도 차감 또는 정정으로 보상한다. 감지와 보상 작업도 영속화한다. | 지급된 포인트의 사용과 잔액 정책을 다뤄야 한다. 이번에는 성공적으로 저장한 결과의 지급을 완료하는 방향을 택한다. [Saga의 전진 복구와 보상](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/saga-patterns.html) |
| 2단계 커밋(2PC) | 코디네이터가 두 DB를 준비시킨 뒤 동일한 커밋 결정을 전달한다. | 준비된 트랜잭션의 복구와 잠금 관리가 필요하다. 현재 브리지를 사용하는 구조에서 결과 선저장과 지급 지연이 허용된다면 추가 비용이 크다. [PostgreSQL 준비 트랜잭션](https://www.postgresql.org/docs/16/sql-prepare-transaction.html) |
| 결과와 원장을 한 DB 트랜잭션으로 통합 | 동일 DB의 한 로컬 트랜잭션으로 결과와 원장을 커밋한다. | 강한 원자성이 제품 요건이면 검토할 수 있다. game과 core의 DB 분리와 데이터 소유권을 바꾸는 별도 작업이다. |

## 적용할 처리 흐름

1. game은 기존 인증과 검증을 마친 뒤, **결과, 최고 기록, 지급 요청 작업을 한 DB 트랜잭션에 커밋**한다. 작업에는 결과 ID, 사용자 ID, 정규화된 제출 UUID, 라운드, 최초 `bestUpdated`, 재시도와 처리 상태를 저장한다. 결과 ID와 사용자별 제출 UUID의 유일성을 DB에서 보장한다. 작업 저장이나 커밋이 실패하면 세 변경이 모두 롤백되며 core 호출은 발생하지 않는다.
2. game의 폴링 작업자가 커밋된 지급 요청만 가져와 기존 서비스 인증으로 core를 호출한다. 짧은 트랜잭션에서 제한된 수량을 임대하고, 트랜잭션 밖에서 HTTP를 호출한다. 유효한 임대 소유자만 상태를 갱신하고, 작업자 종료 후 임대가 만료되면 다른 실행이 이어받는다. 연결 실패, 응답 유실, 일시적 오류는 간격을 늘려 자동 재시도한다. 계약 불일치 등 수동 조치가 필요한 건은 사유 코드와 함께 보존하고 경보 후 같은 키로 재개한다.
3. core는 사용자별 지급 직렬화와 기존 챌린지 양수 원장 키를 사용한다. 신규 정산 요청은 입력과 확정 금액을 기록한 **지급 처리 기록**을 core에 저장한다. 0P도 저장하고, 양수 원장 행이 있으면 같은 트랜잭션에 커밋한다. 같은 정산 요청은 일자가 바뀌어도 최초 확정 금액을 반환한다. 같은 키에 저장된 입력이 다르면 충돌을 반환한다. 구버전에서 같은 UUID로 이미 양수 지급된 경우 기존 금액을 반환하고 원장 행을 추가하지 않는다.
4. game은 응답 금액을 작업에 기록해 정산을 완료한다. core 커밋 뒤 응답이 유실되거나 game의 완료 저장이 실패하면 같은 키로 재호출해 처음 확정된 금액을 받는다. 상태 조회는 이 값을 읽는다. 완료 후에도 제출 UUID와 확정 금액을 재사용할 수 있게 보존한다. 보존 기간을 바꿀 때는 지원하는 재전송 기간부터 계약에 정한다.

이 방식에서는 **결과가 먼저 보이고 포인트는 잠시 처리 중일 수 있다.** 제출을 완료한 사용자가 화면을 닫아도 지급 작업은 DB에 남으며, 일시 장애가 복구되면 사용자 동작 없이 정산된다. 기존 HTTPS 브리지를 재사용하고, 큐는 game DB의 지급 요청 테이블(transactional outbox)로 둔다.

### PostgreSQL 폴링과 정산 순서

작업자는 실행 가능 시각과 ID로 후보를 조회하고, `FOR UPDATE SKIP LOCKED`로 잠기지 않은 행에 임대 토큰과 만료 시각을 기록한다. 후보 조회와 임대 기록은 같은 짧은 트랜잭션이다. 완료 기록에는 현재 임대 토큰과 유효 기간을 조건으로 걸어, 만료된 작업자가 뒤늦게 새 작업자의 상태를 덮어쓰는 일을 막는다. 임대가 만료되어 전송이 겹칠 수 있으므로 중복 지급 방지는 core의 처리 기록이 담당한다. [PostgreSQL SELECT](https://www.postgresql.org/docs/16/sql-select.html), [PostgreSQL UPDATE](https://www.postgresql.org/docs/16/sql-update.html)

폴링 정렬은 조회 우선순위다. `SKIP LOCKED`와 재시도 지연 때문에 동일 사용자의 지급 확정 순서는 제출 순서와 달라질 수 있다. 남은 일일 한도가 적을 때 어느 결과가 양수 지급을 받는지에 영향이 있으므로 사용자 승인에 따라 core의 최초 확정 순서를 사용한다.

로컬 임시 PostgreSQL 16에서 합성 테이블과 두 동시 세션으로 결과와 outbox 동반 롤백, 잠긴 행 건너뛰기, 만료 임대 회수, 이전 임대 토큰의 완료 갱신 거부를 확인했다. 이 검사는 앱 코드와 두 DB 브리지의 검증을 포함하지 않는다.

## 적용 결정

| 항목 | 기획안 | 결정 주체 |
| --- | --- | --- |
| 제출 및 화면 계약 | 결과 커밋 후 기존 `201`과 결과 ID를 반환한다. 처리 중에는 명시적인 지급 상태를 반환하고 `pointsGranted`를 생략한다. 확정된 0P는 정수 0이다. 본인 전용 결과별 지급 상태 조회를 추가하고, 완료 화면에서 조회가 가능한 동안 상태와 잔액을 갱신한다. 구버전 화면은 결과 등록 성공은 표시하고 금액이 생략된 응답을 받으면 보상 안내를 표시하지 않는다. | 2026-12-23 사용자 승인 |
| 일일 한도 날짜 | 현행과 같이 core가 **최초로 지급 결정을 커밋한 시각**을 KST 일일 한도와 오늘 집계에 쓴다. 자정 전에 저장한 결과라도 지급이 자정 뒤 처음 확정되면 다음 날 한도를 사용한다. 앞선 결정이 이미 커밋되었다면 재시도에서도 그 금액을 반환한다. | 2026-12-23 사용자 승인 |
| 동일 사용자의 처리 순서 | 일일 한도는 core가 지급을 확정하는 순서대로 적용한다. 앞선 요청에 일시 장애가 생기면 뒤 요청을 처리할 수 있다. 제출 순서로 보상을 귀속해야 한다면 사용자별 첫 미완료 작업만 처리하도록 설계를 바꾼다. | 2026-12-23 사용자 승인 |
| 제출 재전송 | 사용자와 제출 UUID가 같고 저장된 결과 입력이 같으면 처음 결과 ID와 `bestUpdated`, 현재 지급 상태를 반환한다. 일치 여부를 새 제출의 속도 제한보다 먼저 확인한다. 같은 키에 입력이 다르면 `409`를 반환한다. UUID 없는 구버전 제출은 접수 시 game에서 UUID를 생성해 서버의 지급 재시도에 사용한다. 구버전 클라이언트가 식별자 없이 POST를 다시 보내면 별도 제출로 접수될 수 있다. | 작성자 제안 |
| 구버전 지급과 전환 | 기존 내부 지급 API를 유지하고, 준비된 core에서 버전이 구분되는 정산 계약을 함께 제공한다. 새 정산에서도 과거 UUID로 양수 지급된 행을 재사용한다. game 전환 후 새로 수락한 제출부터 장애 복구를 보장한다. | 작성자 제안 |

현재 GKE edge는 game 경로를 [정확한 경로 목록](../scripts/edge/caddy.py)으로 지정한다. 제출과 조회는 기존 `/api/practice/results` 경로를 공유하며 HTTP 메서드로 구분한다. dev의 기존 경로 선언으로 본인 상태 조회를 검증한다. 새 core 정산 경로는 edge에서 차단되는 `/internal/practice/` 아래에 두고 기존 브리지 인증 적용도 확인한다.

## 구현 계약

- game `POST /api/practice/results`의 챌린지는 `201`과 `id`, `bestUpdated`, `pointsStatus`를 반환한다. `PENDING`이면 `pointsGranted`를 생략한다. `SETTLED`이면 최초 지급액을 정수로 반환한다. game `GET /api/practice/results?resultId={id}`는 본인 결과만 조회하고, 해당 지급 작업이 없으면 `404`를 반환한다. 조회 응답은 `Cache-Control: no-store`다. 기존 game의 다른 모드와 core의 직접 제출 응답 형식은 유지한다.
- core의 신규 HTTPS 정산 경로는 `POST /internal/practice/challenge-grants`다. 기존 브리지 TLS, 서비스 인증과 요청 구조를 재사용하며 이 경로에서는 UUID가 필수다. 사용자별 UUID로 저장된 요청의 결과 ID 또는 라운드가 다르면 `409`다. 유효한 구버전 양수 지급 행은 첫 처리 금액으로 재사용한다. 이후 같은 UUID가 구버전 지급 API로 돌아오면 이미 기록된 0P 또는 양수 결정도 재사용한다.
- 작업자는 core의 `400`, `409`를 계약 오류로 보관한다. 나머지 호출 실패는 최대 간격을 둔 재시도 대상으로 분류한다. 현재 임대 조건에 맞는 작업자만 완료, 재시도 또는 조치 필요 상태를 쓸 수 있다. 조회에서 조치 필요는 지급 미확정(`PENDING`)으로 표시한다.
- game DB에는 작업과 확정 상태를 저장하는 `challenge_grant_outbox`, core DB에는 0P를 포함한 최초 결정의 `challenge_grant_receipt`를 추가한다. 기존 키 유일성과 core 사용자별 락은 유지한다. 락이 있는 짧은 game 트랜잭션과 HTTP 요청, game 완료 기록의 트랜잭션을 구분한다.

[기준 소스와 outbox 모델 실험](GAME_CORE_SETTLEMENT_TROUBLESHOOTING.md)을 앱 회귀의 기준으로 사용한다. 테스트 이름은 아래 표에 연결한다.

## 작업 순서와 수락 기준 game DB의 변경은 game 전용 Flyway 이력에 둔다. core는 처리 기록 테이블만 추가하고 core DB의 레거시 결과 테이블에는 손대지 않는다.

| ID | 작업 및 수락 기준 | 우선 검증 위치와 테스트 이름 |
| --- | --- | --- |
| GCTX-01 | 결과, 최고 기록, 지급 작업이 함께 커밋된다. 지급 작업 저장 또는 game 커밋 실패 시 셋 모두 존재하지 않고 지급 호출이 0회다. core 지급만 일시 중단된 상태에서 이미 인증한 새 제출은 결과가 저장되고 지급은 대기한다. | `practice-game/src/test`의 `PracticePointsBridgeTest`와 두 DB 통합 테스트. `commitsResultBestAndGrantRequestTogether`, `doesNotCallCoreWhenGameCommitFails`, `keepsResultWhenGrantServiceIsUnavailable` |
| GCTX-02 | 동일 사용자, 동일 UUID를 동시에 제출하거나 POST 응답 유실 뒤 재전송해도 결과와 지급 작업이 각각 한 건이고 같은 결과 ID를 반환한다. UUID 대소문자, 입력 충돌, 사용자별 키 범위, UUID가 없는 제출을 검증한다. | `practice-game/src/test`, `replaysSameSubmissionWithoutCreatingAnotherResult`, `rejectsChangedPayloadForSameSubmissionId`, `generatesStableGrantKeyForLegacySubmission` |
| GCTX-03 | core의 신규 정산은 부분 지급, 0P, 동시 호출, 지급 기록 저장 실패 시 원장 롤백, 자정 이후 재전송, 기존 UUID 양수 원장 재사용을 검증한다. 같은 키의 최초 확정 금액과 양수 원장 최대 한 건이 계속 유지된다. | `backend/src/test`의 `InternalPointsControllerTest`와 core PostgreSQL 통합 테스트, `replaysZeroAcrossKstMidnight`, `commitsReceiptAndLedgerTogether`, `reusesLegacyPositiveGrantForSameSubmissionId`, `rejectsChangedGrantInputForSameSubmissionId` |
| GCTX-04 | 서로 다른 PostgreSQL DB와 실제 브리지에서 core 응답 유실, game의 완료 저장 실패, 임대 상태에서 작업자 재시작, 중복 전달 및 장기 지연 뒤 재개를 검증한다. 브라우저 재요청 없이 결과 한 건, 양수 원장 최대 한 건, game에 기록된 금액과 core 확정 금액의 일치를 확인한다. | `practice-game/tests`의 오프라인 통합 리허설, `test_settles_after_core_commit_and_lost_response`, `test_recovers_after_worker_restart`, `test_replays_after_game_ack_write_failure`, `test_resumes_delayed_grant_without_resubmission` |
| GCTX-05 | 화면과 API가 처리 중, 확정 0P, 양수 확정을 구분한다. 다른 계정은 상태를 읽을 수 없다. 완료 화면은 결과 저장 즉시 등록 성공을 표시하고 지급 확정 시 요청자 본인의 잔액을 갱신한다. 인증 단계에서 core 전체가 응답하지 않으면 기존 인증 실패 처리를 따른다. | game 컨트롤러, `frontend/src/features/practice/usePracticeBackend.test.ts`, `frontend/src/pages/Practice.test.tsx`, `rejectsGrantStatusForAnotherUser`, `showsSavedResultWhilePointsArePending`, `refreshesBalanceWhenPointsSettle` |

1. 이 계획의 수락 기준을 서비스 명세에 연결한다. [API](API_SPEC.md), [DB](DB_SPEC.md), [포인트 서비스](services/points.md), [독립 game 계약](services/standalone-practice.md)에 지급 상태, 테이블 소유권, 마이그레이션과 구버전 계약을 연결한다.
2. core 처리 기록과 호환 처리를 먼저 검증하고 game 트랜잭션과 멱등 제출을 연결한다. 이후 작업자와 상태 조회, 화면, 운영 지표를 연결한다. 작업마다 스펙, 실패 테스트 실행 및 커밋, 구현 및 통과 순서를 따른다. [테스트 정책](TEST_POLICY.md)
3. game 단독 빌드와 core 변경 범위 테스트, 두 DB 통합 회귀, 프런트 테스트, PR CI를 확인한다. 시간 경계는 고정 시계로 주입하고 폴링 작업은 테스트에서 직접 실행한다. 백엔드 커버리지 결과는 독립 검증 기준에 따라 확인한다. 앱 연동의 정상 흐름은 DEV-07에서 확인하고 장애 주입은 격리 DB와 합성 데이터로 실행한다. [독립 검증](BACKEND_TEST_COVERAGE.md#독립-검증-에이전트), [DEV-07](GKE_ON_DEMAND_DEV.md#dev-07-에이전트의-자동-기동과-종료)
4. 배포 전 리허설에서 기존 스키마 업그레이드, core 선행 호환성, 구버전 화면, 새 game 활성화, 롤백을 확인한다. 새 game이 받은 지급 작업이 남아 있으면 기존 game 바이너리만 재배포해서는 미정산 작업을 처리할 수 없다. 처리 가능한 버전을 유지하거나 새 제출을 멈추고 대기 작업을 정산한 뒤 전환한다. 양쪽 DB 백업과 migration 승인 경로는 [DB 변경 배포 절차](GKE_CICD_RUNBOOK.md#db-변경-배포)를 따른다.

## 관측과 기존 데이터

- 대기 건수, 가장 오래 기다린 시간, 재시도 횟수, 조치 필요 건수를 관측한다. 같은 지급 작업의 재처리는 기존 키를 사용한다. 로그에는 고정 사유 코드와 집계만 남긴다. 구현 스펙에 일시 장애와 계약상 실패의 분류, 재시도 간격, 경보 기준, 재개 절차를 정한다.
- 기존 UUID 지급 키와 game 결과 사이에는 DB에 저장된 공통 UUID가 없다. `challenge:<resultId>`는 출처도 구분할 수 없다. 과거 0P 결정도 따로 남아 있지 않다. 출처와 결과 ID를 확인할 수 있는 키부터 읽기 전용으로 대조하고, UUID와 출처 불명 건은 추가 증거가 있을 때만 연결 후보로 분류한다. 누락 결과의 원본 값을 입증할 수 있는지와 복구 또는 정정 기준을 별도 작업에서 검토한다.

2026-12-23 1차 앱 테스트에서는 `InternalPointsControllerTest`의 `requires bridge authentication and an id on the settlement contract`, `usePracticeBackend.test.ts`의 `showsSavedResultWhilePointsArePending and refreshesBalanceWhenPointsSettle`, `practice-game/tests/test_candidate.py`의 `test_gctx_replays_submission_and_exposes_only_owners_status`와 `test_gctx_keeps_committed_result_during_grant_failure`를 사용한다.

작업자 상태 전이는 `ChallengeGrantWorkerTest`의 `doesNotSendWhenClaimIsEmptyOrFails`, `completesRetriesAndBlocksByFailureType`에서 확인한다. HTTP fixture의 `test_gctx_invalid_core_response_is_retried`, `test_gctx_contract_error_remains_pending`으로 브리지의 임시 오류와 계약 오류를 검증한다.

결과 재사용과 조회 보완은 `PracticeResultServiceTest`의 `replaysExistingChallengeWithoutWriting`, `PracticeResultControllerTest`의 `returnsPrivateSettlementStatesAndSubmissionConflict`로 검증한다. 화면의 임시 조회 실패와 종료는 `retriesPendingStatusAndStopsAfterLeaving`을 사용한다.

화면과 실제 API 어댑터의 `showsPendingAwardAndThenTheSettledAmount`, 뒤늦은 잔액 응답의 `doesNotOverwriteNewerSubmissionWithLatePoints`와 `ignoresPointsAfterLeavingDuringBalanceRefresh`를 검증한다.

공유 컨트롤러의 호출자 방어와 core 직접 제출 호환성은 `pointsStatusRejectsMissingCaller`, `keepsDirectCoreChallengeSynchronousWithSubmissionId`에서 확인한다.

### GCTX-06 이미지 게시 전 격리 리허설

기존 game 결과 테이블을 참조하는 지급 작업 테이블이 있으므로, 양쪽 쓰기 프로세스를 멈춘 합성 데이터 복사는 대상 결과에 행 단위 삭제와 복사를 트랜잭션으로 적용한다. 남아 있는 outbox 참조는 PostgreSQL의 외래 키로 보호한다. `test_copy_does_not_truncate_referenced_results`로 복사 SQL과 identity 복구를 확인한다. game 쓰기 단계의 지급 3건은 core 종료 전에 처리 완료, 대기 0건과 core 최초 결정 합계 60P를 확인한다. 이 리허설의 SQL을 실제 환경에서 실행하지 않는다.
