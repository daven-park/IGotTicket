# 티켓팅 연습 게임 — TDD 진행 가이드

> 2026-11-17 작성, 2026-11-22 분리 서비스 전제 반영. 무엇을 만드는지는 [티켓팅 연습 게임 명세](PRACTICE_GAME_SPEC.md),
> 함수·화면·백엔드 계약은 [practice 서비스](services/practice.md), 지켜야 할 규칙은 [테스트 정책](TEST_POLICY.md)이 기준이다.
> 이 문서는 그 기준을 따라 실제로 손을 움직이는 순서만 다룬다. 기준과 이 문서가 다르면 기준이 우선한다.
>
> **범위 변경(2026-11-22):** 게임은 예매와 분리된 **풀스택 독립 서비스**다. 아래 1~11단계는 프론트 엔진·화면의 순서이며 유효하다.
> 추가로 (a) **로그인 선택**(PRAC-01, 첫 화면 `익명으로 시작`/`랭킹 등록하기` 두 버튼; 기록은 로컬 상시 저장, 랭킹 등록만 로그인), (b) **게임 전용 백엔드**(서버 업로드 PRAC-08·랭킹 PRAC-15·16, `/api/practice/**`)의
> 백엔드 TDD 단계는 [분리 명세](PRACTICE_GAME_SPEC.md)의 요구사항을 보고 **테스트 선작성 후** 별도로 추가한다(이 가이드의 백엔드 절은 후속 확장).

## 0. 코드 스타일과 클린 코드 (읽히는 코드)

리뷰어(사용자)가 흐름을 쉽게 따라갈 수 있는 **가독성 우선** 코드로 구현한다. 영리함보다 **명확함**을 택한다.

**공통 원칙**
- **이름이 의도를 말한다.** 함수·변수명은 축약 없이 역할이 드러나게(`pickOpenSeats`, `isBetterRecord`처럼). 주석으로 설명해야 할 이름이면 이름을 고친다.
- **함수는 작게, 한 가지 일만.** 깊은 중첩 대신 early return. 한 함수가 한 화면에 다 보이는 정도.
- **매직 넘버 금지.** 수치는 이름 있는 상수로(난이도·좌석 상수는 이미 명세·`engine.ts`에 정의).
- **주석은 "왜"만.** 무엇을 하는지는 코드가 말하게 하고, 비자명한 의도·배경만 주석으로.
- **상태는 명시적 상태 머신**으로(암묵적 플래그 조합 대신 `READY|CAPTCHA|…` 유한 상태).
- **부수효과 분리.** 순수 계산(엔진)과 I/O·DOM·네트워크를 섞지 않는다.

