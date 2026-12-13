상태: 확정 (2026-12-13 사용자 결정: 제안 기본값 전체 채택, 진입점은 로그인 사용자 메뉴의 "내 펫")

# 펫 키우기 (P9)

포인트로 먹이와 꾸미기 아이템을 사고, 경험치(XP)로 레벨을 올린다. 포인트는 구매, 양도, 환전할 수 없다. 펫 종류, 꾸미기, 레벨은 보상률이나 게임 성능에 영향을 주지 않는다. 캐릭터 아트는 보류 상태이며 펫과 꾸미기는 CSS 픽셀 도형으로 표시한다. [계획 7장](../UI_RESTRUCTURE_PLAN.md#펫-키우기-방치형), [P9](../UI_RESTRUCTURE_PLAN.md#p9-펫-키우기-core-프론트-구현-완료)

## 사용자 확인 항목

| 항목 | 제안 기본값 | 대안 |
| --- | --- | --- |
| 입양 흐름 | 사용자당 한 마리, 첫 `/pet` 방문에 종류를 골라 무료 입양, 이후 변경 불가 | 같은 조건에서 입양 후 종류 변경 1회 무료 |
| 외형 3종 | 고양이 `CAT`, 토끼 `RABBIT`, 슬라임 `SLIME` | 강아지 `DOG`, 고양이 `CAT`, 토끼 `RABBIT` |
| 시작과 레벨 곡선 | 레벨 1, 0 XP 시작, 다음 레벨까지 `100 × 현재 레벨` XP | 같은 시작값, 다음 레벨까지 `75 × 현재 레벨` XP |
| 간식 `SNACK` | 10P, 25 XP | 8P, 20 XP |
| 한 끼 `MEAL` | 25P, 70 XP | 20P, 55 XP |
| 꾸미기 `RIBBON` | 리본 30P, 0 XP, 1회 구매 즉시 영구 장착 | 별 `STAR` 20P, 0 XP, 1회 구매 즉시 영구 장착 |
| 시간당 방치 포인트 | 2P | 1P |
| 시간당 방치 경험치 | 5 XP | 3 XP |
| 포인트 일일 상한 | 사용자당 12P, 수령일 KST 00:00 초기화 | 같은 집계 기준에서 8P |
| 방치 시간 계산 | 직전 접속 확인부터 완성된 시간만 계산하고 수령 시 시간 미만 잔여분 소멸 | 같은 접속 기준에서 분 단위로 비례 지급 후 정수 내림 |
| 접속 확인과 자동 수령 | 로그인, 로그인 복원, 화면 복귀 시 자동 수령, 전경에서 5분마다 접속 확인 | 같은 자동 수령 시점에서 전경 확인 간격 15분 |
| `/pet` 진입점 | 연습 홈에 펫 카드 추가 | 로그인 사용자 메뉴에 `내 펫` 링크 추가 |
| `/pet` 화면 배치 | 잔액, 펫, 수령 내역, 상점 순서로 한 열 | 넓은 화면에서 펫과 상점을 두 열로 배치 |

## 성장과 방치 보상

- 첫 방문에 입양 선택 화면을 표시한다. 입양은 원장 행을 만들지 않는다. 먹이는 한 요청에 한 개를 구매해 즉시 소비한다. XP를 더한 뒤 다음 레벨 기준을 넘을 때마다 기준 XP를 차감하고 레벨을 올린다. 남은 XP는 새 레벨에 이월한다.
- 서버가 관측한 마지막 접속 확인 시각을 `last_seen_at`으로 기록한다. 입양 시 초기화하고, 앱 공통 영역은 로그인 직후, 기존 인증 상태로 앱을 다시 열 때, 전경으로 돌아올 때, 그리고 전경에 머무는 동안 5분마다 `POST /api/pet/collect`를 호출한다. 성공한 호출은 보상이 0이어도 시각을 갱신한다. 접속 확인이 끊긴 구간을 방치 시간으로 간주한다. 여러 탭은 같은 사용자 시각을 공유한다.
- 수령 시 서버 시각으로 `hours = min(8, floor(max(0, now − last_seen_at) / 1시간))`를 계산한다. 지급은 `min(2 × hours, max(0, 12 − 오늘 PET_IDLE 합계))` P와 `5 × hours` XP다. 예를 들어 10시간 뒤 돌아와 오늘 이미 10P를 받았다면 2P와 40 XP를 받는다. 포인트 상한 도달 후에도 XP를 받는다. 자정을 걸친 방치 시간은 수령 시점의 KST 하루에 합산하며, 지출은 한도를 복구하지 않는다. 8시간을 넘은 시간과 시간 미만 잔여분은 수령 시 소멸한다.

## API

core의 `/api/pet/**`는 Bearer 인증이 필요하며 인증 주체의 상태만 처리한다. 공통 래퍼는 성공 시 `{"success":true,"data":...,"message":null}`, 오류 시 `{"success":false,"data":null,"message":"..."}`이고, 지정된 오류에는 문자열 `code`를 추가한다. [공통 API 형식](../API_SPEC.md#공통-응답-형식)

| 요청 | JSON 본문 | 성공 HTTP와 `data` 필드 |
| --- | --- | --- |
| `GET /api/pet` | 없음 | `200`, 아래의 상태 객체 그대로. 읽기 전용 |
| `POST /api/pet/adopt` | `{"species":"CAT"}` | `201`, 상태 객체 그대로. 이미 입양한 같은 종류의 재요청은 `200`과 현재 상태 |
| `POST /api/pet/feed` | `{"itemId":"SNACK","requestId":"00000000-0000-4000-8000-000000000001"}` | `200`, `{"state": 상태 객체, "purchase":{"itemId":"SNACK","pointsSpent":10,"xpGained":25}}`. 꾸미기 구매에도 같은 형식을 사용 |
| `POST /api/pet/collect` | `{}` | `200`, `{"state": 상태 객체, "reward":{"hours":8,"pointsGranted":12,"xpGained":40}}`. 미입양 또는 수령할 시간이 없으면 `reward`의 세 값은 0 |

상태 객체의 JSON 예시다. 수치는 모두 정수이며 미입양이면 `pet`은 `null`, 꾸미기 전에는 `decorationId`가 `null`이다. `xp`는 현재 레벨에서 쌓은 XP, `xpToNextLevel`은 현재 레벨의 전체 필요 XP다. `idle`은 사용자별 KST 오늘 집계와 상한이다. `species`는 선택 가능한 코드 배열이다.

```json
{
  "pet": {"species":"CAT","level":1,"xp":25,"xpToNextLevel":100,"decorationId":null},
  "balance": 40,
  "idle": {"pointsEarnedToday":0,"dailyPointCap":12},
  "species": ["CAT","RABBIT","SLIME"],
  "shop": [
    {"itemId":"SNACK","kind":"FOOD","price":10,"xp":25},
    {"itemId":"MEAL","kind":"FOOD","price":25,"xp":70},
    {"itemId":"RIBBON","kind":"DECORATION","price":30,"xp":0}
  ]
}
```

| HTTP | `code` | 조건 |
| --- | --- | --- |
| 400 | `INVALID_PET_REQUEST` | 필수 필드 누락, 지원하지 않는 종 또는 아이템, 유효하지 않은 UUID, 선언 외 필드 |
| 401 / 403 | 생략 | 인증 실패 / BOT 주체 |
| 404 | `PET_NOT_FOUND` | 입양 전 구매 |
| 409 | `PET_ALREADY_ADOPTED`, `PET_INSUFFICIENT_POINTS`, `PET_ITEM_ALREADY_OWNED`, `PET_REQUEST_CONFLICT` | 각각 다른 종으로 재입양, 잔액 부족, 새 키로 꾸미기 재구매, 같은 요청 키로 다른 아이템 구매 |

같은 사용자, `requestId`, 아이템의 구매 재시도는 최초 `purchase`와 현재 `state`를 반환한다. 오류 응답은 펫과 원장을 변경하지 않는다.

## V13과 원장

core의 V13에서 두 테이블을 추가한다. ID는 `BIGINT`이며 생성 시각과 접속 확인 시각은 `TIMESTAMP(6) WITH TIME ZONE`을 사용한다. [DB 계약](../DB_SPEC.md), [P7 포인트 계약과 결정](points.md)

| 테이블 | 컬럼과 제약 |
| --- | --- |
| `pets` | `user_id` PK, `users(id)` FK, `species` CHECK(`CAT`, `RABBIT`, `SLIME`), `level` INTEGER ≥ 1, `xp` BIGINT ≥ 0, `decoration_id` nullable CHECK(`RIBBON`), `created_at`, `last_seen_at`. `decoration_id` 외 필수 |
| `pet_purchases` | `id` identity PK, `user_id` FK `pets(user_id)`, `request_id` UUID, `item_id` CHECK(`SNACK`, `MEAL`, `RIBBON`), `points_spent` INTEGER > 0, `xp_gained` INTEGER ≥ 0, `created_at`, `UNIQUE(user_id, request_id)`. 모든 컬럼 필수 |

- `point_ledger`의 출처와 부호 제약에 `PET_IDLE` 양수, `PET_SPEND` 음수를 추가한다. `PET_SPEND`는 `BET_STAKE`와 같은 차감 방식이다. 기존 출처와 부호 규칙, 유일 `source_key`, 사용자 FK는 유지한다. 잔액은 계속 `COALESCE(SUM(amount), 0)`이다. 기존 포인트 이력은 새 출처와 음수 금액도 반환하며 P7 일일 집계는 기존 출처별 기준을 유지한다.
- core의 P7 사용자별 트랜잭션 잠금을 공유한다. 잔액 조회, 구매 기록, 성장 또는 장착과 `PET_SPEND`(`pet-spend:<purchaseId>`)를 한 트랜잭션에서 처리한다. 포인트를 차감하는 P8 경로도 활성화 시 같은 잠금 규약을 사용한다.
- 수령은 같은 잠금 아래 시각, 일일 한도, XP, `last_seen_at`, `PET_IDLE`(`pet-idle:<userId>:<이전 last_seen_at의 epoch 마이크로초>`)을 처리한다. 서버 시계가 역행하면 이전 `last_seen_at`을 유지한다. 0P에는 원장 행을 생성하지 않는다. 실패하면 전체를 롤백한다. 동시 호출은 갱신된 시각부터 계산하며 같은 시간 구간을 두 번 지급하지 않는다.
- P9은 P7 원장을 사용한다. P8 배수 도전 플래그와 상호작용하지 않으며 P6 공용 모드와 P8 배수 도전이 모두 꺼져 있어도 펫 기능은 동작한다.

## `/pet` 화면

연습 홈의 어두운 배경, 픽셀 제목, 굵은 테두리 카드로 구성한다. 로그인 후 원래 `/pet` 경로로 돌아온다. 첫 방문에는 세 종류를 선택하는 무료 입양 카드를 표시한다. 입양 후에는 잔액, CSS 펫과 장식, 레벨과 XP 진행 막대, KST 오늘 방치 포인트와 최근 수령 결과, 먹이 및 꾸미기 상점을 위에서부터 한 열에 배치한다. 구매 중에는 버튼을 잠그고 잔액 부족과 이미 장착한 꾸미기를 표시한다. 수령과 구매 후에는 서버 응답으로 화면과 사용자 메뉴 잔액을 갱신한다. 0 보상 접속 확인 중에는 이미 표시한 수령 결과를 유지한다.

## 수락 기준과 테스트 이름

T9a는 core 백엔드, V13, PostgreSQL 통합 테스트를 맡는다. T9b는 프론트, 로그인 후 자동 수령, API mock을 맡는다. 백엔드는 `@DisplayName`, 프론트는 표의 `describe`와 테스트 이름을 그대로 사용한다. [테스트 정책](../TEST_POLICY.md)

| 작업 | ID | 수락 기준 | 파일과 정확한 테스트 이름 |
| --- | --- | --- | --- |
| T9a | UIR-PET-01 | 비인증 요청은 401이다. 첫 선택으로만 무료 입양되며 같은 종 재요청에는 펫 한 마리와 동일 잔액이 유지된다. 다른 종은 409다 | `backend/src/test/java/com/ticketing/backend/domain/pet/PetIntegrationTest.java` — `UIR-PET-01 requires authentication and adopts one free pet per user` |
| T9a | UIR-PET-02 | 잔액 25P에서 한 끼를 사면 원장 -25P, 잔액 0P, 70 XP 증가다. 레벨 1의 75 XP에서 구매하면 레벨 2의 45 XP가 된다. 잔액 부족, 동시 구매, 같은 키 재시도에서 추가 차감과 XP 증가가 없다. 실패 시 구매와 원장을 함께 롤백한다 | `PetIntegrationTest.java` — `UIR-PET-02 debits the ledger once and carries food XP across levels`, `UIR-PET-02 rejects overspending and rolls back a failed purchase` |
| T9a | UIR-PET-03 | 1시간 미만은 0, 3시간은 6P와 15 XP다. 8시간 초과는 8시간분까지만 인정하며 12P 상한에서 XP는 계속 지급한다. KST 자정에 상한이 초기화되고, 동시 수령과 즉시 재시도는 중복 지급하지 않는다 | `PetIntegrationTest.java` — `UIR-PET-03 awards whole idle hours up to eight hours and the daily KST cap`, `UIR-PET-03 prevents duplicate points and XP on concurrent collections` |
| T9a | UIR-PET-04 | V13은 올바른 부호의 두 새 출처만 허용하고 기존 원장 행을 보존한다. 종과 리본은 보상이나 성장률에 영향을 주지 않으며 P6와 P8 비활성에서도 구매와 수령이 동작한다 | `PetIntegrationTest.java` — `UIR-PET-04 preserves ledger history and enforces pet source signs`, `UIR-PET-04 keeps species and decorations cosmetic with public and bet features off` |
| T9b | UIR-PET-05 | 로그인 사용자 메뉴의 “내 펫”으로 `/pet`에 진입한다. 로그인 전 직접 접근한 경우 로그인 후 돌아온다. 첫 방문에 CSS 외형 세 종과 무료 입양을 표시하고, 입양 후 레벨과 XP를 표시한다 | `frontend/src/pages/Pet.test.tsx` — `describe('UIR-PET-05 pet access and adoption')`, `returns to the pet page after login and adopts a selected CSS pet` |
| T9b | UIR-PET-06 | 로그인, 복원, 전경 복귀 시 자동 수령하고 전경 접속 확인을 유지한다. 서버가 확정한 수령 결과와 잔액, 레벨, XP, 장착 상태를 화면에 반영하고 잔액이 부족한 구매를 막는다 | `frontend/src/components/Layout.test.tsx` — `describe('UIR-PET-06 pet collection')`, `collects on login and resume and checks presence while in the foreground`<br>`frontend/src/pages/Pet.test.tsx` — `describe('UIR-PET-06 pet shop and rewards')`, `shows the collected rewards and applies the server purchase state` |

## 확정 (2026-12-13)

- 사용자 확인 항목은 모두 "제안 기본값"으로 확정한다.
- `/pet` 진입점은 대안인 로그인 사용자 메뉴의 "내 펫" 링크다. 사용자 메뉴 항목 순서는 예매내역, 마이페이지, 내 펫, 다른 예매처(flag), 문의(flag), 관리자(flag), 로그아웃이다(UIR-02 순서 변경). 연습 홈 펫 카드는 두지 않는다.
- 경계 테스트(작업자 추가, T9b): `preserves the pet return path and query for signed-out visitors`, `opens the pet page from the signed-in user menu`, `discards collection responses and queued checks from a signed-out session`, `clears the initial load error when collection returns the pet state`, `shows load and mutation errors and lets the user retry`
- 경계 테스트(작업자 추가, T9a): `UIR-PET rejects BOT users and invalid requests without changing state`, `UIR-PET keeps last seen on clock rollback and rolls back a failed collection`
- migration 번호: P9는 V13이다. 표준 core Flyway 순서에서 V12 다음에 적용된다.
