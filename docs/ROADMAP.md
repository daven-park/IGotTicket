# 단계별 진행 로드맵

2026-12-30 [DEV-08](GKE_ON_DEMAND_DEV.md#dev-08-windows와-mac-작업자) dev 세션 도구의 Windows 실행을 확인했다. Mac에서도 기존 DEV-07 명령으로 통과했다. Windows 터미널의 수동 입력 확인이 남았다([#348](https://github.com/daven-park/IGotTicket/issues/348)).

2026-12-30 [QC-07](CONTENT_SPEC.md#qc-07-예매처처럼-보이는-연습-화면), [QC-08](CONTENT_SPEC.md#qc-08-실제-좌석-수로-고르는-좌석) 빠른 클릭의 예매처별 화면과 실제 좌석 수 선택은 병합과 dev 화면 확인을 마쳤다. 실제 휴대폰 확인이 남았다.

2026-12-25 [실전 테마](services/real.md#실전-전용-색-테마-uir-real-14) 검증에는 내 순위 강조와 멜론형 진행 막대의 줄무늬 유지도 포함한다.

2026-12-23 [UIR-REAL-14](services/real.md#실전-전용-색-테마-uir-real-14)와 [UIR-CLOCK-07](UI_RESTRUCTURE_PLAN.md#p3-서버-시계-백엔드-프론트-구현-완료)은 실전 전용 색과 초 단위 시간 표시를 적용한다. 실제 화면 색과 시계는 develop 빌드에 포함된 후 dev에서 확인한다.

2026-12-22 [UIR-REAL-13](services/real.md#실전-결과의-최초-대기-인원과-예상-대기-시간-uir-real-13)은 실전 결과에 최초 대기 인원과 예상 대기 시간을 표시한다. DB 마이그레이션과 개인·공용 결과는 로컬과 PR CI에서 먼저 검증한다.

2026-12-22 [UIR-REAL-12](services/real.md#실전-예매-가능-시간과-만료-안내-uir-real-12)는 실전 예매 시각과 만료 후 이동을 회귀 검증한다. 실제 dev 화면은 해당 변경이 develop 빌드에 포함된 후 확인한다.

game과 core의 챌린지 지급 정합성 작업은 [적용 계획](GAME_CORE_TRANSACTION_PLAN.md)에 따라 실패 테스트, 구현, 격리 장애 재현, develop 빌드의 dev 연동 확인 순서로 진행한다.

2026-12-21 이후 앱 연동과 배포 후 검사는 [DEV-07](GKE_ON_DEMAND_DEV.md#dev-07-에이전트의-자동-기동과-종료)을 기본으로 한다. 휴대폰 검증과 운영 승격은 별도다.


2026-12-21 [GKE dev 분리](GKE_ON_DEMAND_DEV.md)의 실제 기동과 Mac 인증을 확인했다. 다음 단계는 휴대폰에서 기기 인증과 앱을 확인한 뒤 해당 빌드의 승격 여부를 결정하는 것이다.

2026-12-19 [GC-03 좌석 선택 연습](CONTENT_SPEC.md#gc-03-좌석-선택-연습)에 구역 재탐색과 선택형 모의 선점을 구현하고 [로컬 검증](PROGRESS.md)을 마쳤다.

2026-12-19 독립 보안문자 연습을 [PR #294](https://github.com/daven-park/IGotTicket/pull/294)로 develop에 병합했다. 배포 후 실기기 확인은 별도다. 이후 개선 후보와 진행 상태는 [게임 콘텐츠 로드맵](GAME_CONTENT_ROADMAP.md)을 따른다.

2026-12-18 [QC-06](CONTENT_SPEC.md#qc-06-공연장과-좌석-경쟁) 빠른 클릭에서 예매처 네 유형, 공연장 세 곳의 축약 배치, 이선좌, 선점 제한 시간, 같은 판 이어하기와 단계별 분석을 제공한다. 실전 방의 서버 지원 예매처와 결제 계약은 유지한다.

2026-12-17 [QC-05](CONTENT_SPEC.md#qc-05-예매처별-대기와-모의-예매) 빠른 클릭의 유효 기록에서 예매처별 대기, 보안문자, 좌석, 모의 결제와 완료 화면까지 연결했다. 실전 모드의 대기와 예매 요청은 기존 서버 계약을 유지한다.

2026-12-17 [QC-04](CONTENT_SPEC.md#qc-04-한-장씩-읽는-예매-안내) 예매 안내의 확인과 이동을 ‘확인했어요’로 통합했다. 마지막 장을 확인해도 연습은 시작 버튼으로 따로 시작한다.

2026-12-17 [QC-04](CONTENT_SPEC.md#qc-04-한-장씩-읽는-예매-안내) 빠른 클릭 사전 안내에 예매처별 질문, 단계 전환, 출처를 반영했다. NOL 공개 메뉴와 후기의 로그인 후 메뉴 예시는 구분한다.

2026-12-17 [QC-03](CONTENT_SPEC.md#qc-03-시작-공지와-결과-분리) 빠른 클릭 준비 점검을 진입 공지로 옮겼다. 클릭맵과 개인 기록은 한 판이 끝난 뒤 같은 화면에서 확인한다.

2026-12-17 [QC-02](CONTENT_SPEC.md#qc-02-예매처별-빠른-클릭) 빠른 클릭에 nar티켓 날짜 선택형과 meron 시간표형을 적용했다. 공연별 실제 정책은 연결한 공지에서 확인한다. 체크리스트와 회차 선택은 연습 화면에서만 사용한다.

2026-12-17 [QC-01](CONTENT_SPEC.md#qc-01-공연-예매-대기-연습) 빠른 클릭 연습에 NOL 티켓, 멜론티켓 선예매 사례를 반영했다. 실제 인증이나 결제, 실전 모드 변경은 범위 밖이다.

2026-12-17 좌석 게임 연습 모드는 작은 공연장부터 시작해 매 라운드 규모를 늘린다. 별도 서비스인 실전 모의 티켓팅(`/real`)의 좌석 상한은 유지한다. 연습 범위는 [난이도 표](PRACTICE_GAME_SPEC.md#난이도-표)를 따른다.

2026-12-17 P10 구현 대상 27개를 PR #258로 develop에 통합했다. [배포 전 리허설](services/integrated-rollout.md)의 공연 확인 시각 검증을 보완한 뒤 이미지 게시와 GKE 반영 여부를 확인한다. 아래 두 항목은 통합 전 기록이다.

2026-12-17 P10 구현 대상 27개를 로컬 통합했다. [진행 기록](PROGRESS.md)을 기준으로 PR CI와 교차 검수, develop 반영, GKE 테스트 환경의 화면 확인이 남았다. 사용자 결정 Q18에 따라 UIR-MK-22는 제외한다. 공용 회차와 배수 도전의 활성화 조건, 빠른 클릭 300ms 정책 확인은 유지한다.

2026-12-17 P10 남은 일: ① UIR-MK-21·24, UIR-MK-28 푸시 전 교차 검수 → PR → 머지(로컬 브랜치 검증 완료) ② UIR-MK-23·27 구현(21·24와 결과 화면 머지 이후) ③ FRONTEND_SPEC 화면 계약 통합과 P10 완료 기록 ④ GKE 테스트 환경 반영과 실제 화면 확인 ⑤ 운영 단계: P6은 격리 검증과 공개 주소 노출 범위 확인 뒤, P8은 법률 확인·활성화 시점 사용자 승인·노출 범위 확인 뒤([결정표](UI_RESTRUCTURE_PLAN.md#2026-12-15-사용자-결정-p10-결정-대기-q01q19)). 사용자 확인: 빠른 클릭 300ms 반복 입력 무시(작성자 제안). [진행 기록](PROGRESS.md)

2026-12-15 다음 작업은 [P10 목업 정합](UI_RESTRUCTURE_PLAN.md#p10-목업-정합-프론트-core-game-진행-중)이다. UIR-MK-01~20(화면) → UIR-MK-21·23(스키마 변경 없는 서버) 순서로 화면별 병렬 진행하고, Q01~Q19는 2026-12-15 사용자가 결정했다([결정표](UI_RESTRUCTURE_PLAN.md#2026-12-15-사용자-결정-p10-결정-대기-q01q19)). 이어서 UIR-MK-24~28을 진행하고, P6은 격리 검증 뒤, P8은 법률 확인·사용자 승인·노출 확인 뒤 운영 단계로 켠다.

2026-12-15 UI 개편을 GKE 테스트 환경에 배포했다(develop `96db8d7`, [기록](PROGRESS.md)). 다음 사용자 판단: 공용 회차·배수 도전(법률 확인 선행) 활성화, Argo CD repository Secret 주소 변경, 저장소 보안 설정(secret scanning·ruleset·외부 기여자 승인). 후속: DB 객체 소유자 사전 점검(#238), Docker Gradle 캐시(#236).

2026-12-13 UIR 서버 시계, 빠른 클릭, 챌린지 지급 후속은 [수락 기준](UI_RESTRUCTURE_PLAN.md#8-요구사항과-수락-기준)에 따라 검증하고 PR CI에서 머지 여부를 판단한다.

2026-12-13 UIR P1~P9와 실전 데이터 7일 보관 정리를 develop에 반영했다. 남은 사용자 판단은 공용 회차(`real.public.enabled`)·배수 도전(`real.bet.enabled`, 사행성 법률 확인 선행) 배포 활성화, 1,000석 초과 템플릿 개방(부하 테스트 선행), 좌석 게임 포스터 출처다.

2026-12-13 UIR P3 서버 시계, P4 빠른 클릭, P5 실전 개인 모드를 develop에 머지했고 P6 실전 공용 모드(기능 플래그 기본 꺼짐)를 검수 중이다. 다음은 P7 포인트 → P8 배수 도전(플래그 꺼짐, 출시 전 법률 확인) → P9 펫 → 실전 데이터 7일 보관 정리다. 공용 회차와 배수 도전을 배포 환경에서 켜는 것은 사용자 승인 사항이다.

2026-12-12 UIR P2 홈과 접근을 마쳤다. 다음은 P3 서버 시계(병렬 진행 중) → P4 빠른 클릭이다.

2026-12-12 UIR 목업 결정(D-15~D-19)을 반영했다. 1,000석 초과 실전 좌석 템플릿은 P5 뒤 부하 테스트 결과로 연다([좌석 규모](UI_RESTRUCTURE_PLAN.md#좌석-규모-d-18)).

2026-12-11 UIR 계획을 개정했다. P1 이후 순서는 P2 홈과 접근 → P3 서버 시계 → P4 빠른 클릭 → P5 실전 개인 모드 → P6 실전 공용 모드 → P7 포인트 → P8 배수 도전 → P9 펫이다([단계와 PR 순서](UI_RESTRUCTURE_PLAN.md#9-단계와-pr-순서)).

2026-12-11 UIR P1 메뉴 개편을 마쳤다. Mac 로컬 테스트·빌드를 허용하고 머지 판정은 PR CI로 한다.

2026-12-09 UIR 클릭 순위 모델을 확정했다(D-5). 구현 검증과 배포는 GCP 원격 환경을 기준으로 한다.

2026-12-07 현재 우선 작업은 [GKE develop 자동 배포와 main 검증](GKE_CICD_RUNBOOK.md)이다. production 자원·main 앱 승격·데이터 이전은 포함하지 않는다. PR/실제 실행 근거를 확인한 뒤 연결 완료로 기록한다.

2026-12-07 [GKE 새 데이터 서비스 전환](evidence/gke-fresh-start-20261207/README.md)을 완료했다. AWS 데이터 이전은 사용자 지시로 취소했다. 다음 운영 확인은 평일 09/18시 예약 이벤트이며, 현재 주소와 운영 범위는 새 결과를 따른다.

2026-12-07 00시대 [GKE 기반 배포와 당시 대기 항목](evidence/gke-test-cutover-20261207/README.md)을 보존한다. 당시 계획했던 AWS 데이터 이전은 이후 사용자 지시로 취소했으며 현재 상태는 위 최신 전환 결과를 따른다.

2026-12-06 [화면 구조 개편 계획(UIR)](UI_RESTRUCTURE_PLAN.md)을 확정했다. IGoTTicket은 Virtual Room 대기열을 클릭 순위 게임으로 재사용하고, 연습 게임·공연 모아보기·추천과 묶는다. 순서는 P1 내비게이션, P2 대기열 화면, P3 OPEN-01~04, P4 클릭 기록·순위, P5 결과 화면, P6 추천·홈이다. 구현은 미착수다.

2026-12-05 [공통 Caddy 템플릿](CADDY_TEMPLATE_SPEC.md)의 출력 동등성과 disposable runner의 회귀·Caddy/Compose parser 검증을 완료했다. 실제 서비스 설정 반영은 별도 배포 작업이다.

2026-12-05 [GCP 테스트 실제 배포 결과](evidence/gcp-test-release-20261205/README.md)에 수락 검증과 운영 시간 밖 중지를 기록했다. 다음 운영 확인은 연결된 예약 정책의 실제 이벤트다. Production 전환과 실데이터 이동은 수행하지 않았다.

2026-12-05 [테스트 예약 가동](GCP_TEST_COMPACT_SPEC.md#예약-가동-계약--2026-12-05)을 한국시간 평일 09–18시로 선언했다. 실제 GCP 활성화와 부팅 검증은 배포 단계다.

2026-12-05 [테스트 환경 비용 절감 구성](GCP_TEST_COMPACT_SPEC.md)을 단일 VM·로컬 데이터 컨테이너로 변경했다. 후보 CI에서 mock·접근 차단·데이터 보존 검증을 통과했으며 실제 GCP 적용 전이다.

2026-12-02 The GCP placement candidate passed offline CI. Platform and data owners still need to review the [live placement prerequisites](GCP_VM_PLACEMENT.md#infrastructure-prerequisites).

Review the [combined candidate and placement prerequisites](services/integrated-rollout.md) before planning any GCP traffic or writer switch.

2026-12-02 [Standalone practice](services/standalone-practice.md) awaits private route isolation, data reconciliation and rollback review before routing can change.

외부 콘서트 조회 분리의 다음 게이트는 [감사 수정 검증](GCP_CONCERT_CATALOG_SPEC.md#감사-수정-검증)에 대한 독립 재검토와 코디네이터 수락이다.

GCP MSA의 첫 작업은 [외부 콘서트 조회 후보](GCP_CONCERT_CATALOG_SPEC.md)다. 첫 작업의 검증 범위와 수락 증거를 검토한 뒤, 자체 공연 재고·좌석과 게임을 포함한 후속 분리 및 게이트웨이 전환 여부를 결정한다.

2026-11-29 [같은 탭의 예매와 대기열 진입](FRONTEND_SPEC.md#같은-탭에서-예매와-대기열-진입)은 명세 → 실패 재현 → 구현 → [AWS 격리 회귀·커버리지 검증](FRONTEND_SPEC.md#aws-격리-검증-결과)까지 완료했다. 브랜치 통합과 배포는 미실행이다.

2026-11-25 [AGG-14~19 frontend 보완 재검증](CONCERT_AGGREGATOR_SPEC.md#개별-테스트-증거-재실행-2026-11-25)에서 red 실패 8건, green 통과 271건, 각 실행의 E2E 6건을 개별 증거와 대조했다. [CI 증거 보관 PR #164](https://github.com/daven-park/IGotTicket/pull/164)와 외부 공연 PR #163의 develop 병합은 보류한다. 두 출처의 활성화 조건은 [수집 명세](CONCERT_AGGREGATOR_SPEC.md#이용약관-검토-2026-11-25-사용자-검토)를 따른다.

2026-11-24 [외부 공연 수집(AGG-01~13)](CONCERT_AGGREGATOR_SPEC.md)을 `feature/concert-aggregator`에서 스펙 → 테스트 → 구현 순서로 커밋했다. 멜론티켓·YES24만 수집기를 두고 NOL/인터파크는 robots.txt `Disallow: /`로 제외했다. 외부 공연은 별도 `external_concerts`에 저장하며 `concerts`·예매·대기열은 변경하지 않았다. 수집 스케줄러는 기본 비활성이다. 같은 날 독립 검증(Codex, 정적 검토)의 결함 5건·위험 4건을 명세 → 테스트 → 수정 순서로 반영했다(전용 수집 스레드 풀로 대기열 입장 스케줄러와 분리, 본문 읽기 오류, detailUrl 필수, URL 공백, 파라미터 형식 400, YES24 페이지 종료). PR #163 CI에서 backend 테스트 통과, aggregator 라인·분기 100%, 변경 코드 diff 100%를 확인했다(CI red 실행은 develop 충돌로 미기록). [독립 커버리지 검증](evidence/concert-aggregator-independent-20261124/README.md)은 새 AWS 서버 재실행 포함 gate 1~6 PASS이며 임시 서버·디스크 삭제를 확인했다. frontend 출처별 조회 화면(AGG-14~19, `/external-concerts`, `VITE_ENABLE_EXTERNAL_CONCERTS` 기본 false)을 CI red(10건 실패) 후 구현해 green(253건)과 변경 줄·분기 100%를 확인했다. 2026-11-25 이용약관 검토 결과 멜론티켓 약관(제26조 제2항)이 크롤러 수집을 제한하고 YES24는 약관 본문을 확보하지 못해, 두 출처 모두 사전 허락 전 수집·화면 활성화를 금지했다([명세 2장](CONCERT_AGGREGATOR_SPEC.md#이용약관-검토-2026-11-25-사용자-검토)). 남은 것은 PR 리뷰·병합이다.

2026-11-24 [게임 백엔드 전 구간 통합 검증](services/practice.md#백엔드-전-구간-통합-검증-2026-11-24)을 마쳤다. 다음은 프론트와 실제 HTTP 서버 사이의 통합, 전체 회귀·커버리지 gate와 배포 검증이며 아래 실제 API 통합 미실행 표시는 당시 범위다.

2026-11-24 [practice UI 단위 테스트와 커버리지 gate](services/practice.md#ui-단위-테스트-보강-2026-11-24)를 통과했다. 다음은 별도 범위를 정한 실제 API 통합·배포와 전체 E2E 회귀이며, 아래 UI 테스트 보강 계획은 당시 기록이다.

2026-11-24 [T-0d 엔진 Vitest 이전·순수 유틸 측정](services/practice.md#구현-내역)을 완료했다. 다음은 practice 훅·컴포넌트 단위 테스트 보강과 전체 모듈 라인 커버리지 95% gate 검증이다. 실제 API 통합·배포와 전체 회귀도 남아 있으며 아래 T-0d 후속 표시는 당시 기록이다.

2026-11-24 [B-5 프론트 연동의 mock 검증](services/practice.md#구현-내역)을 마쳤다. 다음 검토 범위는 실제 API 통합·배포, 전체 회귀와 T-0d/커버리지 gate이며 이번 작업에서는 실행하지 않았다. 아래 B-5 후속 표시는 당시 기록이다.

2026-11-24 [게임 B-3/B-4 로컬 검증](services/practice.md#구현-내역)을 마쳤다. 다음은 B-5 프론트 업로드·내 기록·랭킹·로그인 연동이다. 전체 회귀·커버리지 gate·배포 검증은 별도이며 아래 B-3/B-4 후속 표시는 당시 기록이다.

2026-11-24 [게임 B-1/B-2의 로컬 검증](services/practice.md#구현-내역)을 진행했다. 다음은 [백엔드 TDD 가이드](PRACTICE_GAME_GUIDE.md#6-백엔드-tdd-단계-게임-전용)의 B-3 내 기록·B-4 공개 랭킹·B-5 프론트 업로드이며, 전체 회귀·커버리지 gate·배포 검증은 별도다.

2026-11-24 [챌린지 모드의 로컬 검증](services/practice.md#구현-내역)을 마쳤다. 다음은 서버 기록·랭킹·로그인 경로 연동이며, live API 검증과 커버리지 gate는 남아 있다. 아래 챌린지 미구현 표시는 당시 기록이다.

2026-11-24 [모든 preset의 익명 연습 흐름](services/practice.md#구현-내역)을 로컬에서 검증했다. 다음 범위는 챌린지·서버 기록·랭킹이며 실제 read API 검증과 커버리지 gate도 남아 있다. 아래 타 흐름 미구현 계획은 각 기록 당시의 상태다.

2026-11-24 [basic 연습의 예매 read 콘텐츠](services/practice.md#구현-내역)를 mock 계약으로 검증했다. 타 흐름·챌린지·서버 기록·랭킹과 read API의 live 검증은 후속 범위이며, 아래 basic 코어 직후의 계획은 당시 순서 기록이다.

2026-11-24 연습 게임은 [basic 익명 코어의 로컬 검증](services/practice.md#구현-내역)까지 진행했다. 다음은 [게임 명세](PRACTICE_GAME_SPEC.md)에 따라 흐름 함수의 테스트 선작성, 타 흐름·챌린지, 예매 read 연동, 서버 기록·랭킹 순으로 별도 범위를 정해 진행한다. 커버리지 기준 충족과 기존 예매 회귀는 남아 있다.

2026-11-18 [AWS 후속 보완](evidence/aws-demo-followups-20261118/README.md)을 순서대로 진행한다. STAB-01의 순서 독립 회귀를 원격과 독립 검토로 확인했고 PRICE-01~03은 red 후 구현해 PR 검증 중이다. 공개 포트/관리자와 PR150 검증은 후속 단계다.

2026-11-18 사용자 승인과 권한 추가 후 [실제 develop CI 배포](evidence/aws-develop-ci-20261118/live-deployment.json)를 완료했다. 최신 develop `c1d15c8`의 테스트, ECR 게시와 SSM 배포가 모두 성공했고 main은 변경하지 않았다. 새 UX의 실제 가입/로그인, 대기 창 인계, 5단계 예매와 취소/로그아웃을 확인한 뒤 임시 계정을 정리했다. DB/Redis와 edge를 유지했고 32좌석 모두 복구했다. 아래 IAM/배포 미실행 표시는 당시 이력이다.

2026-11-18 [develop AWS CI 통합](evidence/aws-develop-ci-20261118/README.md)을 커밋하고 최신 UX develop을 merge했다. main과 앱 소스는 변경하지 않았고, 테스트 선행 gate와 제한된 EC2 배포를 구현했다. 독립 검토의 rollback 지적을 수정했고 전체 build-only CI를 통과했다. 별도 IAM 역할과 실제 자동 배포 활성화는 대기 상태다.

2026-11-18 [develop AWS CI 계약](AWS_DEVELOP_CI_SPEC.md)을 구현 중이다. main을 변경하지 않고 테스트와 저장소 검사 후 고정 EC2 배포를 연결한다. 별도 IAM 배포 역할과 명시적 활성화가 필요하며 현재 실제 자동 배포 완료를 의미하지 않는다.

2026-11-18 AWS 재로그인 후 [HTTPS 흐름 후속 검증](evidence/aws-demo-readiness-20261117/https-browser-journey.json)의 `followup`을 완료했다. 실제 HTTPS 대기열/SSE, 토큰, 예매/취소와 정리 PASS, 브라우저 검증 계정도 삭제했다. 최종 합성 계정 0, 미취소 데모 예매 0, 데모 32좌석 모두 가용이다. 정상 브라우저 흐름과 공개 HTTPS 대기열 API 검증을 구분하며, 가격 안내 불일치는 미해결이다. 아래 로그인 대기 상태는 당시 이력이다.

2026-11-18 [실제 HTTPS 브라우저 예매 검증](evidence/aws-demo-readiness-20261117/https-browser-journey.json)에서 가입, 로그인, 같은 좌석 2회 예매/취소, 이력과 로그아웃을 확인했다. 좌석은 16→15→16으로 복구됐다. 가격 안내 30,000원과 실제 VIP 좌석 50,000원 불일치를 발견했다. 혼잡 시 브라우저 대기열 분기는 미실행이며, 공개 HTTPS 대기열/SSE 확인과 임시 계정 삭제는 AWS 로그인 만료로 대기 중이다. 기존 공개 포트도 아직 접근 가능하다.

2026-11-17 사용자 직접 포트 개방 후 [HTTPS 실제 전환](evidence/aws-demo-readiness-20261117/https-activation.json)을 완료했다. `https://igott.duckdns.org`의 인증서, HTTP 리다이렉트, 공개 API와 화면을 확인했고 DB/Redis를 유지했다. 기존 5173/8080 공개 규칙 정리, 소유자 관리자 온보딩과 HTTPS 브라우저 전체 예매 흐름은 남아 있다. 아래 준비 상태는 당시 이력으로 보존한다.

2026-11-17 등록한 DuckDNS의 DNS, EC2의 HTTPS 설정 validate와 HTTPS 이미지 게시를 확인했다. [igott 준비 근거](evidence/aws-demo-readiness-20261117/igott-https-preparation.json)를 따른다. SG 권한은 아직 거절되며 실제 포트 개방, 인증서와 이미지 전환은 미실행이다.

2026-11-17 AWS 배포 준비: 기본 브랜치에는 수동 AWS 이미지 workflow와 사전 검증기만 추가한다. 실제 앱 소스는 검증된 develop에서 빌드하며 이 변경은 main 앱 업그레이드나 자동 배포를 실행하지 않는다. 기존 GCP workflow는 비활성 상태로 보존한다.

## 클라우드 전환 — GCP → AWS ✅ 완료

2026-11-17 GCP 환경 종료, AWS로 전환 완료. 기존 GCP 기록은 아래 "GCP에서 수행한 과거 기록" 섹션에 보존한다.
이후 모든 실행 환경은 AWS이며 과거 GCP 명령을 현재 명령으로 재실행하지 않는다.
상세 전환 기준: [클라우드 전환 기준](CLOUD_TRANSITION.md)

## 프론트엔드 UX 재설계 — 화면 구현과 회귀 검증

2026-11-17 `daven-park/feature-ux-design` 브랜치에서 전체 UX 재설계를 완료했다. PR #151 오픈 상태.

| 항목 | 상태 |
|------|------|
| IGoTT icket 디자인 시스템 (색상·폰트·다크모드) | ✅ 완료 |
| ConcertList / ConcertDetail / Login / Signup / BookingList / MyPage 재설계 | ✅ 완료 |
| BookingRoom 5단계 플로우 (DATE_SELECT→SEAT_SELECT→ORDER_CONFIRM→PAYMENT→COMPLETE) | ✅ 완료 |
| BookingRoom UX (구역 색상·이전 단계·QR·카드폼·반응형 사이드바) | ✅ 완료 |
| 백엔드 계약 검증 (seat.grade API 실제값, 목데이터 없음 확인) | ✅ 완료 |

PR #151은 develop 대상이다. [UX-01~04 회귀 근거](evidence/ux-validation-20261118/README.md)의 최종 CI를 확인한 후 병합을 검토한다. 결제는 학습용 UI, QR은 예시이며 실제 결제/입장권 기능은 이번 범위에 포함하지 않는다. 병합/배포는 미실행이다.

2026-11-17 AWS 데모 공연과 실제 반복 예매/취소, V4, 이전 이미지 복귀와 재복귀, 임시 DB 복원을 확인했다. [후속 실행과 독립 검증](evidence/aws-demo-readiness-20261117/README.md)을 따른다. [HTTPS와 관리자 온보딩](AWS_DEMO_RUNBOOK.md)은 DuckDNS 주소와 SG 정책 연결 후 진행하며 아직 완료로 기록하지 않는다.

2026-11-17 [기존 AWS EC2 배포](AWS_EC2_RELEASE.md)를 완료했다. 검증된 develop 소스로 실제 화면과 API, DB migration과 기존 데이터 컨테이너 보존을 확인했다. [실행 결과와 첫 실패 이력](evidence/aws-ec2-release-20261117/README.md)을 따른다. 리팩토링은 별도 하위 에이전트 작업이며 이번 앱 이미지에는 포함하지 않았다.

## 리팩토링 작업 순서

리팩토링은 [T-0 도구 계약](TEST_TOOLING_SPEC.md)과 [최초 원격 baseline](evidence/test-tooling-20261117/README.md)을 따른다.
T-0의 최종 CI와 독립 검토를 통과해 PR #142를 병합했다. 다음 [auth/user R-1 계획](R1_AUTH_USER_PLAN.md)을 별도 PR로 진행하고, T-0d와 이후 R-2~R-5를 이어간다.
AWS 배포는 별도 작업이며 미검증 리팩토링을 배포 소스에 섞지 않는다.

## 현재 AWS 작업 순서

[AWS 관측성 배포 경로](AWS_OBSERVABILITY_SPEC.md#aws-배포-실행-순서)는 [실제 서비스](AWS_OBSERVABILITY_SPEC.md#aws-실제-서비스-연결)와 연결됐다. develop 앱·관측성 자동 배포와 실제 HTTP p95를 확인했다. 후속 검증은 운영자 Windows 터널, 실제 예매 이벤트와 외부 알림 전달이다.

격리 관측성 점검에서 발견한 [공연 수정 좌석 중복 회귀](services/concert.md#공연-수정과-좌석-위치-재사용)는 AWS PostgreSQL에서 수정 전후를 검증했다. 다음은 검증된 소스의 이미지 반영이다.

관측성은 [AWS 격리 검증](AWS_OBSERVABILITY_SPEC.md#aws-격리-검증)과 기존 메트릭을 사용하는 [기능별 대시보드](AWS_OBSERVABILITY_SPEC.md#대시보드-구현-범위)까지 진행했다. [현재 기능 관측성 개편안](AWS_OBSERVABILITY_SPEC.md#6-현재-기능-관측성-개편안)에 따라 신규 업무 계측·경보, 브라우저 시나리오, SSM과 실제 사설 수집을 검증한다.

[운영 우선 지표](AWS_OBSERVABILITY_SPEC.md#운영-우선-지표)에서 공개 점검과 기존 메트릭을 연결했다. 다음 검증은 AWS 규칙 상태 전이, 실제 대기시간·스케줄러 정상 실행·좌석 정합성 계측, 실제 사설 수집과 알림 전달이다.

2026-11-17 사용자가 기존 GCP 환경에서 AWS로 전환해 진행하도록 요청했다.
현재 AWS 상태, 중단한 GCP 자동화, AWS 후보와 후속 작업은 [클라우드 전환 기준](CLOUD_TRANSITION.md)을 따른다.
GCP에서 수행한 실험과 당시 미완료 결과는 아래 과거 기록으로 보존하며 현재 실행 명령으로 재사용하지 않는다.

2026-11-17 [독립 검증 역할과 실제 재실행](evidence/backend-test-coverage-independent-20261117/README.md)을 완료했다.
수치 gate와 동작 검토 gate를 분리했고 발견한 계약 누락을 수정해 최종 검증했다. 변경은 아직 미병합, 미배포다.

2026-11-17 기존 백엔드 누락 회귀 테스트와 커버리지 gate를 AWS에서 검증하고 임시 자원을 삭제했다.
당시 실행 gate는 통과했으며 초기 검증 시점에는 GitHub Actions 실행과 병합을 수행하지 않았다. 후속 통합 CI는 [진행 기록](PROGRESS.md)을 따르며, 새95% 정책 달성과 구분한다.
도메인별 측정과 남은 분기 검증은 [백엔드 테스트와 커버리지](BACKEND_TEST_COVERAGE.md)를 기준으로 확인한다.

2026-11-17 [AWS Controller IAM과 runtime Secret 주입 후보](evidence/aws-eks/controller-secret-20261117/README.md)의 원격 검증을 통과했다. 다음은 metrics/Argo 선언, 이미지와 생성 권한, 무료 플랜과 도메인/데이터 조건을 준비한 뒤 전체 plan과 비용을 검토하는 순서다. 실제 설치/생성/주입과 부하는 미실행이다.

2026-11-17 [AWS 도구 설치와 원격 회귀](evidence/aws-eks/20261117/README.md)를 완료했다. 다음은 ALB controller IAM/Secret 주입 후보 완성→무료 플랜과 생성 권한, 도메인/데이터 조건 확인→전체 plan과 비용 검토→생성/smoke다. backend1/HPA OFF와 GCP 무변경 경계를 유지한다.

2026-11-17 [AWS 원격 검증 경로](../infra/aws/README.md)의 SSM 실행 권한을 확인했다. 다음은 승인한 기존 Ubuntu EC2의 도구 준비→동일 revision 원격 회귀→실제 plan과 생성 조건 확인 순서다. 인프라 생성은 아직 진행하지 않았다.

2026-11-17 사용자 수락으로 [AWS EKS 이전](AWS_EKS_MIGRATION_PLAN.md)을 별도 작업으로 시작했다. [구현/미완료 목록](../infra/aws)에 따라 원격 검증 환경/권한→mock/Helm/Ansible 검증→배치·LB IAM/Secret 주입→plan/비용 확인→생성·smoke를 진행한다. backend1/HPA OFF를 유지하고 과거 Phase7 실행은 자동 재개하지 않는다.

## 병행 기능 개발 — 2026-11-29

| 기능 | 브랜치 | 상태 | 비고 |
|------|--------|------|------|
| AWS 모니터링·관측 | `feature/monitoring-observability` | ✅ 완료 | Prometheus/Grafana/Alertmanager, HTTP 레이턴시 히스토그램, OBS-02·17~19 테스트, 독립 검증 완료 |
| 티켓팅 연습 게임 | `feature/practice-game` | 🔄 진행 중 | 백엔드 기록·제출·랭킹 API (PRAC-BE-01/02/15/16), 프론트 연동, E2E 2건 완료; 잔여 PRAC 항목 계속 |
| 콘서트 어그리게이터 | `feature/concert-aggregator` | ⛔ 보류 | 이용약관 검토 결과 사전 허락 없이 스크래핑 불가; 사이트별 허락 취득 후 활성화 |

2026-11-29 모니터링·관측 설정은 `feature/monitoring-observability`에서 완료했다. AWS EC2 환경에서 Prometheus + Grafana + Alertmanager를 배포하고, 기존 `TicketingMetrics`를 활용한 HTTP 레이턴시 히스토그램(OBS-02)을 Caddy 메트릭 라우팅과 함께 활성화했다. OBS-17~19 릴리스 안전장치 테스트와 독립 검증을 통과했다. 다음 단계는 develop 병합 후 AWS 배포 반영이다.

2026-11-29 티켓팅 연습 게임은 `feature/practice-game`에서 진행 중이다. PRAC-BE-01/02(게임 기록 스키마·결과 제출), PRAC-15/16(내 기록·랭킹 API), PRAC-08(프론트↔백엔드 연동)이 완료됐다. 단위·통합·E2E 테스트를 포함하고 커버리지 gate를 통과했다. 잔여 PRAC 항목 구현이 다음이다.

2026-11-29 콘서트 어그리게이터는 `feature/concert-aggregator`에서 착수했으나 이용약관 검토 후 보류 상태다. NOL·인터파크·멜론티켓·YES24 등 국내 티켓팅 사이트는 명시적 허락 없는 자동 수집을 금지하고 있다. CI 인프라는 준비됐으며, 운영 활성화는 각 사이트로부터 허락을 취득한 뒤 별도 진행한다.

## GCP에서 수행한 과거 기록

2026-10-26 [#134 READY 원인 경로 재현·controlled WAITING 전체 VM 선행 검증/독립 보존·종료 점검](evidence/phase7-single-pod/retry-state-validation-20261026/README.md)을 통과했다. 실제 GKE 부하·최대 capacity·일반 C5·원래7-04/05 완료와 구분한다. 다음은 [변경 검토/병합→fresh 실제 한 단계 gate](PHASE7_BOUNDED_CAPACITY_ENTRY.md#현재-중단과-다음-순서)이며 과거 FAIL/누락 상태 UNKNOWN을 보존한다.

2026-10-26 [#134 실제 READY→ZRANK 생략→proxy 거부/서버503 재현·보존/정리와 VM81개](evidence/phase7-single-pod/retry-state-validation-20261026/README.md)를 기록했다. 원래 재현 FAIL과 과거 상태 UNKNOWN을 유지한다. VM 전용 WAITING 제어 조건의 저장 경계 통합을 진행 중이며 실제 GKE 부하 증량은 없다.

2026-10-26 [#134 READY/WAITING 재현 모드·VM80개 회귀](evidence/phase7-single-pod/retry-state-validation-20261026/README.md)를 완료하고 같은 고정 이미지의 READY 재현을 진행 중이다. 실제 GKE 부하·저장 경계 성공과 구분하며 과거 FAIL/누락 상태 UNKNOWN을 유지한다.

2026-10-26 [#134 최종 VM454개 회귀·4개 보존 영수증 재검증·소유 source 정리/기존 상태 보존](evidence/phase7-single-pod/bounded-capacity-validation-20261026/README.md)을 완료했다. 최신 실제 앱 통합은 WAITING 주입 전제 FAIL이며 하위 조건 진단 추가 후 재실행하지 않았다. 저장 경계/#134 전체·100VU 이상·일반 C5·7-04/05는 미완료이고 다음은 [현재 중단과 다음 순서](PHASE7_BOUNDED_CAPACITY_ENTRY.md#현재-중단과-다음-순서)다.

2026-10-26 [#134 실제 cap72 peak72/표본64·재시도 주입 FAIL·원인/보존·VM76개 진단 회귀](evidence/phase7-single-pod/bounded-capacity-validation-20261026/README.md)를 기록했다. WAITING 사전조건의 과거 하위 값은 UNKNOWN이며 관측 보완 후 실제 부하 재실행은 보류한다. 다음은 [전제 재현→저장 경계→fresh 실제 한 단계](PHASE7_BOUNDED_CAPACITY_ENTRY.md#현재-중단과-다음-순서)다.100VU 이상·일반 C5·원래7-04/05는 미완료다.

2026-10-26 [#134 실제 cap72·retry3 확인/통제 중단과 저장 경계 guard·VM73개](evidence/phase7-single-pod/bounded-capacity-validation-20261026/README.md)를 기록했다. 원래 통합 중단과 별도 보존/정리 PASS를 유지하며 실제 저장 경계는 재검증 중이다.

2026-10-26 [#134 두 번째 cap 중단·응답 계약/진단 보완과 VM70개 회귀](evidence/phase7-single-pod/bounded-capacity-validation-20261026/README.md)를 기록했다. 최초 FAIL과 개별 상태 분포 UNKNOWN을 유지하며 실제 통합은 재검증 중이다. 저장 경계 검증 전100VU 이상은 보류한다.

2026-10-26 [#134 첫 실제 VM 통합의 drain FAIL·직접 원인·수정 검증](evidence/phase7-single-pod/bounded-capacity-validation-20261026/README.md)을 기록했다. 원래 실패·별도 보존/정리 PASS를 유지하며 수정 통합은 재검증 중이다.100VU 이상은 보류한다.

2026-10-26 [#134 격리 VM fixture 후보](PHASE7_BOUNDED_CAPACITY_ENTRY.md)를 구현하고 VM 단위 회귀를 통과했다. 실제 고정 이미지의 통합·저장 경계 검증과100VU 이상 진입은 아직 완료하지 않았다.

2026-10-26 [실제 bounded5 측정·회복·종료 점검·누적 읽기 전용 보존 하위 gate](evidence/phase7-single-pod/bounded5-readonly-20261026/README.md)를 통과했다. 다음은 [#134 유한 실험의 VM 저장 여유·중단 후 drain 검증](PHASE7_BOUNDED_CAPACITY_ENTRY.md)이며100VU 이상·일반 C5·원래7-04/05는 아직 남아 있다.

2026-10-26 [유한 무삭제 실험의 진입 조건과 남은 VM 검증](PHASE7_BOUNDED_CAPACITY_ENTRY.md)을 명시했다. bounded5/읽기 전용 누적 보존과 전체 C5 live 정리를 구분하며 #134의 저장 여유 검증 전100VU 이상은 보류한다.

2026-10-26 [보존 검증의 TTL·옛 schema 후속 보완](evidence/phase7-single-pod/preservation-negative-validation-20261025/README.md)을 기존 VM에서 통과했다. 최초 검증 한계와 후속 suite를 구분하며 bounded/C5 결합 검증을 이어간다.

2026-10-25 [보존 도구의 거부 경로 VM 검증](evidence/phase7-single-pod/preservation-negative-validation-20261025/README.md)을 완료했다. 다음은 최신 PASS/과거 FAIL 이력을 분리한 bounded/C5 후보 검증이다.

2026-10-25 [PR128 병합·진단 runner 적용/동일5VU 측정·회복·누적 보존 PASS](evidence/phase7-single-pod/numeric-diagnostic-retest-20261025/README.md)를 확인했다. 이전 numeric 오류는 미재현이며 과거 FAIL/원인 UNKNOWN을 유지한다. 다음은 bounded5/C5 후보 검증·실제 gate이며 증량과 원래7-04/05 확장 비교는 남아 있다.

앞선 실행/진단 준비 시점 기록: 2026-10-25 [idle PASS·full5 numeric 중단/종료 후 점검·실패 trace 보존](evidence/phase7-single-pod/full5-numeric-stop-20261025/README.md)을 기록했다. 원래 stage/recovery/evidence FAIL과 별도 worker0·세션0·서비스 정상을 구분한다. #127 진단 로깅·VM 회귀·읽기 전용 실관측을 완료했으며 새 VM 진단 실행과 증량은 보류한다.

2026-10-25 [PR122 병합·실제 guarded 전환/최초 중단과 후속 검증](evidence/phase7-single-pod/bounded-live-rollout-20261025/README.md)을 기록했다. 새 Pod 런타임·소유 자원 정리는 PASS이며 최초 제어기 FAIL/종료 오류 UNKNOWN은 보존한다. runner/idle·5VU와 C5·단계별 용량은 [현재 실행 순서](PHASE7_20261024_EXECUTION.md)를 따른다.

2026-10-24 [과거 profile 가정 fixture의 수정·재검증](evidence/phase7-single-pod/current-profile-fixture-validation-20261024/README.md) 뒤 최종 PR head의 전체 CI→병합 절차로 진행한다. actual pin·새 rollout/부하의 구분은 [실행 진입점](PHASE7_20261024_EXECUTION.md)을 따른다.

2026-10-24 [실제 선언 검증·병합 전 pin](evidence/phase7-single-pod/bounded-rollout-readiness-20261024/README.md)을 완료했다. PR122 최종 head 검사→사용자 병합→새 실제 보존/CM·guarded Recreate→새 Pod/runner/idle/5VU/C5 순서로 이어간다.

2026-10-24 최종 회귀·CI 뒤 [새 진단 이미지 게시](evidence/phase7-single-pod/bounded-image-publication-40095244884/README.md)를 완료했다. 다음은 이 digest의 active profile/외부 guard 선언 검증과 same-target pin→병합→fresh guarded rollout→runner/idle/5VU/C5다. [현재 실행 순서](PHASE7_20261024_EXECUTION.md)를 따른다.

2026-10-24 [bounded 앱 OFF·ON VM 근거](evidence/phase7-single-pod/bounded-image-validation-20261024/README.md)를 확보했다. 다음은 개별 표본 역할 누락의 최종 runner 회귀→exact 후보 CI 게시→검토 가능한 active profile/guard 선언→병합·fresh guarded rollout이다. 현재 실행/중단/원래 전체 Phase 범위는 [실행 진입점](PHASE7_20261024_EXECUTION.md)을 따른다.

2026-10-24 bounded 최종 정합 gate를 보완했다. unknown trace/중복/partial/미회수·coverage/역할·실제 accepted/sent delta와 고유 span 수를 대조하고 누락은 UNKNOWN/FAIL로 유지한다. 새 Pod의 lazy counter는 세션 계정 준비 전 calibration/full 도구 gate로 실제 관측한 뒤 사용한다. [표본/전체 진단 계약](PHASE7_BOUNDED_TRACE_PLAN.md)을 따르며 신규6개 회귀/실제 적용은 이 commit 시점 미실행이다.

2026-10-24 [안전한 unittest 결과 기록](../scripts/ci/SAFE_UNITTEST.md)을 추가했다. 원시 FD출력/예외 메시지·subtest값을 버리고 test ID/고정 예외/소스 위치·UTC·원래 test exit/별도 저장 실패·skip/partial을 bounded JSON으로 남긴다. CI의 문서 helper/Phase7/인프라 회귀에 always artifact를 연결한다. 0개 테스트는 성공으로 쓰지 않는다. 이 commit 시점 신규 실제 canary 회귀/VM 실행은 미실행이다.

2026-10-24 독립 리뷰의 [#123](https://github.com/daven-park/IGotTicket/issues/123) 두 결함을 YAML 실구조 검사로 보완했다. quoted output과 실제 command/args·권한/volume 연결을 검증하고 주석 spoof·중복key/alias/파싱 budget 회귀 및 격리된 parser 의존성을 추가했다. [외부 영수증 계약](PHASE7_EXTERNAL_BINDING_PLAN.md)을 따르며 이 commit 시점 새 VM/CI 검증은 미실행이다.

2026-10-24 병합 후 병렬 실행의 현재 순서/종료 범위는 [오늘 실행 진입점](PHASE7_20261024_EXECUTION.md)을 따른다. 실제 성공·후보·중단/미실행을 구분하며 원래 Phase7 전체 조건은 유지한다.

2026-10-24 [외부 보존 영수증 opt-in 후보](PHASE7_EXTERNAL_BINDING_PLAN.md)를 구현했다. Git/CI의 배포 의도와 Sync 직전 operator의 실제 보존/독립 receipt를 분리해 #121의 TTL 결합을 보완한다. source target/전체 UID 기반 외부 CM명·named-Pod RBAC·승인 guard 게시/source13 proof를 검사하며 runtime13/TTL/기존 tracked 기본값은 유지한다. 이 commit 시점 신규7개 회귀·VM/CI/실제 외부 CM 적용은 미실행이며 static PASS는 runtime 영수증 PASS가 아니다.

2026-10-24 [새 guard 실제 UID 차단·fresh 정상 full sync/복구](evidence/phase7-single-pod/guard-live-recheck-20261024/README.md)를 완료했다. 수정 이미지의 실제 인증/exec와 UID exit2·fresh exit0/2,563byte/9span 보존 검증을 확인했다. 각 case 후 원래 App/Project·소유 hook 정리·같은 Pod/두 앱 Healthy/Synced 복구가 PASS다. 빈 현재 trace에 대한 VM calibration1계정/enter1·세션 반납/logout/access폐기와 원격 안전 결과 정리도 완료했다. 원래 FAIL/SDK loss/최신 capacity UNKNOWN은 보존한다. 다음 실제 rollout에는 새 영수증이 필요하며, CI/병합 시간과 TTL의 결합 결함은 [#121](https://github.com/daven-park/IGotTicket/issues/121)로 분리해 보완 중이다.

2026-10-24 [제한된 trace 표본·전체 요청 진단 후보](PHASE7_BOUNDED_TRACE_PLAN.md)를 구현했다. 기본 full 모드를 유지하며 opt-in에서만 공유 quota/시간 bucket·cleanup 비표본과 전체 enter 고정 진단 coverage를 분리한다. 기존 guard runtime13개는 변경하지 않는다. 이 commit 시점 VM 회귀·새 앱 JAR/이미지·실제 적용/C5·capacity 검증은 미실행이며, 기존 published profile의 capability 불일치에서는 계정 준비 전에 거부한다.

2026-10-24 PR #119 develop `85be4ef` 병합/필수7개와 #118/#120 Closed를 확인하고 [수정 guard CI 게시·불변 pull](evidence/phase7-single-pod/guard-ci-publication-40088977896/README.md)을 완료했다. 새 source13/native15/smoke7·manifest/config·정리는 PASS다. 현재 두 앱 Synced/Healthy·backend/Collector Ready/restart0를 읽었으며10월22일 교체된 Pod를 새 기준으로 고정한다. UID/fresh 실제 gate와 profile3/runner/부하 검증은 이어서 진행하며 #116/#108·기존 실패/capacity UNKNOWN은 유지한다.

> 트러블슈팅 경험을 쌓기 위해 의도적으로 문제를 발생시키고 해결하는 방식으로 진행.

---

## 병행 작업 — 테스트 기준 정렬

[테스트 정책](TEST_POLICY.md) 7장의 T-0(측정 도구, baseline) → [콘텐츠 확장](CONTENT_SPEC.md#구현-순서) → 6장의 기존 기능 리팩토링 R-1~R-5 순서로 진행한다. Phase 7 gate와 별개이며, booking·queue 리팩토링(R-4)은 부하 회귀 기준을 함께 확인한다.

## 현재 진행 Phase

2026-10-20 [Draft PR #119·Docker 시작 원인 확인/명시 subnet 수정·게시 OFF CI PASS](evidence/phase7-single-pod/guard-native-pr-119/README.md)를 완료했다. 실패 두 건과 VM/CI 차이·고정 진단·수정/정리 근거를 보존했다. #118/#120은 PR 종료 연결 후 병합을 기다리며 실제 gate가 남은 #116/#108은 Open이다. 다음은 PR 검토/병합 → 별도 새 guard 게시/digest·후보 proof 갱신 → UID/fresh 실제 gate/복구다. 실제 게시/GKE·계정/부하는 미실행, 기존 실제 FAIL/capacity UNKNOWN을 유지한다.

2026-10-20 수락한 [#118 안전 native 출력/시작 실패 진단·기존 VM 재현/회귀](evidence/phase7-single-pod/guard-native-diagnostics-20261020/README.md)를 완료했다. #117 병합을 반영하고 최초 timeout/시작 실패의 진단 결함과 수정·정리/기존 runner 보존을 기록했다. 원래 CI 실패는 VM에서 미재현·원인 UNKNOWN이다. 다음은 구현 push/Draft PR·정확한 head/게시 OFF CI 검토이며 실제 게시/GKE·계정/부하는 미실행, #118/#116/#108 Open·기존 FAIL/capacity UNKNOWN을 유지한다.

2026-10-19 [Draft PR #117·정확한 head 검사7개/게시 OFF CI 실패](evidence/phase7-single-pod/guard-client-pr-117/README.md)를 기록했다. 필수7개는 PASS지만 수동 CI의 native 출력 gate가 FAIL해 게시/실제 재검증을 중단했다. 구체 조건·원인은 UNKNOWN이며 #118의 안전 진단·기존 VM 재현/회귀·새 proof 보완이 다음이다. #116/#108 Open·원래 FAIL/capacity UNKNOWN을 유지하며 이번 GKE/VM 접속·게시·부하는 없다.

2026-10-17 [#116 client/native VM 회귀·새 이미지 후보 검증](evidence/phase7-single-pod/guard-client-validation-20261017/README.md)을 완료했다. 다음은 구현 push/Draft PR·정확한 head/게시 OFF CI → 별도 새 guard 게시/digest·후보 proof 갱신 → UID/정상 실제 gate/복구·#116/#108 범위 확인 → profile3/runner/idle/VM5VU다. 현재 dev/runner 유지·실제 재실행/부하 미실행이다.

2026-10-17 [실제 guard missing/stale 차단·UID FAIL/원인 재현·복구](evidence/phase7-single-pod/guard-live-execution-20261017/README.md)를 완료했다. 다음은 [#116 client 설정/native 회귀·VM 검증](PHASE7_GUARD_LIVE_VALIDATION_PLAN.md#uid-실패-후-제안하는-client-보완) → 새 guard 구현 PR/게시 검증 → UID/정상 실제 gate·#108 범위 대조 → profile3/runner/idle/VM5VU다. 정상 case·부하는 미실행이며 기존 Pod/설정·runner를 복구해 유지한다.

2026-10-16 [#115 병합·기존 dev/VM 보존 점검과 검토용 patch](evidence/phase7-single-pod/guard-live-readiness-20261016/README.md)를 완료했다. 다음은 [실제 guard 실행 범위 수락](PHASE7_GUARD_LIVE_VALIDATION_PLAN.md) → validation ref/새 보존·권한/Argo 차단·Pod 보존 및 복구 → #108 범위 재검토 → profile3/runner/idle/VM5VU다. 실제 권한/Sync·부하는 미실행이다.

2026-10-16 [Draft PR #115·구현 head 검사7개 PASS/부분 이슈 연결](evidence/phase7-single-pod/guard-check-pr-115/README.md)을 완료했다. 다음은 리뷰/병합 확인 → 별도 불변 검증 source/권한·Argo 실제 차단/Pod 보존 → fresh 보존/profile3 → runner/idle/VM5VU다. #108은 부분 해결/Open이며 실제 gate·새 부하는 미실행이다.

2026-10-16 [profile2 guard 후보·안전 수집기/VM 검증](evidence/phase7-single-pod/guard-check-validation-20261016/README.md)을 완료했다. 다음은 구현 push/Draft PR·head CI → 별도 검증 commit/권한·Argo 실제 차단 → fresh 보존/profile3 적용 → runner/idle/VM5VU다. 현재 Pod/Argo/기존 runner는 유지하고 live gate·부하·#108 종료는 미실행이다.

2026-10-16 [#114 병합·guard 전용 이미지 게시/불변 pull](evidence/phase7-single-pod/guard-ci-publication-38856163077/README.md)을 완료했다. 다음은 [현재 profile2 target의 검증 후보·안전 수집기/VM 준비](PHASE7_GUARD_IMAGE_PUBLICATION_PLAN.md#게시-이후-실제-gate-전-준비) → 별도 권한/실제 Argo 차단 gate → fresh 보존/profile3 적용 → runner/idle/VM5VU다. 실제 GKE/runner 적용·부하는 미실행이고 #108 Open·원래 FAIL/capacity UNKNOWN은 유지한다.

2026-10-16 [Draft PR #114·구현 필수7개/게시 OFF CI](evidence/phase7-single-pod/guard-ci-pr-114/README.md)를 완료했다. 다음은 PR 검토/병합 → 별도 guard 이미지 실제 게시·불변 pull → 권한/Argo 실제 차단 gate → fresh 보존/profile3 적용 → runner/idle/VM5VU다. auth/publish와 일반 앱 job은 skipped이고 #108은 부분 구현/Open이다. CI 성공을 실제 rollout/부하 gate로 사용하지 않는다.

2026-10-16 [전용 guard CI 게시 경로·수동 입력/인증 전 gate](PHASE7_GUARD_IMAGE_PUBLICATION_PLAN.md)와 [VM327개·이미지 smoke7개/정리·기존 앱 job 대조](evidence/phase7-single-pod/guard-image-validation-20261016/README.md)를 통과했다. 다음은 구현 push/PR 범위 확인 → 게시 OFF CI 검증 → 별도 게시/불변 pull → 권한/Argo 실제 차단 gate → fresh 보존/profile3 적용이다. 실제 CI/게시·GKE 적용·부하는 미실행이며 #108은 미해결로 유지한다.

2026-10-16 [guard 불변 입력 이미지·기존 VM native probe/격리7개](../scripts/load/rollout-guard-image/README.md)를 통과했다. 다음은 전용 CI 게시 경로/회귀 근거 → 별도 구현 PR·게시 검증 → 권한/Argo 실제 차단 gate → fresh 보존/profile3 적용이다. 실제 게시/적용·부하는 미실행이며 #108/원래 FAIL/capacity UNKNOWN은 유지한다.

2026-10-16 [fresh receipt 배포 guard·PreSync/CI·적용/rollback 후보](../scripts/load/PHASE7_ROLLOUT_GUARD.md) 구현과 [기존 VM319개·최초 실패/종료 점검·기본 OFF 대조](evidence/phase7-single-pod/rollout-guard-validation-20261016/README.md)를 통과했다. 다음은 guard runtime 이미지 VM build/smoke·게시 경로 준비 → 별도 권한/Argo 실제 차단 gate → fresh 보존/values 적용 → runner/idle/5VU 순서다. 실제 guard 활성화·profile3 적용·부하는 미실행이며 #108과 원래 FAIL/capacity UNKNOWN은 유지한다.

2026-10-16 [실제 trace 보존·독립 receipt 검증 PASS](evidence/phase7-single-pod/trace-preservation-recheck-20261016/README.md)를 확인했다. 다음은 보존 영수증의 배포 진입 guard/실제 강제 경로 구현·기존 VM 검증 → #108 해결 범위 검토 → 별도 profile3/values·runner 적용 순서다. snapshot PASS를 자동 rollout 허용이나 원래 실패의 소급 PASS로 사용하지 않는다.

2026-10-16 [counter VM 재현·판정 보완·최종301개 검증](evidence/phase7-single-pod/counter-contract-validation-20261016/README.md)을 완료했다. 다음은 fresh runtime/전체 nonce 검토 → 실제 후보 보존 한 번/독립 receipt → #108 해결 범위 검토 → 별도 profile3/values·runner 적용 순서다. VM PASS를 실제 gate나 용량 성공으로 사용하지 않으며 원래 FAIL은 유지한다.

2026-10-16 [실제 trace 회수·정제 자료/독립 receipt 검증](evidence/phase7-single-pod/trace-preservation-read-20261016/README.md)을 완료했으나 전체 gate는 `preservation_counter_unknown` FAIL이다. 다음은 기존 VM의 동일 Collector 성공/실패 counter 재현·계약 보완 → 별도 실제 보존 재검증/#108 범위 검토 → profile3/values·runner 적용이다. FAIL을0/PASS로 바꾸거나 부하·Pod 교체로 넘어가지 않는다.

2026-10-16 [승인된 현재 접속 IP 유지·관리 API 접근 복구](evidence/phase7-single-pod/control-plane-access-20261016/README.md)를 완료했다. 다음 순서는 fresh spec/전체 nonce 대조 → 실제 읽기 전용 trace 보존/독립 receipt 검증이다. 추가한 `/32`는 유지하고 향후 IaC drift를 검토한다. 접근 복구만으로 #108·profile 적용·부하 gate를 통과시키지 않는다.

2026-10-15 실제 trace 회수 사전 점검은 [관리 API 접근 gate 실패](evidence/phase7-single-pod/trace-preservation-access-20261015/README.md)에서 중단했다. 다음 순서는 제한된 접근 복구 수락/검증 → fresh Pod·Collector/전체 nonce spec → 실제 읽기 전용 보존/독립 receipt 검증이다. 실제 보존 CLI는 아직 미실행이며 접근 복구와 #108 gate 전 다음 profile 적용·부하로 넘어가지 않는다.

2026-10-15 후속 수락으로 [#108 trace 보존 helper/읽기 전용 adapter·CLI](../scripts/load/PHASE7_TRACE_PRESERVATION.md)를 구현하고 [기존 VM 최종287개·source SHA/종료 점검](evidence/phase7-single-pod/trace-preservation-validation-20261015/README.md)을 통과했다. source/Collector lifecycle·정제 prefix/최초 실패·fsync/reopen/외부 receipt·lazy counter UNKNOWN을 분리한다. 다음은 [fresh spec 검토·실제 읽기 전용 회수 제안](PHASE7_JFR_PUBLICATION_ROLLOUT_PLAN.md)이며 실제 GKE trace 내용 회수·Pod/runner 적용·부하는 미실행이다. #108 Open과 원래 FAIL/capacity UNKNOWN을 유지한다.

2026-10-15 후속 수락으로 [profile3 진단 이미지 CI 게시·digest/JRE·종료 검증](evidence/phase7-single-pod/ci-publication-38704132391/README.md)을 완료했다. 실제 CI JAR 재현·tag/manifest·immutable pull/내부5개 파일·정리를 통과했고 현재 dev/VM runner·trace metadata는 유지했다. 다음은 [#108 보존 gate 코드·기존 VM 검증 제안](PHASE7_JFR_PUBLICATION_ROLLOUT_PLAN.md)이며 실제 trace 회수/Pod/runner 적용·새 계정/부하는 미실행이다. #112 Closed·#108 Open과 원래 FAIL/capacity UNKNOWN을 보존한다.

2026-10-15 #113의 develop `7408b9c` 병합·검사7개/후보 소스 동일성을 확인하고 #112를 해결 범위 대조 후 Closed로 재조회했다. [현재 dev/VM 읽기 점검](evidence/phase7-single-pod/jfr-postmerge-readiness-20261015/README.md)에서 같은 Pod/기존 이미지·runner/worker0를 확인했다. [다음 게시·보존·적용 계획](PHASE7_JFR_PUBLICATION_ROLLOUT_PLAN.md)을 작성했으며 다음 수락 범위는 진단 이미지 CI 게시·digest 검증만이다. 실제 새 진단 게시/적용·계정/부하·증량은 미실행이고 #108 보존 gate와 원래 FAIL/capacity UNKNOWN을 유지한다.

2026-10-15 수락한 [동일 JRE 진단 이미지·게시 후보 준비/종료 점검](evidence/phase7-single-pod/jfr-image-validation-20261015/README.md)을 완료했다. dev와 같은 JRE·agent의 격리 Boot+agent OFF/ON, 전체 backend/runner 회귀를 확인하고 별도 profile3 게시 후보와 JRE 검증 guard를 준비했다. 종료 후 trace metadata 조회 최초 실패의 구체 원인UNKNOWN과 재조회 성공을 구분해 보존했다. 후속 수락으로 push와 [Draft fix PR #113·검사](evidence/phase7-single-pod/jfr-fix-pr-113/README.md)를 진행했다. `Closes #112`/이슈 본문 연결과 병합 전 Open을 확인했으며, 다음은 PR 검토/병합 후 별도 게시·적용 계획이다. 게시/배포·실제 부하는 미실행이다.

2026-10-15 수락한 [#112 JFR 보완·기존 VM 검증·종료 점검](evidence/phase7-single-pod/jfr-repository-remediation-20261015/README.md)을 완료했다. 기존 설정의 초과를 재현하고 profile3 chunk 옵션·최초 실패/정상 pending prefix·독립 최종 집계를 보완했다. 실제 dev/runner·trace와 원래 C4R1 FAIL/capacity UNKNOWN은 유지한다. 다음은 [동일 JRE 이미지 검증·검토 준비 제안](PHASE7_JFR_REPOSITORY_REMEDIATION_PLAN.md)이며 PR/push·게시/배포·새 부하는 미실행이다.

2026-10-15 수락한 [C4R1 실제 실행·원인 확정·종료 점검](evidence/phase7-single-pod/phase7-20261015T044738Z-request-c4r1/README.md)을 완료했다. idle은PASS, VM5VU는 JFR 물리 repository 한도 초과의 numeric 관측 실패로 중단했고 원래 회복/최종 evidence는FAIL이다. request639/639·trace639nonce coverage를 별도 확인했다. 계정/세션·JWT/worker 정리와 같은Pod·서비스 정상은 종료 후 점검으로 보존했다. [#112/JFR 보완 제안](PHASE7_JFR_REPOSITORY_REMEDIATION_PLAN.md)이 다음 수락 범위이며 새 부하/배포·증량은 없다. #108과 capacity UNKNOWN은 유지한다.

2026-10-15 #111 develop `9bcc68c` 병합·검사7개 PASS와 실제 dev/VM18개 SHA·worker0를 확인했다. #110은 해결 범위 대조 후 Closed 재조회했고 #108은 Open이다. [읽기 점검·근거](evidence/phase7-single-pod/request-c4-recheck-readiness-20261015/README.md)를 보존하고 [다음 request 수집 C4 idle/VM5VU 재검증 계획](PHASE7_REQUEST_C4_RECHECK_PLAN.md)을 작성했다. 현재는 준비/문서 commit 단계이며 실제 idle·계정/부하 재실행은 미실행이다. 계획 설명→수락→실행 순서를 유지한다.

2026-10-15 구현 완료 당시 기록: 수락한 [#110 request 연속 수집 구현·VM 회귀/실제 runner 적용](evidence/phase7-single-pod/request-stream-validation-20261015/README.md)을 완료했다. 최종242개 회귀·Helm PASS, 동일 검증 source/archive의18개 runner atomic 교체·전체 hello SHA/credential 없는 EOF·worker0·private backup/정리를 확인했다. 최초 archive 준비 FAIL도 보존했다. [Draft fix PR #111](https://github.com/daven-park/IGotTicket/pull/111)에 `Closes #110`을 명시하고 이슈에 연결했다. 다음은 PR 검토/병합 후 별도 C4 계획이며 실제 부하/계정 재실행은 미실행이다. 원래 C4 FAIL·#108과 capacity UNKNOWN을 유지한다.


> 2026-10-15 수락한 [C4 실제 실행](evidence/phase7-single-pod/phase7-20261015T012230Z-numeric-c4/README.md)을 완료했다. idle은 PASS, VM5VU·원래 회복 gate는 request event 증거 누락으로 FAIL이었다. Cloud Logging에서 누락 요청의 BEGIN/END·201을 회수해 snapshot 노출 범위 단절을 직접 원인으로 확인했다. 종료 후 같은 Pod·서비스 정상/queue0·worker0·JWT 임시 정리를 별도로 확인했으며 재시도/증량은 하지 않았다. [#110 수집 보완 계획](PHASE7_REQUEST_EVENT_STREAM_PLAN.md)을 다음 수락 범위로 따른다. #108과 기존1250VU 원인·새 profile capacity UNKNOWN은 유지한다.

> 2026-10-15 C4 시작 당시 기록: 사용자 후속 수락으로 [C4 실제 실행](evidence/phase7-single-pod/phase7-20261015T012230Z-numeric-c4/README.md)을 진행했다. fresh preflight와 idle gate를 통과하고 기존 VM5VU 한 번을 시작했다. 이 시작 기록 시점의 부하/회복 최종 결과는 미확정이며 새 증량은 하지 않는다.

> 2026-10-15 C4 준비 당시 기록: #109의 develop `7b219dd` 병합·검사7개와 #107 해결 PR 연결/Closed를 확인했다. [C4 계획 사전 점검](evidence/phase7-single-pod/numeric-c4-plan-readiness-20261015/README.md)에서 같은 Pod/VM17개 source를 확인하고, 기본 Python의 빈CA로 발생한 관측 TLS 실패를 기존 정상CA 인터프리터로 재검증했다. [다음 idle/VM5VU 실행 계획](PHASE7_NUMERIC_C4_EXECUTION_PLAN.md)을 작성했다. 실제 idle/5VU·계정 생성은 미실행이며 계획 수락 뒤 진행한다. #108·기존 trace 미회수 FAIL/원인 UNKNOWN과 고부하 전 C5 gate는 유지한다.

> 2026-10-15 C3-B 완료 당시 기록: 후속 수락 범위의 follow timeout/실패 진단 수정·기존 VM 회귀·실제 numeric source 읽기·runner 교체를 완료했다. [실행·최초 FAIL 보존·동일 commit/archive·backup/hello/정리 근거](evidence/phase7-single-pod/numeric-c3b-fix-validation-20261015/README.md)를 따른다. [Draft fix PR #109](https://github.com/daven-park/IGotTicket/pull/109)는 미병합이다. 기존 trace 미회수 FAIL·#108과 capacity 원인 UNKNOWN을 유지하며 새 부하/증량은 미실행이다. 다음은 PR 검토/병합 뒤 C4 idle/5VU 계획 수락이며 고부하 전 C5 보존 gate를 따른다.

> 2026-10-14 후속 진행으로 #103 병합·develop `53fe06a` 실제 새 image/JAR·Ready/restart0·VM runner12개 source/backup·idle을 확인했다. [실행·최초 idle 미완료 진단·다음5VU 조건](evidence/phase7-single-pod/request-dev-rollout-20261014/README.md)을 따른다. 후속 [새profile VM5VU 도구 gate·정리/회복](evidence/phase7-single-pod/phase7-20261014T020200Z-newdiag-probe/README.md)까지 통과했다. [고부하 전 관측·보관 보완 계획](PHASE7_HIGH_LOAD_OBSERVABILITY_PLAN.md)을 작성했다. 사용자 수락 후 A→B 수치 관측·durable ACK 후보 구현/VM 검증을 완료했다. [backend102·runner/CI187·실제 JFR/Redis/Boot+agent·rotation/정리 근거](evidence/phase7-single-pod/numeric-retention-validation-20261014/README.md)를 보존한다. [C 적용 준비 계획](PHASE7_NUMERIC_DEV_ROLLOUT_PLAN.md)을 코드와 대조해 정리했다. 사용자 수락 후 C1 구현·기존 VM 검증을 완료했다. [backend103·최종 runner/CI201·JRE ON/OFF·연속 source/오류 요청 대조·최초 FAIL/정리 근거](evidence/phase7-single-pod/numeric-dev-c1-validation-20261014/README.md)를 따른다. 사용자 후속 수락으로 C2 게시·구현 PR 준비도 완료했다. [PR #104·run38572890377 digest/pull/정리 근거](evidence/phase7-single-pod/numeric-ci-publication-38572890377/README.md)를 따른다. 후속 #104 병합·develop `9ea7784`를 확인하고 [C3 구체 계획/읽기 점검](PHASE7_NUMERIC_C3_ROLLOUT_PLAN.md)을 작성했다. 후속 사용자 수락으로 [S0·C3-A 구현/VM223개·실패/복구 근거](evidence/phase7-single-pod/numeric-c3a-validation-20261015/README.md)를 완료했다. 관리 API 복구·기존 dev Healthy/UID 유지·worker0를 확인했고 후보/rollback·atomic runner 배치 도구를 준비했다. C3-A 완료 당시 실제 rollout은 기존 trace 미회수/partial UNKNOWN으로 보류했다. 이후 실제 상태와 남은 작업은 위 후속 점검을 따른다.

> 2026-10-14 준비 시점 기록: #102 develop 병합 `9259063` 후 [4단계 values 준비·VM 검증](PHASE7_DIAGNOSTIC_ROLLOUT_PLAN.md#2026-10-14-4단계-values-준비vm-검증-완료)을 완료했다. [VM33개 회귀·image1경로 diff·ON rollback·live 기존 artifact](evidence/phase7-single-pod/diagnostic-values-preparation-20261014/README.md)를 확인했고 [Draft values PR #103](https://github.com/daven-park/IGotTicket/pull/103)을 생성했다. 최신 CI는 PR checks를 따른다. 실제 runner source는 아직 불일치하며 배포·runner 교체·idle/5VU·부하는 미실행이다.

> 2026-10-12 사용자 수락 후 정리 재시도 제한 구현·기존 VM 회귀·기본 policy mock 검증을 완료했다. [정리 policy·실행 근거](../scripts/load/PHASE7_RUNNER.md#bounded-cleanup-v1--2026-10-12)를 따른다. 사용자 수락 후 고정 실패 코드/trace 점진 회수 A→B 구현·VM 검증·정리도 완료했다. [근거와 다음 적용 경계](evidence/phase7-single-pod/diagnostic-validation-20261012/README.md)를 따른다. GC/Lettuce 관측 보완과 새 실제 부하·배포·확장은 이번 구현 범위 이후다.

> [진단 구현 계획](PHASE7_DIAGNOSTIC_IMPLEMENTATION_PLAN.md)의 A→B를 완료했다. 수락 범위는 A→B 코드·기존 VM 검증/필요한 Testcontainers·문서/로컬 커밋이며 실제 dev 적용·새 부하·확장은 별도다.

> [새 진단 이미지·VM runner 적용 계획](PHASE7_DIAGNOSTIC_ROLLOUT_PLAN.md)을 실제 publisher/profile/Helm guard와 대조해 준비했다. 사용자가 수락한 1~2단계 게시 후보 분리·VM 회귀/로컬 이미지·격리 timeout fixture 검증을 완료했다. [근거와 다음 게시 경계](evidence/phase7-single-pod/publication-candidate-validation-20261012/README.md)를 따른다. 1~2단계 완료 당시 게시·dev 적용·live 관측/부하는 미실행이었으며 후속 게시 결과는 아래 3단계 기록을 따른다.

> 2026-10-13 후속 진행 지시에 따른 [적용 계획 3단계](PHASE7_DIAGNOSTIC_ROLLOUT_PLAN.md#2026-10-13-3단계-완료)를 완료했다. [Draft 구현 PR #102](https://github.com/daven-park/IGotTicket/pull/102)의 실행 SHA 검사7개와 [새 진단 이미지 CI 게시·digest/pull·정리](evidence/phase7-single-pod/ci-publication-38269001485/README.md)를 통과했다. 구현 PR은 미병합이며 활성 dev profile/values·실제 runner·Pod·부하는 그대로다. 다음은 구현 PR 검토/병합 후 별도 values/runner 적용 계획4단계 준비다. 용량 목표와 확장 gate는 기준 계획을 따른다.

> 후속 현재 상태: develop `d358a2e` 새 profile의 승인된 VM 1,250 VU 진단 중단·증거 회수·정리 완료. 첫 JWT Redis timeout→503 경로를 확인했고 원래 부하·회복 FAIL과 별도 service health 정상은 구분한다. [현재 결과·남은 원인·다음 구현 후보](PHASE7_REQUEST_DEV_ROLLOUT.md#2026-10-08-새-request-profile-1250-vu-진단-중단)를 따른다. 정리/관측 보완→VM 검증→별도 도구·용량 재시험→다중 Pod 안전성 gate→확장 비교 순서다. 후속 범위를 설명·수락받기 전 고부하/배포/replica/HPA 증량은 하지 않는다.

### 이전 진행 이력

> 2026-10-03: Phase 6 GKE + GitOps **dev baseline 검증 완료**. 다음은 Phase 7 단일 Pod 한계 측정 → 다중 Pod 안전성 확보 → 확장 비교. [실행 계획](PHASE7_SINGLE_POD_CAPACITY.md).
> 2026-10-06: 새 JAR·관측 연결 VM 검증 완료, registry 게시는 storage-ro scope로 차단됐다. [게시 경로 확보·구현 PR 검토](PHASE7_TROUBLESHOOTING.md#registry-게시-차단구현-pr-준비--2026-10-06) 및 [draft PR #98](https://github.com/daven-park/IGotTicket/pull/98) 이후 profile/dev/idle/5 VU gate 순서이며 실제 고부하 원인은 아직 미확정이다.
> 2026-10-07: [CI 진단 이미지 게시/digest·profile 확정](PHASE7_TROUBLESHOOTING.md#ci-진단-이미지-게시digest-확정--2026-10-07) 완료, 최종 회귀 후 구현 PR 검토→별도 dev values/rollout→idle/5 VU gate 순서다. 고부하 원인은 아직 미확정이다.
> scheduler·SSE·login limiter 분산화 전에는 replica 증가/HPA를 활성화하지 않는다.
> 2026-10-07 사용자 #98 병합 후 develop `66a737c`의 실제 dev 회복을 확인했다. #101 base는 develop으로 전환하고 VM Helm gate를 통과했다. [검토·적용 순서](PHASE7_REQUEST_DEV_ROLLOUT.md)에 따라 최종 CI·별도 values 적용 승인·idle/5 VU gate가 다음이다. 기존 이미지·request OFF 유지, 고부하 보류다.
> 2026-10-07 사용자 승인으로 현재 IP `/32`를 추가해 [관리 API·Argo CD 접속 복구](PHASE7_TROUBLESHOOTING.md#2026-10-07-argo-cd-접속-시-관리-api-timeout-재발)를 검증했다. 다음 구현 PR 검토·dev values 준비 순서를 유지하며 앱 rollout·부하는 수행하지 않았다.
> 사용자 #98 병합 후 develop `66a737c`의 dev 회복을 확인했다. [values PR #101](https://github.com/daven-park/IGotTicket/pull/101)은 develop 기준 전환·VM Helm gate·최신 PR CI/보안 7개를 통과했다. 별도 values 적용 승인→idle/5 VU 도구 gate 순서이며 #101은 미병합이다.

---

## 참조 문서

전체 문서는 [문서 지도](README.md)에서 현재 기준·계획·과거 기록으로 구분한다.
[이력서·포트폴리오 초안](PORTFOLIO_PROJECT_STORY.md)은 현재 근거의 설명용 정리이며, 다음 보강은 실제 적용·원인 조사·분산 안전성·확장 비교 순서다.
Phase 7 전 문서 구조 정리를 수행했으며, 단일 Pod 지속 부하 runner의 로컬/mock 구현을 준비했다. 실제 실행 조건은 [Phase 7 gate](PHASE7_SINGLE_POD_CAPACITY.md)를 따른다.

보안·문서·IaC 검사 자동화의 로컬 검증은 완료했다. Phase 7 runner의 로컬/mock 회귀 검증을 수행했으며
실제 dev 환경·관측 경로를 읽기 전용으로 점검했다. 사용자 후속 지시로 비용 gate를 해제했다. 실제 5 VU 관측 중단·회복을 기록하고 sampler 수정 뒤 5 VU 부하·회복을 통과했다. 과거 Mac500 VU 관측 중단을 보존하며 기존 VM 발생기로1,000 VU 부하·회복 통과했다. 기존 load VM은 재중지했다. [실행 기록](PHASE7_SINGLE_POD_CAPACITY_RESULTS.md). [검사 결과](REPOSITORY_CHECKS.md).

| 문서 | 용도 |
|------|------|
| `docs/PLANNING.md` | 운영형 콘서트 예매 플랫폼 상위 기획, GKE MSA, AX 장애 대응 워크플로우 |
| `docs/LOAD_TEST_SPEC.md` | Phase별 부하 테스트 시나리오와 결과 기록 기준 |
| `docs/OBSERVABILITY_SPEC.md` | Prometheus/Grafana/OpenTelemetry 기반 관측성 설계 |
| `docs/GITOPS_SPEC.md` | GitHub Actions + Helm + Argo CD + GKE 배포 전략 |
| `docs/RUNBOOK_SPEC.md` | 알림별 런북과 운영 자동화 도구 설계 |
| `docs/DEVOPS_SPEC.md` | GCP 인프라와 Terraform 상위 설계 |
| `docs/VM_BASELINE_DEPLOYMENT_RETROSPECTIVE.md` | VM baseline 배포 병목과 최적화 과제 |

---

## Phase 1 — 단순 구현 → 터트리기

| 항목 | 내용 |
|------|------|
| 목표 | 아무 보호 없는 티켓 예매 API 구현 |
| 구현 범위 | 회원가입/로그인, 콘서트 CRUD, 좌석 조회, 예매 API |
| 배포 환경 | GCE 단일 최소 VM + Docker Compose baseline |
| 의도적 문제 | 재고 음수, 중복 예매, DB 커넥션 풀 고갈 |
| 부하 | k6 500 동시 요청 |
| 상태 | 구현 완료, VM baseline 배포 완료 (부하 테스트 전) |

---

## Phase 2 — DB 동시성 해결

| 항목 | 내용 |
|------|------|
| 목표 | 비관적 락 or 낙관적 락 적용 |
| 구현 범위 | `@Lock(PESSIMISTIC_WRITE)` or `@Version` 적용 |
| 의도적 문제 | 락 대기 타임아웃, 응답속도 급락 |
| 교훈 | "락만으로는 트래픽 자체를 막을 수 없다" |
| 상태 | 좌석 단위 락 구현 및 로컬 게이트 통과, GCP dev VM 대규모 재테스트 대기 |

---

## Phase 3 — Redis 좌석 선점 + DB 최종 확정

| 항목 | 내용 |
|------|------|
| 목표 | Redis 선점으로 경쟁 탈락 요청의 DB lock 진입을 차단 |
| 구현 범위 | `SET NX EX`/Lua 기반 좌석 key, TTL, commit/rollback 보상, reservation metric |
| 비교 기준 | Phase 2의 50 VU 안정(100.42 req/s, p95 606.54ms)·100 VU 포화(5.02 req/s, p95 50.55s) |
| 검증 결과 | 100 VU / 30초에서 p95 308.89ms, 387.14 req/s, Hikari pending·PostgreSQL lock wait 0 |
| 상태 | 완료 — Redis 선점 후 DB 최종 확정, 중복 예매 없이 100 VU 검증 통과 |

---

## Phase 4 — 가상 대기실 도입 (핵심)

| 항목 | 내용 |
|------|------|
| 목표 | 콘서트별 Redis Queue + READY Token + Scheduler 구조로 예매 진입 트래픽 제어 |
| 구현 범위 | QueueFilter, Scheduler, SSE, 대기열 API, availability 429, frontend BookingRoom E2E, Lua 기반 queue enter/READY/exit 원자 lifecycle |
| Redis 구조 | `queue:{concertId}:waiting`, `queue:{concertId}:active`, `queue:session:{uuid}`, `queue:token:{token}` 등 |
| 핵심 API | `POST /api/queue/enter`, `GET /api/queue/status/{uuid}` (SSE), `GET /api/queue/token/{uuid}`, `POST /api/queue/exit` |
| 의도적 문제 | 단일 서버 한계, 분산 환경 동기화 문제 |
| 상태 | ✅ 완료 — backend Testcontainers/MockMvc·실제 Tomcat SSE timeout ASYNC 통합 테스트와 frontend Playwright E2E를 통과했다. 내부망 500 VU REST lifecycle·100 req/s×5초 L4 spike·SSE 500 연결 모두 enter/READY/exit 500/500/500 및 HTTP 실패 0으로 검증했다. 상세: `docs/PHASE4_LOAD_TEST_TROUBLESHOOTING.md` |

---

## Phase 5 — 확장성 + 관측성

| 항목 | 내용 |
|------|------|
| 목표 | 분산 환경 대응 + 각 Phase 지표 비교 시각화 |
| 구현 범위 | Redis Pub/Sub·분산 락·Redis Cluster key-slot 설계, Prometheus + Grafana + OpenTelemetry Collector, Flyway 환경별 migration·운영 DB 변경 절차 고도화 |
| GCP 구성 | GKE 워크로드 메트릭, Cloud Logging, Cloud Monitoring 연동 검토 |
| 참조 문서 | `docs/OBSERVABILITY_SPEC.md` |
| 상태 | VM 기준 기능 검증 완료 — `develop-0046bd3`에서 재고 정합성, Redis pending 정리, timeout의 503 전환과 clean reset을 재검증했다. e2-micro의 1,000 VU p95 기준은 계속 실패하므로 용량 판정은 Phase 6 GKE 환경에서 다시 측정한다. 다중 replica 활성화는 전역 login limiter·SSE fan-out·scheduler leadership을 분산화한 뒤에만 허용한다. |

---

## Phase 6 — GCP/GKE 배포 + GitOps

| 항목 | 내용 |
|------|------|
| 목표 | GCP 관리형 서비스와 GitOps를 사용한 재현 가능한 단일 backend dev 운영 경로 검증 |
| 구현 범위 | GKE, Cloud SQL PostgreSQL, Memorystore Redis, Artifact Registry, Cloud Load Balancing, Secret Manager, 예매/대기열 앱 배포·관측·장애 복구 |
| IaC | Terraform + GCS backend |
| GitOps | GitHub Actions + Helm + Argo CD |
| 핵심 검증 | 이미지 태그 기반 dev 배포, Argo CD sync/revert, 지표 수집, 격리 장애 복구, 사전 인증 100 VU baseline. production 승격·MSA/장애 대응 서비스 독립 배포는 후속 범위 |
| 참조 문서 | `docs/DEVOPS_SPEC.md`, `docs/GITOPS_SPEC.md` |
| 상태 | dev baseline 완료 — 실제 예매 앱·관리형 DB/Redis·GitOps·NetworkPolicy·앱 지표·장애 복구·probe 분리 완료. 100 VU enter/READY/exit/삭제 확인 100/100/100/100, API p95 1021.06ms, 429/5xx=0. 완료 경계: `docs/PHASE6_EXIT_CRITERIA.md`; 결과/정리: `docs/PHASE6_GKE_LOAD_TEST.md`, `docs/PHASE6_TEST_DATA_POLICY.md` |

## Phase 6 이전 — VM Baseline 배포 실험

| 항목 | 내용 |
|------|------|
| 목표 | 최소 사양 단일 VM에서 병목을 먼저 재현하고 이후 구조 개선 근거 확보 |
| 구현 범위 | GCE VM, VPC, 고정 IP, firewall, Docker Compose startup script |
| IaC 위치 | `infra/vm-baseline` |
| 실행 서비스 | frontend, backend, PostgreSQL, Redis |
| 핵심 검증 | 과거 VM baseline 완료. 후속 Phase 1~5 측정 결과는 하단 결과표 참조 |
| 배포 회고 | `docs/VM_BASELINE_DEPLOYMENT_RETROSPECTIVE.md` |
| 후속 진행 | Phase 6 GKE dev baseline 완료. VM 기록은 과거 비교 기준으로 유지 |

---

## Phase 7 — GKE 오토스케일링 + Admission Control 실험

| 항목 | 내용 |
|------|------|
| 목표 | 대기열 기반 트래픽 제어와 GKE 오토스케일링의 역할 분리 검증 |
| 구현 범위 | 단일 Pod 단계적·지속 부하 한계 측정 → scheduler/SSE/login limiter 분산 제어 → 2 Pod 검증 → HPA·노드 확장 및 queue admitRate 비교 |
| 비교 실험 | HPA only vs Queue + HPA vs Queue + HPA + Cluster Autoscaler |
| 핵심 지표 | p95 latency, 5xx rate, pending pod, scale-out 시간, queue wait time |
| 참조 문서 | `docs/LOAD_TEST_SPEC.md`, `docs/OBSERVABILITY_SPEC.md` |
| 상태 | 7-00 조건 정리·7-01 로컬/mock 구현 검증. 실제 5 VU 부하·회복 통과, 기존 VM 발생기로1,000 VU 부하·회복 통과, VM 재중지 완료; [착수 기록](PHASE7_SINGLE_POD_CAPACITY.md) |

---

## Phase 8 — 런북 기반 운영 자동화 / AIOps

| 항목 | 내용 |
|------|------|
| 목표 | GKE MSA 환경에서 알림 발생 시 장애 이벤트 수집, 유형 분석, Runbook 추천, 알림 전송, 상태 추적 자동화 |
| 구현 범위 | alert-ingestor, incident-service, diagnosis-service, runbook-service, notification-service, Markdown runbook, 읽기 전용 진단 스크립트 |
| 운영 도구 | Spring Boot/Python/Go/Shell 기반 장애 대응 서비스와 `scripts/ops/` |
| 핵심 원칙 | 자동 복구보다 증거 수집, 중복 알림 억제, 조사 경로 표준화 우선 |
| 참조 문서 | `docs/RUNBOOK_SPEC.md`, `docs/OBSERVABILITY_SPEC.md` |
| 상태 | 대기 중 |

---


## Phase sequencing and risk tracking gates

> 이 표는 Phase 간 선후관계와 진행/중단 기준을 한 곳에서 추적하기 위한 실행 게이트다. 각 Phase는 이전 Phase의 결과 수치와 위험 완화 증거를 남긴 뒤 다음 Phase로 이동한다.

| 순서 | Phase | 선행 조건 | 완료 기준 | 주요 위험 | 완화/추적 방법 |
|------|-------|-----------|-----------|-----------|----------------|
| 0 | VM Baseline 안정화 | `infra/vm-baseline` 배포 완료, frontend/backend/PostgreSQL/Redis health 확인 | backend warm-up 후 `/actuator/health=UP`, smoke test 성공 | VM 내부 빌드/기동 지연으로 부하 테스트 결과 왜곡 | image pre-build, health check, warm-up 시간을 결과에 함께 기록 |
| 1 | Phase 1 결과 고정 | 예매/콘서트/인증 기본 API 동작, Scenario A/B 실행 가능 | 보호 없는 예매 API의 정합성/지연시간 baseline 수치 기록 | 테스트 전 데이터 상태 불일치, seat 중복 충돌만 관찰되고 재고 음수 재현 누락 | seed/reset 절차와 k6 입력 데이터를 테스트 결과와 같이 보관 |
| 2 | Phase 2 DB 락 비교 | Phase 1 baseline 확정 | 중복 예매 방지 여부와 p95 latency/lock wait trade-off 기록 | 락으로 정합성은 개선되지만 처리량 급락 가능 | lock timeout, DB connection, failed booking reason을 Phase 1과 같은 표로 비교 |
| 3 | Phase 3 Redis 재고 선점 | Phase 2 병목 원인 정리 | DB 부하 감소와 Redis/동기화 실패 케이스 기록 | Redis-DB 불일치, 실패 보상 로직 누락 | DECR 실패/rollback/DB sync 결과를 별도 metric과 테스트 케이스로 추적 |
| 4 | Phase 4 Virtual Room | Redis 재고 구조와 token TTL 기준 확정 | backend lifecycle/filter 통합 테스트 및 L3/L4 k6에서 5xx·queue wait time·admit rate 기록 | 토큰 우회, SSE 재연결 폭주, admit rate 과소/과대 설정 | QueueFilter·token validation·SSE·availability HTTP 계약 및 frontend E2E 완료; 부하 검증 진행 |
| 4a | Booking-room integration gate | backend queue package/API/filter 구현 및 availability 429 contract 완료 | `availability -> queue enter -> queue status -> queue token -> booking` 프론트엔드 E2E 통과 | UI가 stub fallback으로 seat-select에 진입해 backend queue 미구현을 숨김 | ✅ Playwright로 일반 입장과 429→SSE READY→예매 흐름, `X-Queue-Token` 전달 검증 완료 |
| 5 | Phase 5 Observability | Phase 1~4 공통 지표 이름 확정 | Grafana Phase Comparison dashboard와 alert 초안 생성 | Phase별 metric label 불일치로 비교 불가 | metric naming convention과 dashboard JSON을 Git으로 관리 |
| 6 | Phase 6 GitOps/GKE | container image build/push와 values 변경 경로 확정 | dev 배포·관측·복구·100 VU baseline 완료, production 승격은 별도 | dev baseline을 다중 Pod/production capacity로 오해 | `docs/PHASE6_EXIT_CRITERIA.md`의 완료 경계와 실험 조건을 기준으로 판정 |
| 7 | Phase 7 Autoscaling 실험 | GKE 관측성 + queue metrics 수집 가능 | HPA only vs Queue+HPA vs Queue+HPA+CA 비교 결과 기록 | autoscaling과 admission control 역할 혼동 | scale-out 시간, pending pod, queue wait time을 같은 실험표에 병렬 기록 |
| 8 | Phase 8 AIOps/Runbook | alert rule, runbook metadata, incident 상태 모델 확정 | Alert 수신→Incident 생성→Runbook 추천→알림→상태 추적 e2e 성공 | 운영 서비스가 예매 장애와 함께 영향받는 구조 | `virtual-room-ops` namespace 분리와 읽기 전용 진단 원칙 유지 |

### Active risk register

| ID | 위험 | 영향 Phase | 상태 | Trigger | Owner artifact | Next check |
|----|------|------------|------|---------|----------------|------------|
| R1 | Phase 1/2 부하 테스트 전 데이터 reset 절차가 문서화되지 않음 | 1~2 | Open | Scenario A/B 재실행 전 | `docs/LOAD_TEST_SPEC.md` | 테스트 입력/초기 seat 상태 기록 추가 |
| R2 | DB 락 적용 후 latency 급등 원인을 metric 없이 설명할 수 없음 | 2 | Open | 락 구현 PR 전 | `docs/OBSERVABILITY_SPEC.md` | lock wait, DB connection, booking failure metric 후보 확정 |
| R3 | Redis 재고 선점과 DB 최종 반영 사이 불일치 보상 경로가 미정 | 3 | Watch | Redis 도입 설계 전 | `docs/BACKEND_SPEC.md` | 실패 보상/재시도/정산 규칙 설계 |
| R4 | Virtual Room 토큰 검증이 예매 API에 일관되게 적용되지 않을 수 있음 | 4 | Mitigated (backend) | Queue Token 검증 변경 시 | `backend/.../QueueAdmissionFilter.java`, `docs/API_SPEC.md` | Testcontainers/MockMvc로 무토큰·무효·타인·다른 콘서트·성공 후 재사용을 검증; API 범위 확장 시 재점검 |
| R4a | 관리자 큐 API 범위가 아직 결정되지 않음 | 4 | Open (후속 범위) | 관리자 기능 착수 전 | `docs/API_SPEC.md`, `docs/PENDING_FEATURES.md` | Phase 4 core 완료 게이트와 분리해 구현 여부·우선순위 결정 |
| R4b | 동일 계정의 다중 탭이 READY token을 재발급하거나 동시에 예매할 수 있음 | 4~7 | Mitigated (single instance) | 다중 탭으로 같은 콘서트 진입 | `docs/services/queue.md`, `frontend/src/pages/BookingRoom.tsx` | 단일 세션, owner clientId, replace/takeover 및 다중 페이지 E2E 구현 완료; 다중 Pod fan-out/leadership은 Phase 7 HPA 선행 gate에서 검증 |
| R5 | Phase 5 이후 metric 이름/label이 Phase별로 달라 비교 대시보드가 깨질 수 있음 | 5~7 | Watch | custom metric 추가 전 | `docs/OBSERVABILITY_SPEC.md` | metric naming convention 표 확정 |
| R5a | 동시 예매에서 seat/booking은 일치하지만 `concerts.available_seats` 감소가 유실됨 | 5 | Resolved | 1,000 VU concert-wide 예매 | `ConcertRepository`, Flyway V3, `ConcertInventoryConcurrencyIntegrationTest` | `develop-5e3c616` L2에서 booking 6, SOLD 6, available 0 확인 |
| R5b | Redis timeout이 JWT filter에서 controller advice를 우회해 500이 되고, DB-only reset 뒤 Redis 예약 key가 남음 | 5 | Resolved (VM revalidation) | e2-micro 1,000 VU 및 clean load reset | `JwtAuthenticationFilter`, `SeatReservationService`, `vm-reset-dev-data.sh` | `develop-0046bd3`에서 500 0건, JWT/queue/seat timeout은 503으로 수렴, `PENDING` key 0 및 reset 뒤 Redis `DBSIZE=0` 확인 |
| R5c | JVM-local login limiter·SSE emitter·scheduler가 여러 backend Pod에서 전역으로 동작하지 않음 | 5~6 | Open | backend replica를 2 이상으로 늘리거나 HPA를 활성화할 때 | `LoginConcurrencyLimiter`, `QueueSseEmitterRegistry`, `QueueAdmissionScheduler` | 초기 GKE는 backend 1 replica로 제한. Redis/gateway 기반 전역 limiter, Pub/Sub fan-out, scheduler leadership과 multi-pod 검증 뒤 해제 |
| R6 | GKE/MSA 전환 시 장애 대응 서비스와 예매 서비스의 배포/장애 경계가 섞일 수 있음 | 6~8 | Watch | Helm chart 분리 전 | `docs/PLANNING.md`, `docs/GITOPS_SPEC.md` | namespace/chart/values ownership 점검 |

### Phase transition checklist

- 이전 Phase의 테스트 결과 표가 `docs/ROADMAP.md` 또는 `docs/LOAD_TEST_SPEC.md`에 기록되어 있다.
- 새 Phase에서 바뀌는 API/DB/Redis/metric contract가 관련 spec 문서에 반영되어 있다.
- Queue/booking-room 전환은 UI stub 완료와 backend queue 통합 완료를 분리해 판정하고, non-429 fallback이 장애를 숨기지 않는지 확인한다.
- 위험 register의 Open 항목이 다음 Phase의 선행 조건을 막는지 확인하고, 막는 경우 해당 Phase를 착수하지 않는다.
- 부하 테스트, observability, GitOps 변경은 같은 commit/revision 기준으로 추적한다.
- 다음 Phase 착수 선언은 구현 완료가 아니라 검증 가능한 baseline과 위험 완화 계획이 있을 때만 갱신한다.

## 부하 테스트 결과 기록

| Phase | 동시 요청 | 발생 문제 | 해결 방법 | 결과 |
|-------|----------|----------|----------|------|
| Phase 1 Smoke | 5 VU / 30s | 없음 | - | 공개 API smoke: 369 req, 실패율 0%, p95 199.62ms |
| Phase 1 Single Seat Smoke | 10 VU / 10s | 같은 좌석 동시 예매 시 409 충돌 89건 | DB unique constraint + BookingConflictException | 201 1건, 409 89건, 예상 밖 오류 0건, p95 935.99ms |
| Phase 2 Local Gate | unit/k6 inspect | 외부 PostgreSQL 의존 contextLoads 실패 | 도메인 단위 테스트 + k6 inspect 게이트로 분리 | `./gradlew test` 11개 통과, k6 5개 스크립트 inspect 통과 |
| Phase 4 L3 Internal 500 VU | 500 VU burst | login burst에서 Hikari/Redis timeout 및 HTTP p99 60s | login transaction 범위 축소 후 JVM-local Semaphore bulkhead(`max-concurrent=8`)로 즉시 429 | 최종: `http_req_failed=0%`, p99 1.8s, Redis/Hikari 오류 0, login 429 492건. 순수 queue 처리량은 별도 검증 필요 |
| Phase 5 L0/L1 | 5 VU smoke + 10 VU single seat | 없음 | metric contract와 VM 경량 snapshot으로 확인 | L0 p95 22.24ms/실패 0%, L1 booking 1·conflict 99·unexpected 0, p95 342.67ms |
| Phase 5 L2 | 1,000 VU / 2m concert-wide | p95 19.38초로 15초 기준 실패, `available_seats` concurrent lost update | 원인과 metric/DB 사후 상태 기록, 보완 전 Phase 5 gate 유지 | 20,330 req, 150.51 req/s, booking 6·conflict 20,322·5xx 0, OOM/restart 0 |
| Phase 5 L3 | login 포함 100 VU + admission-only 100 VU | login burst 92건이 bulkhead 429로 제한됨 | 인증 부하와 queue lifecycle을 분리해 각각 검증 | admission-only enter/READY/exit 100/100, API p95 1.44s, READY p95 21.03s, Redis 잔여 key 0 |
| Phase 6 L8 | 사전 인증 GKE 100 VU burst | queue 429/5xx·timeout 0 | 로그인 준비 분리, exit 후 404까지 검증 | enter/READY/exit/삭제 확인 100/100/100/100, API p95 1021.06ms, READY 관측 p95 20.40초. 최대 capacity 주장은 아님 |

Phase 7 후속 실행에 안전한 JSONL 실패 진단·회복 actual/limit 기록을 구현했다.
[진단 계약](../scripts/load/PHASE7_RUNNER.md)을 따른다. 진단 로깅 구현 시점에는 실제 추가 클라우드 부하를 실행하지 않았다.

Phase 7 후속 조사: 기존 기준의 500 VU 조사와 pool-aware-v2 수정 후 500 VU 재검증을 완료했다.
SQL 회복 오탐은 해소됐으나 관측 API/exec 경로 실패로 단계는 통과하지 못했다.
문제와 기술 선택 근거는 [Phase 7 트러블슈팅](PHASE7_TROUBLESHOOTING.md)에 누적한다.

같은 backend 1 Pod에서 VM 발생기로500→750→1,000 VU를 통과했다. 다운 임계치는 미측정이며 replica/HPA 증설 필요는 입증되지 않았다.
사용자가 기존 `ticketing-k6-load` VM 재사용을 승인해 시작했다. VM 부하·Mac 관측 분리로 비교했고 실험 후 VM을 다시 중지했다. 결과는 Phase 7 결과/트러블슈팅 문서에 기록한다.

후속 승인 실행은 1,250 VU 초기 enter의 5초 timeout 2건에서 중단했고 회복을 통과했다. 1,500 VU는 미실행이며 VM은 다시 중지했다. 지연 경로와 증설 효과는 미확정이다. 선행 성공·회복 검토와 첫 문제 구간 중단·기록 기준은 [Phase 7](PHASE7_SINGLE_POD_CAPACITY.md)을 따른다.


1250 VU 원인 확정 전 증량을 보류한다. 요청 구간 진단은 로컬 검증했고 실제 재시험은 미실행이다.
사용자의 관측 도구 준비 요청에 따라 [원인 조사용 도구·재시험 gate](PHASE7_TROUBLESHOOTING.md)를 먼저 준비한다.

7-03 후속 관측 경로를 5 VU에서 검증했다. 원인 확정 전에 증량하지 않는 순서를 유지하며
[후속 관측·재시험 기록](PHASE7_SINGLE_POD_CAPACITY_RESULTS.md)을 따른다.


후속 진단1250 VU 측정·회복은 PASS다. 과거 초기 timeout은 미재현·원인 미확정으로 보존하고
1500 VU는 보류했다. VM 재중지·세션/JWT 정리까지 완료했다.
현재 수치·관측 한계·다음 내부 trace gate는 [실행 기록](PHASE7_SINGLE_POD_CAPACITY_RESULTS.md)을 따른다.


서버 내부 추적 후속 준비는 [Phase 7 서버 내부 추적](PHASE7_SERVER_TRACING.md)을 따른다.
agent/Collector·안전한 trace reader·Helm guard는 로컬 구현이며 실제 배포는 미실행이다.
Collector 지표 중단을 runner에 연결하고 dev Pod trace 안전 회수를 구현했다.
필수 span의 로컬 지연 주입·요청 coverage는 PASS다. 실제 적용과 5 VU 도구 gate는 미실행이며
그 검증 전 부하 증량하지 않는다.


사용자 승인 후 진단 이미지 push·digest 검증과 develop 대상 [draft PR #88](https://github.com/daven-park/IGotTicket/pull/88) 생성을 완료했다.
이미지 목적·정보 보호·성능 영향·적용/rollback 순서는 [서버 추적 문서](PHASE7_SERVER_TRACING.md)에 정리했다.
활성 dev values는 기존 backend 태그/tracing OFF를 유지하며 실제 rollout·부하 재실행은 미실행이다.

2026-10-04 PR #88 검토에서 발견한 승인 agent의 preflight 거부 문제를 수정했다.
[트러블슈팅 근거](PHASE7_TROUBLESHOOTING.md)를 따르며 실제 rollout·부하 재실행은 미실행이다.


2026-10-04 PR #88을 develop에 병합했다. dev tracing 활성화 전 관리 API 접속이 차단됐고
현재 Mac IP의 허용 목록 불일치를 확인했다. 앱 HTTP 200·health UP이며 tracing 적용·부하는 미실행이다.
[접속 중단 원인과 복구 gate](PHASE7_TROUBLESHOOTING.md)를 따른다.
세션/원격 runner의 tracing 감시 전달을 보완했고 로컬 회귀 테스트 77개 PASS다.

2026-10-04 사용자가 현재 Mac /32 추가를 승인했고 기존 허용 항목을 유지하여 변경했다.
관리 API 복구 확인 후 dev 진단 profile을 적용하고 5 VU gate부터 검증한다.

2026-10-04 dev tracing 적용을 완료했다. 첫 5 VU 준비는 계정 0개/부하 시작 전 중단됐고
원인은 미재현·미확정이다. VM 재중지와 임시 JWT 정리를 완료했다.
[중단 기록과 강화한 준비 로그](PHASE7_TROUBLESHOOTING.md)를 따라 5 VU 도구 gate부터 재검증한다.

2026-10-04 dev 서버 tracing 5 VU 도구 gate PASS, JWT 정리·VM 재중지를 완료했다.
[관측·회복 근거](PHASE7_SERVER_TRACING.md)를 따라 1250 VU 원인 조사 재시험을 준비한다.
과거 timeout/첫 준비 실패 원인은 미확정이며 1500 VU와 replica 증가는 보류한다.

2026-10-04 서버 tracing 1250 진단은 warmup timeout/cleanup gate로 중단했다.
LB 선택 실패·Tomcat 포화·입장 500과 관측기 gauge 오판을 구별해 기록했다.
VM 재중지·JWT 정리 후 별도 읽기 전용 회복 점검을 완료했으며 원래 FAIL은 유지한다.
[확정 사실·미확정 원인과 다음 gate](PHASE7_TROUBLESHOOTING.md)를 따른다.
#96 원인 조사와 관측 보완 전 추가 부하/1500/replica 증가는 하지 않는다.

2026-10-04 로그/관측 보완 PR #93을 develop에 병합했고 dev GitOps 정상·Pod 유지·VM 중지를 확인했다.
[최종 점검과 미해결 원인 조사](PHASE7_TROUBLESHOOTING.md)를 따른다. 최종 배포 점검 기록은 로컬 문서 커밋으로 보존한다.


### 2026-10-04 원인 검사 후속

입장 Lua `E:` 반환과 Java 재조회 사이 정상 퇴장이 교차할 때 기록된 생성 예외를
실제 로컬 Redis로 재현했다. 대기열 통합 테스트 15개 PASS이며 앱 수정/배포는 하지 않았다.
클라우드 당시 경합 순서는 미확정이고 #96은 미해결이다. 최초 timeout 중단과 별도 500을
구분한다. 다음은 bounded 재시도/원자 snapshot 설계와 관측 보완이며 추가 부하·확장은 보류한다.
상세 근거·검증·다음 gate는 [원인 검사 기록](PHASE7_TROUBLESHOOTING.md#2026-10-04-원인-검사--입장퇴장-경합-로컬-재현-96)을 따른다.


### 2026-10-04 입장 경합 수정 로컬 구현

#96 재현 경로를 최대 3회 재시도/제한 소진 503으로 수정하고 고정 counter/WARN을 추가했다.
owner·READY token 보존 및 제한 소진을 포함한 backend 전체 테스트 87개 PASS. 아직 미배포이며 실제 클라우드의
500 원인 확정과 최초 timeout 해결은 별개다. 추가 부하 전 관측 공백과 다음 gate는
[경합 수정 기록](PHASE7_TROUBLESHOOTING.md#2026-10-04-입장-재사용-경합-수정--로컬-구현-미배포)을 따른다.


### 2026-10-06 요청 진단 문맥 로컬 구현

입장 요청의 검증된 nonce와 서버 진입/완료/시도별 고정 사유를 연결했다. 기본 OFF·미배포다.
전체 source 컴파일과 선택된 JUnit 12개 PASS이며, 소켓 제한으로 Gradle/통합 회귀는 미실행이다.
[진단 계약·검증 제약](PHASE7_SERVER_TRACING.md#2026-10-06-요청-진단-로그-연결--로컬-구현-기본-off)을 따른다.
다음은 원시 서버 로그를 저장하지 않는 reader와 누락 검증이다. 추가 부하/확장은 보류한다.


### 2026-10-06 서버 event 정제 reader

known nonce의 고정 event만 메모리에서 추출하는 reader와 fail-closed/누락 검증 7개 PASS.
[reader 계약](PHASE7_SERVER_TRACING.md#2026-10-06-요청-event-reader--로컬mock-검증)을 따르며
실제 GKE 수집과 교차 대조는 미실행이다. 다음은 Redis 서버 숫자 집계 준비다.


### 2026-10-06 Redis 숫자 관측 reader 준비

Redis INFO의 고정 숫자/command 집계·counter 차이를 읽는 도구와 테스트 6개 PASS.
실제 연결·runner 통합은 미실행이다. 선택 JUnit/신규 reader는 통과했으나 소켓 제한으로
전체 회귀는 완료되지 않았다. [관측 보완과 다음 gate](PHASE7_TROUBLESHOOTING.md#2026-10-06-관측-보완-준비와-실행-환경-제약)를 따른다.
작업별 커밋을 이어가며 정상 환경의 전체 검증·새 앱 포함 이미지 준비가 다음이다.


### 2026-10-06 VM 우선 실행 정책

사용자 요청으로 테스트·빌드·부하는 기존 VM 우선, Mac은 편집·Git·제어·가벼운 정적 검사로 제한한다.
[실행 위치와 관측 예외](../scripts/load/PHASE7_RUNNER.md#현재-실행-위치-정책--2026-10-06)를 따른다.
VM 조회는 로컬 Cloud SDK credential DB permission 오류로 실패해 상태/원격 검증은 미확인이다.
[실패 기록·다음 원격 점검 순서](PHASE7_TROUBLESHOOTING.md#2026-10-06-vm-우선-실행-전환과-관리-cli-제약)를 따르며
Mac에서 무거운 테스트/빌드/부하로 fallback하지 않는다.

사용자 승인 후 VM 회귀 재개를 시도했지만 SDK 상태 디렉터리 접근 제한과 Chrome 앱 접근 미승인으로
VM 조회 전에 중단됐다. VM 시작/전송/원격 검증은 미실행이다.
[재개 조건·확정 근거](PHASE7_TROUBLESHOOTING.md#승인된-vm-검증-재개-시도--2026-10-06)와
[승인된 VM 검증 순서](../scripts/load/PHASE7_RUNNER.md#승인된-vm-회귀-검증-순서--2026-10-06)를 기록했다.

권한 변경 후 기존 VM `RUNNING` 조회와 IAP SSH 접근을 직접 확인했다.
Java/Python과 순간 자원 여유를 확인했으며, 나머지 검증 도구 준비와 전체 회귀는 미완료다.
이전 접근 실패는 과거 기록으로 보존하며 [복구·도구 점검 근거](PHASE7_TROUBLESHOOTING.md#승인된-vm-검증-재개-시도--2026-10-06)를 따른다.

VM 도구 경로/소켓 점검 후 [검증 도구 준비 계획](PHASE7_TROUBLESHOOTING.md#vm-검증-도구-준비-계획--설치-수락-전)을 정리했다.
추가 설치는 사용자 수락 전이며 원격 전체 회귀·부하는 미실행이다.

사용자 수락 후 [VM 도구 설치·소스 고정](PHASE7_TROUBLESHOOTING.md#vm-검증-도구-설치-완료--2026-10-06)을 완료했다.
Linux Collector checksum을 tools lock에 추가했고 VM 전체 회귀를 시작했다. 완료 결과는 별도 기록하며 실제 GKE 부하는 미실행이다.

VM backend/Phase 7 전체 회귀와 실제 trace 지연 분류·privacy/coverage gate를 통과하고 임시 자원·서비스를 정리했다.
[전체 검증 근거와 남은 gate](PHASE7_TROUBLESHOOTING.md#vm-전체-회귀지연-주입정리-완료--2026-10-06)를 따른다.
현재 앱 수정은 미배포다. 다음은 새 JAR을 포함하는 진단 이미지 구성과 실제 reader/runner 연결 준비이며 고부하/확장은 보류한다.

[다음 준비 구현의 순서·수락 범위](PHASE7_TROUBLESHOOTING.md#다음-구현-계획--사용자-수락-전)를 정리했다.
Buildx 설치/새 JAR 이미지·profile gate·event/Redis 연결·VM 회귀 계획이며 구현과 실제 적용은 아직 시작하지 않았다.

사용자 수락 후 새 JAR 진단 이미지 준비를 시작했다. Buildx 고정 설치와 VM 기존 권한의 base image 읽기(HTTP 200)를 확인했다. 현재 JAR/agent checksum을 검증하는 VM 전용 local build helper를 추가했으며 실행 검증은 진행 중이다. 실제 push/dev 변경/부하는 포함하지 않는다.

진단 profile 준비에 artifact SHA preflight와 기본 OFF request flag/Helm gate를 추가했다. 새 registry digest는 미발급이라 candidate는 pending이며 활성 dev values는 유지한다. [구현 계약](PHASE7_TROUBLESHOOTING.md#진단-profile-준비--2026-10-06)을 따르며 VM 회귀 결과는 아직 대기 중이다.

새 JAR local image build/내부 checksum을 VM에서 통과했다. request event·Redis numeric 관측의 runner/remote/finally 연결을 구현했고 [수집 계약과 검증 대기](PHASE7_TROUBLESHOOTING.md#요청-eventredis-runner-연결-준비--2026-10-06)를 기록했다. 전체 회귀/기동 결과는 진행 중이며 실제 GKE 적용·부하/확장은 보류한다.

준비 코드의 전체 VM 회귀를 통과한 뒤 [preflight 별칭 우회](PHASE7_TROUBLESHOOTING.md#사전-점검-별칭-우회-차단--2026-10-06)를 추가 차단했다. 후속 regression을 VM에서 확인하고 새 관측의 실행·정리 근거를 기록한다. 실제 GKE 변경/고부하는 미실행이다.

[Redis 오류 prefix와 원격 실패 전달](PHASE7_TROUBLESHOOTING.md#redis-오류-종류와-원격-실패-전달-보강--2026-10-06)을 보강했다. 초기 fixture의 failed_calls 증가를 실제 요청 실패로 단정하지 않고 안전한 INFO 오류 분류를 VM에서 대조한다.
