# Frontend Specification — 콘서트 티켓팅 시스템


## PRICE-01~03 실제 좌석 가격 안내

2026-11-18 공연의 기준 price를 등급 비율로 추정해 실제 seat.price와 다른 값을 표시하던 문제를 수정한다.
DB의 공연/좌석 가격과 API 계약은 변경하지 않는다.

| ID | 수락 기준 | 테스트 |
| --- | --- | --- |
| PRICE-01 | 공연 상세 등급 안내는 `GET /api/concerts/{id}/seats`의 실제 등급별 최저 seat.price를 사용한다. 예매 안내는 전체 좌석 최저가로 표시하며 VIP 기준이라고 쓰지 않는다. 같은 등급의 복수 가격과 존재하지 않는 등급을 구분한다. | `ConcertDetail.test.tsx` PRICE-01 |
| PRICE-02 | 구역 안내는 실제 section별 최저가와 해당 구역의 실제 grade를 표시한다. 구역 A가 항상 VIP라는 가정을 하지 않는다. 선택 좌석/주문/결제는 기존 seat.price를 유지한다. | `BookingRoom.test.tsx` PRICE-02 |
| PRICE-03 | 조회 중, 조회 실패와 좌석 없음은 각각 표시하고 임의 배율 가격으로 대체하지 않는다. 공연 변경/언마운트 후 오래된 응답은 반영하지 않는다. SOLD 좌석도 안내 가격 데이터로 보존한다. | `useSeatPricing.test.tsx`, `SeatPriceLabel.test.tsx`, 상세/예매 오류 회귀 |

## 기술 스택

| 항목 | 기술 | 버전 |
|------|------|------|
| Runtime | Node.js | v24.15.0 |
| 번들러 | Vite | 6.x |
| UI 라이브러리 | React | 19.x |
| 언어 | TypeScript | 5.x |
| 상태관리 | Zustand | 5.x |
| HTTP 클라이언트 | Axios | 1.x |
| 라우팅 | React Router | v7 |
| 스타일 | Tailwind CSS | 4.x |
| 실시간 | SSE (EventSource), polling fallback | - |
| E2E | Playwright (Chromium) | 1.62.x |

## 디자인 토큰 (UI refresh)

- 기본 테마는 라이트(흰 배경)다. dark는 사용자가 토글로 저장한 경우에만 적용한다 (`index.html` 초기 스크립트, `src/hooks/useTheme.ts`).
- 공통 UI의 포인트 색은 `brand-*` 유틸리티만 쓴다. 팔레트는 `src/index.css`의 `@theme`에 있고 `brand-600`(`#4154FF`)이 키 컬러다 (NOL티켓 블루 참고). `indigo-*` 등 다른 hue를 포인트로 새로 쓰지 않는다. P10에서 승인한 게임 화면과 공연 사이트 화면은 각각의 목업 색상과 서체를 따른다.
- 본문 폰트는 Pretendard (jsDelivr CDN)다.
- `BookingRoom`(예매 화면), `ConcertForm`은 아직 dark 전용 스타일이며 라이트 전환은 후속 작업이다.
  `ConcertForm`은 Layout 안에서 렌더링되므로 흰 배경 기본값에서 제목(`text-white`)이 보이지 않는다 (코드 확인, 실제 렌더 미확인). 라이트 전환 우선순위가 높다.

---

## 페이지 구성