**프론트엔드 (TypeScript / React)** — `CODING_CONVENTIONS`는 백엔드 기준이라 게임 프론트는 아래를 따른다.
- `engine.ts`는 **순수 함수만**(React·브라우저·`Math.random` 미사용). 시간·난수·I/O는 화면에서 주입 → 이미 설계된 분리를 유지한다.
- **타입을 명시**하고 `any` 금지. 공개 함수는 입력·출력 타입을 드러낸다([계약](services/practice.md)).
- 컴포넌트는 작게, 한 컴포넌트 한 책임. 로직이 커지면 훅/함수로 추출.
- 접근성 이름·`data-testid`는 [화면 계약](services/practice.md#화면-계약-e2e가-의존하는-부분)을 그대로 지킨다(테스트가 깨지지 않게).
- 예매 read 연동은 기존 API 클라이언트(`getConcerts`/`getSeats`)를 재사용하고 중복 구현하지 않는다.

**백엔드 (게임 전용 Java/Spring)** — [백엔드 코딩 컨벤션](CODING_CONVENTIONS.md)을 그대로 따른다(record DTO, `@Transactional(readOnly=true)` 기본, Setter 금지·의미 있는 도메인 메서드, `ApiResponse<T>` 래핑, 도메인별 패키지 구조).

**테스트·리뷰 편의**
- 테스트명 `대상_상황_결과`, `@DisplayName` 한글, Given/When/Then 주석([CODING_CONVENTIONS 8장](CODING_CONVENTIONS.md#8-테스트-코드)).
- 커밋·PR은 **요구사항 ID(PRAC-xx) 하나 단위**로 작게 쪼갠다(아래 [4장 순서](#4-순서)). diff가 한눈에 읽히게.

## 1. 개념

| 계층 | 무엇을 확인하나 | 파일 | 브라우저 |
| --- | --- | --- | --- |
| 엔진 (순수 함수) | 보안문자, 좌석 배분, 무작위 좌석, 판정, 난이도, 기록 비교, 흐름·챌린지 | `frontend/src/features/practice/engine.test.ts` (Vitest) | 사용 안 함 |
| 화면 (E2E) | 사용자가 보는 흐름과 시간 초과 | `frontend/e2e/practice-game.spec.ts` | Chromium |

한 사이클은 요구사항 ID 하나 단위로 돈다. **세 단계 모두 [0장 코드 스타일](#0-코드-스타일과-클린-코드-읽히는-코드)을 기준으로 한다.**

1. **Red:** 해당 ID의 테스트만 실행해서 실패를 확인하고, 실패한 테스트 이름을 적어 둔다.
2. **Green:** 그 테스트만 통과하는 최소한의 코드를 쓴다(0장 스타일 준수 — 이름·작은 함수·매직 넘버 금지). 다음 ID의 기능을 미리 만들지 않는다.
3. **Refactor:** 테스트가 계속 통과하는 상태에서 **[0장 코드 스타일](#0-코드-스타일과-클린-코드-읽히는-코드)에 맞춰** 이름과 구조를 정리한다(가독성·중복 제거).

화면 시안(현재 분리 서비스 계획 기준): [게임 화면 UX 목업](mockups/practice-game-ux.html) — 브라우저로 열면 READY/CAPTCHA/SEAT_SELECT/ROUND_CLEAR/GAME_OVER 5개 상태를 전환해 볼 수 있다. 로그인 헤더·서버 기록(`POST /api/practice/results`)·랭킹(`GET /api/practice/ranking`)을 반영한다. 게임 모듈은 **레트로 픽셀 아케이드 테마**(Boshy류)이며 선택은 설명 텍스트 없이 버튼으로만 한다([비주얼 테마](PRACTICE_GAME_SPEC.md#비주얼-테마-게임-모듈)).
옛 시안 [TICKETVAULT 전체 화면 시안](https://claude.ai/artifact/JBiTmt7nsaz9rvMDsY9EwB)의 "티켓팅 연습 게임" 페이지는 **분리/백엔드 계획 이전(프론트 전용·비로그인·localStorage)** 버전이므로 참고만 한다(작성자 계정에서만 열린다).
시안의 숫자는 예시이며, 동작의 기준은 명세다.

## 2. 현재 상태

2026-11-24 현재 엔진의 흐름·챌린지 전환 함수와 모든 preset의 익명 연습·챌린지 화면까지 구현·로컬 검증했다.
최신 테스트 결과·남은 범위는 [구현 내역](services/practice.md#구현-내역)을 따른다.
아래 초기 상태와 단계별 예시는 TDD 진행 당시의 기록이며 현재 미구현 목록으로 해석하지 않는다.

- 엔진 테스트는 T-0d에서 `src/features/practice/engine.test.ts`로 이전했다. PRAC-02~09·12·17의 기존 23개 수락 사례를 유지한다.
- 화면 테스트 `practice-game.spec.ts`: **PRAC-01은 시작 버튼 2개(`익명으로 시작`/`랭킹 등록하기`)로 소폭 수정**, **PRAC-08은 로컬 저장 검증을 유지하고 로그인 업로드 검증을 추가**한다. PRAC-11~14는 아직 없다. [기존 테스트 영향](PRACTICE_GAME_SPEC.md#기존-테스트-영향과-재작성) 참조.
- 백엔드(게임 전용, 서버 업로드·랭킹)는 테스트·구현 모두 없다. 테스트 선작성 후 진행한다.
- `frontend/src/features/practice/engine.ts`와 화면은 없다. 지금 실행하면 전부 실패하는 것이 정상이다.
- T-0d 이후에는 엔진·순수 유틸을 Vitest/V8로 측정한다. 현재 커버리지와 미실행 훅·컴포넌트 범위는 [구현 내역](services/practice.md#구현-내역)을 따른다. 앞의 미구현 설명은 초기 기록이다.

## 3. 폴더·파일

```
frontend/
├── src/
│   ├── features/practice/
│   │   ├── engine.ts          # 순수 로직 전부 (1~8단계)
│   │   ├── engine.test.ts     # Vitest 엔진 수락 사례
│   │   └── *.test.ts          # 로컬 기록·좌석 구역·로그인 복귀 유틸
│   ├── pages/Practice.tsx     # 화면과 상태 전환 (9~10단계)
│   ├── main.tsx               # /practice 라우트 추가
│   └── components/Layout.tsx  # 상단 메뉴에 "티켓팅 연습" 추가
└── e2e/
    └── practice-game.spec.ts
```

`engine.ts`는 React와 브라우저 API를 import하지 않는다. 그래서 브라우저 없이 테스트할 수 있다.

## 4. 순서

각 단계의 실행 명령은 `frontend/` 기준이고 VM에서 실행한다 (5장).

### 0단계 — 준비

```sh
npm ci
npx playwright install chromium
npx vitest run src/features/practice/engine.test.ts   # 최초 구현 전에는 red, 현재 구현은 green
```

### 1단계 — 뼈대 (red 확인용)

[계약](services/practice.md#모듈-계약)의 이름과 타입 그대로 `engine.ts`를 만들고, 모든 함수 본문은
`throw new Error('not implemented')`로 둔다. `VENUES`는 3곳의 `id`, `name`과 빈 `sections`만 채운다
(타입을 지켜야 `npm run build`가 깨지지 않는다).
실행하면 import는 성공하고, 테스트가 각자의 이유로 실패한다. 이 결과를 red 기록으로 남긴다.

### 2단계 — PRAC-09 결정적 난수

`createRng(seed)`는 같은 seed에서 같은 수열을 돌려준다. 짧은 정수 해시 기반 생성기
(예: mulberry32)면 충분하다. `Math.random`을 쓰면 PRAC-09 테스트가 실패한다.

```sh
npx vitest run src/features/practice/engine.test.ts -t "PRAC-09"
```

### 3단계 — PRAC-02 보안문자

`generateCaptcha`는 `A`~`Z` 중에서 rng로 6글자를 고른다. `verifyCaptcha`는 입력의 앞뒤 공백만 제거하고
대문자로 바꾼 다음 비교한다. 가운데 공백(`'ABC DEF'`)은 오답이어야 한다.

### 4단계 — PRAC-06 난이도

예시 사이클이다. 테스트는 이미 있다.

```ts
// Red: -t "PRAC-06" 실행 → "not implemented" 실패 2건
// Green: 명세의 공식을 그대로 옮긴다
export function getRoundConfig(round: number): RoundConfig {
  if (!Number.isInteger(round) || round < 1) throw new RangeError(`invalid round: ${round}`);
  return {
    round,
    totalSeats: Math.min(MIN_VENUE_SEATS + 1000 * (round - 1), 6000),
    timeLimitMs: Math.max(20_000 - 2_000 * (round - 1), 8_000),
  };
}
// Refactor: 1000, 6000, 20000, 2000, 8000을 이름 있는 상수로 뺀다
```

### 5단계 — PRAC-04 예매 가능 좌석

개수는 `1 + floor(rng() × 4)`로 정하되, 전체 좌석 수를 넘지 않게 한다. 위치는 중복 없이 고르고 오름차순으로 돌려준다.
500회 반복 테스트가 1~4개 모두를 기대하므로, 개수를 고정하면 실패한다.

### 6단계 — PRAC-03 좌석 배분

최대 잔여법을 쓴다. 비율대로 내림한 몫을 먼저 주고, 남은 좌석은 소수 부분이 큰 구역부터 1석씩 준다.
동률이면 `sections` 순서가 앞인 구역에 준다. 결과의 구역 순서는 `sections`와 같아야 한다.

### 7단계 — PRAC-05, PRAC-07 판정

`judgeRound`는 시간 초과 → 미선택 → 잘못된 좌석 → 성공 순서로 판정한다. `elapsedMs === timeLimitMs`는 성공이다.

### 8단계 — PRAC-08 기록 비교

`isBetterRecord`는 기록이 없으면 `true`다. 라운드가 크면 좋고, 라운드가 같으면 `totalMs`가 작아야 좋다. 같으면 `false`다.

여기까지 하면 엔진 테스트 18개가 모두 통과해야 한다.

### 9단계 — 화면 (PRAC-01, 02, 04, 05, 06, 07, 08, 10)

`practice-game.spec.ts`를 테스트 하나씩 green으로 만든다. 권장 순서는 파일에 적힌 순서다.

- **상태:** `'READY' | 'CAPTCHA' | 'SEAT_SELECT' | 'ROUND_CLEAR' | 'GAME_OVER'` 하나로 관리한다. 시작 화면에는 흐름 radio 5개를 두되, 이 단계에서는 기본 연습만 동작하면 된다 (나머지는 11단계).
- **seed:** `useSearchParams`로 `seed`를 읽는다. 있으면 `createRng(Number(seed))`를 쓰고, 보안문자 요소에 `data-code`를 붙인다.
  없으면 `createRng(Date.now())`를 쓰고 `data-code`를 붙이지 않는다.
- **타이머:** CAPTCHA에 들어가는 순간 시작 시각을 `performance.now()`로 저장하고, `setInterval`(100ms 정도)로 남은 시간을 갱신한다.
  0 이하가 되면 바로 GAME_OVER로 간다. ROUND_CLEAR에서는 타이머를 멈춘다.
  Playwright `page.clock`이 `performance.now`와 `setInterval`을 함께 제어하므로 PRAC-07 테스트가 이 구현으로 동작한다.
- **좌석:** 예매 가능 좌석만 `<button aria-label="예매 가능 좌석 <구역> <번호>">`로 그리고, 나머지는 `aria-hidden` 요소로 그린다.
- **저장(로컬 상시 + 서버 opt-in):** 라운드 종료 시 흐름·공연장별 최고 기록을 **localStorage에 저장**한다(`try/catch`, 실패해도 게임 진행 유지). GAME_OVER에서 "랭킹 등록"을 택해 로그인하면 로컬 기록을 `POST /api/practice/results`로 업로드한다.
- **라우트와 메뉴:** `main.tsx`의 Layout 안에 `/practice`를 추가하고, `Layout.tsx`의 `navLinks`에 "티켓팅 연습" 항목을 넣는다. **로그인은 선택**이다. 첫 화면에 `익명으로 시작`(로그인 없이)와 `랭킹 등록하기`(로그인 유도) 두 버튼을 둔다(PRAC-01).

### 10단계 — PRAC-11 결과 화면

이 단계는 테스트가 없다. [명세 PRAC-11](PRACTICE_GAME_SPEC.md#요구사항과-수락-기준)의 수락 기준을 보고
`practice-game.spec.ts`에 테스트를 먼저 쓴 다음 구현한다.

- 구간 시간이 화면에 나오는지 확인한다.
- ROUND_CLEAR에서 시간을 앞으로 보내도(`page.clock.fastForward`) 게임이 끝나지 않는지 확인한다.
- 다시 하기와 공연장 바꾸기가 각각 어디로 가는지 확인한다.
- GAME_OVER에 **랭킹**(`GET /api/practice/ranking`)이 보이는지 확인한다(PRAC-15). API 응답은 모킹해 검증한다.

### 11단계 — PRAC-12~14 흐름 선택

9단계까지는 흐름 기본값(`기본 연습` = 보안문자 → 좌석)만으로 통과한다. 이 단계에서 나머지 흐름을 붙인다.
테스트는 없으므로 명세의 수락 기준을 보고 먼저 쓴다.

1. **엔진 (PRAC-12):** `SITE_PRESETS`, `isValidFlow`, `nextStep`의 테스트를 `engine.test.ts`에 쓴다.
   preset이 모두 흐름 규칙을 지키는지, 규칙을 어긴 배열을 거부하는지, `nextStep(steps, null)`이 첫 단계를 주는지 확인한다.
2. **화면 상태:** 9단계의 상태 `'CAPTCHA' | 'SEAT_SELECT'`를 "현재 단계(`FlowStep`)"로 일반화하고, 단계를 완료할 때마다 `nextStep`으로 넘긴다.
   `null`이 나오면 판정한다.
3. **회차 (PRAC-13)와 구역 (PRAC-14):** 각 단계 화면을 추가한다. 구역 단계가 있으면 좌석 맵은 고른 구역만 그린다.
4. **버튼 이름:** 마지막 단계는 `예매하기`, 그 앞은 `다음`, 보안문자는 항상 `입력 완료`다. 9단계 테스트가 계속 통과하는지 확인한다.
5. **기록 키:** `'<siteId>:<venueId>'`로 저장하는지 PRAC-08 테스트로 확인한다.

preset의 단계 순서는 아직 가정이다. 실제 순서를 확인하면 [명세 표](PRACTICE_GAME_SPEC.md#라운드-흐름)를 먼저 고치고 테스트를 맞춘다.

## 5. 실행과 검증 기준

기본 실행 위치는 [프로젝트 규칙](../AGENTS.md)을 따른다. 이번 T-0d 검증은 사용자가 명시적으로 승인한 Windows 로컬에서 실행했다.

```sh
npx vitest run src/features/practice/engine.test.ts       # 엔진 수락 사례
npm run test:coverage                                    # 순수 유틸 포함 Vitest/V8 측정
npx playwright test e2e/practice-game.spec.ts             # 화면 E2E(mock API)
npx playwright test e2e/booking-room-queue.spec.ts        # 기존 E2E 회귀
PRACTICE_LIVE=1 npx playwright test practice-live         # 실백엔드 라이브 E2E(스택 기동 시에만)
npm run build                                             # 타입 검사와 빌드
```

> `practice-live.spec.ts`는 mock 없이 실제 백엔드(`:8080`)를 호출한다. 스택이 없으면 `PRACTICE_LIVE`
> 가드로 skip되므로 기본 실행·CI는 영향받지 않는다. 상세는 [SPEC의 라이브 E2E](PRACTICE_GAME_SPEC.md#프론트실백엔드-라이브-e2e-prac-be-03-live-2026-11-24).

| 단계 | 완료 기준 |
| --- | --- |
| 1 | import 오류 없이 엔진 18개가 실패한다 (red 기록) |
| 2~8 | 해당 `-t "PRAC-xx"` 테스트가 통과하고, 앞 단계 테스트도 계속 통과한다 |
| 8 끝 | 엔진 18개 전부 통과 |
| 9 끝 | 화면 8개 전부 통과, 기존 E2E와 `npm run build` 통과 |
| 10 끝 | PRAC-11 테스트를 포함해 전부 통과 |
| 11 끝 | PRAC-12~14 테스트를 포함해 전부 통과. 5개 흐름을 각각 VM 브라우저에서 1라운드씩 해 본다 |
| 수동 | 6,000석 라운드(4라운드 이상)에서 좌석 클릭과 타이머 표시가 멈추지 않는다. 실제 타이머를 사용하는 브라우저 테스트로 확인하고 실행 환경과 결과를 PR에 적는다 |
| 코드 스타일 | 모든 단계 코드가 [0장 코드 스타일](#0-코드-스타일과-클린-코드-읽히는-코드)을 따른다(가독성·작은 함수·의도 드러나는 이름·매직 넘버 금지·순수/부수효과 분리). PR 리뷰에서 확인 |

커밋과 PR은 [테스트 정책 3장](TEST_POLICY.md#3-tdd--테스트가-구현보다-먼저다)을 따른다. PR 본문 예시:

```
요구사항: PRAC-01~14
Red:   (1단계) practice-engine 18 failed — not implemented
Green: practice-engine 18 passed, practice-game 11 passed, booking-room-queue passed, build OK (VM, <commit>)
커버리지: 미측정 (T-0 미완료)
코드 스타일: 0장 준수 (순수 엔진 분리·의도 드러나는 이름·상수화·작은 함수)
수동 확인: 6,000석 라운드 지연 없음 (VM Chromium)
```

끝나면 [practice 서비스](services/practice.md#구현-내역)의 구현 내역과 [명세 상태](PRACTICE_GAME_SPEC.md#상태)를 갱신한다.

## 6. 백엔드 TDD 단계 (게임 전용)

2026-11-24 B-1~B-5는 구현·게임 범위 로컬 검증을 진행했다(B-5는 mock API 기준). 최신 근거와 실제 통합·전체 회귀·커버리지 미검증 경계는 [구현 내역](services/practice.md#구현-내역)을 따른다. 아래 목록은 구현 순서다.

게임 전용 백엔드는 예매 백엔드와 **도메인·테이블·API 경로를 분리**한다. 같은 Spring 앱 안의 독립 도메인 패키지 `domain/practice`로 두되 예매 스키마를 **FK로 참조하지 않는다**(user_id·venue_id는 값 저장). 프론트는 공연·포스터·좌석을 예매 read API로 직접 읽으므로(4단계 완료) **게임 백엔드는 기록·랭킹만** 담당한다(서버-서버 결합 없음). 모든 코드는 [백엔드 코딩 컨벤션](CODING_CONVENTIONS.md)과 [0장 코드 스타일](#0-코드-스타일과-클린-코드-읽히는-코드)을 따른다. 계약·DB 스키마 기준: [명세 백엔드 계약](PRACTICE_GAME_SPEC.md#백엔드-계약-게임-전용)·[DB 스키마](PRACTICE_GAME_SPEC.md#db-스키마-게임-전용--예매-스키마와-분리)·[services/practice 백엔드 계약](services/practice.md#백엔드-계약-게임-전용).

실행·증거는 [테스트 정책](TEST_POLICY.md): **테스트 커밋이 구현 커밋보다 먼저**, `./gradlew test`(T-0 이후 JaCoCo 커버리지 95%), 커버리지 달성 보고는 [독립 검증 에이전트](BACKEND_TEST_COVERAGE.md#독립-검증-에이전트) 교차확인. 실행 위치는 [AGENTS 실행 위치](../AGENTS.md)(AWS 원격).

```
backend/src/main/java/.../domain/practice/
├── controller/   PracticeController (@RestController, /api/practice)
├── dto/          PracticeResultRequest, MyRecordsResponse, RankingResponse (record)
├── entity/       PracticeResult, PracticeBest (@Entity, @Getter/@Builder, Setter 금지)
├── repository/   PracticeResultRepository, PracticeBestRepository (JpaRepository)
└── service/      PracticeService (@Transactional)
backend/src/main/resources/db/migration/V{n}__practice_schema.sql   (예매 테이블 FK 없음)
backend/src/test/java/.../domain/practice/**                        (테스트 선작성)
```

각 단계는 요구사항 ID 단위로 red → green → refactor(0장).

### B-1 — PRAC-BE-02 스키마·엔티티·리포지토리
- 테스트 먼저: `PracticeRepositoryTest`(@DataJpaTest) — `practice_result`/`practice_best` 저장·조회, `UNIQUE(user_id,mode,site_id,venue_id)` 업서트 키, `mode` CHECK, `venue_id` nullable(챌린지 null).
- 구현: Flyway `V{n}__practice_schema.sql`([DB 스키마](PRACTICE_GAME_SPEC.md#db-스키마-게임-전용--예매-스키마와-분리)대로), 엔티티, 리포지토리. 예매 스키마 FK 없음.

### B-2 — PRAC-BE-01 / PRAC-08(서버) 결과 제출
- 테스트 먼저: `PracticeResultServiceTest`(Mockito) — 더 좋은 기록(round↑, 같으면 totalMs↓)이면 `practice_best` 업서트, 아니면 개별 기록만. `PracticeResultControllerTest`(@WebMvcTest) — `POST /api/practice/results` **인증 필요**(비로그인 401), 성공 시 저장.
- **치팅 기본 검증**(확정): DTO validation으로 `reachedRound`·`totalMs` 범위(양수·상/하한)와 `mode`/`siteId`/`venueId` 허용값. 범위 밖 400. 사용자별 제출 rate limit.
- 구현: record DTO(@Valid 제약), 서비스(업서트), 컨트롤러(`ApiResponse<T>`).

### B-3 — PRAC-16 내 기록
- 테스트 먼저: `PracticeRecordControllerTest` — `GET /api/practice/records/me` **인증 필요**, 모드·흐름·공연장별 최고 기록. 키 `<mode>:<siteId>:<venueId|all>`.
- 구현: 서비스 조회 + 응답 DTO.

### B-4 — PRAC-15 랭킹 (공개)
- 테스트 먼저: `PracticeRankingRepositoryTest`(@DataJpaTest) — `(mode,site_id,venue_id)`별 `reached_round DESC, total_ms ASC` 상위 N, 챌린지는 `venue_id` null → `(mode='challenge',site_id)`. `PracticeRankingControllerTest` — `GET /api/practice/ranking` **공개**(비로그인 200), `generatedAt` 포함.
- 구현: `@Query` 랭킹 조회, 서비스(캐시·generatedAt), 컨트롤러.

### B-5 — 프론트 연동 (백엔드 green 후)
로그인 시 로컬 기록을 `POST /api/practice/results`로 업로드(PRAC-08 서버 경로), GAME_OVER "랭킹 등록" 프롬프트→로그인→업로드, 랭킹/내기록 UI(PRAC-15/16). Playwright는 `/api/practice/*`를 mock. 익명은 로컬만 유지.

완료 기준: 각 B단계 테스트 green + 전체 회귀 + `./gradlew build` + (T-0 이후) 커버리지 95%. 끝나면 [구현 내역](services/practice.md#구현-내역)·[상태](PRACTICE_GAME_SPEC.md#상태) 갱신.
