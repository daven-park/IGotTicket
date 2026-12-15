# UIR 목업 대비 구현 차이 분석 (2026-12-15)

Claude Design 목업 「IGoTTicket 개정안 UI」(아트보드 13개)와 develop `71b37ad`의 구현을 요소 단위로 대조한 원본이다. Codex 작업자(gpt-6.2-sol)가 읽기 전용으로 작성했고 조율자가 검토했다. 기준과 결정은 [UI 개편 계획 P10](../../UI_RESTRUCTURE_PLAN.md#p10-목업-정합-프론트-core-game-진행-중)을 따른다.


## 먼저 확인할 질문

- **랭킹 기간** — 홈의 `THIS WEEK`는 좌석 게임 두 랭킹을 현재 API의 UTC 월요일 기준으로 조회하라는 뜻인가요, KST 주간의 해당 주 최고 기록을 새로 정의하라는 뜻인가요? 직전 공용 회차에는 주간 문구를 적용할지 함께 확인이 필요합니다. 결정 Q03.
- **실전 미션과 실패** — 결과의 2/2가 실제로 고른 회차와 최종 확보 좌석을 뜻하나요, 오답과 재시도를 포함한 행동 채점을 뜻하나요? 선점 충돌 한 번으로 종료하는지도 확인이 필요합니다. 결정 Q12~Q14.
- **집계 문구** — 홈의 TODAY, 콘서트의 마지막 수집, 결과의 정산 전후 잔액은 각각 무엇을 기준으로 표시할까요? 결정 Q02, Q15, Q17.
- **활성화** — P6 공용 회차와 P8 배수 도전은 각각 어떤 환경에서 켤까요? P8은 기존 법적 검토 및 사용자 승인 조건을 따릅니다. 외부 콘서트 ON 화면의 구현은 로컬 검증 기준이며 배포 활성화는 별도 결정입니다. 결정 Q01, Q04, Q16.

- **조작과 콘텐츠** — 조기 클릭 기록의 보존(Q05), 이후 공용 회차의 확정 범위(Q06), 단독판매, 인터미션 설정(Q07), 대기 복귀(Q08), 라운드 즉시 제출과 단계 이동(Q09), 실패 라운드 포함 및 저장 시점(Q10~Q11)은 아래 결정표에 선택지를 적었습니다.

위 질문이 걸린 기능의 수치, 집계 의미, 노출 조건은 결정 전 확정하지 않습니다. 확정된 계약으로 판단할 수 있는 항목은 아래에 정리했습니다.

## 기준과 배포 캡처

- 코드 기준은 `HEAD`와 로컬 `origin/develop`이 가리키는 `71b37ad`입니다. 비교 기준은 `mockups/canvas.json`의 순서와 설명, 각 HTML 본문과 `renderVals`의 상태입니다. 같은 데이터와 동작을 공유하는 반복 행, 좌석, 칩은 한 항목으로 셌습니다.
- 경로 표기에서 `F/`는 `frontend/src/`, `J/`는 `backend/src/main/java/com/ticketing/backend/domain/`, `M/`은 `backend/src/main/resources/db/migration/`입니다. `없음` 옆 근거는 해당 기능을 확인한 인접 코드입니다. A는 현 계약으로 구현 가능, B는 스키마와 제품 규칙을 유지하는 서버 변경, C는 결정 또는 활성화 필요, SAME은 확인한 구현 일치입니다. `SAME-when-flag-on`은 C로 집계합니다.
- `desktop-home`, `mobile-home`, `login-02`/03은 스테이지 우선, 짧은 카드, 두 빈 좌석 게임 랭킹판을 보여 줍니다. `desktop-practice`와 `mobile-practice`는 기존 가운데 정렬 설정, `desktop-quick-click`, `mobile-quick-click`, `login-10`은 시작 전 상태와 최고 기록만 확인됩니다.
- 비로그인 `desktop/mobile-concerts`, `desktop/mobile-real`, `desktop/mobile-pet`은 로그인 페이지로 이동합니다. `login-05`는 개인 로비의 셀렉트, 비활성 대형 좌석 옵션, 경쟁률을 보여 줍니다. `login-08`은 외부 수집 OFF 안내입니다. `login-01/03/04/06/07/09`는 로그인, 사용자 메뉴, 펫 입양 전후, 마이페이지, 예매내역을 확인하는 보조 자료입니다. 캡처의 계정 값은 보고서에 옮기지 않았습니다.
- 상세, 대기열, 예매창, 결과, 좌석 게임 진행과 종료, 외부 목록 ON 상태는 제공 캡처에서 확인할 수 없어 소스 흐름을 추적했습니다. `docs/PROGRESS.md:3`의 배포 기록은 `96db8d7`을 가리킵니다. 캡처의 패턴과 기준 코드의 대조는 했으며 배포 이미지 SHA와 현행 런타임은 직접 조회하지 않았습니다.
- 계약 문서는 `docs/UI_RESTRUCTURE_PLAN.md`의 D-1~D-19와 수락 기준, `docs/FRONTEND_SPEC.md:61`, `docs/API_SPEC.md:250,289,302,402,466`, `docs/DB_SPEC.md:42,79,115,135,174`, `docs/services/{real,queue,practice,points,pet}.md`를 대조했습니다. 배포 선언에서 game과 core 경로가 분리되며 GKE 외부 공연 읽기는 core를 가리킵니다. `deploy/gke-test/render.py:112`, `scripts/edge/caddy.py:44`.
- D-15 게임/사이트 톤, D-18 대형 좌석 잠금, D-19 일반 예매 구조, UIR-CLICK-03의 3초, UIR-CLICK-04 공개 랭킹 금지, UIR-02 사용자 메뉴를 우선합니다. 예시의 이름, 포인트, 날짜, 랭킹 숫자는 동적 값으로 대조했습니다. 목업 조작용 링크와 임의 단계 건너뛰기는 각 표에 표시했습니다.

## 1. Main — 연습 홈

| # | 목업 요소 | 현재 구현 (file:line or "없음") | 분류 | 필요한 데이터/API | 비고 |
| --- | --- | --- | --- | --- | --- |
| 1 | 게임 톤과 픽셀/각진 패널 | F/pages/PracticeHome.tsx:22,109 | SAME | 기존 색상과 폰트 | 게임 톤은 적용됨 |
| 2 | 상단 PLAYER 이름, POINT 잔액 | F/components/Layout.tsx:29,159, F/pages/PracticeHome.tsx:105 | A | 로그인 사용자, GET /api/points/me balance | 홈 띠에는 없음. UIR-MK-01 |
| 3 | 상단 TODAY +P | 없음, J/point/dto/PointsSummary.java:3 | C | 원장의 KST 당일 합계 정의 | 합산 범위 Q02 |
| 4 | 상단 NEXT ROUND 시각과 남은 시간 | 없음, F/features/real/round/PublicRoundCard.tsx:68 | C | GET /api/real/rounds/next, /api/time | Q01. 로비만 플래그 켜지면 표시. 홈 띠는 별도 구현 |
| 5 | HIGH SCORES가 스테이지보다 상단, 제목/부제/색상, 메달색, 랭킹 규칙 | F/pages/PracticeHome.tsx:52,112,145 | A | 현재 랭킹 응답 | UIR-MK-02 |
| 6 | 챌린지/공연장별 연습 TOP 5와 흐름, 공연장 라벨 | F/pages/PracticeHome.tsx:17,38,59 | A | GET /api/practice/ranking | basic 및 기본 공연장으로 이미 조회. NOL/KSPO 예시값 고정 금지. UIR-MK-02 |
| 7 | THIS WEEK 표시와 기간 적용 | F/api/practice.ts:43, J/practice/service/PracticeQueryService.java:45,61 | C | 기존 period=WEEKLY 또는 새 주간 정의 | 현재 홈은 ALL. Q03 |
| 8 | 두 좌석 게임 판의 빨간 내 순위 행, TOP 밖 포함 | 없음, F/pages/PracticeHome.tsx:38,69, J/practice/dto/PracticeRankingResponse.java:6 | B | 인증 사용자 기준 `me` 및 상위 행 식별 | API에는 nickname과 top만 존재. UIR-MK-21 |
| 9 | REAL ROUND 지난 회차 상위/내 기록 | F/pages/PracticeHome.tsx:84,149 | C | GET /api/real/rounds/last/ranking | Q01. 플래그 켜지면 표시, TOP 목록 SAME-when-flag-on. 현재 시각 표제, `me` 강조는 미연결 |
| 10 | 빠른 클릭 공개 랭킹 없음 | J/practice/dto/PracticeRankingQuery.java:6,13 | SAME | 로컬 내 기록 | 목업의 안내 문장 추가는 5행 작업에서 처리 |
| 11 | STAGE SELECT 제목, 01~04 번호와 클릭 링크, 실전 로그인 안내/복귀 | F/pages/PracticeHome.tsx:10,112,124 | SAME | 기존 라우트와 로그인 | 두 좌석 게임 링크는 현재 같은 기본 설정으로 진입 |
| 12 | 스테이지 영문/한글 이름, 설명, PLAY/ENTER, 익명 가능 안내 및 색 테두리 순서 | F/pages/PracticeHome.tsx:10,116 | A | 정적 문구와 기존 라우트 | 목업 배색/밀도, 연습/챌린지 각각 초기 모드 전달. UIR-MK-03 |
| 13 | 세 연습 카드 BEST | 없음, F/features/practice/quickClickRecords.ts:24, F/api/practice.ts:50 | A | 계정별 빠른 클릭 기록, 좌석 게임 로컬 키와 내 기록 | 같은 랭킹 스코프 표기. 빈 값 분리. UIR-MK-03 |
| 14 | 실전 카드 NEXT | 없음, F/pages/PracticeHome.tsx:14,137 | C | next API 및 서버 시계 | Q01. 플래그 켜지면 표시하도록 홈 연결 필요 |
| 15 | DAILY QUEST 챌린지 포인트와 개인 모드 보상 판수, 리셋과 칸형 진행 | 없음, J/point/dto/PointsSummary.java:5 | A | GET /api/points/me `today` | KST 자정, 포인트 지급 판수. UIR-MK-01 |
| 16 | DAILY QUEST 배수 도전 사용량 | 없음, J/point/dto/PointsSummary.java:5, J/point/service/PointsService.java:114 | C | today.betsPlaced/betCap과 기능 가용 여부 | Q04. 플래그 켜지면 표시하도록 홈 연결 필요 |
| 17 | 하단 공용 회차 카드, 공연/장소/흐름/좌석/정원/실제 참가/남은 시간/입장 | 없음, F/features/real/round/PublicRoundCard.tsx:68 | C | next, join, /api/time | Q01. 로비는 플래그 켜지면 표시, 홈 배너는 미구현 |
| 18 | 게임 톤 하단 브랜드 및 실제 예매 안내 | 없음, F/components/Layout.tsx:295 | A | 정적 문구 | 홈 전용. UIR-MK-03 |

## 2. QuickClick — 빠른 클릭

| # | 목업 요소 | 현재 구현 (file:line or "없음") | 분류 | 필요한 데이터/API | 비고 |
| --- | --- | --- | --- | --- | --- |
| 1 | 빨간 픽셀 타이틀, 원리 안내, 제목 옆 BEST | F/pages/QuickClick.tsx:127,136,191 | A | 로컬 best와 N | 시작 CTA 유지. UIR-MK-04 |
| 2 | 카운트다운 OPEN IN 및 초 이하 타이머, 열리면 OPEN! 및 경과 표시 | F/pages/QuickClick.tsx:100,158 | A | 판의 openAt, 고정 offset | 현 정수 초/오픈 문구를 바꿈. 3초 계약 유지, 목업 5초 예시 제외. UIR-MK-04 |
| 3 | 오픈 전 회색 버튼의 조기 클릭 실패, 오픈 후 활성, 다시 하기 | F/pages/QuickClick.tsx:72,122,161,185 | SAME | 판 상태 | 실패와 재시작 동작 일치 |
| 4 | TOO EARLY와 몇 초 빨랐는지 | F/pages/QuickClick.tsx:76,169 | A | 이벤트와 openAt 차이 | 현 실패 문구에 해당 판 차이를 추가. UIR-MK-04 |
| 5 | TIME, RANK, TOP%, ms 기반 표시, 참여자 안내 | F/pages/QuickClick.tsx:130,175, F/features/practice/clickRank.ts:1 | A | 현재 계산 결과 | 계산/정밀도는 일치, 타이포와 결과 배치 차이. UIR-MK-04 |
| 6 | CLICK MAP 0–20s, 분포 막대와 내 구간 강조, 설명 | 없음, F/features/practice/clickRank.ts:1 | A | D-5의 W, τ, 가상 인원, 결과 ms | 0~20초 그래프는 표시 범위. 범위 밖을 마지막 구간으로 오인시키지 않음. UIR-MK-05 |
| 7 | RECENT 목록의 최근 시간과 판별 순위 | 없음, F/features/practice/quickClickRecords.ts:4,24 | A | 현 계정별 최근 20개, clickRank | 읽기만 추가하고 timeout 표기 구분. UIR-MK-05 |
| 8 | RECENT에 EARLY도 다음 방문 때 기록 | 없음, F/pages/QuickClick.tsx:76,88 | C | 로컬 기록의 조기 클릭 결과 타입 | 최근 목록을 얼마나 유지할지 Q05 |
| 9 | 로그인 저장 안내/공개 랭킹 없음 | F/pages/QuickClick.tsx:47,86,180, J/practice/dto/PracticeRankingQuery.java:6 | A | 현재 계정별 저장 조건 | 로그인도 유효한 최고 기록만 서버에 전송한다고 명시. UIR-MK-05 |
| 10 | 좌석 게임으로 CTA | 없음, F/pages/QuickClick.tsx:191 | A | /practice | UIR-MK-05 |

## 3. Nav — 공통 내비바

| # | 목업 요소 | 현재 구현 (file:line or "없음") | 분류 | 필요한 데이터/API | 비고 |
| --- | --- | --- | --- | --- | --- |
| 1 | 흰 헤더, 검정/빨강 로고, 홈 링크 | F/components/Layout.tsx:108,110 | SAME | / | 수평 배치는 2행 |
| 2 | 주 메뉴 순서, 가운데 정렬, 활성 강조 및 연습 홈 링크 | F/components/Layout.tsx:86,99,123,242 | A | 현재 경로, / | 순서와 표시 위치는 일치. 목업은 홈 연결, 구현은 /practice 링크이며 /에서 비활성. UIR-MK-06 |
| 3 | 서버 시간 라벨, ms 숫자, 우측 검정 박스 | F/components/Layout.tsx:141, F/components/ServerClock.tsx:1 | A | GET /api/time, 기존 offset | 기존 KST 시계 및 실패/모바일 보존, 라벨/박스 시각 조정. UIR-MK-06 |
| 4 | 로그인/회원가입 버튼 | F/components/Layout.tsx:189,195,265 | SAME | 인증 라우트 | 모바일 메뉴 포함 |
| 5 | 로그인 시 잔액과 이름, 펼침 화살표 | F/components/Layout.tsx:29,147,159 | SAME | GET /api/points/me, 인증 사용자 | 별도 고정 예시값 없음 |
| 6 | 사용자 메뉴 운영 계약 | F/components/Layout.tsx:88,164,250 | SAME | 기능 플래그, 사용자 권한 | 목업 닫힌 상태. 예매내역, 마이페이지, 내 펫, 조건부 문의/관리자, 로그아웃. 다른 예매처 제거 결정 유지 |
| 7 | 공통 테마와 모바일 조작 | F/components/Layout.tsx:203,214,221 | SAME | 기존 테마 및 상태 | PC 목업에 생략된 컨트롤은 기존 접근성 계약 유지 |

## 4. RealLobby — 실전 로비

| # | 목업 요소 | 현재 구현 (file:line or "없음") | 분류 | 필요한 데이터/API | 비고 |
| --- | --- | --- | --- | --- | --- |
| 1 | 홈 경로, 제목, 설명, 라이트 사이트 폭과 패널 | F/pages/RealLobby.tsx:32 | A | 기존 라우트, 정적 설명 | UIR-MK-07 |
| 2 | 오늘 보상받은 개인 모드 n/상한 | 없음, J/point/dto/PointsSummary.java:5 | A | GET /api/points/me today | 성공해 개인 보상을 받은 판. UIR-MK-07 |
| 3 | 개인 모드 설명, 지금 시작, 방 30분 | F/pages/RealLobby.tsx:37, J/real/service/RealRoomService.java:75 | A | 기존 방 수명 계약, 템플릿 | UIR-MK-07 |
| 4 | 공연장, 봇 수, 대기 시간 선택 칩, 선택 강조 | F/pages/RealLobby.tsx:63,97,125 | A | GET /api/real/templates | venue 라벨과 templateId 유지, 기본 5분. UIR-MK-07 |
| 5 | 300/500/1,000석 선택, 대형 3/5/10천 비활성/툴팁 | F/pages/RealLobby.tsx:105,123, J/real/service/RealRoomService.java:70,75 | A | seatOptions.available | 제한 계약은 일치. 칩과 비활성 안내 스타일만. UIR-MK-07 |
| 6 | 경쟁률/난이도 배수 | F/pages/RealLobby.tsx:70,139, J/point/service/PointsService.java:83 | A | seats, bots, 현 지급식 | 표시는 정수 경쟁률과 서버와 동일한 내림, 상한 배수. UIR-MK-07 |
| 7 | 배수 도전 가능/기본 난이도 미만 | 없음, F/features/real/bet/BetBox.tsx:46,49 | C | P8 가용성, seats ≤500, bots ≥1,000 | Q04. 플래그 켜지면 표시하도록 로비 연결 필요 |
| 8 | 방 만들고 공연 상세, 이미 진행 방 복귀 | F/pages/RealLobby.tsx:40,72,144 | SAME | POST /api/real/rooms, active | 라벨/스타일은 1행 |
| 9 | 검정 공용 패널, 다음 오픈, 공연, 장소, 흐름, 좌석, 정원, 실제 인원, 입장 | F/pages/RealLobby.tsx:54, F/features/real/round/PublicRoundCard.tsx:68 | C | next, join, /api/time | Q01. 플래그 켜지면 표시, 내용과 입장 SAME-when-flag-on. 공용 모드 고정 표제와 주기 문구, 세부 스타일 차이 |
| 10 | 이후 회차 두 줄, 시간, 공연, 공연장, 흐름 | 없음, J/real/service/RealRoundService.java:44, J/real/service/RealRoundLifecycle.java:45 | C | P6, 차후 회차 목록 읽기 계약 | Q01/Q06. 플래그 켜지면 표시할 후속 개발. 생성 확정/예정 구분 필요 |

## 5. Briefing — 공연 상세와 오픈 전 대기

| # | 목업 요소 | 현재 구현 (file:line or "없음") | 분류 | 필요한 데이터/API | 비고 |
| --- | --- | --- | --- | --- | --- |
| 1 | 검정 방 띠, 모드/방/시간, 봇 수와 로비 나가기, 브레드크럼 | F/pages/RealDetail.tsx:106,115 | A | roomId/expiresAt, 개인 competitors−1, /real | 공용 실인원은 별도 15행. UIR-MK-08 |
| 2 | 단독판매 배지 | 없음, F/pages/RealDetail.tsx:120, J/real/dto/RealTemplate.java:5 | C | 가상 단독판매 의미와 소스 | Q07 |
| 3 | 티켓 오픈 배지, 공연 제목, 아티스트, 포스터/캡션 | F/pages/RealDetail.tsx:120,178 | A | title, artist, imageUrl 또는 가상 포스터 fallback, 회차와 venue | UIR-MK-08 |
| 4 | 공연 정보 표, 장소, 기간, 공연시간/인터미션, 연령 | F/pages/RealDetail.tsx:168 | A | 장소/회차, 현재 150분 및 8세 안내 | 현재 고정 정보의 스타일 적용. 인터미션 안내의 사실값은 별도 5행. UIR-MK-08 |
| 5 | 인터미션 없음, 공연별 관람 정책 | 없음, J/real/dto/RealTemplate.java:5, F/pages/RealDetail.tsx:171 | C | 실제 가상 템플릿별 정책의 필요 여부 | Q07 |
| 6 | 등급 색/가격, 흐름, 좌석/경쟁 및 봇/사람 구분 | F/pages/RealDetail.tsx:15,173, J/real/dto/RealRoomResponse.java:17, J/real/service/RealRoomService.java:181 | A | 기존 연습 가격, flow, seats, 개인 competitors | 공용 분리 수치는 15행. D-19에 따라 일반화한 흐름 이름 사용. UIR-MK-08 |
| 7 | 3개 탭과 공연정보의 오픈 시각, 1인1매, 단계 칩, 회차 목록 | F/pages/RealDetail.tsx:202,220,234 | A | openAt, rounds, flow | 실제 단계 순서 및 결제 없음과 일치. UIR-MK-09 |
| 8 | 무대 포함 배치도, 등급 범례, 안내 탭의 대기열, 보안문자, 봇, 선점, 확정 안내 | F/pages/RealDetail.tsx:225,234 | A | 기존 구역 카탈로그, flow | 사이트 톤과 실제 단계 반영. UIR-MK-09 |
| 9 | 서버 시계/오차 보정, mm:ss.SSS, 오픈 후 경과, 진행 중 | F/pages/RealDetail.tsx:49,258,265 | A | /api/time offset, now, openAt | 오픈 후 현재 0에서 고정. UIR-MK-09 |
| 10 | 관람일 달력, 유효일만 선택, 선택 회차와 판매 전 상태 | F/pages/RealDetail.tsx:256,277, F/features/real/RoundCalendar.tsx:1 | A | rounds, openAt | 판매 전 상태와 월/요일 스타일. 실시간 잔여석과 혼동 금지. UIR-MK-09 |
| 11 | 오픈 전 예매 버튼 비활성, 오픈 클릭→대기열 | F/pages/RealDetail.tsx:76,82,280 | SAME | /api/queue/enter | 서버 경계와 실패 처리 있음. 데모 스킵은 목업 조작용 |
| 12 | 미션 회차/목표 및 대체 구역, 예매창에서는 숨김 안내 | F/pages/RealDetail.tsx:144, F/pages/RealBooking.tsx:214 | A | targetRound/targetZone/fallbackZone | 기존 노출과 숨김 동작은 일치, 안내와 등급 라벨 추가. UIR-MK-09 |
| 13 | 배수 도전의 보유, 최대, 금액 칩/입력, 목표, 지급/손실, 기한 | F/pages/RealDetail.tsx:155, F/features/real/bet/BetBox.tsx:46,102 | C | P8 GET/POST /api/real/rooms/:id/bet, /api/points/me | Q04. 플래그 켜지면 표시, 구성/계산/제출 SAME-when-flag-on. 최대값 강조와 배치 차이. 목업에는 제출이 생략되어 있으나 현 UIR-BET-01 제출 유지 |
| 14 | 공용 상세 모드와 진입 | F/pages/RealDetail.tsx:22,108, J/real/service/RealRoomService.java:108 | C | P6 방 상세 및 참가 | Q01. 플래그 켜지면 표시, SAME-when-flag-on |
| 15 | 공용 상세의 실제/봇 인원 분리 표기 | 없음, J/real/dto/RealRoomResponse.java:17, J/real/dto/RealPublicRound.java:5 | C | 공용 방 응답의 joined/bot 집계 | Q01. 플래그 켜지면 표시하도록 상세 연동 필요. next로 다른 방의 수치를 대신할 수 없음 |

## 6. Queue — 대기열 팝업

| # | 목업 요소 | 현재 구현 (file:line or "없음") | 분류 | 필요한 데이터/API | 비고 |
| --- | --- | --- | --- | --- | --- |
| 1 | 공연 상세 배경+딤, 흰 팝업, 검정 헤더와 다크 토글, 타이틀 | F/pages/QueueWait.tsx:284,292,380 | A | room.briefing, 기존 테마 토글 | 라이트 기본/다크 전환은 일치. 배경이 현재 축약된 공연 정보이며 실제 상세와 모양 차이. UIR-MK-10 |
| 2 | 공연명, 대기 순번, 앞/뒤 인원, 진행 막대 | F/pages/QueueWait.tsx:277,303,320 | SAME | position, totalWaiting | 실시간 값과 진행 막대 있음 |
| 3 | 예상 대기, 내 클릭 소수초, 3칸 요약 | F/pages/QueueWait.tsx:339, F/pages/RealQueue.tsx:22 | A | estimatedWaitSeconds, result.clickMs | 입장 속도 외 기존 데이터. UIR-MK-10 |
| 4 | 초당 입장 속도 | 없음, J/queue/service/QueueLimits.java:19,38, J/queue/dto/QueueStatusResponse.java:7 | B | 현재 정책의 `admissionRatePerSecond` 필드 | 200은 현재 기본 설정. 예상대기로 역산 금지. UIR-MK-22 |
| 5 | 새로고침/창 닫기 주의 문구 | F/pages/QueueWait.tsx:352,121,182 | A | 현재 세션 복원 계약 | 문구는 일치하나 같은 탭 복원 경로도 있음. 동작에 맞춰 문구를 한정. 강제 순번 변경은 Q08. UIR-MK-10 |
| 6 | 순서 도달 자동 예매창 | F/pages/QueueWait.tsx:86,102,225,354 | SAME | READY, queue admission | 별도 데모 링크는 도구용 |
| 7 | 개인 모드 사람과 봇 수, 실시간 연결 표시 | F/pages/QueueWait.tsx:356, F/hooks/useQueueSSE.ts:21,44,56 | A | 이미 동작하는 SSE/폴링 상태와 briefing | 실제 SSE 수신 후 또는 대체 조회 중 등 정확한 상태를 훅에서 전달. UIR-MK-10 |
| 8 | 공용 모드 실제와 봇 수 | F/pages/RealQueue.tsx:22,38, F/pages/QueueWait.tsx:358 | C | P6, 기존 결과의 realCount/botCount | Q01. 플래그 켜지면 표시되는 현재 하단은 개인 값으로 고정, 공용 값 연결 필요 |

## 7. Booking — 단계형 예매창

| # | 목업 요소 | 현재 구현 (file:line or "없음") | 분류 | 필요한 데이터/API | 비고 |
| --- | --- | --- | --- | --- | --- |
| 1 | 창 레이아웃, 타이틀, 남은 시간, 빨간 사이트 톤, 단계 완료/현재/예정 | F/pages/RealBooking.tsx:81,181,192 | A | admission.expiresAt, /api/time, step | 현재 인디고 강조, 이전 완료 표시 없음. UIR-MK-11 |
| 2 | 관람일 달력, 유효 날짜, 회차 별도 선택, 미선택 상태 | F/features/real/booking/RoundPicker.tsx:5,7,25,36, F/pages/RealBooking.tsx:120,138 | A | briefing.rounds.startsAt | 현재 달력이 2027년 1월 고정. 날짜 버튼과 회차 버튼이 같은 선택 값을 바꾼다. KST 날짜 그룹과 선택 분리, 기존 타깃 회차 검증 유지. UIR-MK-11 |
| 3 | 보안문자 팝업, 입력/오류/제출 | F/features/real/booking/Captcha.tsx:4,11,28, F/pages/RealBooking.tsx:84,297 | A | 기존 로컬 검증, flow | 디자인 차이만. 목업 KXRT 고정과 네 자리 예시는 제외. 멜론 구역 먼저 유지. 보안문자는 연습 UI. UIR-MK-11 |
| 4 | 구역 미니맵, 무대/등급 칩, 구역 잔여, 매진 비활성 | F/features/real/booking/SeatMaps.tsx:11 | A | GET /api/concerts/:id/seats, 현재 zone | 수치와 배치는 API와 실제 구역을 따름. UIR-MK-12 |
| 5 | 구역 돌아가기, 무대 방향, 행 번호, 빈/판매됨/선택, 선택 토글/범례 | F/features/real/booking/SeatMaps.tsx:34,52,66 | A | seat.section/row/number/status/grade | 시각 배치/범례/토글 확인, 좌석 갱신 유지. UIR-MK-12 |
| 6 | 가격 권종/가격/매수, 일반 1매, 결제 없음 | F/pages/RealBooking.tsx:233 | A | seat.price, seat.grade | 세 열 표와 표시용 문구. 1매 계약 유지. UIR-MK-12 |
| 7 | 확인 화면 공연, 일시, 좌석, 표시 가격, 확정 안내 | F/pages/RealBooking.tsx:244 | A | briefing, round, seat | 공연명/확정 안내 본문에도 표기. UIR-MK-12 |
| 8 | 오른쪽 포스터/공연, 장소/등급, 가격, 잔여/선택 요약 | F/pages/RealBooking.tsx:257,268 | A | briefing.imageUrl, seats.grade/price/status, round | 재고 응답 전에는 모르는 수량을 0으로 표시하지 않음. UIR-MK-12 |
| 9 | 이전/다음/확정, 단계 진입 제어, 성공 결과 이동 | F/pages/RealBooking.tsx:127,138,152,283 | SAME | POST /api/bookings 및 admission | 단계별 문구는 1행. 실제 확정 응답 후 이동 |
| 10 | 미션 비공개, 실전 포스터 퍼즐 생략 | F/pages/RealBooking.tsx:192,212,233 | SAME | 기존 계약 | D-19. Result 목업의 퍼즐 행은 8번 표 참고 |
| 11 | 공용 사용자 예매창 | F/pages/RealBooking.tsx:42,158, J/real/service/RealRoomService.java:146 | C | P6 및 기존 큐/좌석/예매 | Q01. 플래그 켜지면 표시, 참가 후 SAME-when-flag-on |

## 8. Result — 실전 결과

| # | 목업 요소 | 현재 구현 (file:line or "없음") | 분류 | 필요한 데이터/API | 비고 |
| --- | --- | --- | --- | --- | --- |
| 1 | 상단 성공/좌석 미확보 배너, 확보 좌석 강조, 본문 사이트 톤 | F/pages/RealResult.tsx:10,38,56 | A | outcome, seat | 매진과 미완료 원인 문구는 보존. UIR-MK-13 |
| 2 | 공용 모드/회차 제목과 확보 좌석의 관람일/회차 | F/pages/RealResult.tsx:66, F/features/real/round/PublicResultRanking.tsx:12,25 | C | P6, GET /api/real/rooms/:id 결과와 브리핑 | Q01. 플래그 켜지면 랭킹에 회차 시각 표시. 공용 결과 헤더는 미구현. 관람일은 성공한 방의 targetRound와 rounds로 조회 가능 |
| 3 | 다음 회차 입장/연습 홈 CTA | F/pages/RealResult.tsx:81 | A | /real, / | 로비의 기존 공용 입장으로 이어지는 링크, 공용 OFF이면 실전 로비 표현. UIR-MK-13 |
| 4 | 공용 회차 랭킹, 참가/확보 인원, 열/내 줄, 정렬 룰과 봇 제외 | F/pages/RealResult.tsx:66, F/features/real/round/PublicResultRanking.tsx:24, J/real/service/RealRoundService.java:80 | C | P6, round ranking | Q01. 플래그 켜지면 표시, 집계/TOP5/내 줄 SAME-when-flag-on. 표 스타일/룰 문구 차이 |
| 5 | 월간 배수 도전, 성공 횟수, 수익, 월, 순위, 집계 규칙 | F/features/real/bet/PublicBetRankings.tsx:6,26, J/point/service/PointsService.java:122 | C | P6+P8, GET /api/points/bets/monthly | Q01/Q04. 플래그 켜지면 표시, TOP5/내 줄, KST 리셋 SAME-when-flag-on. 월 제목/강조 스타일 차이 |
| 6 | 클릭 기록과 설명, 대기 순번/분모와 실제/봇/상위%, 총 소요 | F/pages/RealResult.tsx:45,57, J/real/dto/RealResultResponse.java:7 | A | clickMs, queuePosition, queueTotal, realCount, botCount, totalMs | 서버가 기록한 queueTotal로 대기 상위 %를 표시하고 개별 포인트 티어는 서버 결과를 사용. UIR-MK-13 |
| 7 | 브리핑 정답 2/2 | 없음, J/real/service/RealRoomService.java:127,159, F/pages/RealBooking.tsx:138 | C | 목표/대체 구역과 최종 결과는 존재, 시도값과 채점 규칙은 미정 | Q12 |
| 8 | 단계별 기록의 클릭, 완료 시각 | F/pages/RealResult.tsx:46,57, M/V9__real_mode.sql:44 | A | clickMs/totalMs, queuePosition | 두 시점은 오픈 기준으로 표시 가능, 중간 단계와 분리. UIR-MK-13 |
| 9 | 대기열 통과, 회차 선택, CAPTCHA 시도/소요, 구역/좌석, 확정의 타임라인 | 없음, F/pages/RealBooking.tsx:120,152, J/real/entity/RealRoomEntry.java:43, M/V14__real_room_retention.sql:18 | C | 단계별 이벤트/시도/실패 원인, 저장 및 보관 정책 | Q13. 현재 결과는 클릭과 bookedAt만으로 중간 시점을 복원할 수 없음 |
| 10 | 실전 타임라인의 포스터 퍼즐 | 없음, F/pages/RealBooking.tsx:192, D-19 | C | 기존 제품 결정 변경 필요 | Q13. 추천은 실전에서 생략 |
| 11 | 가장 오래 걸린 단계 힌트와 좌석 게임 연습 연결 | 없음, F/pages/RealResult.tsx:45,81 | C | 9행 단계 데이터와 추천 우선순위 | Q13. 일반 연습 홈 CTA는 3행 |
| 12 | 좌석 확보 기본/순위 보너스/실전 보상 소계 | F/pages/RealResult.tsx:58, J/point/service/PointsService.java:91,98,108 | B | 원장 항목별 지급, 현 지급식에서 실제 배수/보너스 계산 | 참여 보상은 종료 시 별도, 0과 미지급 분리. UI 추정으로 원장 금액 대체 금지. UIR-MK-23 |
| 13 | 배수 도전 지급/실패 차감/정산 대기 | F/pages/RealResult.tsx:65, F/features/real/bet/BetSettlement.tsx:1 | C | P8 방별 내 도전 | Q04. 플래그 켜지면 표시, 상태, 금액 SAME-when-flag-on |
| 14 | 결과 합계와 잔액 전후, 이달 배수 수익 | 없음, J/point/service/PointsService.java:108,114,122, M/V12__real_bets.sql:11 | C | 일반 지급/도전 차감/지급을 합칠 기준 시점, 월합계 의미, 배수 표시는 P8 | Q04/Q15. 원장 조회만으로 구현 가능한 해석은 결정 후 B 설계 |
| 15 | 매진, 예매 미완료, 선점 실패 후 어느 단계에서 늦었는지 | F/pages/RealResult.tsx:10, F/pages/RealBooking.tsx:166, J/real/service/RealRoomService.java:138 | C | 현재 결과 상태 외 종료 규칙/실패 원인 | Q13/Q14. 매진, 미완료 배너는 1행. 현재 409면 좌석 다시 선택 |

## 9. Concerts — 수집 OFF

| # | 목업 요소 | 현재 구현 (file:line or "없음") | 분류 | 필요한 데이터/API | 비고 |
| --- | --- | --- | --- | --- | --- |
| 1 | 로그인 필요, 로그인 후 콘서트 복귀 | F/AppRoutes.tsx:55, F/components/ProtectedRoute.tsx:1 | SAME | /concerts, 인증 | 캡처로 비로그인 가드를 확인 |
| 2 | 검정 히어로, 콘서트 모아보기 제목 및 외부 예매 안내 | F/pages/Concerts.tsx:6, F/components/FeatureComingSoon.tsx:3 | A | 정적 타이틀/설명 | 범용 준비 화면과 차이. UIR-MK-14 |
| 3 | OFF 이유, 아이콘, 준비 중 패널, 연습 홈 CTA | F/pages/Concerts.tsx:9, F/components/FeatureComingSoon.tsx:3 | A | VITE_ENABLE_EXTERNAL_CONCERTS, / | 콘서트 화면 범위에서 처리. UIR-MK-14 |
| 4 | OFF 시 목록/추천 API 미호출 | F/pages/Concerts.tsx:7 | SAME | 외부 콘서트 플래그 | ON 배포 승인 질문 Q16은 다음 표 |

## 10. ConcertsList — 수집 ON

| # | 목업 요소 | 현재 구현 (file:line or "없음") | 분류 | 필요한 데이터/API | 비고 |
| --- | --- | --- | --- | --- | --- |
| 1 | ON 환경의 접근 및 목록/캐러셀 | F/pages/Concerts.tsx:7,13, deploy/gcp-placement/publish.py:43 | C | VITE_ENABLE_EXTERNAL_CONCERTS, 카탈로그 데이터 | Q16. 테스트 환경 OFF, ON 렌더 경로 확인. 로컬은 아래 A 적용 가능 |
| 2 | 5일 이내 추천, 시작순, 5초 자동/정지/이전/다음/점, 0건 숨김 | F/components/ConcertCarousel.tsx:19,72,106, J/aggregator/service/ExternalConcertQueryService.java:30,49 | SAME | GET /api/external-concerts?startFrom&startTo, KST | 최대 10개 계약 유지 |
| 3 | 캐러셀 검정 톤, 추천 이유/D-day, 포스터, 제목/장소/기간, 출처 링크 | F/components/ConcertCarousel.tsx:32,51,106 | A | startDate/endDate, 현재 KST, API 카드 필드 | D-0~5 산출, 1개/링크 없음/포스터 없음 상태 유지. UIR-MK-15 |
| 4 | 목록 제목/외부 예매 설명, 정렬과 20건 표시 | F/pages/ExternalConcerts.tsx:6,119 | A | startDate 정렬, size=20 | UIR-MK-16 |
| 5 | 마지막 수집 시각 | 없음, J/aggregator/dto/ExternalConcertResponse.java:18, J/aggregator/service/ExternalConcertSyncService.java:38 | C | 최근 수집의 정의. 전역 MAX(last_seen_at) 가능, 0건 성공을 포함한 완료 시각은 별도 저장 | Q17. 현재 페이지 최대값을 전체 성공 시각으로 표기 금지 |
| 6 | 출처 탭 5개, 선택 강조, 바꾸면 첫 페이지 | F/pages/ExternalConcerts.tsx:15,109,126 | SAME | source, page | 수집 없음 설명은 7행 |
| 7 | 수집 중 멜론/YES24, 준비 중 NOL/인터파크, 수집기 없음 안내 | F/pages/ExternalConcerts.tsx:158 | A | 현재 지원 출처의 정적 정보 | 일반 0건과 구분. 수집기 신설 범위 제외. UIR-MK-16 |
| 8 | 카드 그리드, 출처, 제목, 장소 대체, 기간, 포스터 대체, 외부 이동 | F/pages/ExternalConcerts.tsx:39,44,59,65,163 | A | API 카드 데이터 | 현재는 가로 행. 안전 URL과 새 탭 동작 유지. UIR-MK-16 |
| 9 | 이전/다음과 페이지, 처음, 마지막 비활성 | F/pages/ExternalConcerts.tsx:169 | SAME | totalPages, page | 목업의 제한된 샘플 페이징 수치 제외 |
| 10 | 로딩/0건/실패/같은 출처와 페이지 재시도 | F/pages/ExternalConcerts.tsx:89,144,158 | A | 현재 상태 및 요청 파라미터 | 동작 일치. 상태 패널 레이아웃/아이콘/다시 시도 강조를 반영. UIR-MK-16 |

## 11. GameStart — 좌석 게임 시작

| # | 목업 요소 | 현재 구현 (file:line or "없음") | 분류 | 필요한 데이터/API | 비고 |
| --- | --- | --- | --- | --- | --- |
| 1 | SEAT GAME 한글 제목/도움말, 설정 좌측, 기록 우측 | F/pages/Practice.tsx:16,22,180 | A | 엔진 설명 | 고정 장소 연습과 두 라운드마다 전환 기준. UIR-MK-17 |
| 2 | 모드 선택, 각 카드 설명, 선택 강조 | F/pages/Practice.tsx:26 | A | GameMode | 설명/칩 스타일 차이. UIR-MK-17 |
| 3 | 5개 흐름 선택과 단계 칩 | F/pages/Practice.tsx:32, F/features/practice/engine.ts:95 | A | SITE_PRESETS.steps | 칩은 조작할 때 갱신. 연습 preset 이름은 유지. UIR-MK-17 |
| 4 | 연습 공연장별 수용량, 챌린지 공연장 순서/2라운드 안내 | F/pages/Practice.tsx:39,48, F/features/practice/engine.ts:61,240 | A | VENUES와 CHALLENGE_VENUE_ROUNDS | 명목 수용량과 라운드 실제 그리드 크기 구분. UIR-MK-17 |
| 5 | 익명 시작과 로그인 후 같은 설정으로 시작 | F/pages/Practice.tsx:53,89,108,136 | SAME | 로그인 복귀와 scope | 사전 등록 버튼 카피와 복귀 설명은 1행/6행 |
| 6 | 저장과 포인트 안내 | F/pages/Practice.tsx:180, F/features/practice/PracticeBackendPanels.tsx:73 | A | 현 최고 기록 등록 정책과 pointsGranted | 로그인 자체로 모든 판이 저장된다는 문구는 피함. UIR-MK-17 |
| 7 | MY BEST와 흐름/공연장 범위, 게스트 로컬/회원 서버 | F/features/practice/PracticeBackendPanels.tsx:13,52, F/features/practice/localRecords.ts:1 | A | 로컬 스코프와 GET /api/practice/records/me | 같은 mode/site/venue를 표시. UIR-MK-17 |
| 8 | RANKING 카드, 순위/이름/라운드/시간과 정렬 룰 | F/features/practice/PracticeBackendPanels.tsx:13, F/api/practice.ts:43 | A | GET /api/practice/ranking | 기존 정렬과 조회 상태 유지. UIR-MK-17 |
| 9 | 랭킹 빨간 내 줄, TOP 밖 포함 | 없음, J/practice/dto/PracticeRankingResponse.java:6 | B | 홈과 같은 `me` 계약 | UIR-MK-21 |
| 10 | LEVELS 라운드/좌석/시간 표 | 없음, F/features/practice/engine.ts:161 | A | getRoundConfig, 모드와 콘텐츠 좌석 수 | 표는 엔진의 기본 연습 기준을 명시. 실제 데이터 적용 시 차이 가능. UIR-MK-17 |

## 12. GameRound — 좌석 게임 진행

| # | 목업 요소 | 현재 구현 (file:line or "없음") | 분류 | 필요한 데이터/API | 비고 |
| --- | --- | --- | --- | --- | --- |
| 1 | 라운드/모드/흐름/장소 HUD, TIME 숫자와 막대 | F/pages/Practice.tsx:125,141, F/features/practice/usePracticeGame.ts:86 | A | game, config, 남은 ms | 하드코딩된 익명 문구 대신 실제 화면 범위 표시. UIR-MK-18 |
| 2 | 스텝 현재/완료/대기 피프 | F/pages/Practice.tsx:128,147, F/features/practice/engine.ts:95 | A | preset.steps, phase | 피프의 목업 직접 이동은 데모용. 사용자 단계 스킵 의미는 Q09. UIR-MK-18 |
| 3 | 안내 회차의 일시와 선택지, 오답 경고/타이머 계속 | F/features/practice/FlowSelections.tsx:5, F/features/practice/usePracticeGame.ts:175 | A | dateTarget, DATE_OPTIONS, 가상 표시용 날짜/시간 | 회차 숫자에 표시용 일시를 결합. 기존 타이머/정답 검증 유지. UIR-MK-18 |
| 4 | 회차/구역 클릭 즉시 다음 단계 | F/features/practice/FlowSelections.tsx:15,18,32,36 | C | 기존 별도 확인 동작 변경 여부 | Q09. 목업의 클릭 한 번과 기존 선택 후 확인 사이 결정 |
| 5 | 6자 CAPTCHA와 입력 버튼/오답 시 재생성/초기화 | F/features/practice/PracticePanels.tsx:16, F/features/practice/usePracticeGame.ts:157, F/features/practice/engine.ts:1,151 | A | 현 로컬 CAPTCHA 검증 | 동작 유지, 장식/입력 안내 차이. 목업 버튼의 무검증 데모는 제외. UIR-MK-19 |
| 6 | 포스터와 조각/빈칸, 슬라이더, 다음 버튼 피드백 | F/features/practice/PracticePanels.tsx:37, F/features/practice/usePracticeGame.ts:166 | A | 이미 있는 poster, puzzleTarget, 허용 오차 | 정답 처리 유지, 맞춘 때의 표시 개선. UIR-MK-19 |
| 7 | 구역 카드/등급/잔여석, 0석 비활성 | F/features/practice/FlowSelections.tsx:23,32 | A | 기존 섹션 라벨과 실제 seat.grade가 있는 소스 | 등급이 없는 기본 공연장에는 라벨만 사용. UIR-MK-18 |
| 8 | 무대/그리드, 판매 불가/가능/선택 색, 선택 좌석, 가능 개수와 예매 | F/features/practice/PracticePanels.tsx:73,112, F/features/practice/SourceSeatMap.tsx:1 | A | 섹션, 좌석, openSeats | 선택/유효 검사 유지. 좌석 샘플 개수 고정 금지. UIR-MK-19 |
| 9 | ROUND CLEAR, 걸린 시간/제한 시간, 다음 라운드 좌석/시간/장소 및 버튼 | F/pages/Practice.tsx:152, F/features/practice/usePracticeGame.ts:101,219 | A | getRoundConfig, challengeVenueForRound, byVenue | 현재 실제 다음 라운드 설정에서 계산. UIR-MK-18 |

## 13. GameOver — 좌석 게임 종료

| # | 목업 요소 | 현재 구현 (file:line or "없음") | 분류 | 필요한 데이터/API | 비고 |
| --- | --- | --- | --- | --- | --- |
| 1 | 게임 화면 배경의 모달, GAME OVER, 제한시간 초과 | F/features/practice/PracticePanels.tsx:145,157 | A | game phase | 접근 가능한 native dialog는 구현. 좌석 배경, 외곽선, 모달 폭과 타이포 차이. UIR-MK-20 |
| 2 | 종료 라운드/단계/모드/흐름, NEW BEST | F/features/practice/PracticePanels.tsx:162,166, F/features/practice/usePracticeGame.ts:86,149 | A | 현재 게임 전이 직전 phase와 모드/흐름, newRecord | 프론트 세션에 실패 단계 보관 필요. UIR-MK-20 |
| 3 | 도달 라운드, 누적 시간, 획득 포인트 KPI | F/features/practice/PracticePanels.tsx:163,165, F/pages/Practice.tsx:166 | A | 완료 기록과 실패 마감, 제출 응답 | 현재 history.length와 최고 기록을 따로 표시. 실패 라운드는 종료 위치로 분리해 랭킹 규칙 유지. UIR-MK-20 |
| 4 | 실패 라운드를 게임 기록의 도달 라운드로 포함 | F/features/practice/usePracticeGame.ts:207,213, J/practice/service/PracticeQueryService.java:55 | C | 제출 reachedRound/totalMs와 포인트 정의 | Q10. 목업 샘플에서 완료와 실패 라운드가 구분되지 않음 |
| 5 | 라운드별 공연장/좌석 수/소요, 마지막 실패 행 | F/features/practice/PracticePanels.tsx:167, F/features/practice/usePracticeGame.ts:12,207 | A | 진행 중 확정된 venue/totalSeats/elapsed를 메모리에 보관 | 서버 기록/업로드 페이로드 유지. UIR-MK-20 |
| 6 | 모달 RANKING TOP 목록/강조 | F/pages/Practice.tsx:174, F/features/practice/PracticeBackendPanels.tsx:13 | A | 현재 scope 랭킹 | RANKING 카드 배치, 데이터 로딩 유지. UIR-MK-20 |
| 7 | TOP 밖 내 순위와 빨간 행 | 없음, J/practice/dto/PracticeRankingResponse.java:6 | B | 홈/시작과 동일한 `me` | UIR-MK-21 |
| 8 | 서버 저장 안내, 사용자 등록, 로그인 복귀, 포인트 일일 누적 | F/pages/Practice.tsx:99,108,165, F/features/practice/PracticeBackendPanels.tsx:60,73 | SAME | POST /api/practice/results, /api/points/me | 최고 기록 제출 후 안내, 로그인 복귀 구현 있음 |
| 9 | 로그인 사용자의 자동 업로드/매 판 저장 표현 | F/pages/Practice.tsx:80,99,165 | C | 제출 기준, 현재 수동 최고 기록과 챌린지 지급 범위 | Q11. 문구만 변경하면 8행 계약 위반 가능 |
| 10 | 다시 하기, 설정 바꾸기, 실전 CTA | F/pages/Practice.tsx:164, F/features/practice/PracticePanels.tsx:177 | A | 기존 설정/콘텐츠, /real | 다시 시작 시 기존 콘텐츠를 다시 사용, 설정/실전 링크 제공. UIR-MK-20 |

## 구현 묶음 제안

UIR-MK 번호는 작성자 제안입니다. A 묶음을 먼저 적용할 수 있습니다. 각 묶음은 스펙 → 실패 테스트 → 구현 순으로 진행하고, 실제 기존 동작을 유지하는 회귀 테스트까지 확인합니다. 테스트명은 새로 추가할 Vitest `it`, JUnit `@DisplayName`, Playwright `test`의 정확한 이름입니다. 파일 목록의 기준은 위 경로 약칭을 사용합니다.

### A — 기존 데이터 사용

| 묶음 | 요구사항 ID 및 수락 기준 | 테스트 파일과 정확한 이름 | 수정 후보와 선행 조건 |
| --- | --- | --- | --- |
| 홈 요약 | UIR-MK-01 홈 띠에 회원 이름과 잔액, DAILY QUEST에 챌린지 및 개인 모드의 KST 오늘 사용량을 표시하며 게스트에게 인증 요청을 보내지 않는다. | Vitest `pages/PracticeHome.test.tsx` — `UIR-MK-01 shows the signed-in balance and KST daily progress without querying guest points` | F/pages/PracticeHome.tsx, 같은 이름의 테스트. 기존 points API 읽기. 같은 파일의 02, 03과 한 작업자 소유 |
| 홈 랭킹 | UIR-MK-02 랭킹을 스테이지 앞에 배치하고 기존 범위의 상위 기록, 범위 라벨과 정렬 규칙, 빠른 클릭 공개 순위 제외 안내를 표시한다. | Vitest `pages/PracticeHome.test.tsx` — `UIR-MK-02 puts scoped scoreboards before stages and explains the ranking rules` | 01과 동일 파일/작업자. `me`와 주간은 별도 |
| 홈 진입 | UIR-MK-03 카드가 설명과 계정/모드에 맞는 최고 기록을 표시하고, 연습과 챌린지를 선택한 모드로 열며 게스트 실전 진입이 로그인 후 복귀한다. | Vitest `pages/PracticeHome.test.tsx` — `UIR-MK-03 shows scoped bests and carries the selected mode into seat practice` | 홈 소유자는 PracticeHome.tsx만 수정. 시작 묶음 17과 `/practice?mode=practice\|challenge` 계약 합의. 홈 전용 하단 포함 |
| 빠른 클릭 | UIR-MK-04 제목 옆 최고 기록과 각 판 상태의 소수초를 표시하며 기존 3초 시작, 시간 초과, 조기 실패 및 가상 순위 계약을 유지한다. | Vitest `pages/QuickClick.test.tsx` — `UIR-MK-04 renders countdown open elapsed and early delta on the existing boundaries` | F/pages/QuickClick.tsx, 테스트. 05와 같은 작업자 |
| 빠른 클릭 | UIR-MK-05 기존 분포 기반 0–20초 그래프와 최근 기록, 범위 안 결과 강조, 서버 최고 기록 안내와 좌석 게임 링크를 표시한다. | Vitest `pages/QuickClick.test.tsx` — `UIR-MK-05 renders the click distribution and account-scoped recent history` | F/pages/QuickClick.tsx, F/features/practice/clickRank.ts, 테스트. 04와 함께 검증 |
| 공통 내비 | UIR-MK-06 티켓팅 연습 메뉴가 홈으로 가고 현재 화면을 강조하며, 우측에 라벨과 서버 시계를 표시하고 모바일 및 사용자 메뉴 조작을 보존한다. | Vitest `components/Layout.test.tsx` — `UIR-MK-06 links practice navigation to its home and labels the clock on both layouts` | F/components/Layout.tsx, ServerClock.tsx 및 테스트. 홈 파일 변경 불필요 |
| 개인 로비 | UIR-MK-07 개인 로비는 API 옵션을 선택 칩으로 표시하고 잠금, 활성 방 복귀, 생성 요청을 보존하며 보상 판수와 경쟁률/난이도 배수를 보여 준다. | Vitest `pages/RealLobby.test.tsx` — `UIR-MK-07 shows personal cap and server-equivalent difficulty with locked seat options` | F/pages/RealLobby.tsx, 테스트. 기존 points/templates API |
| 공연 상세 개요 | UIR-MK-08 방 띠, 경로, 가상 포스터와 속성 표를 기존 브리핑 값으로 채우고 개인 모드 참가 구성을 표시한다. | Vitest `pages/RealDetail.test.tsx` — `UIR-MK-08 renders personal room metadata and the briefing poster without placeholder values` | F/pages/RealDetail.tsx, 테스트. 09와 같은 작업자 |
| 공연 상세 대기/탭 | UIR-MK-09 서버 오차, 오픈 전후 상태, 관람일과 회차, 미션과 3개 정보 탭이 실제 좌석 및 예매 순서를 안내한다. | Vitest `pages/RealDetail.test.tsx` — `UIR-MK-09 switches show tabs and shows elapsed time after opening` | F/pages/RealDetail.tsx, F/features/real/RoundCalendar.tsx 및 테스트. 08과 한 PR |
| 대기 팝업 | UIR-MK-10 라이트 팝업에서 클릭을 소수초로 표시하고 SSE/대체 조회를 구별하며 세션 복원과 READY 전환을 보존한다. | Vitest `pages/QueueWait.test.tsx` — `UIR-MK-10 shows queue transport state and formats the real click without changing recovery` | F/pages/QueueWait.tsx, RealQueue.tsx, hooks/useQueueSSE.ts 및 테스트. 상세 패널 재사용 시 08에서 읽기 전용 표현 컴포넌트를 추출하고 10은 가져오기만 함 |
| 예매창 시간/단계 | UIR-MK-11 남은 시간과 단계 상태를 보여 주고 KST 날짜 및 회차를 각각 선택하며 현재 흐름의 CAPTCHA 진입 순서와 정답 검증을 유지한다. | Vitest `pages/RealRoom.test.tsx` — `UIR-MK-11 separates date and round selection while preserving CAPTCHA order and expiry` | F/pages/RealBooking.tsx, F/features/real/booking/{RoundPicker,Captcha}.tsx 및 테스트. 12와 한 작업자 |
| 예매창 좌석/요약 | UIR-MK-12 구역/좌석 상태와 선택 범례, 일반 1매의 실제 표시 가격, 우측 요약과 확인을 제공하고 기존 토큰으로 확정한다. | Vitest `pages/RealRoom.test.tsx` — `UIR-MK-12 presents inventory prices and the selected seat through booking confirmation` | F/pages/RealBooking.tsx, F/features/real/booking/SeatMaps.tsx 및 테스트. 11과 한 PR |
| 결과 기본 | UIR-MK-13 결과에서 확보 여부, 좌석, 클릭, 순번, 총 소요와 그 의미를 표시하고 실전 로비/연습 홈으로 이동할 수 있다. | Vitest `pages/RealResult.test.tsx` — `UIR-MK-13 shows outcome wait percentile and measured milestones with both navigation links` | F/pages/RealResult.tsx, 테스트. 현 점수와 정산 컴포넌트 보존, 24의 응답 연결은 후속 |
| 수집 OFF | UIR-MK-14 콘서트 전용 사이트 톤의 준비 화면이 기능 안내와 홈 링크를 보여 주고, OFF에서 수집 요청을 내지 않는다. | Vitest `pages/Concerts.test.tsx` — `UIR-MK-14 shows the concert coming-soon panel without catalog requests` | F/pages/Concerts.tsx, 테스트. 다른 기능의 FeatureComingSoon에는 손대지 않음 |
| 캐러셀 | UIR-MK-15 추천 슬라이드에 실제 KST 일차, 기간, 장소와 유효한 예매 링크를 표시하고 기존 자동/수동 이동과 빈 목록 숨김을 유지한다. | Vitest 새 `components/ConcertCarousel.test.tsx` — `UIR-MK-15 shows concert lead days and dates with safe links and carousel controls` | F/components/ConcertCarousel.tsx, 독립 테스트. 14와 병렬 |
| 콘서트 목록 | UIR-MK-16 수집 ON에서 20건, 정렬 안내, 출처/포스터/장소/기간/링크 카드, 미수집 출처 및 로딩, 0건, 재시도 상태를 렌더링한다. | Vitest `pages/ExternalConcerts.test.tsx` — `UIR-MK-16 renders catalog cards and retries the same source and page` | F/pages/ExternalConcerts.tsx, 테스트. 14, 15와 독립 |
| 좌석 게임 설정 | UIR-MK-17 시작 화면에서 초기 모드, 흐름 단계, 공연장, 수용량, 같은 스코프의 최고 기록/랭킹, 기본 레벨표를 보여 주고 로그인 복귀를 보존한다. | Vitest 새 `pages/PracticeStartMockup.test.tsx` — `UIR-MK-17 opens the chosen mode and updates flow best ranking and level panels` | F/pages/Practice.tsx의 READY 영역을 새 F/features/practice/PracticeReady.tsx로 분리, F/features/practice/PracticeBackendPanels.tsx, Practice.css. 홈 03과 계약만 공유. Practice.tsx/CSS는 17 → 18 → 20 순서로 넘김 |
| 좌석 게임 라운드 | UIR-MK-18 현재 preset의 단계 상태, 모드, 장소, 잔여 시간, 회차/구역 안내와 다음 라운드 실제 설정을 표시한다. | Vitest 새 `pages/PracticeRoundMockup.test.tsx` — `UIR-MK-18 tracks ordered stages and previews the next round without advancing the timer` | F/pages/Practice.tsx, Practice.css, F/features/practice/FlowSelections.tsx. 17 후, 19와 한 작업자 |
| 좌석 게임 단계 | UIR-MK-19 보안문자, 퍼즐, 좌석 선택의 기한/검증을 유지하며 예시 상태, 범례, 잔여, 선택 표시를 제공한다. | Vitest `features/practice/PracticePanels.test.tsx` — `UIR-MK-19 shows puzzle and seat feedback while rejecting invalid actions` | F/features/practice/{PracticePanels,SourceSeatMap}.tsx 및 테스트. 18과 한 PR |
| 좌석 게임 종료 | UIR-MK-20 종료 모달이 현재 실패 위치, 완료 기록, 누적 시간, 신규 최고, 등록 결과와 3개 CTA를 제공한다. | Vitest 새 `pages/PracticeGameOverMockup.test.tsx` — `UIR-MK-20 shows the failed step and completed round details without changing the submitted result` | F/pages/Practice.tsx, Practice.css, F/features/practice/{PracticePanels.tsx,usePracticeGame.ts}. 18/19 완료 후 소유권 이전 |

### B — 스키마와 기존 규칙 유지

B의 응답 필드는 추가형으로 제안합니다. `ranking.me`는 기존 순위/닉네임/라운드/시간 모양과 같은 레코드 또는 null, 실전 `admissionRatePerSecond`는 현재 WAITING 상태에 대응하는 정수, `awardBreakdown`은 확인 가능한 실전 지급 항목입니다. 기존 구버전 응답에서 필드가 비어도 전체 카드와 흐름은 동작해야 합니다.

| 묶음 | 요구사항 ID 및 수락 기준 | 테스트 파일과 정확한 이름 | 수정 후보와 선행 조건 |
| --- | --- | --- | --- |
| 연습 내 순위 | UIR-MK-21 동일 mode/site/venue/period/동률 순서에서 인증 사용자만 전체 기준 `me`를 받고, TOP 밖을 포함해 홈/시작/종료에서 한 번만 강조한다. | JUnit `PracticeResultControllerTest.java` — `UIR-MK-21 returns my rank outside the limit and no personalized rank to guests`. Vitest `PracticeHome.test.tsx` — `UIR-MK-21 highlights my practice rank once inside or outside the top five`. Vitest 새 `PracticePersonalRank.test.tsx` — `UIR-MK-21 shares the personal rank across the start and game-over boards` | J/practice/{controller/PracticeController.java,dto/PracticeRankingResponse.java,service/PracticeQueryService.java,repository/PracticeBestRepository.java}, F/api/practice.ts, F/pages/PracticeHome.tsx, F/features/practice/{PracticeBackendPanels,PracticeReady}.tsx. 기존 TOP 필드 유지, 사용자 ID 비공개, nickname 비교 금지. 동일한 스코프의 전체 순번을 DB에서 산출. 정렬은 reachedRound DESC, totalMs ASC, userId ASC. TOP과 me를 같은 읽기 시점에서 계산. J/practice/repository/PracticeBestRepository.java:24. 공개 응답에 개인정보/캐시 혼입 방지. GKE는 game으로 분기하므로 core와 game 양쪽 검증. `scripts/edge/caddy.py:44`, `deploy/gke-test/render.py:112`, `practice-game/src/main/java/com/ticketing/game/GameWebConfig.java:39`. 인증 헤더 없는 공개 랭킹에서 game의 현재 필수 식별자를 그대로 호출하지 않도록 기존 게스트 응답을 검증. A 홈 및 17/20 이후 UI 연결 |
| 실전 대기 정책 속도 | UIR-MK-22 실전 대기 응답/재접속/SSE의 대기 상태에 현재 정책 입장 한도를 넘겨 세 번째 통계로 표시한다. | JUnit `RealQueueEntryTest.java` — `UIR-MK-22 reports the configured real admission limit for waiting users`. JUnit 새 `RealQueueAdmissionRateTest.java` — `UIR-MK-22 keeps the admission limit consistent in status and SSE updates`. Vitest `pages/QueueWait.test.tsx` — `UIR-MK-22 shows the configured real admission rate when present` | J/queue/{dto/QueueEnterResponse.java,dto/QueueStatusResponse.java,service/QueueLimits.java,service/QueueService.java}, F/types/queue.ts, F/pages/QueueWait.tsx 및 테스트. 10 이후. 필드 없으면 숨김. 실측 속도가 아닌 정책상 최대. Lua, 토큰, 대기 순위 로직 유지. QueueService 수정에 연결된 저장소 고정 해시와 로컬 테스트 확인 |
| 실전 보상 명세 | UIR-MK-23 결과 원장 합계에 맞춰 지급된 기본/순위/난이도 기여와 공용 참여 보상을 표시하고, 상한, 미지급, 종료 전, 보관 후 결과를 올바르게 읽는다. | JUnit `RealPointsIntegrationTest.java` — `UIR-MK-23 breaks down granted real points without counting unsettled or capped awards`. Vitest `pages/RealResult.test.tsx` — `UIR-MK-23 renders the server award breakdown and keeps historical totals readable` | J/point/{service/PointsService.java,repository/PointLedgerRepository.java}, J/real/{service/RealRoomService.java,dto/RealResultResponse.java}, F/api/real.ts, F/pages/RealResult.tsx 및 테스트. 13 이후. 지급식, 원장, 멱등성 변경 없음. 역사 데이터에서 정확한 분해가 불가능하면 원장 합계만 표기. 잔액 전후와 배수 합계는 Q15 |

공통 문서는 파일 소유자가 통합 시 한 번에 갱신합니다. A는 `docs/UI_RESTRUCTURE_PLAN.md`, `docs/FRONTEND_SPEC.md`와 화면별 계약, B는 추가로 `docs/API_SPEC.md`와 `docs/services/{practice,real,points,queue}.md` 중 담당 서비스에 반영합니다. 진행표와 로드맵은 스펙, 테스트, 구현의 상태를 구분해 통합 시 갱신합니다. B 제안에는 migration이 없습니다. 계약과 테스트 변경 시 기존 경로와 API 응답 형식을 보존합니다.

좌석 게임 및 홈, 내비와 실전/콘서트 묶음은 파일 소유권대로 병렬 진행할 수 있습니다. 같은 화면에 A/B가 함께 있으면 API 및 단위 테스트를 선행할 수 있으며 화면 파일은 A 완료 후 B 작업자에게 넘깁니다. Vitest는 `cd frontend && npm test -- <해당 파일>`, 브라우저는 기존 `frontend/e2e/`에 1280px/375px 라우트 흐름을 연결하여 `npx playwright test`로 검증합니다. 신규 브라우저 테스트 이름은 `UIR-MK desktop and mobile navigate from home to practice and protected concert routes`, `UIR-MK personal real booking keeps briefing queue booking and result in order`입니다. 코어 JUnit은 `bash backend/gradlew -p backend test --tests '*<테스트 클래스>'`, 공유 practice 변경은 `bash backend/gradlew -p practice-game test bootJar`도 검증합니다. 변경 전 의도한 단언의 실패, 변경 후 지정 테스트와 기존 회귀의 통과를 기록합니다.

## 결정 필요 목록

| 결정 | 해당 목업 | 확인할 질문과 선택지 | 작성자 추천 |
| --- | --- | --- | --- |
| Q01 | Main 4/9/14/17, RealLobby 9/10, Briefing 14/15, Queue 8, Booking 11, Result 2/4/5 | `real.public.enabled`를 어느 환경에서 활성화할까요? OFF 유지, 로컬, 격리 검증만 ON, 승인 후 GKE 테스트 ON. 공용 표시 추가 개발을 활성화와 같은 릴리스에 넣을지도 확인 | 격리 검증에서 먼저 ON. 기존 카드/랭킹/예매 확인 후 홈 띠, 배너를 기존 next/join에 연결. 홈 직전 회차 시각은 last ranking에 openAt을 제공하고 현재 응답의 me를 활용. 상세는 같은 방 ID의 joined/frozen 수계를 제공. 큐는 이미 받는 결과의 realCount/botCount를 연결. 애플리케이션 설정은 `backend/src/main/resources/application.yml:83`, 서비스 가드 J/real/service/RealRoundService.java:104 |
| Q02 | Main 3 | TODAY를 지급 총액, 차감을 포함한 순증감, 게임 보상만 중 어느 값으로 할까요? 펫 보상/사용과 배수 거래 포함 여부도 확인 | KST 오늘의 게임 지급만 표시하고 집계 범위를 명시. 결정 후 원장의 기존 시간/출처로 집계 B. J/point/service/PointsService.java:114,144 |
| Q03 | Main 7 | ALL 유지, 기존 UTC 주간, KST 기준 주간 실제 최고 기록 중 무엇을 노출할까요? 직전 공용은 기간 라벨을 공유할까요? | 현재 계약의 ALL과 직전 회차를 명시. 주간이 필요하면 먼저 기존 WEEKLY 의미를 승인. 현재는 lifetime best 행의 updatedAt 필터이며 주간 제출 최고와 다를 수 있음. J/practice/service/PracticeQueryService.java:45,61 |
| Q04 | Main 16, RealLobby 7, Briefing 13, Result 5/13/14 | `real.bet.enabled`를 계속 끌까요, 기존 검토와 승인 뒤 지정 환경에서만 켤까요? 홈과 로비의 노출 시점을 같이 정할까요? | 검토와 승인까지 OFF. 승인 시 기존 상세/정산/월간 순위부터 검증. 홈/로비는 실제 가용성을 확인한 뒤 현재 한도/난이도 연동. J/real/config/RealFeatureFlags.java:26, docs/UI_RESTRUCTURE_PLAN.md:448,493 |
| Q05 | QuickClick 8 | 조기 클릭을 그 화면에서만 보여줄까요, 기존 최근 20개에 결과 유형으로 영속할까요? 기존 기록 전환과 민감하지 않은 기간은? | 판 결과에만 먼저 표시. 최근에 남길 때도 기기, 계정 범위를 유지하고 업로드/최고 기록/공개 랭킹은 기존 규칙 유지 |
| Q06 | RealLobby 10 | 이후 회차는 이미 생성된 WAITING만, 스케줄러의 향후 예상 2회, 또는 생략 중 무엇을 표시할까요? | 현재 생성된 확정 회차만 조회하고 없으면 숨김. 예상에 공연명을 붙이려면 스케줄러의 편성과 변동 규칙 합의 필요. J/real/service/RealRoundService.java:44, J/real/service/RealRoundLifecycle.java:45 |
| Q07 | Briefing 2/5 | 단독판매와 인터미션 정보를 가상 템플릿 속성으로 승인할까요, 현재 150분/8세 안내만 사용할까요? | 기존 표시 유지. 추가 시 정적 템플릿 값과 기본값을 결정하고 DTO로 전달하며 영속화 요구는 따로 확인 |
| Q08 | Queue 5 | 세션 복원과 실제 안내를 맞출까요, 새로고침과 창 닫기에서 무조건 재입장시키는 규칙이 필요한가요? | 복원과 탭 소유권 유지. 연결 끊김/만료 위험을 정확히 안내. F/pages/QueueWait.tsx:121,182 |
| Q09 | GameRound 2/4 | 현재 선택 후 확인, 즉시 제출, 데모의 임의 단계 이동 중 어떤 사용자 조작을 허용할까요? | 실제 게임은 기존 확인과 순서를 유지하고 단계 표시는 읽기 전용. 즉시 제출 변경 시 오클릭/키보드 동작 기준 별도 확인 |
| Q10 | GameOver 4 | 도달 라운드가 마지막으로 시도한 라운드인가요, 마지막 완료 라운드인가요? 실패 소요를 점수나 포인트에 포함할까요? | 완료 기반 제출과 지급 유지. 실패 위치와 시간은 화면에서 별도로 보여 줌 |
| Q11 | GameOver 9 | 로그인 사용자가 수동으로 최고 기록을 등록하는 현행, 최고 기록 자동 등록, 모든 판 자동 저장 중 어떤 규칙인가요? | 현재 수동 최고 기록 등록 유지. 변경하면 익명 복귀, 중복 제출 및 지급/일일 상한을 한 계약으로 검토 |
| Q12 | Result 7 | 최종 성공의 회차/확보 구역 확인, 첫 시도 정답, 모든 재시도 평가 중 무엇이 2/2인가요? 대체 구역을 정답으로 볼까요? | 기존 목표 회차와 최종 확보 구역을 읽기 전용 확인으로 표시. 대체 인정과 실패/미확보의 표시 승인 후 B 가능한 범위를 확정. 첫 시도 기준은 Q13 데이터 필요 |
| Q13 | Result 9/10/11/15 | 타임라인을 현 판 메모리에서만 보여줄까요, 서버에 보존할까요? 누가 시각을 정하고, 재시도와 중단, 보관은 어떻게 처리할까요? 포스터 퍼즐을 실전에 다시 넣을까요? | D-19대로 실전 퍼즐 제외. 현재 저장된 클릭/완료를 먼저 제공. 상세 분석을 원하면 단계 정의, 최초/최종 시도, 오답 집계, 서버 시계 기준, 기록 권한, 재접속과 7일 정리 후 보존, 오래된 방의 결측, 가장 오래 걸린 단계와 링크 규칙을 새 스펙에서 확정 |
| Q14 | Result 15 | 단일 좌석 충돌을 즉시 실패로 할까요, 현재처럼 좌석을 다시 고르고 전체 매진/만료만 결과로 처리할까요? | 현행 유지. 개별 선점은 화면 오류, 매진과 미완료는 최종 결과. docs/services/real.md:54 및 F/pages/RealBooking.tsx:166 |
| Q15 | Result 14 | 합계는 방의 순증감, 이번 화면의 신규 지급 합, 총 지급 중 무엇인가요? 전후 잔액 기준 시점과 월 수익에서 차감 포함 여부는? | 방 단위 지급과 도전 차감을 별도 항목으로 보여주고 월은 기존 gross `BET_WIN`과 동일하게 라벨링. 잔액 전후가 필요하면 실제 원장 순서/동시 거래 규칙을 먼저 확정. 최신 balance에서 합계를 빼서 복원하지 않음 |
| Q16 | ConcertsList 1 | UIR D-6 로컬 검증만 유지할까요, 지정 배포 환경에 수집과 화면을 활성화할까요? | 로컬 모의/승인된 데이터에서 ON 화면 검증. 배포 수집/노출은 별도 승인. 수집기 없는 두 출처 상태 유지 |
| Q17 | ConcertsList 5 | 마지막 수집이 마지막으로 발견한 항목 시각, 실제 동기화 성공 완료, 또는 출처별 상태인가요? 0건 성공도 갱신할까요? | 가장 먼저 기존 전역 또는 출처별 `MAX(last_seen_at)`를 B로 제공하고 “마지막 확인된 공연”으로 표기. 0건까지 포함한 실행 성공 이력이 필요하면 잡별 실행 시각/상태를 저장하는 C 결정. M/V7__create_external_concerts_and_shedlock.sql:14, J/aggregator/service/ExternalConcertSyncService.java:38 |

대형 좌석을 여는 결정은 본 목업의 잠금 표시와 별개입니다. D-18의 1,000석 초과 잠금, UIR-REAL-10, 부하 검증 조건을 적용합니다. `docs/PROGRESS.md`와 `docs/ROADMAP.md`의 배포 이력, P6/P8 활성화, G-MK 구현 일정은 각각 확인 시점을 명시합니다.

## 아트보드별 분류 수

| 아트보드 | A | B | C | SAME | 합계 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Main | 7 | 1 | 7 | 3 | 18 |
| QuickClick | 8 | 0 | 1 | 1 | 10 |
| Nav | 2 | 0 | 0 | 5 | 7 |
| RealLobby | 6 | 0 | 3 | 1 | 10 |
| Briefing | 9 | 0 | 5 | 1 | 15 |
| Queue | 4 | 1 | 1 | 2 | 8 |
| Booking | 8 | 0 | 1 | 2 | 11 |
| Result | 4 | 1 | 10 | 0 | 15 |
| Concerts | 2 | 0 | 0 | 2 | 4 |
| ConcertsList | 5 | 0 | 2 | 3 | 10 |
| GameStart | 8 | 1 | 0 | 1 | 10 |
| GameRound | 8 | 0 | 1 | 0 | 9 |
| GameOver | 6 | 1 | 2 | 1 | 10 |
| 전체 | 77 | 5 | 33 | 22 | 137 |

분류표의 행을 기준으로 집계했습니다. 플래그가 켜졌을 때 구현이 일치하는 항목도 C에 포함했습니다. 분석 검증은 13개 목업, 캡처, 코드, 계약, 그리고 분류 행과 소스 위치의 정적 대조까지 수행했습니다. 테스트 실행, 코드 변경, 라이브 재접속과 플래그 변경은 이 분석 범위에 포함되지 않습니다.