| 경로 | 페이지 | 인증 필요 | 비고 |
|------|--------|----------|------|
| `/` | 티켓팅 연습 홈 | X | [홈과 접근](UI_RESTRUCTURE_PLAN.md#p2-홈과-접근-프론트-구현-완료) |
| `/concerts` | 콘서트 모아보기 | O | 외부 공연 조회 또는 준비 중 안내(UIR-HOME-03) |
| `/concerts/:id` | 콘서트 상세 + 좌석 선택 | X | |
| `/login` | 로그인 | X | |
| `/signup` | 회원가입 | X | |
| `/booking-room/:concertId` | 예매 | O | 날짜 선택부터 예매 완료까지 처리 |
| `/queue/:concertId` | 대기열 | O | [같은 탭에서 입장과 순번 확인](#같은-탭에서-예매와-대기열-진입). 계획: [라이트 모드와 클릭 순위 결과](#화면-구조-개편-uir-계획) |
| `/bookings` | 예매 내역 | O | |
| `/mypage` | 마이페이지 | O | |
| `/inquiry` | 문의 목록/작성 | O | |
| `/admin` | 관리자 대시보드 | O (ADMIN) | |
| `/practice` | 티켓팅 연습 게임 | X (등록 O) | 비로그인 플레이와 공개 순위 조회를 지원한다. 기록 등록과 내 순위 조회는 로그인이 필요하다. [연습 게임 명세](PRACTICE_GAME_SPEC.md), [구역 재탐색과 모의 선점](CONTENT_SPEC.md#gc-03-좌석-선택-연습), `?seed=`는 테스트용 |
| `/practice/quick-click` | 빠른 클릭 | X | 공개 순위 없이 개인 기록만 제공 |
| `/practice/captcha` | 보안문자 연습 | X | [GC-02](CONTENT_SPEC.md#gc-02-보안문자-연습), 공용 메뉴 없이 독립 실행 |
| `/real` | 실전 로비 | O | 방 생성, 진행 중인 방 복귀 |
| `/real/:roomId` | 실전 공연 상세 | O | 브리핑, 예매 오픈 대기 |
| `/real/:roomId/queue` | 실전 대기열 | O | 공통 헤더 없이 대기 팝업 형태로 표시 |
| `/real/:roomId/booking` | 실전 예매창 | O | 공통 헤더 없이 단계별 선택과 확정 |
| `/real/:roomId/result` | 실전 결과 | O | 공통 헤더 없이 기록과 보상 표시 |
| `/pet` | 내 펫 | O | 사용자 메뉴에서 진입 |
| `/wishlist` | 찜 목록 | O | 계획. [WISH](CONTENT_SPEC.md#wish--찜) |
| `/external-concerts` | 호환 경로 | O | `/concerts`로 이동한다. [AGG-14~19](CONCERT_AGGREGATOR_SPEC.md#10-frontend-출처별-조회-화면-agg-1419) |

---

## 화면 구조 개편 (UIR 계획)

요구사항·수락 기준·테스트 위치의 기준은 [화면 구조 개편 계획](UI_RESTRUCTURE_PLAN.md)이다(2026-12-11 서비스 방향 개정).

- 상단 주 메뉴는 "콘서트", "티켓팅 연습" 두 개다. 사용자 메뉴의 항목과 순서는 [UIR-02](UI_RESTRUCTURE_PLAN.md#p1-내비게이션-프론트-구현-완료)를 따른다. 자체 예매 화면과 관리자 공연 양식의 목록 이동은 같은 표의 UIR-04를 따른다.
- `/`는 티켓팅 연습 홈이다. 콘서트 모아보기는 `/concerts`로 옮기고 로그인 사용자만 본다 (UIR-HOME).
- 헤더 오른쪽에 서버 시계와 조작 버튼을 묶는다. 데스크톱 주 메뉴는 가운데에 둔다(UIR-CLOCK-05).
- 빠른 클릭 게임은 클릭 시각과 가상 참여자 계산식으로 순위를 보여준다 (UIR-CLICK).
- 내비바 서버 시계는 KST(Asia/Seoul)로 표시한다. 탭이 다시 보일 때와 포그라운드에서 10분마다 공용 offset을 갱신한다. [서버 시계 계약](UI_RESTRUCTURE_PLAN.md#5-서버-시계-d-12)을 따른다.
- 실전 모의 티켓팅은 브리핑 → 오픈 전 대기 → 대기열 → 좌석 단계 → 결과 화면이다. `QueueWait`는 라이트 기본이고 다크 토글을 지원한다 (UIR-10·11, UIR-REAL, UIR-ROUND).
- 포인트, 배수 도전, 펫 화면은 계획 문서 7장과 P7~P9를 따른다.

### P10 화면 계약

아래 번호는 [P10 수락 기준과 테스트](UI_RESTRUCTURE_PLAN.md#p10-목업-정합-프론트-core-game-진행-중)의 `UIR-MK-` 번호다. 화면에서 사용할 데이터는 [API 명세](API_SPEC.md)를 따른다. 기능별 노출 조건은 배포 환경의 활성화 여부와 별개다.

#### 연습 홈과 게임

| 화면 | 번호 | 표시와 동작 |
|---|---|---|
| 공통 메뉴 | 06 | 티켓팅 연습 링크는 홈으로 이동한다. 현재 메뉴를 강조하고 데스크톱과 모바일 모두 서버 시계에 라벨을 붙인다. |
| 홈 요약 | 01, 27 | 회원에게만 이름, 잔액, 오늘 게임 지급액을 표시한다. `today.gameGranted`는 KST 당일 챌린지, 실전, 배수 도전 당첨 지급의 합이다. 펫 보상, 구매, 도전 차감은 제외한다. 이전 응답에 이 필드가 없으면 오늘 지급액을 숨긴다. DAILY QUEST는 챌린지 지급량과 개인 모드 보상 판수를 보여 준다. 게스트에게 회원용 데이터를 요청하지 않고 계정을 바꾸면 이전 응답을 표시하지 않는다. |
| 홈 순위와 스테이지 | 02, 03 | HIGH SCORES에 모드별 상위 5개 기록과 집계 범위, 정렬 기준을 먼저 보여 준다. 빠른 클릭은 공개 순위에서 제외한다. 스테이지 카드에 설명과 계정, 모드별 최고 기록을 표시한다. 선택한 연습 또는 챌린지 모드로 진입하고 실전은 로그인 후 로비로 복귀한다. |
| 좌석 게임 주간 순위 | 21, 24 | 홈, 시작, 종료 화면은 같은 모드, 예매 흐름, 공연장의 `WEEK_KST`를 THIS WEEK로 표시한다. KST 월요일 0시부터 제출한 사용자별 최고 기록을 완료 라운드 내림차순, 누적 시간 오름차순, 사용자 ID 오름차순으로 정렬한다. 로그인한 회원의 `me`는 상위 목록 안팎에서 한 번만 강조한다. 시작과 종료는 같은 순위 응답을 쓴다. |
| 빠른 클릭 | 04, 05, 25 | [QC-03](CONTENT_SPEC.md#qc-03-시작-공지와-결과-분리)에 따라 입장 시 준비 공지를 열고 판 종료 뒤에만 최고 기록, 분포, 최근 기록을 표시한다. 3초 카운트다운, 오픈 경과와 조기 클릭 차이를 소수초로 표시한다. 시작 후 300ms 미만의 반복 입력 무시는 작성자 제안으로 사용자 확인 대기 중이다. 가상 순위와 0~20초 분포에서 범위 내 결과를 강조하고 서버 최고 기록 안내와 좌석 게임 링크를 제공한다. 조기 클릭은 기기와 계정별 최근 20판에 EARLY로 복원한다. 최고 기록, 순위, 업로드에서 제외하고 대기 중인 기록도 이때 재전송하지 않는다. |
| 좌석 게임 시작과 진행 | 17, 18, 19 | [연습 난이도 표](PRACTICE_GAME_SPEC.md#난이도-표)에 맞춰 작은 좌석표를 대체하고 라운드와 미리보기의 전체 좌석 수를 일치시킨다. 초기 모드, 단계, 공연장, 수용량, 최고 기록, 주간 순위, 레벨표를 보여 주고 로그인 후 선택을 복원한다. 라운드에서는 현재 설정에 따라 단계, 남은 시간, 회차, 구역과 다음 라운드 설정을 안내한다. 보안문자, 퍼즐, 좌석의 기한과 검증을 유지하고 예시, 범례, 잔여석, 선택 상태를 구분한다. |
| 좌석 게임 종료 | 20 | 종료 모달은 마지막 완료 라운드와 완료분 누적 시간으로 제출 기록을 보여 준다. 실패 위치와 실패한 판의 시간은 별도로 표시한다. 신규 최고 기록, 등록 결과와 후속 동작 세 가지를 제공한다. |

#### 실전 모의 티켓팅

| 화면 | 번호 | 표시와 동작 |
|---|---|---|
| 개인 로비 | 07 | 서버 옵션을 선택 칩으로 표시하고 잠긴 좌석 규모를 구별한다. 경쟁률, 난이도 배수와 보상 판수를 보여 준다. 포인트 조회 실패로 방 생성이나 활성 방 복귀를 막지 않는다. |
| 공연 상세 | 08, 09, 26 | 브리핑으로 방 정보, 경로, 포스터, 공연 속성과 개인 모드 참가 구성을 채운다. 단독판매는 `exclusiveSale`이 참일 때, 인터미션은 `intermissionMinutes` 값이 있을 때만 표시한다. 서버 시각 오차, 오픈 전후 상태, 관람일, 회차, 미션과 정보 탭 세 개로 좌석과 예매 순서를 안내한다. |
| 대기열 | 10, 22 | 밝은 팝업에 클릭 시간을 소수 둘째 자리 초로 표시하고 SSE와 대체 조회를 구분한다. 세션 복원과 READY 전환을 유지한다. 사용자 결정 Q18에 따라 입장 속도 표시는 제외한다. |
| 예매창 | 11, 12 | 남은 시간과 현재 단계를 보여 주고 시간이 끝나기 전에 예매 확정을 마치도록 안내한다. 시간이 끝나면 결과 보기와 공연 상세로 돌아가기를 제공한다. KST 날짜와 회차를 따로 선택하고 기존 보안문자 순서와 정답 검증을 유지한다. 구역, 좌석 범례, 선택 상태, 일반 1매 가격과 우측 요약을 확인한 뒤 기존 토큰으로 확정한다. [UIR-REAL-12](services/real.md#실전-예매-가능-시간과-만료-안내-uir-real-12) |
| 결과 | 13 | [UIR-REAL-14](services/real.md#실전-전용-색-테마-uir-real-14)의 실전 전용 색을 대기열·예매창과 함께 쓴다. 확보 여부와 좌석, 클릭 시간, 대기 순번, 총 소요 시간의 의미를 안내하고 실전 로비와 연습 홈으로 연결한다. 최초 대기 순번에서 내 앞 인원을 계산하고 저장된 최초 예상 대기 시간을 분·초로 표시한다. [UIR-REAL-13](services/real.md#실전-결과의-최초-대기-인원과-예상-대기-시간-uir-real-13) |
| 방별 지급 내역 | 23 | `pointsBySource`의 개인 성공(`REAL_PERSONAL`), 공용 성공(`REAL_PUBLIC_SUCCESS`), 공용 참여(`REAL_PUBLIC_JOIN`)와 방별 실전 합계 `pointsGranted`를 보여 준다. 지급액이 양수인 항목만 나열하며 이전 응답에 항목이 없으면 합계만 사용한다. 보관 정리 후에도 기록을 읽을 수 있어야 한다. 미지급이나 종료 전에는 0으로 표시하거나 숨긴다. 배수 도전은 실전 합계에서 제외한다. 등록 차감은 PLACED, LOST, WON에서 한 번만, 당첨 지급은 WON에서만 별도로 표시한다. 미등록 또는 기능 비활성 시 도전 내역을 숨긴다. |

#### 콘서트 모아보기

| 화면 | 번호 | 표시와 동작 |
|---|---|---|
| 준비 화면 | 14 | 외부 공연 기능이 꺼지면 목록을 요청하지 않고 기능 안내와 연습 홈 링크를 표시한다. |
| 추천과 목록 | 15, 16 | 추천 슬라이드에 KST 기준 일차, 기간, 장소와 유효한 예매 링크를 표시한다. 자동과 수동 이동을 지원하며 빈 캐러셀은 숨긴다. 목록은 페이지당 20건으로 정렬 기준, 출처, 포스터, 장소, 기간, 예매 링크를 제공한다. 미수집 출처, 로딩, 빈 결과와 실패 후 재시도를 구분한다. |
| 마지막 확인 | 28 | 목록 상단에 `lastSeenBySource`의 시각을 표시한다. 전체 탭은 값이 있는 모든 출처, 개별 탭은 해당 출처만 표시한다. 날짜와 페이지 필터로 목록이 비어도 시각을 유지하며 값이 없으면 숨긴다. |

---

## 미구현 기능 목록 (더미 처리)
> ⚠️ 아래 기능은 현재 더미로 처리됨. 추후 개발 필요.

관리자 Queue와 문의 route는 현재 fake 데이터 화면을 노출하지 않고 준비 중 화면을 표시한다. 해당 기능은 API 구현과 함께 활성화한다.

- 실제 결제 PG 연동 (현재: 더미 결제 확인 플로우)
- 소셜 로그인 (카카오 / 구글)
- 이메일 인증
- 비밀번호 찾기 / 재설정
- 콘서트 카테고리 / 필터 ([GENRE 명세](CONTENT_SPEC.md#genre--장르-카테고리필터))
- 문의 답변 기능 (현재: 작성만 가능, 상태 표시만)
- Push 알림 (대기 완료 시)

---

## 서비스 문서 업데이트 규칙

> 프론트엔드 기능을 구현할 때마다 해당 서비스 md 파일의 **구현 내역** 테이블을 반드시 업데이트한다.

```
기능 구현 완료
    │
    └─ docs/services/{서비스명}.md 열기
         └─ 구현 내역 테이블에 행 추가
              - 기능: 구현한 기능 이름
              - 구현 방식: 어떤 방식으로 구현했는지 (hook, context, SSE 등)
              - 파일 위치: 실제 소스 파일 경로
              - 비고: 더미 처리 여부, Phase 조건 등
```

**예시:**
| 기능 | 구현 방식 | 파일 위치 | 비고 |
|------|----------|----------|------|
| 로그인 | JWT 발급 후 Zustand 저장, axios interceptor 연동 | `src/api/auth.ts`, `src/store/authStore.ts` | |
| 토큰 자동 갱신 | axios response interceptor에서 401 감지 후 refresh | `src/api/axios.ts` | |

---

## TypeScript 타입 정의

> 서비스별로 분리된 파일을 참조할 것. 각 파일에는 타입 정의와 구현 내역이 함께 관리된다.

| 서비스 | 파일 | 주요 타입 |
|--------|------|----------|
| 인증 | `docs/services/auth.md` | `LoginRequest`, `LoginResponse`, `SignupRequest` |
| 사용자 | `docs/services/user.md` | `User`, `UpdateUserRequest` |
| 콘서트 | `docs/services/concert.md` | `Concert`, `Seat`, `SeatGrade`, `SeatStatus` |
| 예매 | `docs/services/booking.md` | `Booking`, `BookingRequest` |
| 대기열 | `docs/services/queue.md` | `QueueEnterRequest/Response`, `QueueStatus`, `QueueToken` |
| 문의 | `docs/services/inquiry.md` | `Inquiry`, `CreateInquiryRequest` |
| 관리자 | `docs/services/admin.md` | `QueueStats`, `QueueConfigUpdateRequest` |
| 연습 게임 | `docs/services/practice.md` | `RoundConfig`, `Venue`, `RoundResult` |
| 찜 | `docs/services/wishlist.md` | `WishlistToggle` |
| 공통 | `docs/services/common.md` | `ApiResponse<T>`, `PageResponse<T>` |

---

## 콘서트 등록 폼 입력 구조 (ADMIN)

- 콘서트 기본 정보와 함께 `seatPlans`를 섹션 단위로 입력한다.
- 섹션 입력 항목:
  - `section`
  - `grade` (`VIP` / `R` / `S` / `A`)
  - `price` (섹션 고정 가격)
  - `seatCount`
  - `seatsPerRow`
- `row`, `seat number`는 프론트 입력 항목에서 제외한다.
- 백엔드가 숫자 row 기준(`"1"`, `"2"`, `"3"` ...)으로 자동 생성한다.

---

## 같은 탭에서 예매와 대기열 진입

수정 전에는 `ConcertDetail`이 클릭 즉시 대기 팝업을 열었다. 팝업의 ‘트래픽 확인 중’ 화면은 입장 가능 여부와 혼잡 시 대기열 입장 응답을 기다렸다. UX-05~08은 입장 가능 여부 확인을 공연 상세에서 처리하고, 결과에 따라 같은 탭의 예매 화면이나 대기열로 이동하는 계약이다.

### 목표 흐름과 수락 기준

| ID | 상황 | 기대 동작 | 추가·수정할 테스트 |
| --- | --- | --- | --- |
| UX-05 | 로그인 후 예매 클릭, availability `200`과 `queueRequired: false` | 같은 탭의 `/booking-room/:concertId`에서 날짜 선택으로 이동한다. 팝업 0개, 대기열 입장 요청 0건이다. 비로그인 사용자는 기존 로그인 흐름으로 이동한다. | `ConcertDetail.test.tsx`의 ‘UX-05 일반 입장과 로그인’, `booking-room-queue.spec.ts`의 ‘UX-05 팝업 없는 날짜 선택’ |
| UX-06 | availability 응답 지연, 시간 초과 또는 오류 | 공연 상세에 머물며 조회 중에는 해당 버튼을 비활성화한다. 300ms 이상 지연될 때 버튼에 ‘입장 확인 중…’을 표시한다. 5초 안에 조회가 끝나지 않거나 네트워크 오류·5xx가 발생하면 상세에서 재시도를 안내하고 버튼을 다시 활성화한다. 유효하지 않은 성공 응답도 오류로 처리한다. 연타는 요청 1건으로 제한하며, 시간 초과나 공연 이동 후 도착한 응답은 화면을 전환하지 않는다. | `ConcertDetail.test.tsx`의 ‘UX-06 지연·시간 초과·실패·연타’, `booking-room-queue.spec.ts`의 ‘UX-06 상세에서 조회 대기와 재시도’ |
| UX-07 | 클릭한 공연의 availability `429` | 추가 클릭 없이 같은 탭의 `/queue/:concertId`로 이동하고 `POST /api/queue/enter`를 1회 시작한다. 이 전환에서는 availability를 다시 조회하지 않는다. 입장 응답 전에는 ‘대기열 입장 중’을, WAITING 응답 뒤에는 실제 순번을 표시한다. 입장 요청이 10초를 넘기거나 실패하면 대기열 화면에서 동일 `clientId`로 재시도할 수 있다. 서버가 준 `Retry-After`가 있으면 그 시간을 따른다. | `QueueWait.test.tsx`의 ‘UX-07 대기열 입장과 재시도’, `booking-room-queue.spec.ts`의 ‘UX-07 추가 클릭 없는 대기열 입장’ |
| UX-08 | 대기 세션 복귀, READY 또는 여러 탭에서 진입 | 같은 탭에서 READY 토큰을 받아 날짜 선택으로 이동한다. 최초 입장 응답이 READY인 경우도 처리한다. 최종 예매 요청에 `X-Queue-Token`을 전달한다. 새로고침·직접 진입 시 로그인과 해당 공연의 기존 세션을 확인한다. 세션이 있으면 기존 UUID/소유권을 복구하고, 확인된 세션이 없으면 공연 상세로 돌아간다. 다른 탭은 명시적 권한 이전 전까지 토큰을 발급받지 못한다. | `QueueWait.test.tsx`의 ‘UX-08 세션 복구와 READY 소유권’, `booking-room-queue.spec.ts`의 ‘UX-08 READY 토큰으로 예매’ 및 ‘UX-08 다중 탭 소유권’ |

availability의 5초는 클릭부터 판정까지의 사용자 대기 시간에 적용한다. 조회를 재시도할 때는 판정을 새로 받는다. 입장 요청의 응답을 잃어 재시도할 경우 서버의 동일 계정·공연 세션 재사용 계약을 따른다.

UX-08의 예매 권한 이전이나 새 대기열 시작에 실패하면 ‘다시 시도’는 실패한 작업을 재시도한다. 기존 순번을 포기하는 작업은 재시도할 때도 사용자 확인을 받는다. `QueueWait.test.tsx`의 ‘UX-08 retries the failed takeover action’과 ‘UX-08 reconfirms replacement on retry’에서 검증한다.

### 구현 범위와 검증 순서

1. 이 명세를 커밋하고, [테스트 정책](TEST_POLICY.md)에 따라 정상 입장 테스트의 기존 팝업 기대값을 바꾼다. AWS 원격에서 현재 코드가 새 수락 기준을 위반하는 테스트 이름과 실패 내용을 확인한 뒤 테스트 커밋을 남긴다.
2. `ConcertDetail`에서 기존 availability API를 호출한다. 백엔드는 공연 존재 여부 확인 후 Redis에서 공연별 active와 waiting을 한 스냅샷으로 읽는다. active가 정원에 이르거나 waiting이 있으면 `429`를 반환한다. 클라이언트의 판정 결과는 화면 전환에만 쓰며 실제 예매 시 서버의 입장 권한 검증을 적용한다. 지연 조사에서는 먼저 availability와 enter의 응답 시간을 각각 확인한다. availability가 늦는 표본이 있으면 공연 DB 조회와 Redis 조회 시간도 확인한다. [대기열 API](services/queue.md)
3. `QueueWait`에 같은 탭 진입과 기존 세션 복구를 연결한다. 클릭에서 받은 `429`는 해당 공연의 이번 전환에만 사용한다. 세션 복구는 기존 대기열 API와 탭별 `clientId`를 사용한다. READY 전달은 같은 탭 라우팅으로 연결하고 토큰을 URL에 넣지 않는다. 뒤로가기·공연 변경·재마운트 후 늦은 응답이 예매 화면을 열거나 대기열 입장을 중복 요청하지 않는지 확인한다.
4. AWS 원격에서 Vitest·Playwright·빌드를 실행한다. Playwright는 늦게 응답하는 availability와 대기열 입장을 각각 모킹한다. 날짜 선택, WAITING 순번, READY 후 브라우저가 보내는 예매 요청의 헤더와 팝업 0개를 확인한다. 변경 줄·분기 95% 및 모듈 기준선 비하락을 확인하고 결과를 [진행 현황](PROGRESS.md)과 [로드맵](ROADMAP.md)에 기록한다. 실제 서비스 부하는 별도 승인 범위다.

### AWS 격리 검증 결과

2026-11-29 운영 호스트와 분리한 서울 리전 Ubuntu EC2에서 Node 24.15.0으로 실행했다. 기준 소스는 `25075c7`이며, 최종 실행 전 프런트엔드 Git 트리가 `4ac2191`과 동일한지 확인했다.

| 단계 | 결과 |
| --- | --- |
| 기능 수정 전 `fc2b98b` | Vitest 267 통과·27 실패, Playwright 3 통과·4 실패. ‘UX-05 팝업 없는 날짜 선택’과 ‘UX-07 routes the 429 decision to this concert queue’ 등 새 기준의 실패를 확인했다. |
| 첫 수정 후 `74c37da` | Vitest 294, Playwright 7, 빌드 통과. 변경 분기 135/145로 95% gate 실패를 기록하고 회귀 테스트를 보강했다. |
| 권한 재시도 수정 전 `c39039b` | 권한 이전 재시도와 새 대기열 시작 재확인 테스트 2개 실패를 확인했다. |
| 최종 `4ac2191` | Vitest 310, Playwright 7, 프런트엔드 빌드 통과. 변경 줄 256/257, 분기 152/154, 모듈 기준선 비하락 통과. |

브라우저 검증은 availability와 대기열 enter를 계약 응답으로 모킹해 각 요청의 지연을 재현했다. 검증 후 임시 인스턴스 종료, 루트 디스크 및 보안 그룹 삭제를 확인했다. 실제 서비스의 원래 지연 원인과 DB·Redis 응답 시간은 이번 검증 범위 밖이며 앱 배포는 미실행이다.

## 이전 예매 플로우 기록 (새 창 방식)

아래는 과거 새 창 설계 기록이다. 이번 수정의 수락 기준은 위의 같은 탭 흐름을 따른다.

### 진입 방식
콘서트 상세 페이지(`/concerts/:id`)의 예매 버튼 클릭 시 새 브라우저 창을 열고,
그 안에서 대기 → 좌석 선택 → 결제까지 전체 예매 플로우를 처리한다.

```typescript
// 콘서트 상세 페이지 — 예매 버튼 핸들러
const handleBookingOpen = () => {
  // 반드시 클릭 이벤트 핸들러 내 동기 호출 (팝업 차단 방지)
  window.open(
    `/booking-room/${concertId}`,
    'booking_room',
    'width=560,height=820,resizable=no'
  );
};
```

### 새 창 라우트: `/booking-room/:concertId`
새 창은 이 단일 라우트에서 내부 step으로 화면을 전환한다.

```
[새 창 진입] /booking-room/:concertId
    │
    ▼
GET /api/concerts/:id/availability  (트래픽 여유 확인)
    │
    ├─ 여유 있음 ──→ step: SEAT_SELECT  (구역/좌석 선택 화면)
    │
    └─ 초과 (429) ──→ step: WAITING    (대기 화면)
                          │
                     READY 수신 시
                          │
                          ▼
                     step: SEAT_SELECT  (구역/좌석 선택 화면)
                          │
                          ▼
                     step: PAYMENT      (더미 결제 화면)
                          │
                          ▼
                     step: COMPLETE     (예매 완료 화면)
                          │
                     postMessage → 원래 창 갱신
                     window.close()
```

### Step 정의
| Step | 화면 | 설명 |
|------|------|------|
| `WAITING` | 대기창 | 순번/예상시간 표시, SSE 연결 |
| `SEAT_SELECT` | 구역 선택 → 좌석 선택 | SVG 시각적 좌석 맵 |
| `PAYMENT` | 결제 | 더미 결제 플로우 |
| `COMPLETE` | 완료 | 예매 번호 표시 후 창 닫기 |

### 동일 브라우저 다중 탭 정책

- 콘서트별 Queue UUID와 owner 정보는 브라우저 저장소로 동기화한다. 탭마다 고유한 `clientId`는 `sessionStorage`에, 공유 Queue 메타데이터는 `localStorage`에 둔다.
- `WAITING`에서는 모든 탭이 동일한 UUID의 상태를 보여 줄 수 있지만, 새 대기열을 만들지 않는다.
- `READY`에서는 owner 탭만 `getQueueToken()`과 예매 화면 전환을 수행한다. 다른 탭은 읽기 전용 “다른 탭에서 예매 진행 중” 화면을 표시한다.
- 탭 간 상태 이벤트는 `BroadcastChannel`로 전달한다. owner가 종료됐다고 추정해서 자동 전환하지 않으며, 사용자의 명시적 takeover 선택이 있을 때만 전환한다.
- 기존 순번/READY 권한을 포기하고 새 대기열로 이동하는 UI는 확인 모달을 통해서만 실행한다. 순번을 잃는다는 안내를 포함한다.

### E2E 검증

`frontend/e2e/booking-room-queue.spec.ts`는 실제 Vite 앱을 Chromium에서 실행한다. 백엔드 데이터 준비와 외부 인프라 변동을 분리하기 위해 HTTP 응답은 API 계약 형식으로 모킹하며, 아래 화면 전환과 헤더 전달을 검증한다.

- 입장 가능 응답이면 대기열 호출 없이 `SEAT_SELECT`로 진입한다.
- availability `429`이면 `enter → SSE READY → token → booking` 순서로 진행하고 예매 요청의 `X-Queue-Token`을 확인한다.
- Playwright 다중 페이지 시나리오로 같은 브라우저의 두 번째 탭이 READY여도 token을 발급하지 않는지 검증한다.

[`external-concerts.spec.ts`](../frontend/e2e/external-concerts.spec.ts)는 [AGG-19](CONCERT_AGGREGATOR_SPEC.md#10-frontend-출처별-조회-화면-agg-1419)의 실제 route 분기를 검증한다.
Playwright는 외부 공연 플래그 false인 Vite 서버(5173, 기존 예매 E2E 유지)와 true인 서버(5174)를 각각 기동한다.
잘못된 플래그의 기존 서버를 재사용하지 않으며, 두 경우 모두 `/external-concerts`로 직접 진입한다.
로컬에서 실행할 때는 5173과 5174 포트가 모두 비어 있어야 한다.
off에서는 준비 중·API 무호출, on에서는 Playwright routing으로 대체한 API 응답의 목록 표시를 검증한다.
PR CI의 UX browser journeys 실행 목록은 예매와 외부 공연 E2E 두 파일이다.

실행 명령은 `npm run build`, `npm run test:e2e`다. 이 테스트는 백엔드 실환경 부하 검증을 대체하지 않으며, 해당 범위는 k6 시나리오에서 다룬다.

### 원래 창 ↔ 새 창 통신
```typescript
// 새 창 — 예매 완료 시
window.opener?.postMessage({ type: 'BOOKING_COMPLETE', bookingId: 123 }, window.location.origin);
window.close();

// 원래 창 (콘서트 상세) — 수신 후 UI 갱신
window.addEventListener('message', (e) => {
  if (e.data.type === 'BOOKING_COMPLETE') {
    // 잔여석 수 갱신, 완료 토스트 표시 등
  }
});
```

---

## API 참조

> API 명세 (URL, Request/Response, 플로우)는 `docs/API_SPEC.md`를 참조할 것.
## UX 검증 보완 계약 (2026-11-18)

UX-01의 팝업 인계와 UX-02의 대기 창 진입은 당시 검증 기록이다. 이번 수정에서 예매 진입 검증은 UX-05~08을 따른다.

| ID | 수락 기준 | 테스트 |
| --- | --- | --- |
| UX-01 | 공연 상세에서 연 대기열 팝업의 동일 origin, 동일 source, 동일 공연 입장 메시지만 받아 본창을 예매 화면으로 전환한다. 차단된 팝업은 안내한다. | `ConcertDetail.test.tsx`, `e2e/booking-room-queue.spec.ts` |
| UX-02 | 입장 여유/READY는 본창의 날짜 선택으로 이동한다. WAITING은 owner만 토큰을 발급하며 최초 enter 응답이 READY여도 같은 처리를 한다. 만료/재입장/토큰 실패는 오류로 표시한다. | `QueueWait.test.tsx`, `e2e/booking-room-queue.spec.ts` |
| UX-03 | 날짜 선택, 실제 API 좌석 선택, 주문 동의, 모의 결제 동의를 거쳐 concertId/seatId와 입장 토큰으로 예매한다. 요청 실패는 완료로 전환하지 않는다. 카드 결제는 학습용이며 QR은 입장권이 아닌 예시임을 표시한다. | `BookingRoom.test.tsx`, `e2e/booking-room-queue.spec.ts` |
| UX-04 | 목록/상세/인증/프로필/예매내역은 API 성공, 빈 결과, 실패와 사용자 입력 경계를 검증한다. 공통 헤더는 역할/기능 flag와 테마/모바일 메뉴를 따른다. | 페이지별 Vitest 테스트 |

실행은 TEST_TOOLING_SPEC의 원격 Ubuntu CI 경로를 사용한다. 기존 앱 서버와 실제 결제/서비스 부하는 사용하지 않는다.

빠른 클릭의 예매 대기 화면과 시각 기준은 [QC-01](CONTENT_SPEC.md#qc-01-공연-예매-대기-연습)을 따른다.

QC-01 좁은 화면 보완. 360px 미만에서는 헤더 시계의 제목과 값을 두 줄로 배치해 320px에서도 동기화 실패 문구와 메뉴를 함께 표시한다. [ServerClock.test.tsx](../frontend/src/components/ServerClock.test.tsx)의 `QC-01 stacks the header clock on narrow screens`과 브라우저에서 확인한다.

[QC-02](CONTENT_SPEC.md#qc-02-예매처별-빠른-클릭)는 빠른 클릭의 사이트와 공연 선택, 준비 안내을 정의한다.

[QC-04](CONTENT_SPEC.md#qc-04-한-장씩-읽는-예매-안내)는 예매 공지의 ‘확인했어요’, ‘이전’ 이동과 공식 화면 인용 범위를 정의한다.

[QC-05](CONTENT_SPEC.md#qc-05-예매처별-대기와-모의-예매)는 빠른 클릭의 가상 대기열과 실전 모드의 서버 대기열을 구분하고, 예매처별 화면과 모의 결제 범위를 정의한다.

[QC-06](CONTENT_SPEC.md#qc-06-공연장과-좌석-경쟁)은 빠른 클릭의 네 가지 예매 유형과 모의 좌석 경쟁, 기록 복귀를 정의한다.

[QC-07](CONTENT_SPEC.md#qc-07-예매처처럼-보이는-연습-화면)은 빠른 클릭의 예매처별 화면과 공지, 게임 표현 범위를, [QC-08](CONTENT_SPEC.md#qc-08-실제-좌석-수로-고르는-좌석)은 공연장 좌석 수와 구역별 좌석 선택을 정의한다.
