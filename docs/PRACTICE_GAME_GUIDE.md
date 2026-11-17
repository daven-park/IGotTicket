# 티켓팅 연습 게임 — TDD 진행 가이드

> 2026-11-17 작성. 무엇을 만드는지는 [PRAC 명세](CONTENT_SPEC.md#prac--티켓팅-연습-게임),
> 함수와 화면 계약은 [practice 서비스](services/practice.md), 지켜야 할 규칙은 [테스트 정책](TEST_POLICY.md)이 기준이다.
> 이 문서는 그 기준을 따라 실제로 손을 움직이는 순서만 다룬다. 기준과 이 문서가 다르면 기준이 우선한다.

## 1. 개념

| 계층 | 무엇을 확인하나 | 파일 | 브라우저 |
| --- | --- | --- | --- |
| 엔진 (순수 함수) | 보안문자, 좌석 배분, 무작위 좌석, 판정, 난이도, 기록 비교 | `frontend/e2e/practice-engine.spec.ts` (테스트 18개) | 사용 안 함 |
| 화면 (E2E) | 사용자가 보는 흐름과 시간 초과 | `frontend/e2e/practice-game.spec.ts` (테스트 8개) | Chromium |

한 사이클은 요구사항 ID 하나 단위로 돈다.

1. **Red:** 해당 ID의 테스트만 실행해서 실패를 확인하고, 실패한 테스트 이름을 적어 둔다.
2. **Green:** 그 테스트만 통과하는 최소한의 코드를 쓴다. 다음 ID의 기능을 미리 만들지 않는다.
3. **Refactor:** 테스트가 계속 통과하는 상태에서 이름과 구조를 정리한다.

화면 시안: [TICKETVAULT 전체 화면 시안](https://claude.ai/artifact/JBiTmt7nsaz9rvMDsY9EwB)의 "티켓팅 연습 게임" 페이지
(작성자 계정에서만 열린다. 공유가 필요하면 시안 페이지의 Share 메뉴를 쓴다.)
시안의 숫자는 예시이며, 동작의 기준은 명세다.

## 2. 현재 상태

- 테스트는 PRAC-01~10까지 작성되어 있고 PRAC-11은 아직 없다.
- `frontend/src/features/practice/engine.ts`와 화면은 없다. 지금 실행하면 전부 실패하는 것이 정상이다.
- 커버리지 도구(T-0)가 아직 없다. 그동안 엔진 테스트는 Playwright 러너로 돌리고, 커버리지는 "미측정"으로 적는다.
  T-0d가 끝나면 엔진 테스트를 Vitest `src/features/practice/engine.test.ts`로 옮기고 이 문서의 명령을 바꾼다.

## 3. 폴더·파일

```
frontend/
├── src/
│   ├── features/practice/
│   │   └── engine.ts          # 순수 로직 전부 (1~8단계)
│   ├── pages/Practice.tsx     # 화면과 상태 전환 (9~10단계)
│   ├── main.tsx               # /practice 라우트 추가
│   └── components/Layout.tsx  # 상단 메뉴에 "티켓팅 연습" 추가
└── e2e/
    ├── practice-engine.spec.ts
    └── practice-game.spec.ts
```

`engine.ts`는 React와 브라우저 API를 import하지 않는다. 그래서 브라우저 없이 테스트할 수 있다.

## 4. 순서

각 단계의 실행 명령은 `frontend/` 기준이고 VM에서 실행한다 (5장).

### 0단계 — 준비

```sh
npm ci
npx playwright install chromium
npx playwright test e2e/practice-engine.spec.ts   # 모듈이 없어서 전부 실패하는 것을 확인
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
npx playwright test e2e/practice-engine.spec.ts -g "PRAC-09"
```

### 3단계 — PRAC-02 보안문자

`generateCaptcha`는 `A`~`Z` 중에서 rng로 6글자를 고른다. `verifyCaptcha`는 입력의 앞뒤 공백만 제거하고
대문자로 바꾼 다음 비교한다. 가운데 공백(`'ABC DEF'`)은 오답이어야 한다.

### 4단계 — PRAC-06 난이도

예시 사이클이다. 테스트는 이미 있다.

```ts
// Red: -g "PRAC-06" 실행 → "not implemented" 실패 2건
// Green: 명세의 공식을 그대로 옮긴다
export function getRoundConfig(round: number): RoundConfig {
  if (!Number.isInteger(round) || round < 1) throw new RangeError(`invalid round: ${round}`);
  return {
    round,
    totalSeats: Math.min(1000 * round, 6000),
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
- **저장:** `localStorage` 읽기와 쓰기를 각각 `try/catch`로 감싼다. 저장에 실패해도 게임 진행 상태는 바뀌면 안 된다.
- **라우트와 메뉴:** `main.tsx`의 Layout 안에 `/practice`를 추가하고, `Layout.tsx`의 `navLinks`에 "티켓팅 연습"을 넣는다. 로그인 없이 보여야 한다.

### 10단계 — PRAC-11 결과 화면

이 단계는 테스트가 없다. [명세 PRAC-11](CONTENT_SPEC.md#요구사항과-수락-기준)의 수락 기준을 보고
`practice-game.spec.ts`에 테스트를 먼저 쓴 다음 구현한다.

- 구간 시간이 화면에 나오는지 확인한다.
- ROUND_CLEAR에서 시간을 앞으로 보내도(`page.clock.fastForward`) 게임이 끝나지 않는지 확인한다.
- 다시 하기와 공연장 바꾸기가 각각 어디로 가는지 확인한다.

### 11단계 — PRAC-12~14 흐름 선택

9단계까지는 흐름 기본값(`기본 연습` = 보안문자 → 좌석)만으로 통과한다. 이 단계에서 나머지 흐름을 붙인다.
테스트는 없으므로 명세의 수락 기준을 보고 먼저 쓴다.

1. **엔진 (PRAC-12):** `SITE_PRESETS`, `isValidFlow`, `nextStep`의 테스트를 `practice-engine.spec.ts`에 쓴다.
   preset이 모두 흐름 규칙을 지키는지, 규칙을 어긴 배열을 거부하는지, `nextStep(steps, null)`이 첫 단계를 주는지 확인한다.
2. **화면 상태:** 9단계의 상태 `'CAPTCHA' | 'SEAT_SELECT'`를 "현재 단계(`FlowStep`)"로 일반화하고, 단계를 완료할 때마다 `nextStep`으로 넘긴다.
   `null`이 나오면 판정한다.
3. **회차 (PRAC-13)와 구역 (PRAC-14):** 각 단계 화면을 추가한다. 구역 단계가 있으면 좌석 맵은 고른 구역만 그린다.
4. **버튼 이름:** 마지막 단계는 `예매하기`, 그 앞은 `다음`, 보안문자는 항상 `입력 완료`다. 9단계 테스트가 계속 통과하는지 확인한다.
5. **기록 키:** `'<siteId>:<venueId>'`로 저장하는지 PRAC-08 테스트로 확인한다.

preset의 단계 순서는 아직 가정이다. 실제 순서를 확인하면 [명세 표](CONTENT_SPEC.md#라운드-흐름)를 먼저 고치고 테스트를 맞춘다.

## 5. 실행과 검증 기준

VM에서 실행한다. Mac에서는 실행하지 않는다 ([실행 위치](../AGENTS.md#실행-위치-2026-10-06-사용자-선호)).

```sh
npx playwright test e2e/practice-engine.spec.ts           # 엔진 18개
npx playwright test e2e/practice-game.spec.ts             # 화면 8개 (+ PRAC-11에서 추가한 수)
npx playwright test e2e/booking-room-queue.spec.ts        # 기존 E2E 회귀
npm run build                                             # 타입 검사와 빌드
```

| 단계 | 완료 기준 |
| --- | --- |
| 1 | import 오류 없이 엔진 18개가 실패한다 (red 기록) |
| 2~8 | 해당 `-g "PRAC-xx"` 테스트가 통과하고, 앞 단계 테스트도 계속 통과한다 |
| 8 끝 | 엔진 18개 전부 통과 |
| 9 끝 | 화면 8개 전부 통과, 기존 E2E와 `npm run build` 통과 |
| 10 끝 | PRAC-11 테스트를 포함해 전부 통과 |
| 11 끝 | PRAC-12~14 테스트를 포함해 전부 통과. 5개 흐름을 각각 VM 브라우저에서 1라운드씩 해 본다 |
| 수동 | 6,000석 라운드(6라운드)에서 좌석 클릭과 타이머 표시가 멈추지 않는다. VM 브라우저에서 확인하고 결과를 PR에 적는다 |

커밋과 PR은 [테스트 정책 3장](TEST_POLICY.md#3-tdd--테스트가-구현보다-먼저다)을 따른다. PR 본문 예시:

```
요구사항: PRAC-01~14
Red:   (1단계) practice-engine 18 failed — not implemented
Green: practice-engine 18 passed, practice-game 11 passed, booking-room-queue passed, build OK (VM, <commit>)
커버리지: 미측정 (T-0 미완료)
수동 확인: 6,000석 라운드 지연 없음 (VM Chromium)
```

끝나면 [practice 서비스](services/practice.md#구현-내역)의 구현 내역과 [명세 상태](CONTENT_SPEC.md#상태)를 갱신한다.
