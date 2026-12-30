# 화면 구조 개편 계획 (UIR)

> 상태: 기획 확정 (2026-12-06), 순위 모델 확정 (2026-12-08), **서비스 방향 개정 (2026-12-11)**, 화면 목업 반영 (2026-12-12). P1~P9 구현 완료, **P10 목업 정합 진행 중 (2026-12-15)**: 2026-12-17 기준 UIR-MK-01~20, 25, 26 머지, 21·24·28 로컬 검증 완료(검수·PR 대기), 23·27 미착수([진행 기록](PROGRESS.md)).
> 이 문서가 UIR 요구사항의 기준이다. 2026-12-11 개정으로 대체된 요구사항은 [11장](#11-대체된-요구사항-2026-12-11)에 남긴다.
> 구현은 [테스트 정책](TEST_POLICY.md) 순서(스펙 → 테스트 → 구현)를 따른다.

## 1. 배경과 목표

이 프로젝트는 티켓 오픈 트래픽을 감당하는 대기열 서비스 **Virtual Room**으로 시작했다.
목적은 트래픽이 몰릴 때 버티는 아키텍처를 직접 만들고, 문제를 겪고, 해결해 보는 것이었다.
Phase 1~7에서 좌석 동시성, Redis 대기열, 부하·장애 테스트로 그 구조를 검증했다.

실제 콘서트 판매·결제·재고 운영은 사이드 프로젝트로 감당할 수 없고, 이미 각 예매처가 제공한다.
그래서 서비스는 **티켓팅 연습장 IGoTTicket**으로 방향을 바꾼다(2026-12-11).
Virtual Room은 버리지 않고 **실전 모의 티켓팅의 서버 엔진**으로 쓴다.

| 기존 자산 | 개정 후 쓰임 |
| --- | --- |
| Virtual Room (대기열, 좌석 선점 Lua, 예매) | 실전 모의 티켓팅: 가상 공연을 만들고 봇과 실제로 좌석을 겨룬다 |
| 티켓팅 연습 게임 (`/practice`, game 서비스) | 좌석 게임(연습·챌린지)과 새 빠른 클릭 게임 |
| 클릭 순위 모델 (4장) | 빠른 클릭 게임의 순위 계산, 실전 모드 봇의 클릭 시각 분포 |
| 외부 공연 수집 (`ExternalConcerts`, AGG) | 로그인 사용자용 콘서트 모아보기. 수집은 로컬에서만 검증한다 |

## 2. 결정 사항

### 2026-12-06 ~ 12-09

| ID | 결정 | 개정 후 상태 |
| --- | --- | --- |
| D-1 | "콘서트" 탭은 한 홈에서 여러 공연을 모아 보여준다 | 유지. 로그인 사용자 전용으로 바뀐다(D-6) |
| D-2 | 클릭 순위는 가장 빠른 순서로 매기고, 참여 인원이 적으면 가상 참여자로 채운다 | 유지. 계산 위치가 game으로 바뀐다(D-8) |
| D-3 | "오픈 후 클릭까지 N초" 표시는 필수다. OPEN-01~04의 `ticketOpenAt`을 쓴다 | **대체**. 오픈 시각은 가상 공연이 가진다(D-10) |
| D-4 | "회원님에게 맞는 추천 콘서트"를 구현한다 | **부분 대체**. 이력 기반 추천은 근거 데이터가 없어 보류하고, "5일 안에 시작하는 공연" 캐러셀로 대신한다(D-16) |
| D-5 | `N` = 10,000, 오픈 직후 몰림 분포(`W` = 120초, `τ` = 10초), ms 정밀도 | 유지 |

### 2026-12-11 사용자 확정

| ID | 결정 |
| --- | --- |
| D-6 | 홈(`/`)은 티켓팅 연습이다. 콘서트 모아보기는 `/concerts`로 옮기고 로그인 사용자만 본다. 외부 수집은 로컬에서만 검증한다 |
| D-7 | 서비스 경계: 서버 동시성이 걸린 콘텐츠는 core, 프론트에서 흉내 내는 게임은 game이 맡는다 |
| D-8 | 빠른 클릭 게임은 game에서 클릭 시각과 가상 참여자 계산식으로 순위를 낸다. 익명으로도 할 수 있다 |
| D-9 | 실전 모의 티켓팅은 챌린지와 별개 모드다. 로그인 사용자 전용이고, 기존 Virtual Room의 공연·좌석·예매 테이블과 Redis를 그대로 쓴다 |
| D-10 | 실전 모드는 매번 가상 공연을 새로 만든다. **개인 모드**(사용자 + 봇)와 **공용 모드**(정해진 시각, 여러 사용자 + 봇)가 있다. 지난 공연은 지우지 않고 기록으로 남긴다 |
| D-11 | 실전 모드 흐름: 브리핑 → 오픈 전 대기(서버 시계 카운트다운) → 오픈 클릭 → 대기열 → 좌석 단계 → 예매. 좌석 단계 화면은 game의 단계 컴포넌트를 재사용한다 |
| D-12 | 내비바에 서버 기준 현재 시각을 표시한다. 클릭 판정 기준(서버 시각)과 화면 시각을 맞추는 장치다 |
| D-13 | 로그인 사용자가 챌린지 모드나 실전 모드를 성공하면 순위·시간 기반 포인트를 준다 |
| D-14 | 포인트로 펫(캐릭터)을 키우는 방치형 성장 콘텐츠와, 실전 모드에서 포인트를 거는 배수 도전을 기획한다. 포인트는 구매·양도·환전할 수 없다 |

### 2026-12-12 사용자 확정 (화면 목업 검토)

| ID | 결정 |
| --- | --- |
| D-15 | 화면 톤을 나눈다. 실전 모의 티켓팅과 콘서트 모아보기는 실제 예매 사이트처럼 정보를 주는 사이트 톤이다. 연습 홈, 빠른 클릭, 좌석 게임(연습·챌린지)은 게임 톤이다. 화면 문구는 기능 설명만 쓰고 홍보 문구는 쓰지 않는다. 2026-12-30 사용자 결정으로 빠른 클릭은 사이트 톤으로 바꾸고 판이 끝난 뒤의 기록만 게임 톤을 유지한다([QC-07](CONTENT_SPEC.md#qc-07-예매처처럼-보이는-연습-화면)) |
| D-16 | 콘서트 모아보기 상단 배너는 오늘부터 5일 안에 시작하는 공연을 보여주는 캐러셀이다 |
| D-17 | 배너와 결과 화면은 랭킹을 보여준다. 연습 홈은 모드별 랭킹, 실전 결과는 회차 랭킹과 이달의 배수 도전 랭킹이다 |
| D-18 | 실전 모드 좌석 수는 최대 10,000석까지 설계한다. 1,000석을 넘는 템플릿은 "추후 예정"으로 표시하고, 부하 테스트로 감당되는지 확인한 뒤 연다 |
| D-19 | 실전 모드 화면은 일반적인 공연 예매 사이트의 구조와 테마를 따른다: 공연 상세 페이지(브리핑·오픈 전 대기) → 대기열 팝업 → 예매창(단계 표시줄, 좌석도, 예매 정보 패널) → 예매 완료. 좌석 단계는 game의 단계 로직을 쓰되 화면은 예매창으로 새로 그린다(D-11의 "단계 컴포넌트 재사용"을 바꾼다). 특정 예매처의 화면·로고·이름은 쓰지 않는다 |

### 2026-12-15 사용자 확정 (목업 정합)

| ID | 결정 |
| --- | --- |
| D-20 | 승인된 목업 「IGoTTicket 개정안 UI」에서 생기는 기능을 기획에 추가한다. 현재 DB 구조와 서버 규칙으로 가능한 것(A: 화면만, B: 스키마 변경 없는 서버 조회 추가)은 먼저 구현하고, 새 데이터·DB 변경·새 규칙·꺼진 플래그가 필요한 것(C)은 [결정 대기](#p10-결정-대기-작성자-제안)로 두었고, 2026-12-15 사용자가 [결정표](#2026-12-15-사용자-결정-p10-결정-대기-q01q19)로 모두 확정했다. 목업의 이름·숫자·날짜는 예시이며 요구사항이 아니다 |

### 2026-12-15 사용자 결정 (P10 결정 대기 Q01~Q19)

| 질문 | 사용자 결정 |
| --- | --- |
| Q01 공용 회차 | 격리 환경에서 먼저 켜서 회차 생성·랭킹·예매를 확인하고, GKE 테스트 환경이 공개 주소라는 노출 범위를 확인한 뒤 별도 운영 단계로 켠다 |
| Q02 TODAY | KST 오늘 게임으로 받은 포인트만(챌린지·실전·배수 도전 당첨). 펫 방치 보상·구매·배수 차감 제외, 라벨에 범위 표시(UIR-MK-27) |
| Q03 HIGH SCORES 기간 | KST 주간(월요일 00:00 시작) 랭킹을 새로 정의한다(UIR-MK-24) |
| Q04 배수 도전 | 테스트 환경에서만 켠다. 단 UIR-BET-01의 선행 조건(사행성 법률 확인 완료, 활성화 시점의 명시적 사용자 승인)은 그대로 적용하고, GKE 테스트 환경이 공개 주소라는 노출 범위를 확인한 뒤 켠다 |
| Q05 빠른 클릭 조기 클릭 | 최근 기록에 EARLY로 남긴다(기기·계정 범위, 업로드·최고 기록·공개 랭킹 영향 없음, UIR-MK-25) |
| Q06 이후 회차 | 이미 생성된 회차만 표시, 없으면 숨김 |
| Q07 공연 속성 | 가상 공연 템플릿에 단독판매·인터미션 속성을 추가해 상세에 표시(UIR-MK-26) |
| Q08 대기열 새로고침 | 세션 복원 유지, 안내 문구를 사실대로(순서 유지, 연결 끊김·시간 초과 시 만료 가능) |
| Q09 좌석 게임 조작 | 선택 후 확인 유지, 단계 표시줄은 읽기 전용 |
| Q10 도달 라운드 | 마지막으로 완료한 라운드 |
| Q11 좌석 게임 등록 | 최고 기록 수동 등록 유지 |
| Q12 브리핑 정답 | 저장된 값만으로 채점한다. 확보 좌석의 구역이 목표 구역과 같은지를 정답으로 표시한다. 선택 회차는 저장되지 않고 결과 응답에 회차 검사 결과도 없으므로, 회차는 채점하지 않고 목표 회차를 안내로만 보여 준다(작성자 제안: 예매창은 좌석 단계로 넘어갈 때 목표 회차가 아니면 진행을 막는다, `RealBooking.tsx`의 `next`) |
| Q13 단계별 기록 | 저장된 값(클릭, 완료, 총 소요)만 표시, 단계별 서버 저장 없음 |
| Q14 좌석 충돌 | 현행(다시 고름, 매진·만료만 최종 실패) |
| Q15 포인트 합계 | 이 방의 지급과 배수 도전 차감을 별도 줄로, 전후 잔액 없음(UIR-MK-23) |
| Q16 콘서트 수집 | 로컬 검증만, 배포는 보류 |
| Q17 마지막 수집 | 출처별 저장된 최신 확인 시각(`last_seen_at`)을 "마지막 확인"으로(UIR-MK-28) |
| Q18 입장 속도 | 표시하지 않음(`QueueService` 변경 없음) |
| Q19 보상 분해 | 원장 출처별 합계만 |

## 3. 정보 구조 (IA)

### 상단 내비게이션

| 구분 | 내용 |
| --- | --- |
| 주 메뉴 | "콘서트", "티켓팅 연습" 두 개 (UIR-01, 구현 완료) |
| 사용자 메뉴 | 이름 버튼 드롭다운 (UIR-02, 구현 완료). 로그인 시 포인트 잔액을 표시한다(UIR-PT-05) |
| 서버 시계 | 오른쪽 인증 및 헤더 조작 영역에 `20:00:03.512` 형식 (UIR-CLOCK) |

내비바는 모든 화면에서 사이트 톤이다. 게임 톤은 본문에만 쓴다(D-15).

비로그인 사용자도 "콘서트" 메뉴를 본다. 누르면 로그인 화면으로 보내고, 로그인 후 원래 경로로 돌아온다. 이렇게 하면 UIR-01 테스트를 그대로 유지한다.

### 페이지

| 경로 | 현재 | 목표 |
| --- | --- | --- |
| `/` | 자체 공연 목록 | 티켓팅 연습 홈(게임 톤): 모드별 랭킹판, 스테이지 선택(빠른 클릭, 좌석 게임 연습·챌린지, 실전 모의 티켓팅), 다음 공용 회차 |
| `/concerts` | 없음 | 콘서트 모아보기 (로그인, 사이트 톤): 5일 안 공연 캐러셀, 출처 탭, 공연 카드, 페이지 이동. 기존 `ExternalConcerts` 화면 구조를 쓴다. 배포 환경에서 외부 수집이 꺼져 있으면 "준비 중" 안내 |
| `/practice` | 좌석 게임 | 유지. 홈의 좌석 게임 카드가 이 경로로 간다 |
| `/practice/quick-click` | 없음 | 빠른 클릭 게임 |
| `/real` | 없음 | 실전 모의 티켓팅 로비: 개인 모드 시작, 다음 공용 회차 |
| `/real/:roomId` | 없음 | 브리핑 → 대기 → 오픈 → 대기열 → 좌석 → 결과 |
| `/queue/:concertId` | 다크 전용 대기 화면 | 실전 모드 대기열 화면. 라이트 기본(UIR-10, 11) |
| `/pet` | 없음 | 내 펫 (로그인) |
| `/concerts/:id`, `/booking-room/:concertId`, `/bookings` | 자체 예매 흐름 | 라우트는 지우지 않는다. 주 경로에서 빠진다. 정리 여부는 9장 |
| `/external-concerts` | flag 뒤 별도 화면 | `/concerts`로 합친다 |

## 4. 클릭 순위 모델 (D-2, D-5, D-8)

빠른 클릭 게임의 순위 계산과 실전 모드 봇의 클릭 시각에 같은 모델을 쓴다.

### 가상 참여자 분포

| 값 | 기본 | 뜻 |
| --- | --- | --- |
| `N` | 10,000 | 참여 인원(실제 + 가상) |
| `W` | 120초 | 모든 가상 참여자가 누르는 구간 |
| `τ` | 10초 | 몰림 정도. 작을수록 앞쪽에 더 몰린다 |

- 실제 참여자 수 `R`, 가상 참여자 수 `V = max(0, N − R)`
- 가상 참여자의 클릭 시각은 `W`초에서 자른 지수 분포를 따른다. `t`초까지 누른 비율은
  `F(t) = (1 − e^(−t/τ)) / (1 − e^(−W/τ))`다.
  기본값이면 절반이 6.9초, 90%가 23초, 99%가 46초 안에 누르고, 120초에 모두 누른다.
- 내 기록이 `t`초일 때
  - 나보다 빠른 가상 참여자 = `t > W`이면 `V`, 아니면 `clamp(ceil(V × F(t)) − 1, 0, V)`. 같은 시각이면 나를 앞에 둔다
  - 순위 = 나보다 빠른 실제 참여자 + 나보다 빠른 가상 참여자 + 1, 전체 = `R + V`
  - 상위 X% = `ceil(순위 / 전체 × 100)`
- 예: 기본값이고 실제 참여자가 나뿐이면(R = 1, V = 9,999)

  | 내 기록 | 순위 | 상위 |
  | --- | --- | --- |
  | 0.214초 | 212위 | 3% |
  | 1초 | 952위 | 10% |
  | 3.512초 | 2,962위 | 30% |
  | 10초 | 6,321위 | 64% |
  | 120초 초과 | 10,000위 | 100% |

- 같은 입력이면 같은 결과가 나오도록 `exp`만 쓰는 닫힌 식으로 둔다. 순수 함수로 만들어 game 프론트와 core 봇 시뮬레이터가 같은 값을 쓴다.
- 결과 화면에 실제·가상 인원을 함께 표시한다. 가상 인원을 실제처럼 보이게 하지 않는다.

### 빠른 클릭 게임에서의 쓰임

- 실제 참여자는 나 한 명이다(R = 1). 순위는 위 계산식으로만 낸다.
- 기록은 서버 시계(5장)로 맞춘 오픈 시각부터 클릭까지의 ms다. 프론트에서 재므로 조작할 수 있다. 그래서 공개 랭킹은 두지 않고 내 기록만 저장한다.
- 클릭은 오픈 후 정확히 120,000ms까지 유효하다. 120,000ms를 초과하거나 기한 안에 누르지 않으면 120,001ms로 꼴찌를 표시한다.
- 오픈 전에 누르면 "아직 열리지 않았습니다"를 보이고 그 판은 실패로 끝난다. 실제 티켓팅의 조기 클릭과 같다.

## 5. 서버 시계 (D-12)

- `GET /api/time`은 공용 `serverClock`의 현재 시각을 epoch ms로 돌려준다. 인증이 필요 없다.
- 클라이언트는 요청을 몇 번(기본 5회) 보내 `offset = serverMs − (요청 시각 + 응답 시각) / 2`를 계산하고, 왕복 시간이 가장 짧은 측정값을 쓴다.
- HTTP `Date` 헤더는 초 단위라 쓰지 않는다.
- 동기화에 실패하면 시계를 숨기고 "서버 시간 확인 실패"를 표시한다. 기기 시각을 서버 시각처럼 보이지 않는다.
- 내비바 시계는 기기 시간대와 관계없이 KST(Asia/Seoul)로 표시한다.
- 탭이 다시 보일 때와 포그라운드에서 10분마다 공용 offset을 다시 측정한다. 숨겨진 탭에서는 주기 측정을 멈춘다. 새 측정이 진행되는 동안에는 기존 offset을 쓰고, 재측정이 모두 실패하면 마지막으로 성공한 offset을 그대로 쓴다(실패 표시는 한 번도 성공하지 못했을 때만, 검수 테스트 `keeps the last good offset when a resync fails`; 빠른 클릭 경계 `does not show an upload failure on the current round when retrying a previous best fails`), 빠른 클릭의 각 판에는 시작 시점의 offset을 적용한다.
- 내비바 시계는 별도 컴포넌트로 두고 100ms 간격으로 텍스트만 갱신한다. Layout 전체를 다시 그리지 않는다.
- 빠른 클릭 게임과 실전 모드 카운트다운은 같은 offset을 쓴다.

## 6. 실전 모의 티켓팅 (D-9, D-10, D-11)

개인 모드 P5의 세부 계약은 [실전 개인 모드 서비스](services/real.md)를 따른다.
공용 모드 P6의 생성, 참여, 결과 계약은 [실전 공용 모드 서비스](services/real.md#공용-모드-p6)를 따른다.

### 모드

| | 개인 모드 | 공용 모드 |
| --- | --- | --- |
| 공연 생성 | 사용자가 "시작"을 누르면 생성 | 스케줄러가 정해진 주기(기본 30분)로 생성 |
| 참여자 | 사용자 1명 + 봇 | 실제 사용자 여러 명 + 봇 (`N − R`명) |
| 오픈 시각 | 시작 시각 + 대기 시간(1·3·5분 중 선택, 기본 5분) | 회차 정각 |
| 난이도 | 템플릿에서 선택: 좌석 300·500·1,000석, 봇 1,000·3,000명. 3,000·5,000·10,000석은 추후 예정(아래 좌석 규모) | 고정: 500석, 참여 10,000명 |
| 상한 | 사용자당 동시 방 1개, 방 TTL 30분 | 동시에 열린 회차 최대 2개 |
| 의미 | 원하는 난이도로 언제든 연습 | 실제 티켓 오픈 같은 동시 접속. 매 회차가 실제 트래픽 스파이크 |

구현 순서는 개인 모드 → 공용 모드다. 두 모드는 엔진이 같고, 방을 누가 언제 여는지만 다르다.

### 좌석 규모 (D-18)

| 좌석 템플릿 | 상태 |
| --- | --- |
| 300·500·1,000석 | P5에서 연다 |
| 3,000·5,000·10,000석 | **추후 예정**. 로비에 비활성으로 보이고 "추후 예정"을 표시한다. API는 `400`으로 막는다 |

1,000석을 넘는 템플릿은 아래를 부하 테스트로 확인한 뒤 설정값으로 연다.

- 방 생성: `createConcert`가 좌석 10,000행을 만드는 시간과 DB 부하
- 봇 예매: 좌석 수만큼 생기는 예매 쓰기(최대 10,000건)가 오픈 직후 몰릴 때 선점 Lua와 DB의 처리량
- 좌석 화면: 좌석 10,000개를 그리는 프론트 렌더링과 좌석 API 응답 크기
- 보관: 방마다 쌓이는 좌석·예매 행과 정리 작업 시간

부하 측정은 [부하 명세](LOAD_TEST_SPEC.md)와 [AGENTS 실행 위치](../AGENTS.md#실행-위치-2026-12-09-사용자-변경)를 따르고, 실행 조건과 승인 범위를 따로 확인한다.

### 흐름

```
[로비] ─시작/입장─▶ [공연 상세: 브리핑 + 오픈 전 대기(서버 시계, 남은 시간)] ─오픈─▶ [예매하기 클릭]
   ─▶ [대기열 팝업: 실제 순번, SSE] ─READY─▶ [예매창: 관람일·회차 → 좌석 → 가격 → 예매 확인] ─▶ [예매 완료]
                                                        └ 매진·선점 실패 ─▶ [결과: 실패]
```

### 화면 구조 (D-19)

| 화면 | 구조 |
| --- | --- |
| 공연 상세 (브리핑, 오픈 전 대기) | 위: 방 정보 줄(모드, 방, 남은 방 시간). 왼쪽: 포스터와 공연 정보표(장소, 공연 기간, 관람 시간, 관람 등급, 등급별 가격). 오른쪽 예매 상자: 서버 시계, 오픈까지 남은 시간, 달력, 회차 목록, 예매하기 버튼, 이번 미션(예매할 회차·목표 구역). 아래 탭: 공연 정보, 좌석 배치도, 예매 안내. 오른쪽 아래 배수 도전 상자 |
| 대기열 | 공연 상세 위에 뜨는 팝업. 내 순번, 진행 막대, 뒤 인원, 예상 대기, 주의 문구. 라이트 기본, 다크 토글(UIR-10) |
| 예매창 | 창 형태. 위 단계 표시줄. 왼쪽 본문: 1 관람일·회차(달력과 회차, 미션 표시 없음) → 2 좌석 선택(보안문자 팝업 → 구역 미니맵 → 좌석도, 등급 범례) → 3 가격(일반 1매) → 4 예매 확인. 오른쪽 예매 정보: 포스터, 공연명, 선택 일시, 등급별 잔여석, 선택 좌석, 이전·다음 버튼 |
| 예매 완료 | 예매 번호, 좌석, 클릭 기록, 대기 순번, 총 소요, 포인트, 랭킹 배너(6-1장) |

- 결제는 없다. 가격 단계는 매수 선택만 있고 금액은 표시용이다.
- 플랫폼 흐름(`SITE_PRESETS`)은 보안문자와 구역 선택의 순서처럼 단계 순서만 바꾼다. 화면 형태는 하나다.
- 포스터 퍼즐은 실제 예매에 없는 단계라 예매창에 넣지 않는다. 좌석 게임에만 남는다.

### 브리핑 (방탈출의 문제 설명처럼)

방에 들어가면 이번 공연 정보를 먼저 준다. 브리핑 정보는 뒤 단계의 정답이 된다.

| 항목 | 예시 | 뒤 단계와의 연결 |
| --- | --- | --- |
| 아티스트, 공연명 | "가상 아티스트 ○○ 2027 투어 〈△△〉" | 예매창 예매 정보의 공연명·포스터 |
| 공연장 | KSPO DOME, 고척스카이돔, 올림픽홀 (실제 장소) | 좌석 배치와 구역 |
| 예매 플랫폼 흐름 | NOL, 인터파크, 멜론, YES24 (단계 순서만) | 좌석 단계 순서 (`SITE_PRESETS`) |
| 공연 일시, 회차 | "1월 16일 2회차 18:00" | 회차 선택 단계의 정답 (PRAC-13) |
| 오픈 시각, 좌석 수, 경쟁 인원 | "20:00 오픈, 500석, 10,000명" | 대기열, 매진 경쟁 |
| 목표 구역 (선택) | "R석 A구역" | 구역 선택 단계의 힌트 |

- 아티스트·공연명은 가상의 이름만 쓴다. 실존 인물을 쓰지 않는다.
- 플랫폼은 단계 순서만 반영하고 실제 사이트 화면·브랜드는 재현하지 않는다([연습 게임 명세](PRACTICE_GAME_SPEC.md)와 같은 원칙).
- 공연 템플릿(아티스트, 공연명, 공연장, 플랫폼, 회차 목록, 포스터)은 core의 정적 설정으로 시작한다.
- 브리핑은 공연 상세 페이지다. 대기열 뒤 예매창은 공연명과 포스터만 보이고 미션(회차·목표 구역)은 보여주지 않는다. 사용자는 상세 페이지에서 본 회차·구역을 기억해서 고른다.

### 오픈 전 대기 (공연 상세의 예매 상자)

| 요소 | 내용 |
| --- | --- |
| 서버 시계 | `19:55:00.512` (5장 offset 적용) |
| 남은 시간 | "오픈까지 04:59.488" |
| 예매 버튼 | 오픈 전 비활성("20:00 오픈"). 서버 시계가 오픈 시각에 닿으면 활성 |

### 오픈 클릭과 대기열

- 예매 클릭은 그 가상 공연의 대기열 `enter`다. 서버 수신 시각 − 오픈 시각이 클릭 기록이다.
- 오픈 전 요청은 `409 TICKET_NOT_OPEN`이며 기록하지 않는다.
- 순번은 실제 대기열 순번이다. 봇도 같은 대기열에 들어간다.
- 실전 공연은 공연별 입장 속도를 따로 둔다(기본 200명/초). 전역 기본값 5명/초로는 3,000번째가 10분을 기다린다.

### 봇 시뮬레이터

- core 안의 스케줄러가 HTTP를 거치지 않고 `QueueService`, `SeatReservationService`, `BookingService`를 직접 호출한다.
- 봇의 클릭 시각은 4장 분포에서 뽑는다. 같은 시드면 같은 시각이 나온다(테스트용).
- 봇은 실제 사용자와 같은 선점 Lua, 같은 DB 행을 두고 경쟁한다.
- 예매에 성공할 수 있는 봇은 최대 좌석 수만큼이다. 나머지 봇은 매진을 확인하고 나간다. DB 쓰기는 좌석 수만큼만 생긴다.
- 예매하는 봇은 봇 전용 계정 풀을 쓴다. 봇 계정은 로그인할 수 없다.

### 가상 공연과 데이터

- 공연은 기존 `createConcert`(좌석 포함 생성)를 재사용한다. 사용자에게 공연 생성 API를 직접 열지 않고, 실전 모드 API가 템플릿과 상한 안에서 대신 호출한다.
- `concerts`에 실전 공연 구분 컬럼을 추가한다(Flyway). 콘서트 모아보기, 관리자 통계, 좌석 게임의 공연 읽기에서 실전 공연을 뺀다.
- 공연, 좌석, 예매는 [실전 서비스 계약](services/real.md#결정-2026-12-13-pr-217-검수)의 보관 기간이 지나면 정리한다.
- 대기열 Redis 키는 `concertId` 단위라 새 공연마다 자동으로 분리된다.

### 결과

| 항목 | 예시 |
| --- | --- |
| 클릭 기록 | "3.512초" |
| 대기 순번 | "10,000명 중 2,962번째" (실제·봇 인원 함께 표시) |
| 좌석 | "A구역 12열 7번 확보" 또는 "매진" |
| 총 소요 | 오픈부터 예매 완료까지 |
| 포인트 | 획득 포인트, 배수 도전 정산 (7장) |
| 배너 (공용 모드) | 회차 랭킹과 이달의 배수 도전 랭킹 (아래 랭킹) |

## 6-1. 랭킹 (D-17)

| 랭킹 | 위치 | 대상과 순서 | 집계 주기 |
| --- | --- | --- | --- |
| 모드별 랭킹 | 연습 홈 랭킹판 | 챌린지, 좌석 게임 연습(공연장별): 기존 `GET /api/practice/ranking`의 도달 라운드 내림차순, 시간 오름차순. 실전 공용: 직전 회차 랭킹 상위 | 기존 기준 유지 |
| 회차 랭킹 | 실전 공용 결과 배너 | 그 회차에서 좌석을 확보한 실제 참여자. 총 소요 시간 오름차순, 같으면 클릭 기록 오름차순. 봇은 넣지 않는다 | 회차 |
| 이달의 배수 도전 | 실전 결과 배너 | 이번 달 배수 도전 성공으로 받은 포인트 합계 내림차순, 같으면 먼저 도달한 사람이 앞. 실패로 잃은 포인트는 빼지 않는다 | 월. 매월 1일 00:00(KST) 초기화 |

- 배너에는 상위 5명과 내 순위를 보인다. 내가 순위 밖이거나 대상이 아니면 내 줄 대신 상태(예: "매진으로 순위 없음")를 보인다.
- 회차 랭킹 머리에는 좌석 확보 인원과 실제 참여 인원을 함께 보인다(예: "좌석 확보 87명 / 실제 참여 214명").
- 빠른 클릭은 프론트에서 기록을 재므로 공개 랭킹에 넣지 않는다(4장).

## 7. 포인트와 성장 (D-13, D-14)

### 포인트 획득

로그인 사용자만 받는다. 값은 초기 제안이며 상수로 조정한다.

| 출처 | 조건 | 포인트 |
| --- | --- | --- |
| 챌린지 모드 | 서버에 기록이 저장된 판 | `10 × 도달 라운드`. 하루 최대 300 |
| 실전 개인 모드 | 좌석 확보 | 기본 50 + 순위 보너스(상위 1% +100, 10% +50, 30% +20) × 난이도 배수(최대 ×2). 포인트를 받는 판은 하루 5회 |
| 실전 공용 모드 | 좌석 확보 | 기본 100 + 순위 보너스 × 2 |
| 실전 공용 모드 | 참여 (실패 포함) | 10 |

- 챌린지 기록은 클라이언트가 보고하므로 조작할 수 있다. 그래서 하루 상한을 둔다. 실전 모드 결과는 서버가 판정한다.
- 지급은 출처 기록 하나당 한 번이다. 같은 결과로 두 번 받지 않는다(멱등 키).

### 포인트 원장

- 잔액을 직접 덮어쓰지 않고 거래 내역(원장)을 쌓는다. 잔액은 원장 합계다.
- 포인트는 **구매·양도·환전할 수 없다**. 유료 상품과 연결하지 않는다.
- 원장은 챌린지 기록과 실전 결과를 저장하는 core에 둔다. 지급식과 트랜잭션 경계는 [포인트 서비스 계약](services/points.md)을 따른다.

### 펫 키우기 (방치형)

- 포인트로 먹이·아이템을 사서 펫을 키운다. 펫은 경험치로 레벨이 오른다.
- 접속하지 않는 동안 펫이 시간당 소량의 포인트·경험치를 모은다. 최대 8시간분까지 쌓이고, 접속해서 받는다.
- 펫 종류와 꾸미기는 외형만 바꾼다. 게임 성능에 영향을 주지 않는다.
- 상세는 별도 명세로 쓴다(P9 착수 전).

### 배수 도전

실전 모드 오픈 전에 포인트를 걸고 목표를 고른다. 운이 아니라 실력에 거는 방식이다.

| 목표 | 성공 시 |
| --- | --- |
| 좌석 확보 | 건 포인트 × 1.5 |
| 상위 30% 안에서 좌석 확보 | × 2 |
| 상위 10% 안에서 좌석 확보 | × 3 |

- 실패하면 건 포인트를 잃는다.
- 걸 수 있는 포인트는 10 이상, `min(500, 잔액의 20%)` 이하다. 하루 5회까지다.
- 개인 모드는 기본 난이도 이상일 때만 걸 수 있다. 쉬운 난이도로 포인트를 불리는 것을 막는다.
- 무작위 배수(룰렛, 뽑기)는 두지 않는다.
- 정산은 서버가 결과 판정과 함께 한다. 화면에 목표별 성공 조건을 미리 보여준다.

## 8. 요구사항과 수락 기준

테스트 이름에 ID를 넣는다. 백엔드 클래스 이름은 구현 시 기존 패키지 구조에 맞춘다.

### P1 내비게이션 (프론트, 구현 완료)

| ID | 수락 기준 | 테스트 |
| --- | --- | --- |
| UIR-01 | 데스크톱·모바일 주 메뉴는 로그인 여부와 flag에 관계없이 "콘서트", "티켓팅 연습" 두 개다. 햄버거 버튼에 `aria-expanded`가 있고 모바일 메뉴는 항목 선택으로 닫힌다 | `components/Layout.test.tsx` ‘UIR-01 main navigation’: `desktop and mobile main menus have only two items (%s)`, `links main items to their routes`, `marks the hamburger expanded state and closes the mobile menu after navigation` |
| UIR-02 | 로그인 사용자는 이름 버튼("{이름}님", 펼침 화살표)으로 사용자 메뉴를 연다. 화살표는 접근 이름에 들어가지 않는다. 문의와 관리자는 flag와 권한에 따라 보인다. 항목 순서는 예매내역, 마이페이지, 내 펫(P9), 문의, 관리자, 구분선, 로그아웃이다. 외부 공연 flag와 관계없이 사용자 메뉴에서 "다른 예매처"를 제거한다. Esc, 바깥 클릭, 메뉴 밖 링크의 키보드 활성화, 항목 선택으로 닫히고 버튼에 `aria-expanded`가 있다. 메뉴가 열린 채 로그인이 해제되면(토큰 갱신 실패 등) 오류 없이 닫히고, 다시 로그인해도 닫힌 상태다. 메뉴가 열린 채 화면이 Layout 밖으로 바뀌어도 오류가 없다. 비로그인이면 이름 버튼 대신 로그인·회원가입이 있고, 모바일의 로그인·회원가입·예매내역은 누르면 해당 경로로 가며 모바일 메뉴가 닫힌다 | `Layout.test.tsx` ‘UIR-02 user menu’: `shows login and signup instead of a user menu for guests`, `navigates and closes the mobile menu from each auth link (%s, %s)`, `opens from the name button and lists items in order for a member with all flags on`, `shows a decorative expand arrow next to the name`, `adds the admin item only for administrators with the admin flag`, `hides flagged items when flags are off, even for administrators`, `closes with Escape, outside click and item selection`, `ignores other keys and toggles closed from the name button`, `closes the user menu without errors when the session ends while it is open`, `closes when a link outside the menu is activated from the keyboard`, `ignores outside presses after the layout is removed with the menu open`, `logs out from the user menu and closes it`, `lists main items then user items in the same order on mobile` |
| UIR-03 | `/bookings`, `/mypage`, `/inquiry`, `/admin` 직접 진입은 기존처럼 동작한다 | `Pages.test.tsx` 기존 테스트 유지 |
| UIR-04 | 자체 예매 상세의 일반 화면과 조회 실패 화면, 예매창 조회 실패 화면은 "예매내역으로" 버튼으로 `/bookings`에 이동한다. 예매 완료 화면은 `/bookings`로 이동하는 "예매 내역 보기" 버튼 하나를 제공한다. 관리자 공연 양식의 조회 실패 화면은 "관리자로 돌아가기" 버튼으로 `/admin`에 이동한다 | `ConcertDetail.test.tsx` ‘UIR-04’: `UX-06 ignores a response after leaving the detail`, `returns to bookings when the concert detail cannot load`; `BookingRoom.test.tsx` ‘UIR-04’: `keeps failed bookings on payment and allows retry without a queue token`, `shows concert fetch failure`; `ConcertForm.test.tsx` ‘UIR-04’: `returns to admin when the concert form cannot load` |

### P2 홈과 접근 (프론트, 구현 완료)

| ID | 수락 기준 | 테스트 |
| --- | --- | --- |
| UIR-HOME-01 | `/`는 티켓팅 연습 홈(게임 톤)이다. 스테이지 선택에 빠른 클릭(`/practice/quick-click`), 좌석 게임 연습·챌린지(`/practice`), 실전 모의 티켓팅(`/real`)이 있다. 아직 없는 화면(실전 P5)은 "준비 중"으로 비활성 표시한다. 빠른 클릭은 P4부터 열린다. 실전은 비로그인이면 "로그인 필요"를 표시하고 누르면 로그인으로 보낸다 | `pages/PracticeHome.test.tsx` ‘UIR-HOME-01’: `lists the playable stages with their routes`, `sends guests to login from the real-mode stage` |
| UIR-HOME-02 | 주 메뉴 "콘서트"는 `/concerts`로 간다. 데스크톱과 모바일에서 경로가 `/concerts`와 정확히 일치할 때만 활성으로 표시한다. 비로그인이면 로그인으로 보내고 로그인 후 `/concerts`로 돌아온다 | `components/Layout.test.tsx` ‘UIR-HOME-02’: `links the concerts menu to /concerts`, `marks the concerts link active only on /concerts (%s, %s)`; `AppRoutes.test.tsx` ‘UIR-HOME-02’: `redirects guests from /concerts to login with the return path`, `renders the practice home at /` |
| UIR-HOME-03 | `/concerts`는 `VITE_ENABLE_EXTERNAL_CONCERTS=true`이면 외부 공연 목록(기존 `ExternalConcerts` 구조: 출처 탭, 카드, 페이지 이동)을, 아니면 "준비 중" 안내를 보이고 외부 공연 API를 호출하지 않는다. 실전 공연은 나오지 않는다 | `pages/Concerts.test.tsx` ‘UIR-HOME-03’: `shows external concerts when the flag is on`, `shows the coming-soon notice without calling the API when the flag is off` |
| UIR-HOME-04 | 기존 `/external-concerts`는 `/concerts`로 이동한다 | `AppRoutes.test.tsx` ‘UIR-HOME-04’: `redirects /external-concerts to /concerts` |
| UIR-HOME-05 | 연습 홈 랭킹판은 챌린지와 좌석 게임 연습(공연장별) 상위 5개 기록을 `GET /api/practice/ranking`에서 읽는다. 실전 공용 랭킹판은 P6 전까지 숨긴다. 랭킹 읽기에 실패해도 스테이지 선택은 동작한다 | `PracticeHome.test.tsx` ‘UIR-HOME-05’: `shows the top five records per mode from the ranking API`, `keeps stage selection working when the ranking request fails`, `does not show a real round board before P6` |
| UIR-HOME-06 | `/concerts` 상단 캐러셀은 시작일이 오늘(KST)부터 5일 뒤까지인 외부 공연을 시작일 오름차순으로 최대 10개 보인다. 5초마다 넘어가고 정지·이전·다음·위치 점 조작이 있다. 해당 공연이 없으면 캐러셀을 숨긴다. `GET /api/external-concerts`는 선택 파라미터 `startFrom`·`startTo`(ISO 날짜, 양끝 포함)로 시작일을 거른다. 형식 오류나 `startFrom > startTo`는 `400` | `Concerts.test.tsx` ‘UIR-HOME-06’: `requests concerts starting within five days for the carousel`, `advances every five seconds and supports pause, previous, next and dots`, `hides the carousel when no concert starts within five days`, `hides the carousel when its request fails`, `shows a single concert with a fallback poster and no unsupported external link`, `discards a carousel response that arrives after unmounting`; `api/externalConcert.test.ts` ‘UIR-HOME-06’: `sends both date bounds when given`, `sends each date bound independently and omits absent bounds`; `ExternalConcertQueryServiceTest` ‘UIR-HOME-06’: `filters by an inclusive start date range`; `ExternalConcertApiIntegrationTest` ‘UIR-HOME-06’: `rejects a malformed or reversed start date range with 400`, `applies date bounds before ordering and paging`; catalog 후보 `CatalogEndpointTest` ‘UIR-HOME-06’: `filters by start date bounds and rejects bad ranges in the catalog candidate`; 브라우저 경로는 AGG-19 e2e |
| UIR-HOME-07 | 연습 홈의 Press Start 2P 스타일시트는 `frontend/index.html`의 head에 한 번 선언한다 | `PracticeHome.test.tsx` ‘UIR-HOME-07’: `loads Press Start 2P from the app HTML without adding a page stylesheet` |

### P3 서버 시계 (백엔드, 프론트, 구현 완료)

| ID | 수락 기준 | 테스트 |
| --- | --- | --- |
| UIR-CLOCK-01 | `GET /api/time`은 인증 없이 `200`과 `{ serverEpochMs }`를 돌려준다. 값은 전역 설정의 공용 `serverClock`에서 온다. core의 연습, 공연 수집 설정도 같은 Clock 인스턴스를 사용한다. 독립 game은 서버 Clock이 없을 때 기존 시스템 시계를 사용한다 | `TimeControllerTest` ‘UIR-CLOCK-01’: `returns the server clock epoch millis without authentication`, `shares the core clock with practice and the aggregator`, `uses the system clock when practice runs standalone` |
| UIR-CLOCK-02 | offset 계산은 순수 함수다. 측정값 여러 개 중 왕복 시간이 가장 짧은 것으로 `serverMs − (t0 + t1) / 2`를 낸다. 측정값이 없으면 실패를 돌려준다 | `utils/serverTime.test.ts` ‘UIR-CLOCK-02’: `uses the sample with the shortest round trip`, `returns null when there are no samples` |
| UIR-CLOCK-03 | 내비바에 서버 시계가 기기 시간대와 관계없이 KST(Asia/Seoul) `HH:mm:ss`로 보인다(2026-12-23 UIR-CLOCK-07로 소수점 제거). 동기화는 5회 측정한다. 실패 시 시계 대신 "서버 시간 확인 실패"를 보인다 | `components/ServerClock.test.tsx` ‘UIR-CLOCK-03’: `shows server time as HH:mm:ss after syncing`, `shows KST regardless of the device time zone`, `shows a failure notice when syncing fails`; `Layout.test.tsx` ‘UIR-CLOCK-03’: `renders the server clock in the header` (배너 역할과 표시 순서를 검사하며 DOM 깊이에 의존하지 않는다) |
| UIR-CLOCK-04 | 시계는 100ms마다 자기 텍스트만 갱신하며, 표시는 초가 바뀔 때 달라진다. Layout은 다시 그리지 않는다 | `ServerClock.test.tsx` ‘UIR-CLOCK-04’: `updates every 100ms without re-rendering its parent` |
| UIR-CLOCK-05 | 데스크톱 헤더에서 주 메뉴를 가운데 배치하고 우측에 시계와 인증, 테마 조작을 묶는다. 모바일에서는 시계와 테마, 전체 메뉴 버튼을 우측에 묶는다. 1280px 및 375px Chromium에서 배치를 확인한다 | `Layout.test.tsx` ‘UIR-CLOCK-05’: `groups the server clock with the header actions`; [Chromium 1280px 및 375px 배치 확인](evidence/uir-green-layout/README.md) |
| UIR-CLOCK-06 | 탭이 다시 보일 때와 포그라운드에서 10분마다 한 번씩 재측정하고 공용 offset을 갱신한다. 구독자가 사라지면 관련 리스너와 타이머를 해제한다 | `hooks/useServerOffset.test.ts` ‘UIR-CLOCK-06’ — `resyncs once for all consumers when the tab becomes visible`, `resyncs every ten foreground minutes and stops after the last consumer unmounts` |
| UIR-CLOCK-07 | **사용자 결정(2026-12-23):** 시각과 남은·경과 시간은 초까지만 표시하고 소수점을 뺀다. 계산은 밀리초를 그대로 쓴다. 적용 대상은 내비바 서버 시계, 빠른 클릭의 큰 시계·오픈 시각·카운트다운, 공연 상세의 서버 시각·일반 예매 시각·오픈까지·오픈 후 경과다. 실전 모드의 초 기록(클릭, 총 소요, 단계 시각, 회차 랭킹, 대기열 팝업의 내 클릭, 오차 보정)은 소수 둘째 자리까지 반올림한다. 빠른 클릭과 모의 예매의 기록은 바꾸지 않는다. **사용자 승인(2026-12-23, PR #335 검수):** 오픈까지 남은 시간은 올림, 경과 시간은 내림으로 초를 정해 오픈 전에 `00:00`이 보이지 않게 한다 | `features/real/briefing.test.ts` ‘UIR-CLOCK-07’: `formats clocks to whole seconds and real records to hundredths`; 바뀐 기존 단언: `ServerClock.test.tsx` UIR-CLOCK-03·04, `Layout.test.tsx` UIR-CLOCK-03, `QuickClick.test.tsx`의 카운트다운과 `tracks KST across midnight and locks the opening instant`, `RealDetail.test.tsx`의 서버 시각·오픈 시각 단언, `RealRoom.test.tsx`·`RealResult.test.tsx`·`QueueWait.test.tsx`의 실전 기록 단언 |

### P4 빠른 클릭 게임 (game, 프론트, 구현 완료)

| ID | 수락 기준 | 테스트 |
| --- | --- | --- |
| UIR-CLICK-01 | 가상 참여자 계산은 순수 함수다(4장 식). `t`가 커질수록 빠른 가상 참여자 수가 줄지 않는다. 기본값, R = 1일 때 0초 → 0명, 0.214초 → 211명, 3.512초 → 2,961명, 10초 → 6,320명, 30초 → 9,501명, 120.001초 → 9,999명이다. R ≥ N이면 0명이다. 순위 = 빠른 실제 + 빠른 가상 + 1, 전체 = R + V, 상위 % = ceil(순위 / 전체 × 100) | `features/practice/clickRank.test.ts` ‘UIR-CLICK-01’: `counts faster virtual participants for the reference times`, `never decreases as the click time grows`, `returns zero virtual participants when real participants fill N`, `computes rank, total and top percent`, `uses the supplied distribution options` |
| UIR-CLICK-02 | 초 표시는 순수 함수다. 3512ms → `3.512초`, 0ms → `0.000초` | `clickRank.test.ts` ‘UIR-CLICK-02’: `formats milliseconds as seconds with three decimals` |
| UIR-CLICK-03 | 시작하면 서버 시계 기준 3초 카운트다운 뒤 오픈된다. 오픈되면 버튼이 활성화되고, 클릭하면 서버 시계 기준 ms 기록, 순위(10,000명 중), 상위 %, 실제·가상 인원을 보인다. 오픈 전 클릭은 "아직 열리지 않았습니다"로 그 판이 실패로 끝난다. 다시 하기가 있다 | `pages/QuickClick.test.tsx` ‘UIR-CLICK-03’: `enables the button at open and shows the click record and rank card`, `fails the round when clicked before open`, `starts a new round from the retry button`; `AppRoutes.test.tsx` ‘UIR-CLICK-03’: `renders the quick click game at /practice/quick-click`; `PracticeHome.test.tsx` ‘UIR-CLICK-03’: `links the quick click stage to the game` |
| UIR-CLICK-04 | 기록은 localStorage에 로그인 계정별로 최근 20개와 최고 기록을 저장한다. 비로그인 기록과 기존 공용 키는 게스트 기록으로 유지한다. 로그인 사용자는 자신의 최고 기록을 갱신한 유효한 판 또는 대기 중인 최고 기록의 재시도만 `POST /api/practice/results`에 `mode='quick-click'`, `siteId='basic'`, `venueId=null`, `reachedRound=0`, `totalMs=클릭 ms`(0~120,000)로 올리고 최고 기록은 가장 빠른 값이다. 업로드 실패는 화면 흐름을 막지 않는다. 대기 중인 최고 기록은 다음 같은 계정의 로그인 상태 진입 또는 다음 유효한 클릭 결과에서 한 번 전송한다. 더 빠른 기록이 생기면 대기 기록을 교체하고, 성공한 기록은 다시 보내지 않는다. 공개 랭킹은 없다: `GET /api/practice/ranking?mode=quick-click`은 400 | `QuickClick.test.tsx` ‘UIR-CLICK-04’: `stores each record and the best in localStorage`, `uploads the record for logged-in users only`, `uploads only when the round beats the local best`, `keeps the result visible when the upload fails`; 경계 `QuickClick.test.tsx`: `waits for the sync attempt to finish before starting`, `uses device time and shows a notice when all sync samples fail`, `uses the click timestamp when the countdown timer has not run`, `uses the timeout result when a click arrives after the deadline before the timer runs`, `keeps the result and session best visible when storage is unavailable`, `starts fresh when the stored record data is malformed`, `ignores an upload failure from the previous round after retry`; `PracticeResultServiceTest` ‘UIR-CLICK-04’: `accepts a quick-click record and keeps the fastest as best`; `PracticeResultControllerTest` ‘UIR-CLICK-04’: `accepts both quick-click time boundaries`; `PracticeResultControllerTest` ‘UIR-CLICK-04’: `rejects an invalid quick-click record with 400`; `PracticeRankingQueryTest` ‘UIR-CLICK-04’: `rejects a quick-click ranking query` |
| UIR-CLICK-05 | 각 판은 시작 시점의 서버 offset으로 측정한다. 정확히 120,000ms 클릭은 유효하며 1ms 뒤에는 미클릭 판을 시간 초과로 끝낸다 | `pages/QuickClick.test.tsx` ‘UIR-CLICK-05’ — `accepts and uploads a click at exactly 120000 ms`, `keeps the starting offset for an active round after resync`; 변경된 타임아웃 수락 테스트 ‘UIR-CLICK-03’ — `ranks an untouched round last after the inclusive deadline without uploading it` |
| UIR-CLICK-06 | 게스트, 로그인 계정별 최고 기록은 서로 업로드를 막지 않는다. 다음 유효한 클릭 결과 또는 같은 계정의 재진입에서 실패한 최고 기록을 재전송하고 성공 시 대기를 해제한다. 더 빠른 판은 대기 중인 기록을 교체한다 | `pages/QuickClick.test.tsx` ‘UIR-CLICK-06’ — `isolates quick-click bests across guests and signed-in accounts`, `retries the failed best on the next valid click and stops after success`, `retries a persisted pending best only for its owner on reentry`, `replaces a failed pending best with a faster click` |

### P5 실전 개인 모드 (core, 프론트, 구현 완료)

[실전 개인 모드 계약](services/real.md)을 기준으로 한다. 백엔드 테스트 파일의 기준 경로는 `backend/src/test/java/com/ticketing/backend/domain/`이다. 표의 백엔드 문자열은 `@DisplayName`이다. 프런트 테스트 파일의 기준 경로는 `frontend/src/`이다. 프런트는 ID를 `describe` 이름에 넣고 표의 문자열을 `it` 이름으로 쓴다.

| 작업 | ID | 수락 기준 | 테스트 파일과 이름 |
| --- | --- | --- | --- |
| T5a | UIR-REAL-01 | 템플릿은 세 공연의 회차와 옵션을 반환한다. 방 생성은 목표 회차 공연 하나와 요청한 좌석을 만들고 브리핑과 오픈 시각을 `201`로 반환한다. 같은 시드의 미션은 같다. 활성 방 중복은 `409 REAL_ROOM_ACTIVE`다. 비로그인은 `401`, 잘못된 입력은 `400`이다. 방과 결과를 소유자만 읽으며 타인과 없는 방은 `404`다. 결과 API는 좌석 확보, 매진, 미완료 상태와 기록을 반환한다. 고정 회차가 과거여도 내부 생성은 성공하며 관리자 등록의 날짜 검증은 유지한다. V9는 BOT 1000계정을 추가한다. BOT 로그인은 잘못된 자격 증명과 같은 401 응답이다. 활성 방 조회는 본인의 WAITING 또는 OPEN 방을 200으로 반환하고 없으면 본문 없이 204를 반환한다. 코드가 지정된 오류는 기존 오류 필드에 선택 필드 `code`를 추가한다. | `real/controller/RealRoomControllerTest.java` — `UIR-REAL-01 세 템플릿의 회차와 난이도 옵션을 반환한다`, `UIR-REAL-01 방 생성은 201과 브리핑 및 오픈 시각을 반환한다`, `UIR-REAL-01 활성 방이 있으면 409 REAL_ROOM_ACTIVE를 반환한다`, `UIR-REAL-01 비로그인으로 실전 API를 호출하면 401을 반환한다`, `UIR-REAL-01 잘못된 템플릿과 옵션은 400을 반환한다`, `UIR-REAL-01 방과 결과는 소유자만 읽고 타인과 없는 방에는 404를 반환한다`, `UIR-REAL-01 결과 API는 좌석 확보 매진 미완료의 필드와 null을 반환한다`, `UIR-REAL-01 활성 방 조회는 본인의 WAITING 또는 OPEN 방을 200으로 반환한다`, `UIR-REAL-01 활성 방이 없으면 다른 사용자의 방과 닫힌 방을 제외하고 본문 없이 204를 반환한다`, `UIR-REAL-01 실전 오류 코드를 추가해도 기존 오류 응답 필드를 유지한다`<br>`real/service/RealRoomServiceTest.java` (Testcontainers) — `UIR-REAL-01 목표 회차 공연 하나와 요청한 구역별 좌석을 만든다`, `UIR-REAL-01 고정 회차가 과거여도 내부 방 생성은 REAL 공연을 저장한다`, `UIR-REAL-01 같은 시드는 같은 목표 회차와 서로 다른 두 구역을 만든다`, `UIR-REAL-01 동시 방 생성은 활성 방 한 건만 저장한다`, 경계 `Room creation preserves unrelated data integrity failures`, `UIR-REAL-01 V9는 기존 공연을 NORMAL로 두고 BOT 계정 1000개를 추가한다`<br>`auth/service/AuthServiceTest.java` — `UIR-REAL-01 BOT 계정의 로그인을 거부한다`, `UIR-REAL-01 BOT 로그인과 잘못된 자격 증명은 같은 응답을 반환한다`<br>`concert/controller/ConcertControllerTest.java` — `UIR-REAL-01 관리자 HTTP 등록은 과거 공연 날짜를 거절한다` |
| T5a | UIR-REAL-02 | 공연 목록과 검색은 REAL을 페이지와 총 건수에서 제외한다. REAL 공연 상세와 좌석 GET은 방 소유자에게만 응답하며 타인과 비로그인에는 404를 반환한다. 연습 게임은 목록을 통해 REAL을 제외한다. 운영 큐 스냅샷에는 REAL을 포함할 수 있다. core에는 관리자 통계 API가 없다. | `concert/service/ConcertServiceTest.java` — `UIR-REAL-02 목록과 검색의 페이지 및 총 건수에서 실전 공연을 제외한다`, `UIR-REAL-02 좌석 게임의 공연 포스터와 좌석 읽기에서 실전 공연을 제외한다`<br>`concert/controller/ConcertControllerTest.java` — `UIR-REAL-02 방 소유자는 실전 공연 상세와 좌석을 조회한다`, `UIR-REAL-02 실전 공연 상세와 좌석은 타인과 비로그인에 404를 반환한다` |
| T5a | UIR-REAL-09 | 만료 시각에 방을 닫고 공연, 좌석, 예매, 결과를 보존한다. 소유자는 닫힌 방을 조회하고 새 방을 만들 수 있다. | `real/service/RealRoomServiceTest.java` (Testcontainers) — `UIR-REAL-09 만료된 방을 닫고 공연 좌석 예매와 결과를 보존한다`, `UIR-REAL-09 닫힌 방을 조회하고 새 방을 만들 수 있다` |
| T5a | UIR-REAL-10 | 기본 상한에서 큰 좌석 옵션을 비활성으로 반환한다. 생성 요청은 `400 REAL_SEATS_LOCKED`다. 1,000석 초과 옵션은 부하 테스트 전까지 잠근다. 부하 테스트 후 상한을 올리면 목록 안의 해당 옵션이 열린다. | `real/controller/RealRoomControllerTest.java` — `UIR-REAL-10 기본 상한을 넘는 좌석 옵션을 비활성으로 반환한다`, `UIR-REAL-10 잠긴 좌석 옵션은 400 REAL_SEATS_LOCKED를 반환한다`, `UIR-REAL-10 좌석 상한 설정을 올리면 해당 옵션이 열린다` |
| T5b | UIR-REAL-03 | `enter`와 `replace`는 방 소유자에게만 허용한다. 오픈 전에는 `409 TICKET_NOT_OPEN`, 닫혔거나 만료된 방은 `410 REAL_ROOM_CLOSED`이며 대기열과 결과를 변경하지 않는다. 첫 성공 `enter`의 서버 수신 시각에서 오픈 시각을 뺀 값을 ms로 기록한다. 중복 진입과 교체는 첫 기록을 보존한다. | `queue/service/RealQueueEntryTest.java` (Testcontainers) — `UIR-REAL-03 오픈 전에는 409 TICKET_NOT_OPEN이고 세션과 결과를 쓰지 않는다`, `UIR-REAL-03 오픈 시각부터 최초 서버 수신 시각 차이를 클릭 ms로 저장한다`, `UIR-REAL-03 중복 진입은 최초 클릭 ms와 순번을 보존한다`, `UIR-REAL-03 실전 진입과 교체는 방 소유자만 할 수 있다`, `UIR-REAL-03 오픈 전 교체는 409 TICKET_NOT_OPEN이고 대기열과 결과를 변경하지 않는다`, `UIR-REAL-03 닫히거나 만료된 방의 진입과 교체는 410 REAL_ROOM_CLOSED를 반환한다`, `UIR-REAL-03 세션 교체는 최초 클릭 ms와 순번을 보존한다` |
| T5b | UIR-REAL-05 | 실전 공연은 `real.admit-rate-per-second`(기본 200명/초)와 `real.max-concurrent`(기본 200명)를 적용하며 예상 대기 시간은 해당 공연의 입장 속도로 계산한다. 기존 공연은 전역 설정과 기존 대기열 동작을 유지한다. | `queue/scheduler/QueueAdmissionSchedulerTest.java` — `UIR-REAL-05 실전 공연의 초당 입장에 실전 설정을 적용한다`, `UIR-REAL-05 실전 공연은 전역 정원과 별도로 실전 동시 입장 정원을 적용한다`, `UIR-REAL-05 일반 공연은 전역 입장 속도와 정원 제한을 유지한다`<br>`queue/service/RealQueueEntryTest.java` — `UIR-REAL-05 실전 대기열의 예상 시간에 실전 입장 속도를 적용한다`<br>기존 queue 테스트 유지 |
| T5c | UIR-REAL-04 | Java 계산식은 4장과 프런트 참조값에 일치한다. 같은 시드의 봇 클릭 시각은 같다. 봇은 내부 메서드로 기존 선점과 확정을 한 번 실행한다. 봇과 사용자의 같은 좌석 경쟁은 한 건만 확정한다. 봇 예매는 좌석 수 이하이고 큐 전용 봇은 매진 시 떠난다. | `real/bot/RealBotSimulatorTest.java` — `UIR-REAL-04 Java 분포의 빠른 가상 인원 수가 프런트 참조값과 일치한다`, `UIR-REAL-04 같은 시드와 봇 수는 같은 클릭 시각을 만든다`, `UIR-REAL-04 봇과 사용자가 같은 좌석을 노려도 한 건만 확정된다`, `UIR-REAL-04 봇 예매는 좌석 수를 넘지 않고 큐 전용 봇은 매진 시 나간다`<br>`booking/service/BookingServiceTest.java` — `UIR-REAL-04 봇 내부 예매는 기존 좌석 선점과 확정을 한 번만 실행한다` |
| T5c | UIR-REAL-11 | 실전 예매는 대기열 정원과 관계없이 방 소유권과 대기열 토큰을 검사한다. 닫혔거나 만료된 방은 유효한 토큰이 있어도 `410 REAL_ROOM_CLOSED`다. 취소는 `409 REAL_BOOKING_FINAL`이며 예매와 좌석을 유지한다. 결과는 소유자의 첫 성공 예매만 기록한다. | `booking/controller/RealBookingControllerTest.java` — `UIR-REAL-11 대기열에 여유가 있어도 실전 예매에는 토큰이 필요하다`, `UIR-REAL-11 방 소유자만 실전 예매를 할 수 있다`, `UIR-REAL-11 닫히거나 만료된 방은 유효한 토큰으로 예매해도 410 REAL_ROOM_CLOSED를 반환한다`, `UIR-REAL-11 실전 예매 취소는 409 REAL_BOOKING_FINAL이고 예매와 좌석을 유지한다`<br>`booking/service/BookingServiceTest.java` — `UIR-REAL-11 결과는 소유자의 첫 성공 예매 좌석과 시각을 보존한다` |
| T5d | UIR-REAL-06 | 공연 상세에 공연 정보, 전체 회차와 미션, 좌석 수, 경쟁 인원과 오픈 시각이 나온다. 서버 시계와 남은 시간을 표시하고 오픈 시각에 버튼을 활성화한다. 관람 시간 150분과 관람 등급 8세 이상을 표시하고 제목으로 CSS 포스터를 그린다. | `pages/RealDetail.test.tsx` — `shows the concert briefing, all rounds and the mission`, `shows server time and enables booking at openAt`, `shows the fixed running time, age rating and a CSS poster generated from the title`; 경계: `keeps booking disabled when the server clock cannot synchronize`, `keeps booking disabled after the room expires`, `allows another attempt when queue entry is rejected before open`, `shows a lobby link when the room cannot be loaded`, `closes booking when the queue API reports that the room has ended`, `offers a retry after a queue network error` |
| T5d | UIR-REAL-10 | 비활성 좌석 옵션은 로비에서 “추후 예정”으로 표시하며 생성에 쓸 수 없다. | `pages/RealLobby.test.tsx` — `disables unavailable seat options and labels them as coming soon`; 경계: `uses server availability and submits the chosen difficulty and template`, `links to an active room without creating another one`, `recovers the active room after another tab creates it`, `allows retrying lobby setup after the active room lookup fails`, `reports a server-side seat lock without leaving the lobby`, `disables creation when the server has locked every seat option`, `lets the user try again when a conflicting room can no longer be recovered`; `PracticeHome.test.tsx` ‘UIR-REAL-10’: `opens the real-mode lobby from stage 04 for signed-in users`; `AppRoutes.test.tsx` ‘UIR-REAL-10’: `protects both the real-mode lobby and detail routes`; `features/real/api.test.ts` ‘UIR-REAL-10’: `unwraps each real-mode endpoint and handles an empty active room response` |
| T5e | UIR-10 | `QueueWait`는 라이트 기본이며 다크 토글을 지원한다. 실전 모드에서는 공연 상세 위 팝업으로 열린다. | `pages/QueueWait.test.tsx` — `defaults to light and toggles dark mode` |
| T5e | UIR-11 | WAITING 중 SSE 순번, 진행률, 뒤 인원과 예상 대기 시간을 갱신하고 주의 문구를 표시한다. UX-07, UX-08 회귀를 유지한다. | `pages/QueueWait.test.tsx` — `updates position, progress, people behind and estimated wait on WAITING events`<br>기존 UX-07, UX-08 전체 |
| T5e | UIR-REAL-07 | READY 뒤 새 실전 예매창 컴포넌트에 단계 표시줄과 정보 패널이 나온다. 기본 순서는 회차 → 보안문자 → 구역 미니맵 → 좌석 → 가격 → 예매 확인이다. 플랫폼별 차이는 보안문자 위치(구역 미니맵 앞 또는 좌석 앞)뿐이다. 모든 흐름에서 구역 미니맵은 좌석 단계에 속하고 `melon`에는 별도 `SECTION_SELECT`가 없다. 금액은 표시용이며 결제 단계는 없다. 미션은 숨긴다. 다른 회차는 안내 뒤 돌아갈 수 있다. 목표 회차는 실제 좌석 API를 쓰고, 전체 매진이면 실패 결과를 표시한다. | `pages/RealRoom.test.tsx` — `opens the booking window on READY and follows the preset without the mission`, `moves only the captcha between the two positions in the seat step`, `shows the zone minimap within the seat step for melon`, `shows the price without a payment step before confirmation`, `shows the no-seats message for a different round and lets the user go back`, `loads live seats for the target round and confirms with the queue token`, `shows the sold-out result when no seats remain` |
| T5e | UIR-REAL-08 | 결과 API의 클릭 기록, 대기열 순번, 실제 인원과 봇 수, 첫 성공 예매의 좌석 확보 여부와 총 소요 시간을 표시한다. 기록이나 좌석이 아직 없으면 해당 값은 빈 상태로 표시한다. | `pages/RealRoom.test.tsx` — `shows click time, queue position, participant counts, seat and total time`, `shows an unfinished result without a seat or total time`<br>결과 API 응답 검증은 T5a UIR-REAL-01 |

P5 작업 배정 보정(2026-12-12): UIR-REAL-11 예매 규칙과 UIR-REAL-04의 봇 내부 예매 메서드는 T5b가 구현한다. T5c는 시뮬레이터만 맡는다.

P5 경계 테스트(작업자 추가, 수락 기준 보강):
- T5b 백엔드(`RealBookingControllerTest`, `BookingServiceTest`, `RealQueueEntryTest`, `QueueAdmissionSchedulerTest`, `RealRoomEntryTest`): `Owner booking attempt closes a sold-out REAL room`, `A seat conflict leaves the REAL room open while seats remain`, `Booking an unknown concert without a token returns 404`, `Internal bot booking rejects a non-BOT account before reservation`, `REAL booking rejects an admission for another user or concert`, `READY re-entry restores a missing entry using the original queue position and total`, `READY re-entry preserves the stored entry when Redis entry metadata is incomplete`, `REAL queue limits reject nonpositive capacity and admission rate`, `Recording another booking preserves the first result seat and time`
- T5f 서버 시계 offset 공유(5장, 이슈 #199): `hooks/useServerOffset.test.ts` ‘UIR-REAL-06’: `measures once and shares the offset across consumers`, `remeasures after a failed sync when a new consumer mounts`, 경계 `ignores a pending response from before the cache reset`
- T5h 스케줄러·지표 대상 제한(PR #200 검수): `QueueAdmissionSchedulerTest` ‘UIR-REAL-05’: `skips concerts of closed real rooms`; `TicketingMetricsTest` ‘UIR-REAL-05’: `registers queue gauges only for normal concerts and active real rooms`
- #202 UIR-REAL-05: 네 인자 지표 갱신의 DB 조회는 스냅샷 맵 갱신 밖에서 실행한다. 대상 공연은 등록된 게이지를 재사용하고, 대상이 아닌 공연의 판정은 최대 5초간 캐시하고, 캐시는 최대 1024개만 두며 넘치면 가장 오래 전에 판정한 공연을 내보낸다(작성자 제안: 존재하지 않는 공연 ID를 계속 보내도 메모리가 늘지 않게 한다). `TicketingMetricsTest` — `UIR-REAL-05 caches ineligible queue snapshot targets`, `UIR-REAL-05 does not block another snapshot on a colliding concert id`, `UIR-REAL-05 evicts the oldest ineligible queue target when the cache exceeds capacity`.
- T5c 봇(`domain/real/bot/*Test`): `UIR-REAL-04 internal queue entry reuses the REAL session without writing the owner's click`, `UIR-REAL-04 expiry stops future clicks and removes queued bots`, `UIR-REAL-04 next wake-up follows the first seeded click deadline`, `UIR-REAL-04 scheduler runs the simulator at its returned deadline`, `UIR-REAL-04 discovery and queue entry recover without duplicating a click`, `UIR-REAL-04 failed one-shot bookings release their queue slots`, `UIR-REAL-04 booking waits for READY and available seats and stops on closure`
- CI 보강(PR #200): `pages/RealRoom.test.tsx` ‘UIR-REAL-01’ `returns to the lobby for invalid room IDs without requesting room data`, ‘UIR-REAL-11’ `shows the result when booking opens for an already closed room`; Phase 7 Lua 재고정 `scripts/load/tests/test_phase7_redis_fixture_proxy.py`: `test_create_retries_forward_and_replay_the_p5_concert_kind`, `test_create_retries_recognize_the_pinned_diagnostic_image_script`
- T5e 프론트(`pages/RealRoom.test.tsx`, `AppRoutes.test.tsx`): `preserves the return path when a guest opens a real-mode queue, booking or result route`, `requires the queue admission before showing the booking form`, `refreshes the same zone after a seat conflict and lets the user pick again`, `shows the sold-out result after a conflict exhausts all seats`, `restores a saved real-mode session without entering again`, `retries seat loading and returns through the previous booking steps`, `keeps the seat step open when all seats are temporarily held`, `returns from the captcha to the previous choice for either preset`, `shows a return link when the room request fails`, `retries the result lookup and preserves zero-valued records`, `disables booking after the admission expires`, `rejects admission from a different concert`, `opens the result when the server closes the room during confirmation`, `keeps confirmation available after a transient booking error`

### P6 실전 공용 모드 (core, 구현 완료)

[공용 JSON 계약](API_SPEC.md#실전-공용-모드-api-p6)의 필드와 상태로 프런트 API를 모킹한다. 백엔드 이름은 `@DisplayName`에, 프런트 이름은 명시한 `describe` 아래에 그대로 쓴다.

| 작업 | ID | 수락 기준 | 테스트 |
| --- | --- | --- | --- |
| T6a | UIR-ROUND-01 | `real.public.enabled`가 정확히 `true`가 아니면 공용 API는 404다. 스케줄러는 기존 WAITING, OPEN 회차를 만료 시 종료하고 참여 지급과 도전을 정산한다. 새 회차 생성, 오픈, 봇 시작은 생략한다. 활성화하면 슬롯당 1회, 기본 30분 주기로 생성하고 기본 30분 후 오픈한다. 여러 인스턴스와 재실행에서도 슬롯당 1회이며 미종료 회차는 최대 2개다. 500석, 목표 10,000명, P5 템플릿 3종을 순환한다. V10은 기존 개인 행과 사용자당 활성 개인 방 1개의 제약을 보존한다. | `real/service/RealRoundSchedulerTest.java` — `UIR-ROUND-01 expires existing rounds without opening or creating rounds when public mode is disabled`, `UIR-ROUND-01 creates one 500-seat round per slot and rotates the three templates`, `UIR-ROUND-01 opens rounds at the configured lead and keeps at most two non-closed rounds`, `UIR-ROUND-01 creates a slot only once across instances and retries`<br>`real/repository/RealPublicMigrationTest.java` (Testcontainers) — `UIR-ROUND-01 migrates V9 rooms to PERSONAL and enforces public ownership and personal uniqueness`<br>`real/controller/RealRoundControllerTest.java` — `UIR-ROUND-01 returns 404 from public round endpoints when disabled` |
| T6a | UIR-ROUND-02 | 오픈 시 실제 참여 인원 `R`을 확정한다. P5 봇 실행을 한 번 시작하고 `max(0, 10000 − R)`명을 사용한다. `R = 0`에서는 10,000명, `R ≥ 10000`에서는 0명이다. | `real/service/RealRoundSchedulerTest.java` — `UIR-ROUND-02 freezes the joined count at open and starts exactly 10000 minus R bots once`, `UIR-ROUND-02 starts 10000 bots when nobody joined`, `UIR-ROUND-02 starts no bots when the real count reaches or exceeds 10000` |
| T6a | UIR-ROUND-03 | 다음 회차 조회는 미종료 회차의 브리핑, 시각, 참여 현황을 반환한다. 로그인 사용자의 오픈 전 참여는 중복 안전하며 개인 방 생성에 영향을 주지 않는다. 미참가자는 공용 대기열에 진입할 수 없고 참가자에게는 오픈 전 409, 종료 후 410을 적용한다. 공용 결과는 참가자별로 보존한다. | `real/controller/RealRoundControllerTest.java` — `UIR-ROUND-03 returns the next non-closed round with briefing and participation fields`, `UIR-ROUND-03 returns 204 when no round is available`, `UIR-ROUND-03 requires login and rejects joining at open or after closure`, `UIR-ROUND-03 joins once before open without blocking personal room creation`<br>`queue/service/RealPublicQueueEntryTest.java` — `UIR-ROUND-03 requires membership for public queue entry and replacement`, `UIR-ROUND-03 rejects a joined user before open or after closure without recording an entry`, `UIR-ROUND-03 fills the joined user's first queue record and preserves it on retry`<br>`real/service/RealRoundBookingTest.java` — `UIR-ROUND-03 records results per participant without closing the public round` |
| T6b | UIR-ROUND-03 | 로비는 브리핑, 서버 시계 기반 카운트다운, 참여 인원을 표시한다. 오픈 전 등록 후 상세로 이동하고 이미 참가한 사용자는 바로 상세로 이동한다. 404 또는 204이면 공용 카드를 숨긴다. | `pages/RealLobby.test.tsx` — `describe('UIR-ROUND-03 public lobby')`, `shows the next public round briefing, joined count and server countdown`, `joins the waiting public round and opens its detail`, `opens the public round detail without joining again`, `hides the public card when public rounds are disabled or unavailable` |
| T6a | UIR-ROUND-04 | 랭킹은 좌석 확보 실제 참가자만 총 소요 시간, 클릭 기록 순으로 매긴다. 봇은 제외한다. `limit`은 상위 목록에만 적용하며 집계와 내 순위는 전체 기준이다. | `real/service/RealRoundRankingTest.java` — `UIR-ROUND-04 ranks only real users with seats by total time then click time`, `UIR-ROUND-04 limits the items without limiting the counts or my rank`, `UIR-ROUND-04 returns null for my rank when I have no secured seat`<br>`real/controller/RealRoundControllerTest.java` — `UIR-ROUND-04 returns the ranking JSON and defaults limit to five` |
| T6b | UIR-ROUND-04 | 공용 결과 배너에 상위 5명, 내 순위, 좌석 확보 인원과 실제 참여 인원을 표시한다. `me`가 null이면 순위 없음 상태를 표시한다. | `pages/RealResult.test.tsx` — `describe('UIR-ROUND-04 public result ranking')`, `shows the top five, my rank outside the top five, and both participant counts`, `shows an unranked state when my rank is null` |
| T6a | UIR-ROUND-04 | (P6 결정) 좌석을 확보한 참가자의 추가 예매는 409 `REAL_ALREADY_SECURED`다. 한 참가자의 성공으로 회차는 닫히지 않는다. `GET /api/real/rounds/last/ranking`은 최근 CLOSED 회차 랭킹 또는 204다 | `RealRoundServiceTest` ‘UIR-ROUND-04’: `rejects an extra booking after securing a seat with 409 REAL_ALREADY_SECURED`, `keeps the round open after one participant secures a seat`; `RealRoundControllerTest` ‘UIR-ROUND-04’: `returns the last closed round ranking or 204` |
| T6b | UIR-HOME-05 | (P6 결정) 연습 홈의 실전 공용 랭킹판은 직전 회차 랭킹 API가 랭킹을 돌려줄 때만 보인다. 404·204·실패면 숨긴다 | `pages/PracticeHome.test.tsx` ‘UIR-HOME-05’: `shows the last public round board only when the API returns a ranking` |

P6 공용 매진 판정(사용자 결정): `RealRoundBookingTest` ‘UIR-ROUND-04’: `reports sold out to participants without a seat once the round closes sold out`, `reports not finished when the round expires with seats left`

UIR-ROUND-01 공용 API의 플래그 검사는 서비스에서 수행한다. `RealRoundControllerTest` — `delegates public round requests to the service without a separate feature check`.

P6 경계 테스트(작업자 추가): T6a 백엔드(`domain/real/**/RealRound*Test`, `RealPublicMigrationTest`, `RealPublicQueueEntryTest`): `closes the round when the last seat is secured`, `reports sold out to both participants after one attempts booking a sold-out round`, `starts and stops the enabled public scheduler`, `rejects non-positive public round timing settings`; T6b 프론트(`RealLobby.test.tsx`, `RealResult.test.tsx`, `PracticeHome.test.tsx`): `keeps the public card usable after a join request fails`, `shows an open round to a nonparticipant without offering to join`, `waits for server clock synchronization before allowing a join`, `highlights my row once when I am already in the top five`, `keeps personal results free of public ranking requests`, `keeps the booking result visible when the round ranking request fails`, `shows an empty real round board when a round has no ranked players`

P6 테스트 결정성(이슈 #216): `RealRoundSchedulerTest` ‘UIR-ROUND-01’: `uses the fixed slot clock in the test context`; 테스트 DB 연결 한도(PR #217 CI): `IntegrationDataSourceTest` `T10d caps the Hikari pool for shared PostgreSQL integration tests`
P6 백그라운드 스케줄링 차단(G-C3) [`no scheduled job runs by itself in test contexts`](../backend/src/test/java/com/ticketing/backend/support/IntegrationDataSourceTest.java)

PR #217 검수 반영: `RealRetentionJobTest` ‘UIR-REAL-09’: `drains every due room in batches within one run`, 경계 `commits the first retention batch when the second batch fails`; `RealBetControllerTest` ‘UIR-REAL-09’: `returns my bet after the room concert was cleaned up`; `IntegrationDataSourceTest`: `UIR-REAL-09 disables the retention cron in test contexts`

실전 데이터 보관(2026-12-13 사용자 결정 7일): 하루 1회 배치별로 커밋하며 정리 대상이 없을 때까지 반복한다. `RealRetentionJobTest` ‘UIR-REAL-09’: `deletes concert, seats and bookings of rooms closed more than seven days ago`, `keeps rooms, results and round rankings`, `skips rooms closed within seven days and active rooms`, `removes the queue redis keys of the deleted concert`; `RealRoomControllerTest` ‘UIR-REAL-09’: `returns a result after the room concert was cleaned up`; 경계: `UIR-REAL-09 leaves inventory and queue keys intact when no room is due for retention`, `UIR-REAL-09 removes a waiting session without an admission token`, `UIR-REAL-09 finishes queue cleanup when a user index expires after scan`, `UIR-REAL-09 rejects retention settings with zero days or zero batch size`

UIR-REAL-09 정리된 방의 대기열 화면은 `concertId: null`이면 대기열 연결 없이 결과 보기 링크를 제공한다. `pages/RealRoom.test.tsx`, `describe('UIR-REAL-09 archived room queue')` — `links to the result without connecting to the queue for an archived room`.

### P7 포인트 (core, 프론트, 구현 완료)

T7a는 백엔드 원장, 지급, API를 구현하고 T7b는 메뉴와 결과 화면을 구현한다. 백엔드는 `@DisplayName`에, 프론트는 명시한 `describe` 아래에 테스트 이름을 그대로 쓴다. 프론트는 [포인트 API JSON](API_SPEC.md#포인트-api-p7)으로 API를 모킹한다.

| 작업 | ID | 수락 기준 | 테스트 |
| --- | --- | --- | --- |
| T7a | UIR-PT-01 | V11의 원장은 유효한 사용자와 출처의 양수 지급만 저장한다. 출처 키는 유일하고 잔액은 사용자별 지급 합계다. 인증된 사용자는 자신의 잔액, KST 오늘 집계와 페이징된 이력을 읽는다. | `points/repository/PointLedgerMigrationTest.java` (Testcontainers) — `UIR-PT-01 enforces positive amounts, valid sources, user references and unique source keys`<br>`points/controller/PointsControllerTest.java` — `UIR-PT-01 returns my ledger balance and KST daily counters`, `UIR-PT-01 returns my newest grants in the requested history page`, `UIR-PT-01 rejects unauthenticated points reads and invalid history pagination` |
| T7a | UIR-PT-02 | 챌린지 결과 저장 시 `10 × reachedRound`를 지급한다. KST 하루 최대 300P이며 남은 한도까지 부분 지급한다. 소진 뒤에는 0을 반환하며 다른 모드도 지급하지 않는다. | `points/ChallengePointsIntegrationTest.java` — `UIR-PT-02 grants ten points per reached round for each saved challenge result`, `UIR-PT-02 partially grants up to 300 and resets the cap at KST midnight`, `UIR-PT-02 returns zero for non-challenge submissions` |
| T7b | UIR-PT-02 | 챌린지 종료 화면에 제출로 확정한 획득량과 조회한 오늘 누적액을 표시한다. 한도 소진으로 0P를 받은 결과도 표시한다. | `pages/Practice.test.tsx` — `describe('UIR-PT-02 challenge result points')`, `shows the saved challenge grant and refreshed daily total at game over`, `shows zero earned points when the challenge cap is exhausted` |
| T7a | UIR-PT-03 | 개인 성공은 [포인트 서비스 계약](services/points.md#지급과-집계)의 순위 보너스와 내림 규칙을 적용하고 KST 하루 5판까지만 지급한다. 공용 성공과 종료 참여는 별도 지급하며 등록만 한 사용자도 종료 시 10P를 받는다. 봇은 모든 지급에서 제외한다. 결과 조회는 원장 금액을 반환한다. | `points/RealPointsIntegrationTest.java` — `UIR-PT-03 applies personal rank thresholds and floors the difficulty multiplier and grant`, `UIR-PT-03 pays only the first five personal successes per KST day`, `UIR-PT-03 pays public success and adds participation points at round closure`, `UIR-PT-03 pays joined users without seats or queue entries when the round closes`, `UIR-PT-03 excludes BOT accounts and returns zero when no grant exists` |
| T7b | UIR-PT-03 | 실전 개인 및 공용 결과 화면은 양수 `pointsGranted`를 `+N P`로 표시한다. 0이면 획득 표시를 숨긴다. | `pages/RealResult.test.tsx` — `describe('UIR-PT-03 real result points')`, `shows pointsGranted for personal and public results`, `hides the points award when pointsGranted is zero` |
| T7a | UIR-PT-04 | core의 지급과 원본 변경은 같은 트랜잭션이다. game은 결과 저장 중 core 지급을 요청하고, 지급 요청 실패 시 결과를 롤백한다. 지급이 확정된 제출의 재시도에는 최초 지급액을 반환한다. 동시 지급에도 한도를 지킨다. | `points/ChallengePointsIntegrationTest.java` — `UIR-PT-04 rolls back a challenge result with its grant and pays once on retry`, `UIR-PT-04 enforces the challenge cap across concurrent submissions`<br>`points/RealPointsIntegrationTest.java` — `UIR-PT-04 rolls back a real success with its grant and pays once on retry`, `UIR-PT-04 rolls back public closure with its join grants and pays once on retry`, `UIR-PT-04 enforces the personal cap across concurrent grants` |
| T7b | UIR-PT-05 | 로그인 사용자 메뉴 버튼의 이름 옆에 `1,240P` 형식의 잔액을 표시한다. 비로그인 상태에서는 포인트 API를 호출하지 않는다. | `components/Layout.test.tsx` — `describe('UIR-PT-05 user menu balance')`, `shows the formatted points balance beside the signed-in user name`, `does not request the points balance for a signed-out visitor` |

P7 챌린지 지급 경로([포인트 서비스](services/points.md#트랜잭션과-응답)): core `InternalPointsControllerTest` ‘UIR-PT-04’: `grants a challenge result once through the internal bridge`, `rejects internal grants without the bridge secret`; game `PracticePointsBridgeTest` ‘UIR-PT-04’: `rolls back the saved result when the core grant call fails`, `returns the core grant on success`; 경계: `InternalPointsControllerTest` `rejects an invalid challenge round from the bridge`, `PracticePointsBridgeFilterTest` `rejects an invalid bridge credential configuration`, `practice-game/tests/test_candidate.py` `test_challenge_grant_failure_preserves_no_game_records`

P7 제출 ID(사용자 결정): `InternalPointsControllerTest` ‘UIR-PT-04’: `returns the first grant for a repeated submission id`; `PracticePointsBridgeTest` ‘UIR-PT-04’: `forwards the submission id to core`; `usePracticeBackend.test.ts` ‘UIR-PT-04’: `reuses the submission id when retrying the same registration`

UIR-PT-04 구버전 요청에 새로 지급할 때 `challenge:<sourceService>:<userId>:<resultId>`를 쓴다. 기존 `challenge:<resultId>` 행은 같은 사용자에 한해 원래 금액을 반환한다. `InternalPointsControllerTest` — `scopes new legacy grants to the source service and user`, `reuses an existing legacy grant only for its original user`.

P7 제출 ID 보존(UIR-PT-04, #210). 프론트는 계정과 등록 기록별 UUID를 localStorage에 보존하고 재진입해도 재사용한다. 성공한 등록의 UUID를 지운다. `usePracticeBackend.test.ts` ‘UIR-PT-04’ — `reuses a pending submission id across remounts and clears it on success`, `isolates pending submission ids by account and registration`, `reuses a submission id in memory when storage is unavailable`.

P7 경계 테스트(작업자 추가): game `PracticePointsBridgeTest` — `rejects malformed submission ids before saving the result`; `practice-game/tests/test_candidate.py` — `test_challenge_submission_id_reaches_core_over_http`; T7b 프론트(`pages/Practice.test.tsx`, `components/Layout.test.tsx`): `keeps a saved award visible when the daily points lookup fails`, `hides the previous award when a new best is awaiting registration`, `updates the visible balance after a challenge submission on the same page`

### P8 배수 도전 (core, game, 구현 완료)

| 작업 | ID | 수락 기준 | 테스트 |
| --- | --- | --- | --- |
| T8a | UIR-BET-01 | `real.bet.enabled` 기본값은 `false`이고 도전 API는 모두 404다. 어떤 배포 환경에서도 [10장의 법적 검토](#10-남은-확인-사항) 완료 후 사용자 승인으로만 플래그를 켠다. 활성 상태에서 REAL 방의 소유자 또는 공용 참가자만 오픈 전에 정수 `10 ≤ stake ≤ min(500, floor(balance × 0.2))`를 걸 수 있다. 범위 밖은 400, 오픈 시각부터 또는 동일 방 중복은 409, KST 당일 5회 소진은 429다. 차감과 등록은 원자적이며 동시 요청도 잔액과 한도를 지킨다. 내 도전은 200, 없으면 204다. | `real/controller/RealBetControllerTest.java` — `UIR-BET-01 returns 404 from all bet endpoints by default`, `UIR-BET-01 creates and reads my bet in personal and joined public rooms`, `UIR-BET-01 returns 204 without a bet and 404 without room access`, `UIR-BET-01 rejects invalid targets and stakes with 400`, `UIR-BET-01 returns 409 at open and for a duplicate bet`, `UIR-BET-01 returns 429 on the sixth bet and resets the limit at KST midnight`<br>`real/RealBetIntegrationTest.java` — `UIR-BET-01 serializes concurrent placements before checking the balance and daily limit`, `UIR-BET-01 rolls back placement and debit together` |
| T8b | UIR-BET-01 | 상세 오른쪽 미션 카드 아래에서 오픈 전 안내와 포인트 구매, 양도, 환전 불가 안내를 표시한다. 금액 입력과 한도 안의 50P, 100P, 200P 칩, 목표를 제공하고 `201` 후 내 도전과 갱신된 잔액을 표시한다. `204`는 내 도전 없음, `404`는 숨김, 중복, 오픈, 잔액 부족, 일일 한도 소진은 비활성 사유로 표시한다. | `pages/RealDetail.test.tsx` — `describe('UIR-BET-01 pre-open bet placement')`, `shows the bet box below the mission with eligible stake chips and points terms`, `submits the selected target and integer stake and refreshes the balance`, `hides the bet box when the bet endpoint returns 404`, `disables placement with a reason when open, already placed, or below the minimum balance`, `shows the daily limit reason after a 429 response` |
| T8a | UIR-BET-02 | V12는 기존 지급을 보존하고 등록 시 `BET_STAKE` 차감만 음수로 허용한다. 결과 판정과 함께 P7 분모로 `SEAT` ×1.5, `TOP30` ×2, `TOP10` ×3 목표를 판정한다. 성공 시 `BET_WIN`으로 지급액을 내림하고 실패는 추가 차감 없이 `LOST`로 정산한다. 판정과 원장 쓰기는 함께 롤백되며 모든 종료 경로와 재시도에서 한 번만 정산한다. | `points/repository/RealBetMigrationTest.java` (Testcontainers) — `UIR-BET-02 preserves V11 grants and enforces signed sources and unique bets in V12`<br>`real/RealBetIntegrationTest.java` — `UIR-BET-02 applies all fixed multipliers and floors the winning payout`, `UIR-BET-02 uses P7 competitor denominators at both rank thresholds`, `UIR-BET-02 settles sold-out and expired bets without a second debit`, `UIR-BET-02 settles only once across result retries and room closure`, `UIR-BET-02 rolls back the result and settlement when the win write fails` |
| T8b | UIR-BET-02 | 상세에서 고정된 세 목표와 배수, 성공 지급액과 실패 금액을 표시한다. 결과에서 내 도전의 `PLACED`, `WON`, `LOST` 상태를 읽어 각각 정산 대기, 지급, 차감으로 표시한다. `204` 및 `404`에서는 정산 표시를 숨긴다. | `pages/RealDetail.test.tsx` — `describe('UIR-BET-02 fixed bet targets')`, `previews the fixed target multipliers, floored payout and stake loss`<br>`pages/RealResult.test.tsx` — `describe('UIR-BET-02 bet settlement')`, `shows pending, won and lost settlements from my bet`, `hides settlement when my bet is absent or betting is disabled` |
| T8a | UIR-BET-03 | 개인 방에서 `seatCount ≤ 500`과 `botCount ≥ 1000`을 모두 만족할 때만 등록한다. 조건 미충족은 400이다. | `real/controller/RealBetControllerTest.java` — `UIR-BET-03 returns 400 for a personal room below the required difficulty`<br>`real/RealBetIntegrationTest.java` — `UIR-BET-03 enforces both inclusive personal difficulty boundaries` |
| T8b | UIR-BET-03 | 개인 방의 좌석 수와 경쟁 인원으로 난이도를 확인하고 조건 미충족 시 이유를 표시하며 등록을 비활성화한다. 공용 회차에는 개인 난이도 제한을 적용하지 않는다. | `pages/RealDetail.test.tsx` — `describe('UIR-BET-03 personal bet difficulty')`, `disables betting below the personal difficulty threshold`, `allows eligible personal rooms and skips the personal difficulty check for public rounds` |
| T8a | UIR-BET-04 | 현재 KST 월의 `BET_WIN` 합계 내림차순, 같은 합계는 먼저 달성한 순서로 순위를 매긴다. 실패 차감은 집계하지 않는다. 매월 1일 00:00 KST에 새로 집계한다. `limit`은 1~50 정수이며 기본값은 5다. 상위 목록과 별도로 내 순위 또는 `null`을 반환한다. | `points/MonthlyBetRankingIntegrationTest.java` — `UIR-BET-04 ranks wins by gross payout and breaks ties by earliest reach`, `UIR-BET-04 starts a new ranking at the first KST midnight of the month`, `UIR-BET-04 returns the monthly JSON with a default limit of five and my rank outside the list`, `UIR-BET-04 returns an empty list and null rank without wins and rejects invalid limits` |
| T8b | UIR-BET-04 | 공용 결과 배너의 두 번째 랭킹판 “이달의 배수 도전”에 월간 상위 5명과 내 순위 또는 순위 없음 상태를 표시한다. 랭킹 API가 `404`이면 월간 랭킹판을 숨긴다. | `pages/RealResult.test.tsx` — `describe('UIR-BET-04 monthly bet ranking')`, `shows the monthly board beside the round board with wins, won points and my rank`, `shows an unranked state when the monthly response has no rank for me`, `hides the monthly board when betting is disabled` |

P8 결정 테스트: T8a `PointsControllerTest` ‘UIR-BET-01’: `reports bets placed today and the bet cap`; `RealBetSettlementTest` ‘UIR-BET-02’: `settles open bets on every room and round close path`

P8 검수 반영: `DisabledRealBetsSecurityTest` ‘UIR-BET-01’: `keeps bets disabled for any value other than true`; `DisabledRealRoundsSecurityTest` ‘UIR-ROUND-01’: `keeps public rounds disabled for any value other than true`; `PointsControllerTest` ‘UIR-BET-04’: `rejects a monthly board limit outside 1 to 50`; `RealDetail.test.tsx` ‘UIR-ROUND-03’: `labels a public round detail as public mode`

P8 경계 테스트(작업자 추가): T8b 프론트(`RealDetail.test.tsx`, `RealResult.test.tsx`): `disables placement when my points summary already reports the daily cap`, `rejects fractional stakes and amounts outside the balance and absolute caps`, `shows lookup failures without enabling placement`, `responds to server conflicts and feature disablement after the bet box loads`, `preserves the successful placement if the refreshed balance lookup fails`, `shows a submission error and allows another attempt`, `highlights my monthly rank without adding a duplicate top-five row`, `keeps the booking result and round board visible when P8 lookups fail`

### P9 펫 키우기 (core, 프론트, 구현 완료)

확정된 요구사항(UIR-PET-*)과 테스트 연결은 펫 명세를 따른다. 7장의 방향(먹이·아이템, 경험치·레벨, 최대 8시간 방치 보상, 외형만 바꾸는 꾸미기)을 따른다.
> [P9 펫 키우기 명세](services/pet.md)

### P10 목업 정합 (프론트, core, game, 진행 중)

D-20. 목업 요소 137개를 분류했다(A 77, B 5(이 중 UIR-MK-22는 Q18로 이동), C 33, 이미 일치 22, [분석 원본](evidence/uir-mockup-gap-20261215/README.md)). 아래 요구사항 번호와 수락 기준은 작성자 제안을 사용자 지시(D-20)로 채택한 것이다. 표의 `F/`는 `frontend/src/`, `J/`는 `backend/src/main/java/com/ticketing/backend/domain/`이다. 각 묶음은 스펙 → 실패 테스트 → 구현 순서이고 기존 계약(UIR-CLICK-03 3초, UIR-CLICK-04 공개 랭킹 없음, D-15 톤, D-18 대형 좌석 잠금, D-19 예매 구조, UIR-02 사용자 메뉴)을 유지한다. B는 migration이 없고 응답 필드는 추가형이며, `QueueService.java`·대기열 Lua는 바꾸지 않는다(바꿔야 하면 멈추고 보고).

#### P10-A 기존 데이터로 구현

| 묶음 | 요구사항 ID 및 수락 기준 | 테스트 파일과 정확한 이름 | 수정 후보와 선행 조건 |
| --- | --- | --- | --- |
| 홈 요약 | UIR-MK-01 홈 띠에 회원 이름과 잔액, DAILY QUEST에 챌린지 및 개인 모드의 KST 오늘 사용량을 표시하며 게스트에게 인증 요청을 보내지 않는다. | Vitest `pages/PracticeHome.test.tsx` — `UIR-MK-01 shows the signed-in balance and KST daily progress without querying guest points`; 경계(작업자 추가) `keeps pending and failed home requests scoped to the active account` | F/pages/PracticeHome.tsx, 같은 이름의 테스트. 기존 points API 읽기. 같은 파일의 02, 03과 한 작업자 소유 |
| 홈 랭킹 | UIR-MK-02 랭킹을 스테이지 앞에 배치하고 기존 범위의 상위 기록, 범위 라벨과 정렬 규칙, 빠른 클릭 공개 순위 제외 안내를 표시한다. | Vitest `pages/PracticeHome.test.tsx` — `UIR-MK-02 puts scoped scoreboards before stages and explains the ranking rules` | 01과 동일 파일/작업자. `me`와 주간은 별도 |
| 홈 진입 | UIR-MK-03 카드가 설명과 계정/모드에 맞는 최고 기록을 표시하고, 연습과 챌린지를 선택한 모드로 열며 게스트 실전 진입이 로그인 후 복귀한다. | Vitest `pages/PracticeHome.test.tsx` — `UIR-MK-03 shows scoped bests and carries the selected mode into seat practice` | 홈 소유자는 PracticeHome.tsx만 수정. 시작 묶음 17과 `/practice?mode=practice\|challenge` 계약 합의. 홈 전용 하단 포함 |
| 빠른 클릭 | UIR-MK-04 제목 옆 최고 기록과 각 판 상태의 소수초를 표시하며 기존 3초 시작, 시간 초과, 조기 실패 및 가상 순위 계약을 유지한다. 단, 시작·다시 하기의 반복 입력(더블클릭, Enter 길게 누름)이 예매하기로 넘어가 조기 실패가 되지 않도록 단계마다 버튼을 새로 그리고, 판 시작 후 300ms 안의 예매하기 입력은 무시한다(실패로 치지 않음). 오픈은 시작 3초 후라 정상 입력은 잃지 않는다(작성자 제안 2026-12-16, 검수 지적 반영). | Vitest `pages/QuickClick.test.tsx` — `UIR-MK-04 renders countdown open elapsed and early delta on the existing boundaries`, `UIR-MK-04 ignores a repeated start input instead of failing the round early` | F/pages/QuickClick.tsx, 테스트. 05와 같은 작업자 |
| 빠른 클릭 | UIR-MK-05 기존 분포 기반 0–20초 그래프와 최근 기록, 범위 안 결과 강조, 서버 최고 기록 안내와 좌석 게임 링크를 표시한다. | Vitest `pages/QuickClick.test.tsx` — `UIR-MK-05 renders the click distribution and account-scoped recent history` | F/pages/QuickClick.tsx, F/features/practice/clickRank.ts, 테스트. 04와 함께 검증 |
| 공통 내비 | UIR-MK-06 티켓팅 연습 메뉴가 홈으로 가고 현재 화면을 강조하며, 우측에 라벨과 서버 시계를 표시하고 모바일 및 사용자 메뉴 조작을 보존한다. | Vitest `components/Layout.test.tsx` — `UIR-MK-06 links practice navigation to its home and labels the clock on both layouts` | F/components/Layout.tsx, ServerClock.tsx 및 테스트. 홈 파일 변경 불필요 |
| 개인 로비 | UIR-MK-07 개인 로비는 API 옵션을 선택 칩으로 표시하고 잠금, 활성 방 복귀, 생성 요청을 보존하며 보상 판수와 경쟁률/난이도 배수를 보여 준다. | Vitest `pages/RealLobby.test.tsx` — `UIR-MK-07 shows personal cap and server-equivalent difficulty with locked seat options`, 추가: `keeps personal room setup available when the points summary fails` | F/pages/RealLobby.tsx, 테스트. 기존 points/templates API |
| 공연 상세 개요 | UIR-MK-08 방 띠, 경로, 가상 포스터와 속성 표를 기존 브리핑 값으로 채우고 개인 모드 참가 구성을 표시한다. | Vitest `pages/RealDetail.test.tsx` — `UIR-MK-08 renders personal room metadata and the briefing poster without placeholder values` | F/pages/RealDetail.tsx, 테스트. 09와 같은 작업자 |
| 공연 상세 대기/탭 | UIR-MK-09 서버 오차, 오픈 전후 상태, 관람일과 회차, 미션과 3개 정보 탭이 실제 좌석 및 예매 순서를 안내한다. | Vitest `pages/RealDetail.test.tsx` — `UIR-MK-09 switches show tabs and shows elapsed time after opening` | F/pages/RealDetail.tsx, F/features/real/RoundCalendar.tsx 및 테스트. 08과 한 PR |
| 대기 팝업 | UIR-MK-10 라이트 팝업에서 클릭을 소수초로 표시하고 SSE/대체 조회를 구별하며 세션 복원과 READY 전환을 보존한다. | Vitest `pages/QueueWait.test.tsx` — `UIR-MK-10 shows queue transport state and formats the real click without changing recovery`, 추가: `polls without EventSource and discards an in-flight snapshot after the queue changes` | F/pages/QueueWait.tsx, RealQueue.tsx, hooks/useQueueSSE.ts 및 테스트. 상세 패널 재사용 시 08에서 읽기 전용 표현 컴포넌트를 추출하고 10은 가져오기만 함 |
| 예매창 시간/단계 | UIR-MK-11 남은 시간과 단계 상태를 보여 주고 KST 날짜 및 회차를 각각 선택하며 현재 흐름의 CAPTCHA 진입 순서와 정답 검증을 유지한다. | Vitest `pages/RealRoom.test.tsx` — `UIR-MK-11 separates date and round selection while preserving CAPTCHA order and expiry` | F/pages/RealBooking.tsx, F/features/real/booking/{RoundPicker,Captcha}.tsx 및 테스트. 12와 한 작업자 |
| 예매창 좌석/요약 | UIR-MK-12 구역/좌석 상태와 선택 범례, 일반 1매의 실제 표시 가격, 우측 요약과 확인을 제공하고 기존 토큰으로 확정한다. | Vitest `pages/RealRoom.test.tsx` — `UIR-MK-12 presents inventory prices and the selected seat through booking confirmation`, 추가: `keeps booking disabled when no rounds are available` | F/pages/RealBooking.tsx, F/features/real/booking/SeatMaps.tsx 및 테스트. 11과 한 PR |
| 결과 기본 | UIR-MK-13 결과에서 확보 여부, 좌석, 클릭, 순번, 총 소요와 그 의미를 표시하고 실전 로비/연습 홈으로 이동할 수 있다. | Vitest `pages/RealResult.test.tsx` — `UIR-MK-13 shows outcome wait percentile and measured milestones with both navigation links`, 추가: `grades only the secured zone and lists the target round after concert cleanup`, `keeps the secured seat visible if the briefing lookup fails`, `preserves both failure reasons and only lists milestones with stored times`, `shows a load failure and retries without leaving the result`, `does not request results for an invalid room id` | F/pages/RealResult.tsx, 테스트. 현 점수와 정산 컴포넌트 보존, 23의 응답 연결은 후속 |
| 수집 OFF | UIR-MK-14 콘서트 전용 사이트 톤의 준비 화면이 기능 안내와 홈 링크를 보여 주고, OFF에서 수집 요청을 내지 않는다. | Vitest `pages/Concerts.test.tsx` — `UIR-MK-14 shows the concert coming-soon panel without catalog requests` | F/pages/Concerts.tsx, 테스트. 다른 기능의 FeatureComingSoon에는 손대지 않음 |
| 캐러셀 | UIR-MK-15 추천 슬라이드에 실제 KST 일차, 기간, 장소와 유효한 예매 링크를 표시하고 기존 자동/수동 이동과 빈 목록 숨김을 유지한다. | Vitest 새 `components/ConcertCarousel.test.tsx` — `UIR-MK-15 shows concert lead days and dates with safe links and carousel controls` | F/components/ConcertCarousel.tsx, 독립 테스트. 14와 병렬 |
| 콘서트 목록 | UIR-MK-16 수집 ON에서 20건, 정렬 안내, 출처/포스터/장소/기간/링크 카드, 미수집 출처 및 로딩, 0건, 재시도 상태를 렌더링한다. | Vitest `pages/ExternalConcerts.test.tsx` — `UIR-MK-16 renders catalog cards and retries the same source and page`, 추가: `does not show a page-derived last-seen label for loaded concerts` | F/pages/ExternalConcerts.tsx, 테스트. 14, 15와 독립 |
| 좌석 게임 설정 | UIR-MK-17 시작 화면에서 초기 모드, 흐름 단계, 공연장, 수용량, 같은 스코프의 최고 기록/랭킹, 기본 레벨표를 보여 주고 로그인 복귀를 보존한다. | Vitest 새 `pages/PracticeStartMockup.test.tsx` — `UIR-MK-17 opens the chosen mode and updates flow best ranking and level panels` | F/pages/Practice.tsx의 READY 영역을 새 F/features/practice/PracticeReady.tsx로 분리, F/features/practice/PracticeBackendPanels.tsx, Practice.css. 홈 03과 계약만 공유. Practice.tsx/CSS는 17 → 18 → 20 순서로 넘김 |
| 좌석 게임 라운드 | UIR-MK-18 현재 preset의 단계 상태, 모드, 장소, 잔여 시간, 회차/구역 안내와 다음 라운드 실제 설정을 표시한다. | Vitest 새 `pages/PracticeRoundMockup.test.tsx` — `UIR-MK-18 tracks ordered stages and previews the next round without advancing the timer` | F/pages/Practice.tsx, Practice.css, F/features/practice/FlowSelections.tsx. 17 후, 19와 한 작업자 |
| 좌석 게임 단계 | UIR-MK-19 보안문자, 퍼즐, 좌석 선택의 기한/검증을 유지하며 예시 상태, 범례, 잔여, 선택 표시를 제공한다. | Vitest `features/practice/PracticePanels.test.tsx` — `UIR-MK-19 shows puzzle and seat feedback while rejecting invalid actions` | F/features/practice/{PracticePanels,SourceSeatMap}.tsx 및 테스트. 18과 한 PR |
| 좌석 게임 종료 | UIR-MK-20 종료 모달이 현재 실패 위치, 완료 기록, 누적 시간(제출·랭킹 기록은 현행대로 완료 라운드 기준, 실패한 라운드의 소요는 별도 라벨로만 표시, 사용자 결정 Q10: 도달 라운드는 마지막 완료 라운드, 규칙 변경 없음), 신규 최고, 등록 결과와 3개 CTA를 제공한다. | Vitest 새 `pages/PracticeGameOverMockup.test.tsx` — `UIR-MK-20 shows the failed step and completed round details without changing the submitted result` | F/pages/Practice.tsx, Practice.css, F/features/practice/{PracticePanels.tsx,usePracticeGame.ts}. 18/19 완료 후 소유권 이전 |

#### P10-B 스키마 변경 없는 서버 추가

B의 응답 필드는 추가형이다. UIR-MK-21의 `ranking.me`는 기존 순위/닉네임/라운드/시간 모양과 같은 레코드 또는 null, UIR-MK-23은 방 단위 원장의 `sourceType`별 지급 합계와 원장 합계다. 대기열 입장 속도(Q18)와 지급식 항목 분해(Q19)는 이번 B 범위가 아니다. 기존 구버전 응답에서 필드가 비어도 전체 카드와 흐름은 동작해야 한다.

| 묶음 | 요구사항 ID 및 수락 기준 | 테스트 파일과 정확한 이름 | 수정 후보와 선행 조건 |
| --- | --- | --- | --- |
| 연습 내 순위 | UIR-MK-21 동일 mode/site/venue/period/동률 순서에서 인증 사용자만 전체 기준 `me`를 받고, TOP 밖을 포함해 홈/시작/종료에서 한 번만 강조한다. | JUnit `PracticeResultControllerTest.java` — `UIR-MK-21 returns my rank outside the limit and no personalized rank to guests`. Vitest `PracticeHome.test.tsx` — `UIR-MK-21 highlights my practice rank once inside or outside the top five`. Vitest 새 `PracticePersonalRank.test.tsx` — `UIR-MK-21 shares the personal rank across the start and game-over boards` | J/practice/{controller/PracticeController.java,dto/PracticeRankingResponse.java,service/PracticeQueryService.java,repository/PracticeBestRepository.java}, F/api/practice.ts, F/pages/PracticeHome.tsx, F/features/practice/{PracticeBackendPanels,PracticeReady}.tsx. 기존 TOP 필드 유지, 사용자 ID 비공개, nickname 비교 금지. 동일한 스코프의 전체 순번을 DB에서 산출. 정렬은 reachedRound DESC, totalMs ASC, userId ASC. TOP과 me를 같은 읽기 시점에서 계산. J/practice/repository/PracticeBestRepository.java:24. 공개 응답에 개인정보/캐시 혼입 방지. GKE는 game으로 분기하므로 core와 game 양쪽 검증. `scripts/edge/caddy.py:44`, `deploy/gke-test/render.py:112`, `practice-game/src/main/java/com/ticketing/game/GameWebConfig.java:39`. 인증 헤더 없는 공개 랭킹에서 game의 현재 필수 식별자를 그대로 호출하지 않도록 기존 게스트 응답을 검증. A 홈 및 17/20 이후 UI 연결 |
| 실전 대기 정책 속도 | UIR-MK-22 **제외(사용자 결정 Q18: 입장 속도 표시하지 않음)**: 대기 응답에 입장 한도를 추가하려면 `QueueService.java`와 `QueueAdmissionScheduler.java`의 응답 생성부를 고쳐야 하고 Phase 7 고정값 검사가 걸린다. 이번 구현에서 제외한다 | — | — |
| 실전 보상 명세 | UIR-MK-23 결과 화면에 이 방에서 지급된 포인트를 원장의 `sourceType`별 합계(`REAL_PERSONAL`, `REAL_PUBLIC_SUCCESS`, `REAL_PUBLIC_JOIN`)와 원장 합계로 표시하고, 배수 도전은 등록 차감(`BET_STAKE`)과 당첨 지급(`BET_WIN`)을 각각 한 줄로 보여 주고 실전 지급 합계에 섞지 않는다. 도전을 등록하지 않았거나 기능이 꺼져 있으면 배수 줄을 숨긴다(사용자 결정 Q15, 전후 잔액 없음). 미지급·종료 전은 0 또는 숨김, 보관 정리 뒤에도 읽힌다. 지급식의 기본/순위/난이도 항목 분해는 하지 않는다(사용자 결정 Q19). 배수 줄은 기존 `BetSettlement`의 차감 표시와 합쳐 등록 차감을 `PLACED`·`LOST`·`WON` 어느 상태에서도 한 번만 보여 주고, 당첨 지급 줄은 `WON`일 때만 보여 준다 | JUnit `RealPointsIntegrationTest.java` — `UIR-MK-23 reports real points granted for the room by ledger source type`. Vitest `pages/RealResult.test.tsx` — `UIR-MK-23 renders the room's granted points by source type and keeps historical totals readable`, `UIR-MK-23 shows the bet stake and win once each apart from real grants`, `UIR-MK-23 hides bet lines when no bet was placed or bets are off`, `UIR-MK-23 shows the stake once for placed and lost bets and the win only when won` | J/point/{service/PointsService.java,repository/PointLedgerRepository.java}, J/real/{service/RealRoomService.java,dto/RealResultResponse.java}, F/api/real.ts, F/pages/RealResult.tsx, F/features/real/bet/BetSettlement.tsx 및 테스트. 13 이후. 지급식·원장·멱등성 변경 없음 |
| KST 주간 랭킹 | UIR-MK-24 연습 랭킹 API에 `period=WEEK_KST`를 추가한다(기존 `ALL`, `DAILY`, `WEEKLY` 계약은 그대로). KST 월요일 00:00부터 지금까지 `practice_result`에 제출된 결과 중 사용자별 최고 기록(도달 라운드 DESC, 누적 시간 ASC, userId ASC)으로 TOP과 `me`(UIR-MK-21)를 같은 스코프·기간으로 계산한다. 홈과 좌석 게임 시작·종료 화면의 랭킹(시작과 종료는 같은 랭킹 응답을 쓴다)은 이 기간을 요청하고 "THIS WEEK"로 표시한다. 스키마 변경 없음 | JUnit `PracticeRankingWeeklyTest.java` — `UIR-MK-24 ranks the best result per user within the current KST week`, `UIR-MK-24 starts the week at Monday 00:00 KST`, `UIR-MK-24 returns my weekly rank in the same scope and period`, `UIR-MK-24 keeps the existing ALL DAILY and WEEKLY periods unchanged`. Vitest `pages/PracticeHome.test.tsx` — `UIR-MK-24 shows this week's ranking with the KST week label`. Vitest `features/practice/PracticeBackendPanels.test.tsx` — `UIR-MK-24 requests the KST week and labels it THIS WEEK on the seat game start and game over screens` | J/practice/{controller,service/PracticeQueryService.java,repository}, F/api/practice.ts, F/features/practice/usePracticeBackend.ts, F/pages/PracticeHome.tsx, F/features/practice/PracticeBackendPanels.tsx. core와 game 양쪽(`practice-game test bootJar`) 검증. 순서: 21 → 24 → 27(홈·연습 API 파일 공유) |
| 빠른 클릭 EARLY 기록 | UIR-MK-25 오픈 전 클릭 판을 최근 기록에 `EARLY`로 남긴다. 저장은 기존처럼 기기·계정 범위이고, 기존 숫자 기록과 함께 재진입 후 복원된다. 업로드, 최고 기록, 재전송 대기, 순위 계산에는 넣지 않는다(공개 랭킹 없음 유지). EARLY 판 직후에는 어떤 업로드·재전송 요청도 보내지 않고, 이미 재전송 대기 중인 최고 기록은 기존 조건(같은 계정 재진입 또는 다음 유효 클릭)에서만 재전송한다 | Vitest `pages/QuickClick.test.tsx` — `UIR-MK-25 keeps early rounds in recent history without uploading them or changing the best`, `UIR-MK-25 restores early rounds with existing records per account and keeps guests separate`, `UIR-MK-25 sends nothing on an early round and retries the pending best only on re-entry or the next valid click`. Vitest `features/practice/quickClickRecords.test.ts` — `UIR-MK-25 reads stored records that predate early entries`, `UIR-MK-25 keeps a pending best upload untouched when an early round is saved` | F/pages/QuickClick.tsx, F/features/practice/quickClickRecords.ts와 테스트. UIR-MK-04·05 다음 |
| 공연 속성 | UIR-MK-26 가상 공연 템플릿(`RealTemplateCatalog`)에 `exclusiveSale`(boolean)과 `intermissionMinutes`(정수 또는 null)를 추가하고 템플릿 목록과 방 브리핑 응답에 같은 값으로 전달한다. 공연 상세 속성 표는 "단독판매", "인터미션 N분"을 값이 있을 때만 보여 준다. 특정 예매처 이름은 쓰지 않는다(D-19). 값은 가상 콘텐츠(작성자 제안: 노을빛 소년단 단독판매·인터미션 없음, 별빛 오케스트라 인터미션 20분, 파도타기 밴드 없음) | JUnit `RealTemplateCatalogTest.java` — `UIR-MK-26 exposes exclusive sale and intermission per template`. JUnit `RealRoomServiceTest.java` — `UIR-MK-26 carries the template attributes into the room briefing`. Vitest `pages/RealDetail.test.tsx` — `UIR-MK-26 shows exclusive sale and intermission rows only when present` | J/real/{service/RealTemplateCatalog.java,dto/RealTemplate.java,dto/RealRoomResponse.java}, F/types/real.ts, F/pages/RealDetail.tsx. UIR-MK-08·09 다음 |
| 오늘 게임 포인트 | UIR-MK-27 포인트 요약의 `today`에 `gameGranted`(KST 오늘 00:00~24:00의 `CHALLENGE`, `REAL_PERSONAL`, `REAL_PUBLIC_SUCCESS`, `REAL_PUBLIC_JOIN`, `BET_WIN` 지급 합)를 추가형 필드로 넣는다. 펫 보상·구매·배수 차감은 제외한다. 홈 띠는 "TODAY · 게임 지급"처럼 범위를 드러내는 라벨로 표시한다 | JUnit `PointsSummaryTest.java` — `UIR-MK-27 sums today's game grants in KST excluding pet and spend entries`, `UIR-MK-27 resets at KST midnight`. Vitest `pages/PracticeHome.test.tsx` — `UIR-MK-27 shows today's game points with the game-grant label` | J/point/{dto/PointsSummary.java,service/PointsService.java,repository/PointLedgerRepository.java}, F/api/points.ts, F/pages/PracticeHome.tsx. 순서: 홈 파일은 21 → 24 → 27, 포인트 파일은 23 → 27 |
| 마지막 확인 | UIR-MK-28 외부 공연 목록 응답에 출처별 최신 `last_seen_at`(그 출처의 저장 행 전체 기준, 페이지·날짜 필터와 무관)을 추가형으로 넣는다. 응답은 요청한 출처와 관계없이 모든 출처의 값을 `lastSeenBySource`(출처 → 시각 또는 null)로 준다. 저장 행이 없는 출처는 null이다. 목록 상단에 "마지막 확인"으로 표시한다. 단일 출처 탭은 그 출처의 값을, `전체` 탭은 값이 있는 출처를 모두 보여 주며, 날짜·페이지 필터로 목록이 비어도 시각은 유지하고 null이면 숨긴다. 배포 환경 수집은 켜지 않는다(Q16, 로컬 검증) | JUnit `ExternalConcertQueryServiceTest.java` — `UIR-MK-28 reports the latest seen time per source independent of page and date filters`, `UIR-MK-28 returns null for a source without stored concerts`. Vitest `pages/ExternalConcerts.test.tsx` — `UIR-MK-28 shows the last seen time per source when present and hides it when empty`, `UIR-MK-28 keeps the last seen time on an empty filtered page` | J/aggregator/{repository/ExternalConcertRepository.java(출처별 MAX 집계),service 조회 서비스,controller/ExternalConcertController.java,dto}, 전용 DTO를 쓰면 `backend/external-concert-catalog/build.gradle` 소스 포함 목록, catalog 모듈 검사(`backend/external-concert-catalog check`), F/api/externalConcert.ts, F/pages/ExternalConcerts.tsx. UIR-MK-16 다음 |

공통 문서 담당: 묶음 작업자는 문서를 고치지 않고 PR 본문과 보고서에 문서 변경안과 추가 테스트 이름을 적는다. 조율자가 각 PR의 테스트 커밋 전에 그 묶음 행에만 추가 테스트를 연결하고, `docs/FRONTEND_SPEC.md`·`docs/API_SPEC.md`·`docs/services/*`·PROGRESS·ROADMAP은 P10 마무리 통합 PR에서 한 번에 반영한다. A는 `docs/UI_RESTRUCTURE_PLAN.md`, `docs/FRONTEND_SPEC.md`와 화면별 계약, B는 추가로 `docs/API_SPEC.md`와 `docs/services/{practice,real,points,queue}.md` 중 담당 서비스에 반영합니다. 진행표와 로드맵은 스펙, 테스트, 구현의 상태를 구분해 통합 시 갱신합니다. B 제안에는 migration이 없습니다. 계약과 테스트 변경 시 기존 경로와 API 응답 형식을 보존합니다.

좌석 게임 및 홈, 내비와 실전/콘서트 묶음은 파일 소유권대로 병렬 진행할 수 있습니다. 같은 화면에 A/B가 함께 있으면 API 및 단위 테스트를 선행할 수 있으며 화면 파일은 A 완료 후 B 작업자에게 넘깁니다. Vitest는 `cd frontend && npm test -- <해당 파일>`, 브라우저는 기존 `frontend/e2e/`에 1280px/375px 라우트 흐름을 연결하여 `npx playwright test`로 검증합니다. 신규 브라우저 테스트 이름은 `UIR-MK desktop and mobile navigate from home to practice and protected concert routes`, `UIR-MK personal real booking keeps briefing queue booking and result in order`입니다. 코어 JUnit은 `bash backend/gradlew -p backend test --tests '*<테스트 클래스>'`, 공유 practice 변경은 `bash backend/gradlew -p practice-game test bootJar`도 검증합니다. 변경 전 의도한 단언의 실패, 변경 후 지정 테스트와 기존 회귀의 통과를 기록합니다.

#### P10 조회 경계 회귀 테스트

- UIR-MK-21은 같은 사용자의 인증 토큰 갱신 뒤 공개 응답을 다시 조회해 내 순위를 복원한다. `pages/PracticeHome.test.tsx`의 `UIR-MK-21 reloads home ranks after token refresh`, `features/practice/usePracticeBackend.test.ts`의 `UIR-MK-21 restores my rank after token refresh`로 검증한다.
- UIR-MK-21, UIR-MK-24의 `practice-game/tests/test_candidate.py`에서 `test_public_ranking_and_records`는 기간 경계를 넘겨도 유지되는 전체 순위로 인증을 비교하고 주간 응답은 별도로 확인한다. 주간 경계와 개인 순위는 고정 시계를 쓰는 `PracticeRankingWeeklyTest.java`에서 검증한다.
- UIR-MK-28은 모든 출처의 확인 시각이 null이면 영역 전체를 숨긴다. `pages/ExternalConcerts.test.tsx`의 `UIR-MK-28 hides the last seen list when all sources are null`로 검증한다.

#### P10 결정 대기 (작성자 제안)

2026-12-15 사용자가 모두 결정했다([결정표](#2026-12-15-사용자-결정-p10-결정-대기-q01q19)). 아래는 결정 전 질문과 작성자 추천 기록이다.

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
| Q18 | Queue 7 | 대기 팝업의 '입장 속도(초당 N명)'를 표시할까요? 표시하려면 `QueueService.java`·`QueueAdmissionScheduler.java`의 응답 생성부에 추가형 필드를 넣어야 하고 Phase 7 고정값 재확인이 필요합니다 | 작성자 제안: 대기열 핵심 코드 변경 승인 후 응답 생성부의 추가형 필드만 허용(Lua·순번·토큰·admit 로직 금지, Phase 7 runner 테스트 통과). 승인 전에는 표시하지 않음 |
| Q19 | Result 14 | 실전 보상을 지급식 항목(기본, 순위 보너스, 난이도 배수)으로 나눠 보여줄까요? 상한에 걸렸을 때 어느 항목에서 깎인 것으로 표시할지 규칙이 필요합니다 | 작성자 제안: 지금은 원장 출처별 합계만(UIR-MK-23). 항목 분해를 원하면 지급 시 항목별 금액을 원장 메타데이터로 남기는 C 변경(스키마 또는 sourceKey 규칙)과 상한 적용 순서를 함께 결정 |

대형 좌석을 여는 결정은 본 목업의 잠금 표시와 별개입니다. D-18의 1,000석 초과 잠금, UIR-REAL-10, 부하 검증 조건을 적용합니다. `docs/PROGRESS.md`와 `docs/ROADMAP.md`의 배포 이력, P6/P8 활성화, G-MK 구현 일정은 각각 확인 시점을 명시합니다.

#### 아트보드별 분류 수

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

## 9. 단계와 PR 순서

| 순서 | 범위 | 서비스 | 선행 |
| --- | --- | --- | --- |
| 1 | P1 내비게이션 | 프론트 | 완료 (PR #169) |
| 2 | P2 홈과 접근 | 프론트 | 1 |
| 3 | P3 서버 시계 | core, 프론트 | 없음 |
| 4 | P4 빠른 클릭 | game 프론트 | 3 |
| 5 | P5 실전 개인 모드 | core, 프론트 | 3 |
| 6 | P6 실전 공용 모드 | core | 5 |
| 7 | P7 포인트 | core | 5 (챌린지 지급은 먼저 가능) |
| 8 | P8 배수 도전 | core, game | 7 |
| 9 | P9 펫 키우기 | core, 프론트 | 8, 별도 명세 |
| 10 | P10 목업 정합 | 프론트, core, game | 9. A(UIR-MK-01~20) 화면별 병렬 → B(UIR-MK-21, 23, 24, 26~28)와 UIR-MK-25는 해당 화면 A 이후. P6·P8 켜기는 운영 절차 |
| 추후 | 1,000석 초과 좌석 템플릿 열기(UIR-REAL-10 설정 변경) | core | 5, 부하 테스트 결과 |

PR마다 독립적으로 develop에 병합한다. API·DB가 바뀌는 PR은 같은 PR에서 API·DB·services 문서를 고친다.
테스트·빌드·커버리지는 [AGENTS 실행 위치](../AGENTS.md#실행-위치-2026-12-09-사용자-변경)를 따르고, 머지 판정은 PR CI 결과로 한다.

## 10. 남은 확인 사항

- 포인트 원장은 core에 두며 game의 챌린지 지급 요청을 받는다. [포인트 서비스 계약](services/points.md)
- 봇 계정 풀 크기 (제안: 연 좌석 템플릿 최대값. 지금 1,000개, 10,000석을 열면 10,000개). 대기열에만 들어가는 봇의 식별자 방식
- 10,000석 템플릿의 경쟁 인원. 클릭 모델 `N` = 10,000이면 좌석 수와 같아 매진 경쟁이 없다. 큰 템플릿은 `N`을 좌석 수의 몇 배로 둘지 정한다(제안: 3배)
- 자체 예매 화면과 관리자 공연 양식의 목록 이동 경로는 2026-12-13에 확정했다(UIR-04). 사용자 메뉴 "예매내역"을 실전 모드 기록 화면으로 바꿀지는 추후 결정한다
- 좌석 게임의 포스터 퍼즐은 "진행 중인 콘서트 포스터"를 쓴다(PRAC-18). 실전 공연을 빼면 출처를 실전 템플릿 포스터로 바꿔야 한다
- 공용 모드는 정각마다 트래픽이 몰린다. backend replica 증가는 [AGENTS 규칙](../AGENTS.md#상태와-권한)의 다중 Pod 안전성 gate 뒤에 한다. 실제 서비스 부하 측정은 별도 승인 범위다
- 포인트·배수 도전 출시 전에 게임산업법상 사행성 해당 여부를 확인한다. 포인트를 구매·양도·환전할 수 없게 하는 것이 전제다

## 11. 대체된 요구사항 (2026-12-11)

2026-12-06 계획의 아래 요구사항은 서비스 방향 개정으로 대체하거나 보류했다. 원문은 이 문서의 git 이력(`4af2be1` 기준)에 있다.

| 이전 ID | 내용 | 처리 |
| --- | --- | --- |
| P3 (OPEN-01~04를 UIR로 구현) | 실제 공연의 `ticketOpenAt`과 상세 카운트다운 | UIR에서 분리. 오픈 시각은 실전 공연이 가진다(D-10). OPEN 자체는 [콘텐츠 명세](CONTENT_SPEC.md)에 남는다 |
| UIR-30~34 | core `POST /api/queue/click`, `GET /api/queue/click-rank`, 회차 키 | 대체. 빠른 클릭은 game 계산식(UIR-CLICK), 실전은 대기열 `enter` 기록(UIR-REAL-03) |
| UIR-40~44 | 실제 예매 흐름의 순위 결과 카드·배너, 연습 링크 | 대체. 결과는 빠른 클릭 화면(UIR-CLICK-03)과 실전 결과(UIR-REAL-08) |
| UIR-50 | 추천 API | 보류(D-4) |
| UIR-51~54 | 추천 → 자체 공연 → 다른 예매처 순서의 콘서트 홈 | 대체. `/concerts`는 외부 공연 모아보기(UIR-HOME-03) |

## 12. 범위 밖

- 배포 환경의 외부 공연 수집 활성화(약관 확인 전), 결제, 유료 포인트
- 실제 예매 사이트 화면·브랜드 재현, 실존 아티스트 사용
- 무작위 배수(룰렛, 뽑기)
- 다중 Pod 안전성 gate 이전의 replica 증가
