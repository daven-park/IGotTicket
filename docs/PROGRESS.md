# 구현 진행 현황

2026-12-31 [DEV-09](GKE_ON_DEMAND_DEV.md#dev-09-마지막-점검-기록) dev 세션의 마지막 점검 결과를 서버에 남기고 `status`로 조회한다. Windows에서 develop `7fbd1fa2`로 `auto`를 실행해(`d64d4277`) 종료 후 `PASSED` 기록을 조회했고 Pod, 노드, 남은 종료 예약 0과 세션 idle을 확인했다.

- 같은 도구의 DEV-08은 2026-12-30 23:50에 사용자가 Mac에서 `7fbd1fa2`로 실행해 `AUTO_CHECK_PASSED`를 확인했다. 서버 기록에서도 Mac 작업자의 이미지 패치 성공과 정리 완료를 조회했다. DEV-09의 Mac 실행과 실제 세션의 실패 기록은 미실행이며 실패 기록은 모의 테스트로만 확인했다.

2026-12-30 [DEV-08](GKE_ON_DEMAND_DEV.md#dev-08-windows와-mac-작업자) dev 세션 도구가 Windows와 Mac을 모두 지원한다. Windows 작업자 PC에서 `auto`로 develop `29a34ace`의 dev 기동, 기기 인증과 API 점검, 이미지 대조, 정리까지 약 4분에 통과했다(최종 `632df805`와 같은 구현). 종료 후 Pod, 노드, replica, 남은 종료 예약이 모두 0이고 세션이 idle인 것을 확인했다.

- 구현 전 새 테스트 6건 실패, [PR #347](https://github.com/daven-park/IGotTicket/pull/347) 검수를 반영할 때마다 새 기준의 실패를 먼저 확인했다. 최종 GKE 파이프라인 테스트 87건 통과(Linux 컨테이너). 검수에서 찾은 기존 결함도 고쳤다. 인증서 없는 요청은 서버가 기기 인증서를 요구한 경우에만 거부로 인정한다. Windows에서는 `test_db_release_backup_streams_both_databases_and_records_sha256` 1건이 파일 권한 차이로 실패하며 변경 전 develop에서도 같다.
- Mac 실행 결과는 위 기록을 따른다. Windows 터미널의 수동 `test` 입력은 미실행이다. 수동 입력은 모의 콘솔 테스트로만 확인했다.
- 같은 날 [PR #343](https://github.com/daven-park/IGotTicket/pull/343)을 develop에 병합(`29a34ace`)하고, dev에서 Chromium 1280px, 390px로 네 예매처를 모의 결제 완료까지 진행했다. 실제 휴대폰 확인과 운영 승격은 미실행이다.

2026-12-30 [QC-07](CONTENT_SPEC.md#qc-07-예매처처럼-보이는-연습-화면), [QC-08](CONTENT_SPEC.md#qc-08-실제-좌석-수로-고르는-좌석)을 로컬에서 구현했다. 빠른 클릭의 상세, 공지, 예매창을 예매처별 사이트 화면으로 바꾸고 게임 표현은 종료 후 기록에만 남겼다. 구역과 개별 좌석은 KSPO DOME 15,000석, 고척스카이돔 18,983석, 인스파이어 10,921석으로 표시한다.

- 구현 전 관련 테스트 파일 세 개의 실패를 확인했다. 구현 후 Windows 로컬에서 Vitest 621건(워커 2개, 제한 30초), TypeScript, 빌드를 통과했다. Chromium 320px, 1280px에서 네 예매처를 상세부터 모의 결제와 기록까지 진행했고 상세 화면의 가로 넘침이 없었다. 서버 시각은 모의 응답이다.
- [PR #343](https://github.com/daven-park/IGotTicket/pull/343)의 첫 검수(be34d45)에서 재고 차감 경계, 앞 열 우선 판매, 약해진 단언 세 건을 지적받아 고쳤다. 고척과 인스파이어는 균등 배분 대신 사용자가 승인한 팬 사이트 집계를 쓴다. 병합과 dev 확인은 위 기록을 따른다.

2026-12-25 PR #335 검수에서 UIR-REAL-14 순위 강조와 멜론 진행 막대의 색상 덮어쓰기를 확인했다. UIR-CLOCK-04는 첫 100ms 안에서 초 경계를 지나도록 검증한다.

2026-12-23 [UIR-REAL-14](services/real.md#실전-전용-색-테마-uir-real-14)와 [UIR-CLOCK-07](UI_RESTRUCTURE_PLAN.md#p3-서버-시계-백엔드-프론트-구현-완료)을 구현했다. 실전 대기열·예매창·결과는 구성과 예매처 형태를 유지하고 실전 전용 색(코랄·플럼)을 쓴다. 시각과 남은 시간은 초까지, 실전 기록은 소수 둘째 자리까지 표시한다.

- 구현 전 Vitest 26건이 실패했다. 구현 후 Windows 로컬에서 Vitest 전체 607건(2개 워커, 20초 제한), TypeScript, 프런트 빌드를 통과했다. 변경 라인 41/41, 변경 분기 64/66, 모듈 baseline gate를 확인했다.
- 로컬에서 ESLint(설치 안 됨), Docker 이미지 빌드(Docker 미기동), gitleaks(미설치)는 실행하지 못했다. 실제 화면은 develop 반영 후 dev에서 확인한다.
- #336 `RealRoundSchedulerTest` 간헐 실패를 고쳤다. Docker 컨테이너에서 8회 반복 중 2회 실패했고, 잠금 진단 로그에서 DB 시계가 약 1초 뒤로 보정되어 해제된 `real-public-rounds` 잠금의 `lock_until`이 미래로 남고 다음 직접 `tick`이 건너뛰어진 것을 확인했다. 테스트는 직접 호출 전에 잠금을 푼다([테스트 정책](TEST_POLICY.md#시간-기반-백엔드-테스트)). 운영 스케줄러는 1초마다 재시도하므로 최대 1초 정도 지연될 뿐 동작을 바꾸지 않았다.

2026-12-22 [UIR-REAL-13](services/real.md#실전-결과의-최초-대기-인원과-예상-대기-시간-uir-real-13)을 구현했다. 실전 결과의 대기 순번 카드에 최초 입장 당시 앞 인원과 예상 대기 시간을 표시한다. 개인·공용의 최초 예상 초는 V16에 저장하며 기존 결과에는 저장된 최초 순번에서 앞 인원만 표시한다.

- 구현 전 결과 화면 테스트 4건과 대기열·결과 API 테스트 5건에서 누락을 확인했다. 구현 후 Windows 로컬에서 대기열과 실전 방 관련 백엔드 테스트 134건, Phase 7 대기열 fixture 23건, 프런트 빌드와 Chromium 결과 카드 검증을 통과했다. 프런트 전체 첫 실행에서 기존 좌석 충돌 결과 테스트가 1건 실패했다. 백엔드 검사 종료 후 프런트 전체를 재실행해 599건이 통과했다. dev 배포와 V15 원격 적용은 미실행이다.
- 2026-12-23 develop에 V15 챌린지 지급 영수증이 먼저 머지되어 최초 예상 대기 migration을 V16으로 옮겼다. develop 리베이스 후 Windows 로컬 백엔드 `test` 729건 중 727건, Vitest 612건, 프런트 빌드가 통과했다. 실패 2건은 위 UIR-REAL-12 기록과 같은 Phase 7 Windows 전용 단언이다.

2026-12-22 [UIR-REAL-12](services/real.md#실전-예매-가능-시간과-만료-안내-uir-real-12)를 구현했다. 대기열 토큰 API는 UTC 만료 시각을 보낸다. 예매창은 입장 권한과 방의 만료 시각 중 이른 시각까지 남은 시간을 안내한다. 만료되면 입력을 종료하고 결과와 공연 상세로 연결한다.

- 구현 전 대기열 단위·HTTP 회귀 4건과 예매창 테스트 9건이 실패했다. 구현 후 대기열 테스트 99건, 예매창 Vitest 38건, 기존 예매 Chromium 5건, Phase 7 대기열 fixture 23건과 프런트 빌드를 통과했다. 서울 시간대의 데스크톱·모바일 Chromium에서 UTC 응답과 이전 무오프셋 응답을 모킹해 날짜 선택, 만료 알림 포커스와 결과 이동을 확인했다. dev 배포는 미실행이다.
- Windows 로컬에서 Vitest 전체 첫 실행은 4개 워커로 13건이 기본 제한 시간에 닿았다. 2개 워커와 20초 제한으로 재실행한 결과 595건이 통과했다. 프런트 변경 라인 57/57, 변경 분기 35/36을 확인했다.
- 백엔드 전체 `check`에서는 717건 중 715건이 통과했다. Phase 7의 `repositoryReadFailurePreservesFilesAndFailsClosed`는 Windows 심볼릭 링크 권한, `repositoryRequiresOneExactBoundedJvmOption`은 Windows 경로 구분자에 따른 단언에서 실패했다. 두 테스트는 변경 전 `origin/develop`(`86312ff`)에서 개별 실행해도 같은 예외로 실패했다.

2026-12-23 [포인트 정산 트러블슈팅](GAME_CORE_SETTLEMENT_TROUBLESHOOTING.md)의 격리 비교 39회를 확인했다. 결과 저장 직후 성공을 표시하고 지급은 처리 중으로 표시하며, core의 KST 최초 확정일과 확정 순서로 한도를 적용하기로 사용자가 결정했다.

2026-12-21 [game 챌린지 결과와 core 포인트 지급 정합성](GAME_CORE_TRANSACTION_PLAN.md)의 실패 구간과 대안을 비교하고 PostgreSQL 폴링과 core 멱등 처리를 적용할 계획을 작성했다. 임시 PostgreSQL 16에서 폴링과 임대 회수를 확인했다. 앱 구현과 두 DB 장애 재현 테스트는 미착수다.

2026-12-21 [DEV-07](GKE_ON_DEMAND_DEV.md#dev-07-에이전트의-자동-기동과-종료)에서 에이전트가 지정한 develop 빌드를 기동하고 HTTPS와 배포 이미지를 점검한 후 정리하는 auto 명령을 추가했다.


2026-12-21 [GKE dev 환경](GKE_ON_DEMAND_DEV.md)에 별도 주소, 기기 인증, 임시 데이터, 종료 큐를 적용했다. 실제 도메인에서 Mac 기기 인증과 API 응답을 확인했다. 휴대폰 검증과 빌드 승인은 별도다.

2026-12-19 [GC-03 좌석 선택 연습](CONTENT_SPEC.md#gc-03-좌석-선택-연습)을 구현했다. 사용자가 선택한 모의 선점은 기본으로 꺼 두며 연습에서만 켤 수 있다. 구역을 바꾸거나 선점 뒤 좌석을 다시 고르는 동안에도 시간은 계속 흐른다.

- Mac에서 명세 `8c0a717`, 실패 테스트 `808e680`, 단언 보강 `b85ba68`, 구현 `09959a5` 순으로 커밋했다. 구현 전 구역 복귀 함수와 체크박스 부재, 다른 구역 좌석 허용, 로그인 복귀 옵션 누락으로 Vitest 6건과 Chromium 1건이 실패했다. 실제 좌석표의 연속 제출 단언은 구현 중 보강했다.
- 구현 커밋 기준 로컬 검사 18개 통과, 실패 0개, 범위 밖 8개 생략. Vitest 588건, 공용 UX 8건, 변경 라인 65/67, 변경 분기 58/61. 별도 Chromium 연습 게임 42건과 보안문자 2건 통과. 좁은 화면은 브라우저 에뮬레이션이다.

2026-12-19 [보안문자 #294](https://github.com/daven-park/IGotTicket/pull/294)를 develop에 병합했다(`f0fecad`). 사용자가 세부 규칙을 승인한 뒤 최종 검수에서 필수 수정과 주의가 모두 0건이었다. [빠른 클릭 배포](https://github.com/daven-park/IGotTicket/actions/runs/50461485794)는 운영 시간 밖이라 보류됐다. 실기기와 배포 화면 확인은 남아 있다.

2026-12-19 [빠른 클릭 #280](https://github.com/daven-park/IGotTicket/pull/280)을 develop에 병합하고(`670828e7`), [GC-02 #294](https://github.com/daven-park/IGotTicket/pull/294)에 통합했다(`28fd1f4`). 아래 최초 구현 기록과 측정 기준이 다르다.

- Mac에서 두 브라우저 검사를 동시에 실행하던 중 포트 충돌과 공용 UX 실패가 발생했다. 분리 실행으로 통합 소스의 Chromium 연습 게임 41건, 보안문자 2건과 로컬 검증 18개(실패 0개, 생략 8개)가 통과했다. 로컬 검증에 Vitest 582건, 공용 UX 8건, TypeScript, Vite, Docker 이미지 빌드가 포함된다.
- 전체 프론트엔드 라인 8809/9470, 분기 3122/3202, 변경 라인 144/144, 변경 분기 41/41. 해당 커밋의 PR 검사 8개 통과, AWS 검사 1개 조건부 생략. 독립 검수에서 확인을 요청한 난이도별 표현, 입력과 오답 판정, 집계와 결과 표시의 기존안을 이후 사용자가 승인했다. 실기기 키보드와 GKE 화면은 미확인이다.

2026-12-19 [GC-02 보안문자 연습](GAME_CONTENT_ROADMAP.md#gc-02-보안문자-연습)을 develop `7707879`에서 분리한 `feat/captcha-practice`에 구현했다. 사용자가 한 판의 문제 수를 5문제로 확정해 기존 구현을 유지했다. [명세](CONTENT_SPEC.md#gc-02-보안문자-연습) `da876c6`, 실패 테스트 `8da7971`, 테스트 보강 `9c197d5`, 구현 `5cd9d8f` 순이다. Mac에서 홈 진입, 설정, 판정 3건의 실패를 확인했다. E2E 모의 응답이 소스 요청까지 가로채던 문제를 수정하고 구현 전 홈에서 링크 부재로 PC와 모바일 테스트가 실패하는 것을 재확인했다.

- 구현 커밋에서 `scripts/ci/verify-local.sh --base 7707879` 18개 통과, 0개 실패, 범위 밖 8개 생략. Vitest 559건, 공용 UX 8건, TypeScript, Vite, Docker 이미지 빌드 통과. Vite의 500 kB 초과 청크 경고가 남았다.
- 변경 라인 144/144, 변경 분기 41/41. 전체 프론트엔드 라인 92.44%, 분기 97.36%로 기존 기준을 통과했다.
- 별도 Chromium 테스트로 기존 practice-game 41건과 GC-02 키보드 1366×768, 터치 360×740 각 1건 통과. 모바일은 브라우저 에뮬레이션이다. 실기기, 실제 API, PR CI, 병합, 배포는 미실행이다. [빠른 클릭 PR #280](https://github.com/daven-park/IGotTicket/pull/280)은 별도 작업으로 유지했다.

2026-12-18 [PR #280](https://github.com/daven-park/IGotTicket/pull/280) 1차 검증(850034a)에서 QC-01~06 전체 변경 줄 786/786, 분기 310/314를 확인했다. PR CI와 저장소 검사 등 실행 대상 8개 통과. 아래는 각 단계 완료 당시의 기록이다.

2026-12-18 [QC-06](CONTENT_SPEC.md#qc-06-공연장과-좌석-경쟁) 빠른 클릭 네 유형을 Chromium 320px, 1280px에서 예매, 결제 선택 후 기록 복귀, 완료까지 확인했다. Mac Vitest 577건 통과(워커 2개, 제한 30초), QC-06 증분(60a2908 기준) 변경 줄 264/264, 분기 141/142, 빌드 성공(500 kB 초과 청크 경고). 실전 방, 대기, 예매 백엔드 테스트 31건 통과. 격리한 로컬 PostgreSQL과 Redis, 봇을 끈 Spring 서버에서 Chromium으로 개인 방 nol 유형의 입장, 지정 회차와 구역 선택, 예매 확정 후 결과 SUCCESS를 확인했다. PR CI, 배포는 미실행.

2026-12-17 [QC-05](CONTENT_SPEC.md#qc-05-예매처별-대기와-모의-예매) 빠른 클릭과 실전 모드에 예매처별 대기 화면을 적용했다. Mac Vitest 573건 통과(워커 2개, 제한 30초), 변경 줄 276/276, 변경 분기 123/126, 빌드 성공(500 kB 초과 청크 경고). Chromium에서 nar티켓 375px, 1280px와 meron 320px, 1280px로 빠른 클릭부터 모의 결제, 기록 복귀까지 확인했다. 실전 API는 모의 응답으로 검증했다. PR CI, 배포는 미실행.

2026-12-17 [QC-04](CONTENT_SPEC.md#qc-04-한-장씩-읽는-예매-안내) 준비 안내에서 체크박스와 별도 확인 개수를 제거했다. Mac에서 Vitest 567건 통과(워커 2개, 제한 30초), 빌드 성공. Chromium에서 두 사이트의 320px, 1280px 화면으로 다섯 장 이동과 대기 상태 복귀를 확인했다.

2026-12-17 [QC-04](CONTENT_SPEC.md#qc-04-한-장씩-읽는-예매-안내) 빠른 클릭의 준비 안내를 다섯 장으로 분리했다. Mac Vitest 567건 통과(워커 2개, 실행 시 제한 30초), 변경 줄 168/168, 분기 55/55, 빌드 성공. Chromium에서 320px, 390px, 1280px의 이동, 화면 예시와 키보드, 320px에서 동작 줄이기를 확인했다. PR CI와 배포는 미실행.

2026-12-17 [QC-03](CONTENT_SPEC.md#qc-03-시작-공지와-결과-분리) 빠른 클릭 진입 공지와 종료 후 기록을 구현했다. Chromium에서 320px, 390px, 1280px를 확인했다. Mac 빌드 성공, Vitest 564건 통과(워커 2개, 기존 좌석 테스트 두 건이 5초를 초과해 실행 시에만 30초 적용), 변경 줄 71/71, 분기 14/14. PR CI와 배포는 미실행.

2026-12-17 [QC-02](CONTENT_SPEC.md#qc-02-예매처별-빠른-클릭) 빠른 클릭에서 가상 예매처를 선택하고 공연 공지, 수령 방식, 대기 요령을 점검할 수 있다. Mac Vitest 562건 통과, 변경 줄 170/170, 분기 38/38, 빌드 성공. Chromium에서 두 사이트 오픈과 결과를 확인했다. PR CI와 배포는 미실행.

2026-12-17 [QC-01](CONTENT_SPEC.md#qc-01-공연-예매-대기-연습) 로컬에서 빠른 클릭에 공연별 공지와 KST 오픈 시계를 적용했다. Mac에서 Vitest 560건 통과(워커 2개), 변경 줄 125/125, 분기 39/39, 빌드 성공. PR CI와 배포는 미실행.

2026-12-17 PRAC-06 연습 좌석 수의 기준을 최소 공연장 용량으로 변경했다. 소규모 공연 응답, 구역 선택, 다음 라운드 미리보기의 검증 기준은 [난이도 표](PRACTICE_GAME_SPEC.md#난이도-표)를 따른다.

2026-12-17 PR #258을 develop에 머지했다. [배포 전 리허설](https://github.com/daven-park/IGotTicket/actions/runs/49976719130)에서 ROLL-01의 예상 응답에 UIR-MK-28의 lastSeenBySource가 빠져 이미지 게시 전에 중단됐다. [검증 계약](services/integrated-rollout.md)에 필터와 관계없이 네 출처를 확인하는 조건을 추가했다.

2026-12-17 P10 통합 브랜치에서 UIR-MK-21, 24, 28과 UIR-MK-23 실전 보상 내역, UIR-MK-27 오늘 게임 지급액을 연결했다. 인증 갱신 뒤 내 순위 재조회도 추가했다. [화면 계약](FRONTEND_SPEC.md)과 [API](API_SPEC.md)에 반영했다. Mac에서 관련 프론트엔드 89건, 포인트 통합 테스트 17건이 통과했다. 아래 중간 정리는 통합 전 이력이다.

2026-12-17 P10 목업 정합 중간 정리. develop에 머지: UIR-MK-01~20 화면 전체(#242 홈, #243 내비, #245 좌석 게임, #246 실전 로비, #248 공연 상세, #249 예매창, #250 대기 팝업, #252 콘서트, #253 빠른 클릭, #254 실전 결과), 결정 기록(#244), UIR-MK-25 빠른 클릭 EARLY 기록(#255), UIR-MK-26 공연 단독판매·인터미션(#251). 구현 PR(#242, #243, #245, #246, #248~#255)은 작업자가 기록한 RED, 로컬 verify-local, 다른 회사 에이전트의 푸시 전 검수, PR CI 통과를 거쳐 머지했고 근거는 각 PR 본문과 커밋 메시지에 있다. #244는 결정 기록 문서 PR이다. 미완료: UIR-MK-21·24(연습 내 순위·KST 주간 랭킹, 브랜치 `feat/uir-mk-rank`)와 UIR-MK-28(외부 공연 출처별 마지막 확인, `feat/uir-mk-lastseen`)은 구현과 verify-local이 끝났지만 푸시 전 교차 검수가 검수 세션 사용량 한도로 실행되지 않아 푸시하지 않았다(로컬 작업 트리 보존). UIR-MK-23·27(실전 보상 명세·오늘 게임 포인트)은 작업 지시만 작성했고 구현 전이다. API 계약 문서는 #251(`API_SPEC.md`, `services/real.md`)과 #255(`API_SPEC.md`, `services/practice.md`)가 갱신했다. 화면만 바꾼 PR의 FRONTEND_SPEC 화면 계약 통합 반영은 P10 마무리 때 한다. 작성자 제안으로 들어간 규칙: 빠른 클릭 시작 후 300ms 안의 예매하기 반복 입력은 무시(UIR-MK-04, 사용자 확인 대기). CI 간헐 실패 2건을 이슈로 남겼다(#247 `RealRoundSchedulerTest`, #256 Phase 7 redis fixture proxy). GKE 테스트 환경 반영 여부와 실제 화면 확인은 이 기록에서 확인하지 않았다(미확인).

2026-12-15 P10 결정 대기 Q01~Q19를 사용자가 모두 결정했다([결정표](UI_RESTRUCTURE_PLAN.md#2026-12-15-사용자-결정-p10-결정-대기-q01q19)). 새 요구사항 UIR-MK-24(KST 주간 랭킹), 25(빠른 클릭 EARLY 기록), 26(공연 단독판매·인터미션), 27(오늘 게임 포인트), 28(외부 공연 마지막 확인)을 추가했다. 모두 스키마 변경이 없다. 공용 회차는 격리 검증과 노출 범위 확인 뒤, 배수 도전은 법률 확인 완료·사용자 승인·노출 범위 확인 뒤 테스트 환경에서만 켜는 운영 단계가 남았다.

2026-12-15 승인된 목업 대비 배포 화면이 단순하게 구현된 것을 확인하고(사용자 지적), 목업 요소 137개를 분류해 [P10 목업 정합](UI_RESTRUCTURE_PLAN.md#p10-목업-정합-프론트-core-game-진행-중)을 기획에 추가했다(D-20). 화면만 바꾸는 UIR-MK-01~20과 스키마 변경 없는 서버 추가 UIR-MK-21·23을 먼저 구현하고, 새 데이터·DB·규칙·플래그·대기열 핵심 코드가 필요한 Q01~Q19는 같은 날 사용자가 결정했다(위 항목).

2026-12-15 UI 개편(UIR P1~P9, 보관 정리, 후속 정리) develop `96db8d7`을 GKE 테스트 환경(`igott.duckdns.org`)에 배포하고 실제 화면을 확인했다. [DB 변경 배포](GKE_CICD_RUNBOOK.md#db-변경-배포) 절차대로 core(`ticketing`)·game(`practice`)을 백업하고 승인한 뒤 controller를 실행했다. 1차 시도는 core Flyway V8이 `must be owner of table practice_result`로 실패해 이미지가 이전 검증본(`dae57c4`)으로 자동 복귀했고 `DB_RESTORE_REVIEW`를 보고했다. DB는 V7 그대로라 복원은 필요 없었다. `ticketing`의 `practice_result`·`practice_best`는 GKE 전환 때 의도적으로 관리 역할(`postgres`) 소유·`core_writer` SELECT만으로 격리한 레거시 연습 테이블이다. 조율자가 이를 과거 이전의 흔적으로 잘못 판단해, 사용자 승인 후 소유자를 `core_writer`로 옮기고(행 데이터는 두 테이블 모두 0행으로 변경 없음) `verify_now`로 다시 실행해 `VERIFIED`를 확인했다(run 49441597727, core Flyway V14). 문서 검수에서 격리 훼손이 지적되어, 사용자 승인 후 같은 날 소유자를 `postgres`로 되돌리고 `core_writer`의 DML·sequence 권한을 다시 회수했다(SELECT만 유지, `has_table_privilege`로 확인). 배포 후 앱 응답은 정상이다. 공개 확인: 홈·연습 홈(STAGE SELECT)·빠른 클릭 화면, 가운데 주 메뉴와 우측 KST 서버 시계(데스크톱·모바일), `/api/time` 200, 빠른 클릭 공개 랭킹 400, 공용 회차 404·배수 도전 404(두 플래그 꺼짐), actuator·internal 경로 404, 실전·펫·공연은 비로그인 시 로그인으로 이동. 로그인 후 펫·실전 화면 확인은 테스트 계정이 필요해 남겼다. 재발 방지로 배포 전 DB 객체 소유자 사전 점검을 [#238](https://github.com/daven-park/IGotTicket/issues/238)에 기록했다.

2026-12-14 GKE 배포 컨트롤러에 검토된 DB migration 승인(CD-12)과 운영자 백업·승인·복원 도구(CD-13)를 추가했다(사용자 결정, main #234). deployer RBAC에 `gke-db-approval` `get`만 추가해 클러스터에 적용했다. UI 개편 빌드(V10–V14)는 [DB 변경 배포](GKE_CICD_RUNBOOK.md#db-변경-배포) 절차로 운영 창에서 전개한다.

2026-12-14 저장소 이름을 `daven-park/IGotTicket`으로 바꾸고 공개로 전환했다(사용자 결정, Actions 월 한도 소진 대응). 코드·배포 선언·현재 문서의 저장소 경로를 새 이름으로 바꿨고 과거 증거(`docs/evidence/`)는 그대로 둔다. GKE 배포의 GCP Workload Identity 조건(`infra/gcp-gke/test/cicd.tf`의 `github_workflow_root`)은 GCP에 다시 적용해야 develop 배포 인증이 통과한다(IAM 변경, 사용자 승인 필요). GKE 배포 컨트롤러는 `main`의 `scripts/gke/cicd.py`로 저장소 이름을 확인하므로, GIT_RULES의 main CI/controller 별도 PR로 같은 이름 변경을 `main`에도 반영해야 한다(사용자 승인 필요). 기존 Argo CD 설치는 repository Secret의 `url`을 새 주소로 바꾼다([Argo CD 절차](../deploy/argocd/README.md)).

2026-12-13 UIR 후속 #190, #191, #192, #196, #197, #198, #210의 [수락 기준](UI_RESTRUCTURE_PLAN.md#8-요구사항과-수락-기준)을 작업 브랜치에 반영했다. 공용 서버 시계, 계정별 빠른 클릭 기록과 재전송, 새로고침 후 챌린지 제출 ID 재사용을 포함한다.

2026-12-13 PR #223 리뷰를 반영해 [로컬 검증과 에이전트 hook](REPOSITORY_CHECKS.md#로컬-검증과-에이전트-hook)의 CI 검사 범위, Flyway 위치별 검증, Git 대상 경로 처리를 보완했다.

2026-12-13 실전 데이터 7일 보관 정리(UIR-REAL-09, 사용자 결정)를 구현했다. 하루 1회 ShedLock을 얻어 닫힌 지 7일 지난 실전 방을 기본 50방씩 별도 트랜잭션에서 처리하며 대상이 없어질 때까지 반복한다. 예매, 좌석, 공연과 Redis 대기열 키를 지우고 방, 결과, 랭킹 값은 보존한다(V14). P6 스케줄러 테스트의 실제 시계 의존(이슈 #216)을 고정 시계로 고쳤다. 이로써 UIR 계획 P1~P9와 후속 정리가 모두 develop에 들어간다. 공용 회차와 배수 도전은 기능 플래그가 꺼진 상태이며 켜는 것은 사용자 승인 사항이다.

2026-12-13 UIR P9 펫 키우기(UIR-PET)를 구현했다. 사용자당 1마리 무료 입양(고양이·토끼·슬라임, 외형만), 다음 레벨까지 100×레벨 XP, 간식 10P/25XP·식사 25P/70XP·리본 30P, 방치 보상 시간당 2P·5XP(최대 8시간, 포인트 하루 12P, KST), 접속 시 자동 수령이다(V13, PET_IDLE/PET_SPEND 원장). 진입점은 사용자 메뉴 "내 펫"이다. 캐릭터 에셋은 보류 중이라 CSS 임시 표시를 쓴다. 구현은 Codex 작업자, 조율은 Claude.

2026-12-13 UIR P8 배수 도전(UIR-BET-01~04)을 `real.bet.enabled`(기본 꺼짐) 뒤에 구현했다. 오픈 전 목표(좌석 ×1.5, 상위 30% ×2, 상위 10% ×3)와 금액(10 이상, min(500, 잔액 20%) 이하, 하루 5회, 방당 1회)을 걸면 즉시 차감하고(V12, 잔액 확인과 차감을 한 트랜잭션), 방·회차가 닫히는 모든 경로에서 정산한다. 이달의 배수 도전 랭킹은 성공 지급 합계다. 배포 환경에서 켜려면 계획 10장의 사행성 법률 확인 뒤 사용자 승인이 필요하다. 구현은 Codex 작업자, 조율은 Claude.

2026-12-13 UIR P7 포인트(UIR-PT-01~05)를 구현했다. 원장은 core의 `point_ledger`(V11, 잔액 = 합계, 출처 키 고유)다. 챌린지 10×라운드(하루 300), 실전 개인 성공 (50 + 순위 보너스) × 난이도 배수(하루 5판), 공용 성공 100 + 보너스×2, 공용 참여 10을 지급한다. 실전 지급은 core 결과와 같은 트랜잭션이고, 챌린지 지급은 game → core 내부 호출로 제출 ID 단위 한 번만 지급한다. 사용자 메뉴에 잔액, 결과·챌린지 종료 화면에 획득 포인트가 보인다. 포인트는 구매·양도·환전할 수 없다. 구현은 Codex 작업자, 조율은 Claude.

2026-12-13 UIR P6 실전 공용 모드(UIR-ROUND-01~04)를 구현했다. `real.public.enabled`(기본 꺼짐) 뒤에서 30분마다 500석·참여 10,000명 회차를 만들고(ShedLock, 미종료 최대 2개), 참여자 R명과 봇 N−R명이 겨룬다(V10). 회차 랭킹(좌석 확보 실제 참가자, 총 소요 → 클릭 순)과 연습 홈 직전 회차 랭킹판이 있다. 배포 환경에서 켜려면 사용자 승인이 필요하다. 구현은 Codex 작업자, 조율은 Claude.

2026-12-12 UIR P5 실전 개인 모드(UIR-10, 11, UIR-REAL-01~11)를 구현했다. 템플릿 3개·좌석 300/500/1,000석(3,000석 이상 잠금)·봇 1,000/3,000명으로 방을 만들면 REAL 공연(V9)과 봇 계정 1,000개 풀로 실전 예매를 겨룬다. 공연 상세(브리핑·오픈 전 대기) → 대기열 팝업 → 4단계 예매창 → 결과 흐름이고, 오픈 전 입장 409, 실전 공연별 입장 속도 200명/초, 결과 확정 시 방 종료, 시드 기반 봇 시뮬레이터(봇 예매 ≤ 좌석 수)가 있다. 봇 진행 상태는 메모리(replica 1 전제)다. 구현은 Codex 작업자, 조율은 Claude.

2026-12-12 UIR P4 빠른 클릭(UIR-CLICK-01~04)을 구현했다. 4장 닫힌 식 순위(10,000명 기준), 서버 시계 기준 3초 카운트다운과 오픈 전 클릭 실패, localStorage 기록, 로그인 사용자의 `quick-click` 모드 업로드(이 기기의 최고 기록을 갱신한 판만, 2026-12-12 사용자 결정)(V8, 공개 랭킹 없음)다. 연습 홈 1번 스테이지가 열렸다. 구현은 Codex 작업자, 조율은 Claude.

2026-12-12 UIR P3 서버 시계(UIR-CLOCK-01~04)를 구현했다. `GET /api/time`(인증 불필요)과 내비바 서버 시계(5회 측정, 왕복 최단 offset, 100ms 자체 갱신, 실패 안내)다. 구현은 Codex 작업자, 조율은 Claude.

2026-12-12 UIR P2 홈과 접근(UIR-HOME-01~06)을 구현했다. `/`는 게임 톤 연습 홈(스테이지 선택, 모드별 랭킹판), `/concerts`는 로그인 전용 콘서트 모아보기와 5일 캐러셀, `/external-concerts`는 `/concerts`로 이동한다. 외부 공연 API에 `startFrom`·`startTo` 시작일 필터를 추가했다. 구현은 Codex 작업자가 하고 Claude가 스펙·커밋·검수를 조율했다.

2026-12-12 사용자 지시로 [PR 점검과 자동 머지](GIT_RULES.md#pr-점검과-자동-머지-2026-12-12-사용자-지시) 규칙을 추가했다. PR 생성 뒤 작성과 다른 에이전트(Claude ↔ Codex)가 새 세션에서 CI와 diff를 검수하고 🔴(필수 수정)·🟡(검토 필요)이 없을 때만 머지한다. 문서 변경만 있다.

2026-12-12 화면 목업 검토 결과를 [UIR 계획](UI_RESTRUCTURE_PLAN.md)에 반영했다(D-15~D-19). 실전 모드는 일반 공연 예매 사이트 구조(공연 상세 → 대기열 팝업 → 단계형 예매창)를 따르고, 연습 콘텐츠는 게임 톤이다. 콘서트 모아보기 5일 캐러셀, 모드별·회차·월간 배수 도전 랭킹을 넣었다. 실전 좌석은 최대 10,000석으로 설계하되 1,000석 초과는 부하 테스트 뒤에 연다. 문서 변경만 있다.

2026-12-11 [UIR 계획](UI_RESTRUCTURE_PLAN.md)을 티켓팅 연습장 방향으로 개정했다(D-6~D-14). 홈은 티켓팅 연습, Virtual Room은 실전 모의 티켓팅(개인·공용 모드, 봇 경쟁) 엔진이 되고, 서버 시계·빠른 클릭·포인트·배수 도전·펫을 계획에 넣었다. 문서 변경만 있다.

2026-12-11 UIR P1 메뉴 개편(UIR-01, UIR-02)을 구현했다. PR CI에서 red 15건 실패, green 323건 통과, 변경 줄 커버리지 100%를 확인했다. 사용자 변경으로 [AGENTS.md](../AGENTS.md#실행-위치-2026-12-09-사용자-변경)의 Mac 테스트·빌드 제한을 해제했다.

2026-12-09 [UIR 클릭 순위](UI_RESTRUCTURE_PLAN.md#가상-참여자-분포)를 오픈 직후 몰림 분포(N = 10,000, W = 120초, τ = 10초, ms 정밀도)로 확정하고, 실행 위치를 GCP로 되돌린 [AGENTS.md](../AGENTS.md#실행-위치-2026-12-09-사용자-변경)에 맞췄다. 문서 변경만 있다.

2026-12-07 [GKE CI/CD 계약](GKE_CICD_SPEC.md)과 [운영 절차](GKE_CICD_RUNBOOK.md)를 구현했다. WIF publisher/deployer·DNS API·RBAC·상태 baseline 적용, 합성 31개 green. PR170은 main CI-only, PR171은 develop 통합이며 hosted 검사와 실제 controller 연결을 검증 중이다.

2026-12-07 사용자 변경에 따라 AWS 데이터 이전을 생략하고 [새 GCP 데이터로 GKE·DuckDNS 전환](evidence/gke-fresh-start-20261207/README.md)을 완료했다. core/game·HTTPS·예매/SSE·game 단일 writer·브라우저·노드 복구를 확인하고 평일 09–18시 예약을 활성화했다. 기존 GCE 예약은 해제하고 AWS 원본은 보존했다.

2026-12-07 00시대 [GKE core/game 기반 준비 기록](evidence/gke-test-cutover-20261207/README.md)을 보존한다. 당시에는 AWS 인증 만료로 데이터·주소 전환 대기 중이었다. 이후 데이터 이전 취소와 실제 주소 전환은 위 최신 결과를 따른다.

2026-12-06 [화면 구조 개편 계획(UIR)](UI_RESTRUCTURE_PLAN.md)과 관련 명세(Frontend, API, DB, 대기열, 공연, 콘텐츠, 연습 게임)를 갱신했다. 문서 변경만 있고 코드·테스트는 아직 없다.

2026-12-05 [공통 Caddy 템플릿](CADDY_TEMPLATE_SPEC.md)으로 AWS/GCP 생성기의 문자열 치환을 제거했다. 후보 CI에서 수정 전 red 재현, 기존 출력 동등성, unit/Compose/Caddy parser와 기존 인프라 회귀를 통과했다. 실제 VM 설정은 재배포하지 않았다.

2026-12-05 [GCP 테스트 VM 실제 배포](evidence/gcp-test-release-20261205/README.md)를 완료했다. HTTPS·인증·예매/취소·대기열 SSE·독립 game 저장·접근 차단·재기동 복구와 기본 계정 마감을 확인했다. 운영 시간 밖에는 중지하며, 연결한 예약 정책의 미래 이벤트는 미확인이다. Production과 AWS는 변경하지 않았다.

2026-12-05 [테스트 예약 가동](GCP_TEST_COMPACT_SPEC.md#예약-가동-계약--2026-12-05)을 한국시간 평일 09–18시로 선언했다. 실제 GCP 활성화와 부팅 검증은 배포 단계다.

2026-12-05 [테스트 환경 비용 절감 구성](GCP_TEST_COMPACT_SPEC.md)을 단일 VM·로컬 데이터 컨테이너로 변경했다. 후보 CI에서 mock·접근 차단·데이터 보존 검증을 통과했으며 실제 GCP 적용 전이다.

2026-12-02 Hosted offline validation passed for the [GCP test and production VM placement candidate](GCP_VM_PLACEMENT.md#offline-verification).

The core, catalog and game images completed the first [offline integration and rollback rehearsal](services/integrated-rollout.md). The catalog browser-origin regression and its repair are tracked on the combined candidate.

2026-12-02 The [standalone practice candidate](services/standalone-practice.md) builds a separate game image and retains the core routes. Synthetic CI verification and the route-cutover gate are tracked on the candidate branch.

2026-12-02 외부 콘서트 조회 후보의 단일 DB 호스트와 대형 페이지 처리를 수정했다. [감사 수정 검증](GCP_CONCERT_CATALOG_SPEC.md#감사-수정-검증)에 합성 DB 기반 회귀와 빌드 결과를 기록했다. 후보는 독립 감사 대기 중이다.

2026-12-02 [GCP MSA 1단계 외부 콘서트 조회 후보](GCP_CONCERT_CATALOG_SPEC.md#1차-수락-증거)를 전용 검증 ref에서 구현했다. 독립 JAR과 이미지, 합성 PostgreSQL의 API·오류·격리 검증을 GitHub-hosted amd64에서 통과했다. 독립 커버리지 확인과 다음 단계 진입은 코디네이터 검토 대상이다.

2026-11-29 [같은 탭의 예매와 대기열 진입](FRONTEND_SPEC.md#같은-탭에서-예매와-대기열-진입)을 구현했다. 정상 입장과 혼잡 분기에서 팝업 0개, 조회 시간 제한, 세션 복구와 READY 토큰을 확인했다. [AWS 격리 검증](FRONTEND_SPEC.md#aws-격리-검증-결과)에서 수정 전 실패 재현 후 최종 회귀와 커버리지 gate를 통과했다. 실제 서비스 지연 측정과 배포는 미실행이다.

2026-11-29 [AWS 실제 서비스 연결](AWS_OBSERVABILITY_SPEC.md#aws-실제-서비스-연결)을 완료했다. 전용 관측 EC2에서 사설 TLS 수집, Grafana 대시보드 4개와 공개 점검 2개를 확인했다. develop 앱·관측성 자동 배포가 성공했고 실제 공연 목록 요청의 HTTP p95가 계산됐다.

2026-11-28 [AWS 배포 경로 격리 검증](AWS_OBSERVABILITY_SPEC.md#aws-배포-경로-격리-검증)에서 Caddy 경로 순서를 수정하고 사설 TLS 수집과 신뢰하지 않는 CA의 거부·롤백을 확인했다. 전용 관측 호스트에서의 실제 연결과 자동 배포 활성화는 대기 중이다.

2026-11-27 [AWS 관측성 배포 경로](AWS_OBSERVABILITY_SPEC.md#aws-배포-실행-순서)를 구현했다. 기존 앱 배포에 연결되는 전용 SSM job, 앱 사설 TLS edge, 수집과 복귀 확인을 추가했다. AWS 계정에는 앱 EC2만 확인됐고 전용 배포 역할과 운영 적용은 대기 중이다.

2026-11-27 [운영 우선 지표](AWS_OBSERVABILITY_SPEC.md#운영-우선-지표)를 보완했다. 로컬에서 공개 HTTPS 점검 두 경로, 예매·대기열 표본과 DB 풀 연결 대기 패널, 경보 규칙 로딩을 확인했다. 규칙의 상태 전이와 알림 전달, AWS 상시 수집은 별도 검증 범위다.

2026-11-27 [공연 수정 좌석 중복 회귀](services/concert.md#공연-수정과-좌석-위치-재사용)를 AWS 격리 PostgreSQL에서 수정 전 HTTP 500 두 건으로 재현했다. 좌석 교체 순서를 변경한 뒤 동일·부분 중복 사례와 전체 테스트 450개가 통과했다. 배포는 대기 중이다.

2026-11-27 [Grafana 서비스 개요 요약 패널](AWS_OBSERVABILITY_SPEC.md#서비스-개요-요약-패널)을 추가했다. 로컬에서 Gauge·Donut·Stat 6개의 실제 Prometheus 데이터를 확인했다.

2026-11-27 [기능별 Grafana 대시보드](AWS_OBSERVABILITY_SPEC.md#대시보드-구현-범위)를 저장소 프로비저닝에 추가했다. 공통 API·인증·공연과 예매·대기열 상세, 연습 API, 외부 공연 조회를 기존 메트릭에 연결했다. 신규 업무 계측과 실제 AWS 수집은 별도 단계다.

2026-11-27 [현재 기능 관측성 개편 초안](AWS_OBSERVABILITY_SPEC.md#6-현재-기능-관측성-개편안)을 작성했다. 최신 develop의 인증·공연·관리자 쓰기, 예매·대기열, 연습 게임과 외부 공연 기능을 실제 코드와 대조했다. 기능별 계측·브라우저 검증과 운영 적용은 기획 단계다.

2026-11-27 [AWS 격리 관측성 검증](AWS_OBSERVABILITY_SPEC.md#aws-격리-검증)에서 Prometheus 수집 장애·복구와 규칙, Grafana 인증, 실제 배포 백엔드 이미지의 histogram과 예매·대기열·DB 풀 지표를 검증했다. 임시 EC2 종료와 볼륨 삭제를 확인했다. 실제 서비스에 대한 모니터링 배포와 Windows SSM 포트 포워딩 검증은 남아 있다.

2026-11-27 [AWS 앱 EC2 읽기 점검](AWS_OBSERVABILITY_SPEC.md#라이브-ec2-읽기-점검)에서 내부 Actuator와 공개 차단을 확인했다. 라이브 표본에는 HTTP histogram bucket이 없었다.

2026-11-27 [AWS EC2 관측성 1차 구성](AWS_OBSERVABILITY_SPEC.md#5-구현과-검증-상태)을 구현했다. 최소 Compose와 기존 Application SLI 계측을 연결하고 합성 테스트를 추가했다. 정적 검사와 Compose 렌더링을 통과했으며 AWS 원격 검증과 실제 수집은 대기 중이다.

2026-11-25 [CI 테스트별 안전한 증거 계약](../scripts/ci/SAFE_UNITTEST.md#frontend--ux-per-test-evidence-ci-evidence)을 [PR #164](https://github.com/daven-park/IGotTicket/pull/164)에 구현했다.
red safety runs `45571547472`(신규 8 ERROR), `45572500135`(추가 1 FAIL·1 ERROR) 후 `69521ef`의 safety run `45572810870`이 156개 테스트와 전체 job을 통과했다.
PR CI `45572810885`의 실제 artifact에서 frontend 237 PASS·UX 4 PASS, 허용 외 필드/비밀 패턴 0건과 `.each` 제목 88건 대체를 확인했다.
로컬은 `python -I` 합성 fixture 10개(앱 도구 대신 stub reporter를 쓰는 Node subprocess 포함)만 검증했다. 원시 메시지/stack은 보존하지 않으며 구조화된 오류 종류가 없으면 OTHER다.
합성 parameter repr이 남았던 중간 frontend artifact `15003295388`, `15002542336`은 승인 후 삭제·목록 재확인했다(실제 secret 없음). 최종 CI 전체 판정과 병합 여부는 PR에서 확인하며 배포는 수행하지 않았다.

2026-11-25 [AGG-14~19 frontend 독립 검토 보완](CONCERT_AGGREGATOR_SPEC.md#9-검증-상태)을 SDD → TDD → 수정 순서로 반영했다. 최초 CI에서 red 8건 실패, green 271건 통과와 변경 라인 166/166·분기 48/48을 확인했다. 독립 재검증에서 미확인이었던 개별 결과는 [격리 CI 재실행](CONCERT_AGGREGATOR_SPEC.md#개별-테스트-증거-재실행-2026-11-25)으로 확인했다. Red 실패 8건의 식별자, green 271건 통과, 두 실행의 E2E 6건 개별 통과를 대조했다. 원래 CI의 개별 증거는 남아 있지 않다.

2026-11-24 [외부 공연 수집(AGG-01~13)](CONCERT_AGGREGATOR_SPEC.md)을 `feature/concert-aggregator`에서 스펙 → 테스트 → 구현 순서로 커밋했다. 멜론티켓·YES24만 수집기를 두고 NOL/인터파크는 robots.txt `Disallow: /`로 제외했다. 외부 공연은 별도 `external_concerts`에 저장하며 `concerts`·예매·대기열은 변경하지 않았다. 수집 스케줄러는 기본 비활성이다. 같은 날 독립 검증(Codex, 정적 검토)의 결함 5건·위험 4건을 명세 → 테스트 → 수정 순서로 반영했다(전용 수집 스레드 풀로 대기열 입장 스케줄러와 분리, 본문 읽기 오류, detailUrl 필수, URL 공백, 파라미터 형식 400, YES24 페이지 종료). PR #163 CI에서 backend 테스트 통과, aggregator 라인·분기 100%, 변경 코드 diff 100%를 확인했다(CI red 실행은 develop 충돌로 미기록). [독립 커버리지 검증](evidence/concert-aggregator-independent-20261124/README.md)은 새 AWS 서버 재실행 포함 gate 1~6 PASS이며 임시 서버·디스크 삭제를 확인했다. frontend 출처별 조회 화면(AGG-14~19, `/external-concerts`, `VITE_ENABLE_EXTERNAL_CONCERTS` 기본 false)을 CI red(10건 실패) 후 구현해 green(253건)과 변경 줄·분기 100%를 확인했다. 2026-11-25 이용약관 검토 결과 멜론티켓 약관(제26조 제2항)이 크롤러 수집을 제한하고 YES24는 약관 본문을 확보하지 못해, 두 출처 모두 사전 허락 전 수집·화면 활성화를 금지했다([명세 2장](CONCERT_AGGREGATOR_SPEC.md#이용약관-검토-2026-11-25-사용자-검토)). 남은 것은 PR 리뷰·병합이다.

2026-11-24 [게임 백엔드 전 구간 통합 검증](services/practice.md#백엔드-전-구간-통합-검증-2026-11-24)을 완료했다. 실제 JWT 보안 필터부터 PostgreSQL까지 승인된 로컬 Testcontainers에서 확인했다. 전체 회귀·커버리지 gate·브라우저와 실제 API 연동·배포는 별도다.

2026-11-24 [practice UI 단위 테스트 보강](services/practice.md#ui-단위-테스트-보강-2026-11-24)을 완료했다. 훅·화면·API를 포함한 모듈의 라인·분기 gate와 전체 Vitest, 지정 게임 E2E, 프론트 빌드를 승인된 Windows 로컬에서 통과했다. 실제 API 통합·배포와 전체 E2E 회귀는 별도이며 아래 최초 측정은 당시 기록이다.

2026-11-24 [T-0d 이전과 게임 프론트 커버리지 측정](services/practice.md#구현-내역)을 완료했다. 엔진 23개 수락 사례를 Vitest로 옮기고 순수 유틸 52개를 추가했다. practice 전체 라인 32.55%·분기 95.68%(V8), 엔진·순수 유틸 4개 파일은 라인·분기 100%다. 미실행 훅·컴포넌트가 있어 전체 모듈 95% gate는 미충족이며 실제 API 통합·배포·전체 회귀는 남아 있다.

2026-11-24 [게임 B-5 프론트 연동](services/practice.md#구현-내역)을 테스트 red 후 구현했다. 명시적 랭킹 등록·로그인 복귀·랭킹/내 기록 표와 익명 로컬 유지·실패 안내를 mock API로 검증했다. 실제 API 통합·배포와 전체 회귀·커버리지 gate는 남아 있다.

2026-11-24 [게임 B-3/B-4](services/practice.md#구현-내역)의 인증 내 기록·공개 랭킹 API를 테스트 red 후 구현했다. 게임 범위 PostgreSQL·서비스·HTTP 검증과 컴파일을 통과했으며, 프론트 B-5·전체 회귀·커버리지 gate·배포 migration은 남아 있다.

2026-11-24 [연습 게임 B-1/B-2](services/practice.md#구현-내역)의 게임 전용 스키마와 인증 결과 제출 API를 테스트 red 후 구현했다. 승인된 Windows 로컬의 PostgreSQL 컨테이너·서비스·HTTP 검증과 컴파일을 통과했다. 내 기록·랭킹 GET, 프론트 업로드, 전체 회귀·커버리지 gate와 배포 migration은 미실행이다.

2026-11-24 [연습 게임 챌린지 모드](services/practice.md#구현-내역)를 테스트 red 후 구현했다. 공연장 자동 전환·현재 용량·모드별 로컬 기록·실제 좌석 콘텐츠 전환을 로컬 mock으로 검증했다. 서버 업로드·랭킹·로그인 경로 완성·live API 검증·커버리지 측정은 남아 있다.

2026-11-24 [연습 게임의 모든 preset 흐름](services/practice.md#구현-내역)을 테스트 red 후 구현했다. 회차·구역 선택, 구역별 게임 잔여석과 사이트별 로컬 기록을 검증했다. 챌린지·서버 기록·랭킹과 live API 검증·커버리지 측정은 남아 있다.

2026-11-24 [연습 게임 read 콘텐츠 연동](services/practice.md#구현-내역)을 테스트 red 후 구현했다. 기존 예매 읽기 클라이언트로 포스터·공연장 좌석을 가져오고 기본 콘텐츠 대체를 제공한다. 검증은 승인된 Windows 로컬의 API mock 기준이며 실제 배포 API 검증·커버리지 측정·게임 서버 기록은 남아 있다.

2026-11-24 [연습 게임 basic 코어 화면](services/practice.md#구현-내역)을 테스트 red 후 구현하고 승인된 Windows 로컬에서 검증했다. 익명 연습·퍼즐·좌석·타이머·로컬 기록·종료 모달과 `/practice` 진입이 대상이다. 챌린지·다른 흐름·실제 read API·서버 기록·랭킹은 미구현이고 커버리지는 미측정이다.

2026-11-23 스펙의 **가정 항목 4개를 확정**했다. ① 흐름 preset 순서를 실제 사이트([NOL/인터파크](https://ticket.interpark.com/TiKi/Info/BookingGuide.asp?Url=guide_03.html)·[멜론](https://ticket.melon.com/customerservice/howto.htm)·[YES24](https://ticket.yes24.com/UserGuide/Guide)) 조사로 반영해 `verified=true`로 확정(NOL=인터파크=YES24는 날짜→보안문자→구역→좌석, 멜론은 구역 없음), ② 모든 흐름에 `POSTER_PUZZLE`을 CAPTCHA 다음 단계로 포함, ③ 치팅 방지 = 기본 검증(값 범위·rate limit), ④ 공연장 매핑 실패 시 최근 종료 콘서트 최근순 대체(없으면 `VENUES` 기본). 이로써 서버 기록·랭킹 백엔드 스펙을 초안→확정으로 승격했다(상태 표).

2026-11-23 게임 구현의 **코드 스타일(클린 코드·가독성)**을 문서화했다. 기존 `CODING_CONVENTIONS.md`가 백엔드 전용이라 비어 있던 **프론트(TS/React) 규칙과 가독성 우선 원칙**(의도 드러나는 이름·작은 함수·early return·매직 넘버 금지·"왜"만 주석·순수/부수효과 분리·명시적 상태 머신)을 `PRACTICE_GAME_GUIDE.md` 0장으로 추가하고, 백엔드는 `CODING_CONVENTIONS.md`를 따르도록 연결했다. 사용자가 리뷰하기 쉬운 코드를 원하는 선호는 feedback 기억으로 저장했다.

2026-11-23 비로그인 플레이를 **익명 시작**으로 명시화했다. no-login 버튼을 `바로 시작하기` → **`익명으로 시작`**으로 바꾸고(현행 계약 문서·목업 일괄), 익명 플레이어는 **표시명 `익명`·로컬 기록만**, 랭킹 등록은 로그인 경로로만(익명 로컬 기록도 로그인하면 서버 업로드 가능) 규칙을 명세/PRAC-01에 추가했다.

2026-11-23 티켓팅 연습 게임에 **포스터 퍼즐 캡차(`POSTER_PUZZLE`, 캡차 다음 단계)**를 추가하고 **분리 원칙을 read-only로 완화**했다. 사용자 결정에 따라 좌석·포스터는 예매의 **실제 공연·좌석 구조를 read-only로 읽어** 실전 연습이 되게 한다(예매/대기열 쓰기·게임 기록·플레이 로직은 여전히 분리). 네비바는 기존 `Layout`을 재사용(수정 금지)하고 본문 선택창은 가운데 정렬로 바꿨다. 명세·`services/practice.md`·`DB_SPEC.md`·`CONTENT_SPEC.md`·기억을 이 완화에 맞춰 일관 갱신했고 목업에 퍼즐 단계·중앙 정렬·헤더(기존 테마) 유지를 반영했다. 이어 포스터는 "**현재 진행중(= `status !== 'ENDED'`) 콘서트 중 랜덤**"으로 확정하고, 예매 read API 연동(프론트가 기존 `GET /api/concerts`·`GET /api/concerts/{id}/seats` 재사용, 공연장↔콘서트 매핑·"진행중" 필터 부재 대응·대체 규칙)을 명세 **"예매 read 연동"** 절로 문서화했다.

2026-11-23 티켓팅 연습 게임의 **DB 스키마와 비주얼 테마**를 정리했다. 게임 전용 스키마(`practice_result`/`practice_best`, mode·site·venue·reached_round·total_ms, 랭킹/업서트 인덱스)를 [게임 명세](PRACTICE_GAME_SPEC.md#db-스키마-게임-전용--예매-스키마와-분리)에 정의하고, 예매 `DB_SPEC.md`에는 "게임은 분리 스키마"라는 경계만 명시했다(예매 DB에 게임 테이블 미추가). `services/practice.md` DTO에 `mode`를 반영했다. UX 목업은 사용자 요청대로 **설명용 회색 텍스트를 제거하고 선택을 전부 버튼화**했으며, 게임 모듈 테마를 **레트로 픽셀 아케이드(I Wanna Be The Boshy류 마조코어)**로 전면 교체했다(검은 배경·픽셀 폰트·블러드 레드·스캔라인·DEATHS·💀 GAME OVER). 메인 예매 앱 테마와는 분리다.

2026-11-22 티켓팅 연습 게임에 **게임 모드 2종과 종료 모달**을 추가했다. 연습 모드(고른 공연장 고정)와 챌린지 모드(라운드가 오를수록 좌석 많은 공연장으로 자동 전환), GAME_OVER는 모달로 띄워 집중시킨다. 명세에 게임 모드 절·PRAC-17·PRAC-11(모달)을 추가하고 목업을 갱신했다. 챌린지 전환은 **N라운드마다 다음 공연장**(기본 N=2: 올림픽홀→KSPO DOME→고척스카이돔, 마지막 반복), 공연장 규모는 **실제에 가깝게**(~3천/~1.5만/~1.7만)로 확정했다. 실제 규모가 크므로 **구역 단위 상세 렌더**를 좌석 성능 기준으로 확정하고(명세 "좌석 렌더링과 성능"), "실제 좌석맵 생김새 재현"을 범위 안으로 옮겼다. 엔진 계약에 `capacity`·`GameMode`·`CHALLENGE_VENUE_ROUNDS/ORDER`를 추가했다.

2026-11-22 티켓팅 연습 게임의 **로그인·기록 모델을 확정하고 UX 목업**을 만들었다. 로그인은 선택 — 첫 화면에 `바로 시작하기`(로그인 없이)와 `랭킹 등록하기`(로그인 유도) 두 버튼. 기록은 **로컬(localStorage) 상시 저장**하고, 게임 종료 시 "랭킹 등록" 프롬프트로 로그인하면 `POST /api/practice/results`로 서버 업로드해 랭킹 반영한다(앞서 "로그인 필수·localStorage 폐기"를 되돌림). 좌석 화면은 실제 콘서트 좌석 맵 생김새(무대·행·번호·등급색, 게임 생성 데이터)로 그린다. 인터랙티브 HTML 목업 `docs/mockups/practice-game-ux.html`을 추가하고 명세·가이드·FRONTEND_SPEC을 이 모델로 갱신했다. 좌석 6,000석 성능 전략(구역 단위 상세 렌더)과 "실제 좌석 맵 재현"의 범위 안 이동은 후속 반영이다.

2026-11-22 티켓팅 연습 게임을 **예매와 분리된 독립 서비스**로 재정의하고 문서화했다(기획 문서화, 구현 아님). [티켓팅 연습 게임 명세](PRACTICE_GAME_SPEC.md)를 신설해 프론트 라우트 + 게임 전용 백엔드(`/api/practice/**`), 서버 기록·랭킹, 기존 예매 계정 로그인 공유, 네비 "티켓팅 연습" 항목 추가를 기준으로 정했다. concert/seat/booking은 재사용하지 않는다. `services/practice.md`에 백엔드 계약을 추가했고, `CONTENT_SPEC.md`의 프론트 전용·localStorage·비로그인 전제(PRAC-01/08)를 분리 명세로 넘겨 보정했으며 `PRACTICE_GAME_GUIDE.md`·`README.md`를 갱신했다. 계획 변경에 맞춰 기존 테스트 영향도 문서화했다: 엔진 테스트(`practice-engine.spec.ts`)는 재사용, 화면 테스트의 PRAC-01(로그인)·PRAC-08(localStorage→서버 저장)은 재작성 대상, 백엔드·랭킹 E2E는 신규 테스트 선작성으로 명시했다. 실제 테스트 `.spec.ts` 재작성과 백엔드 TDD 단계 상세, DB 스키마 확정은 후속이다.

2026-11-18 [AWS 후속 보완](evidence/aws-demo-followups-20261118/README.md)을 순서대로 진행한다. STAB-01의 순서 독립 회귀를 원격과 독립 검토로 확인했고 PRICE-01~03은 red 후 구현해 PR 검증 중이다. 공개 포트/관리자와 PR150 검증은 후속 단계다.

2026-11-18 사용자 승인과 권한 추가 후 [실제 develop CI 배포](evidence/aws-develop-ci-20261118/live-deployment.json)를 완료했다. 최신 develop `c1d15c8`의 테스트, ECR 게시와 SSM 배포가 모두 성공했고 main은 변경하지 않았다. 새 UX의 실제 가입/로그인, 대기 창 인계, 5단계 예매와 취소/로그아웃을 확인한 뒤 임시 계정을 정리했다. DB/Redis와 edge를 유지했고 32좌석 모두 복구했다. 아래 IAM/배포 미실행 표시는 당시 이력이다.

2026-11-18 [develop AWS CI 통합](evidence/aws-develop-ci-20261118/README.md)을 커밋하고 최신 UX develop을 merge했다. main과 앱 소스는 변경하지 않았고, 테스트 선행 gate와 제한된 EC2 배포를 구현했다. 독립 검토의 rollback 지적을 수정했고 전체 build-only CI를 통과했다. 별도 IAM 역할과 실제 자동 배포 활성화는 대기 상태다.

2026-11-18 [develop AWS CI 계약](AWS_DEVELOP_CI_SPEC.md)을 구현 중이다. main을 변경하지 않고 테스트와 저장소 검사 후 고정 EC2 배포를 연결한다. 별도 IAM 배포 역할과 명시적 활성화가 필요하며 현재 실제 자동 배포 완료를 의미하지 않는다.

2026-11-18 AWS 재로그인 후 [HTTPS 흐름 후속 검증](evidence/aws-demo-readiness-20261117/https-browser-journey.json)의 `followup`을 완료했다. 실제 HTTPS 대기열/SSE, 토큰, 예매/취소와 정리 PASS, 브라우저 검증 계정도 삭제했다. 최종 합성 계정 0, 미취소 데모 예매 0, 데모 32좌석 모두 가용이다. 정상 브라우저 흐름과 공개 HTTPS 대기열 API 검증을 구분하며, 가격 안내 불일치는 미해결이다. 아래 로그인 대기 상태는 당시 이력이다.

2026-11-18 [실제 HTTPS 브라우저 예매 검증](evidence/aws-demo-readiness-20261117/https-browser-journey.json)에서 가입, 로그인, 같은 좌석 2회 예매/취소, 이력과 로그아웃을 확인했다. 좌석은 16→15→16으로 복구됐다. 가격 안내 30,000원과 실제 VIP 좌석 50,000원 불일치를 발견했다. 혼잡 시 브라우저 대기열 분기는 미실행이며, 공개 HTTPS 대기열/SSE 확인과 임시 계정 삭제는 AWS 로그인 만료로 대기 중이다. 기존 공개 포트도 아직 접근 가능하다.

2026-11-17 사용자 직접 포트 개방 후 [HTTPS 실제 전환](evidence/aws-demo-readiness-20261117/https-activation.json)을 완료했다. `https://igott.duckdns.org`의 인증서, HTTP 리다이렉트, 공개 API와 화면을 확인했고 DB/Redis를 유지했다. 기존 5173/8080 공개 규칙 정리, 소유자 관리자 온보딩과 HTTPS 브라우저 전체 예매 흐름은 남아 있다. 아래 준비 상태는 당시 이력으로 보존한다.

2026-11-17 등록한 DuckDNS의 DNS, EC2의 HTTPS 설정 validate와 HTTPS 이미지 게시를 확인했다. [igott 준비 근거](evidence/aws-demo-readiness-20261117/igott-https-preparation.json)를 따른다. SG 권한은 아직 거절되며 실제 포트 개방, 인증서와 이미지 전환은 미실행이다.

2026-11-17 AWS 배포 준비: 기본 브랜치에는 수동 AWS 이미지 workflow와 사전 검증기만 추가한다. 실제 앱 소스는 검증된 develop에서 빌드하며 이 변경은 main 앱 업그레이드나 자동 배포를 실행하지 않는다. 기존 GCP workflow는 비활성 상태로 보존한다.

## 병행 기능 개발 (2026-11-29)

2026-11-29 **모니터링·관측 설정** (`feature/monitoring-observability`) — AWS 환경에서 Prometheus + Grafana + Alertmanager 파이프라인을 완전히 배포하고 독립 검증을 완료했다. 기존 `TicketingMetrics` 계측을 활용해 HTTP 레이턴시 히스토그램(OBS-02)을 Caddy 메트릭 라우팅과 함께 활성화했다. OBS-17~19 AWS 릴리스 안전장치 테스트, TLS 격리 검증, 롤백 시나리오 포함. 최신 커밋: `docs: record live monitoring and independent AWS verification`.

2026-11-29 **티켓팅 연습 게임** (`feature/practice-game`) — 프론트엔드 엔진·화면과 백엔드를 완전 연동했다. PRAC-BE-01/02: 게임 기록 스키마·엔티티·결과 제출 API; PRAC-15/16: 내 기록 + 공개 랭킹 API; PRAC-08: 프론트↔백엔드 랭킹 등록·UI 완성. 단위 테스트(엔진·유틸 100%, 모듈 커버리지 95%), @SpringBootTest 통합 11건, 프론트↔실백엔드 라이브 E2E 2건 포함. 인증 가드·랭킹 null 분기 CI coverage gate까지 통과. 구현 진행 중.

2026-11-29 **콘서트 어그리게이터** (`feature/concert-aggregator`) — NOL·인터파크·멜론티켓·YES24 등 국내 콘서트 사이트 이용약관을 검토한 결과, 사전 명시적 허락 없이 스크래핑을 활성화할 수 없다는 판단을 내렸다. CI 증거 수집 인프라(parameterized title redaction, privacy contract)는 구축 완료했으나 실제 외부 스크래핑 파이프라인은 비활성 대기 상태. 운영 활성화는 각 사이트 허락 취득 후 별도 진행.

## 클라우드 전환 — GCP → AWS ✅ 완료

2026-11-17 사용자 요청으로 GCP 환경을 종료하고 AWS로 전환했다. 기존 GCP 실험 기록은 아래 "GCP에서 수행한 과거 기록" 섹션에 보존한다. 이후 모든 실행(테스트·빌드·부하)은 AWS 원격 환경에서 진행하며 과거 GCP 명령을 현재 명령으로 재실행하지 않는다. 상세 전환 기준: [클라우드 전환 기준](CLOUD_TRANSITION.md)

## 프론트엔드 UX 재설계 — 화면 구현과 회귀 검증

2026-11-17 `daven-park/feature-ux-design` 브랜치에서 전체 UX를 재설계했다. AI 느낌 요소를 제거하고 Interpark/Melon Ticket 스타일로 전환했다.

- **IGoTT icket 디자인 시스템**: 레드 단일 액센트(`#e8003d`/`#ff2d55`), 다크 히어로 섹션, Pretendard Variable 폰트, 다크모드 완전 지원
- **ConcertList / ConcertDetail / Login / Signup / BookingList / MyPage**: 에디토리얼 포스터 카드, 플랫 보더 UI, 언더라인 입력 스타일로 전면 재설계
- **BookingRoom 5단계 플로우**: `DATE_SELECT → SEAT_SELECT → ORDER_CONFIRM → PAYMENT → COMPLETE`로 재설계. 구역별 색상 구분, 좌석 크기 확대, 이전 단계 버튼, 단계 전환 애니메이션, QR 코드, 카드 결제 폼, 반응형 사이드바 추가
- **백엔드 계약 검증**: 공연·좌석·예매는 실제 API를 사용한다. 결제 수단은 학습용 UI이며 결제 대행사 미연동, QR은 고정 예시로 입장권이 아니다. `SECTION_META` 가정 대신 `seat.grade` API 실제값 사용하도록 4곳 수정. `getConcertById` / `getSeats` / `createBooking` / `X-Queue-Token` 계약 모두 일치 확인

2026-11-17 AWS 데모 공연과 실제 반복 예매/취소, V4, 이전 이미지 복귀와 재복귀, 임시 DB 복원을 확인했다. [후속 실행과 독립 검증](evidence/aws-demo-readiness-20261117/README.md)을 따른다. [HTTPS와 관리자 온보딩](AWS_DEMO_RUNBOOK.md)은 DuckDNS 주소와 SG 정책 연결 후 진행하며 아직 완료로 기록하지 않는다.

2026-11-17 [기존 AWS EC2 배포](AWS_EC2_RELEASE.md)를 완료했다. 검증된 develop 소스로 실제 화면과 API, DB migration과 기존 데이터 컨테이너 보존을 확인했다. [실행 결과와 첫 실패 이력](evidence/aws-ec2-release-20261117/README.md)을 따른다. 리팩토링은 별도 하위 에이전트 작업이며 이번 앱 이미지에는 포함하지 않았다.

2026-11-18 UX-01~04 검증 보완: 팝업 source/공연 검증, 초기 READY, 브로드캐스트 수신 탭 소유권, WAITING 권한 이전, 로그인 label을 수정했다. [실행 근거](evidence/ux-validation-20261118/README.md)를 따른다. PR #151은 develop 대상이며 병합과 배포는 미실행이다.

## 리팩토링 T-0 작업

2026-11-17 사용자가 리팩토링을 하위 에이전트에 위임했다. [측정 도구 계약](TEST_TOOLING_SPEC.md)을 먼저 작성하고
테스트 red 이후 Vitest/V8, Testing Library와 baseline 비교기를 구현했다. [원격 실행 근거](evidence/test-tooling-20261117/README.md)에
최초 frontend 측정과 원래 실패를 기록했다. 후속 최종 CI 8개와 독립 검토를 통과해 PR #142가 develop에 병합됐다. baseline 비하락과 diff95 gate를 적용했으며,
T-0d와 R-1~R-5, 전체 모듈95% 달성은 미완료다. 이 브랜치는 AWS 앱 배포와 분리한다.

## 현재 AWS 전환 상태

2026-11-17 사용자가 기존 GCP 환경에서 AWS로 전환해 진행하도록 요청했다.
현재 AWS 상태, 중단한 GCP 자동화, AWS 후보와 후속 작업은 [클라우드 전환 기준](CLOUD_TRANSITION.md)을 따른다.
GCP에서 수행한 실험과 당시 미완료 결과는 아래 과거 기록으로 보존하며 현재 실행 명령으로 재사용하지 않는다.

2026-11-17 GCP 이력과 기존 AWS 후보를 통합하고 자동 GCP 실행을 차단했다.
PR #140의 통합 CI 7개 job을 통과했으며, 과거 고정 unit fixture의 GitGuardian 경고는 독립 분류 후 사용자 수동 검토 중이다.
[실행과 보존 근거](evidence/cloud-transition-20261117/README.md)에 현재 AWS 관측과 검사 head, 미배포 범위를 기록했다.

2026-11-17 독립 검증 에이전트와 별도 실행기를 구성하고 새 AWS 서버에서 실제 clean check를 재현했다.
수치 검증 외에 발견한 snapshot query JWT 계약 누락을 수정한 뒤 전체 회귀와 gate를 재확인하고 임시 자원을 삭제했다.
[독립 검증 근거](evidence/backend-test-coverage-independent-20261117/README.md)에 이전 수치 재현과 원래 회귀 실패, 최종 결과를 분리했다.

2026-11-17 최신 develop 기준 누락 회귀 테스트와 JaCoCo, PR CI coverage gate를 보완했다.
AWS 임시 서버의 전체 테스트와 커버리지 gate를 통과했고 최초 CORS fixture 실패와 수정, 임시 자원 삭제를 기록했다.
측정값과 실행 소스, 남은 미검증 범위는 [백엔드 테스트와 커버리지](BACKEND_TEST_COVERAGE.md)를 따른다.
초기 AWS 백엔드 검증 당시에는 Mac 테스트와 빌드, GitHub Actions 실행과 배포를 수행하지 않았다. 후속 통합 CI는 위 기록을 따른다.

2026-11-17 [AWS Controller/Secret 후보와 원격 회귀](evidence/aws-eks/controller-secret-20261117/README.md)를 완료했다. 최초 fixture 실패와 helper 실패 보고서 소실을 보완해 검증했다. 실제 IAM 생성, Controller 설치, 비밀값 읽기/쓰기와 cloud plan/apply는 미실행이다. 아래 같은 날짜 기록은 각 시점의 이력이다.

2026-11-17 [AWS 원격 회귀](evidence/aws-eks/20261117/README.md)를 기존 Ubuntu EC2에서 통과했다. 단위/mock16개와 Ansible 구문 PASS, 재적용 changed0, provider6.73.0 lock 후 mock4개 재검증 PASS다. 최초 설치 실패와 서비스 관측 한계도 보존했다. 실제 cloud plan/apply, 앱 배포, 부하, CI는 미실행이다.

2026-11-17 [AWS SSM 권한 적용 후 확인](../infra/aws/README.md)을 완료했다. 정책 읽기, 명령 실행, 결과 조회 PASS와 명령 exit0을 확인했다. Terraform, Helm, Ansible은 미설치이며 도구 준비와 원격 회귀는 미실행이다.

2026-11-17 [AWS 이전 구현 후보와 검증 제약](../infra/aws)을 기록했다. 노드2대/RDS/ECR Terraform, 독립 AWS Helm, Ansible 후보·안전한 preflight/원격 검증기를 작성했다. 인증/무료 플랜 읽기는 PASS, VPC DryRun은 UnauthorizedOperation이다. fmt/AST/JSON만 확인했으며 원격 회귀·실제 생성은 미실행이다.

## 같은 날짜의 UI와 테스트 정책 기록

2026-11-17 [연습 게임 TDD 가이드](PRACTICE_GAME_GUIDE.md)를 작성하고 결과 화면 요구사항 PRAC-11을 추가했다. UI 리팩토링의 VM 빌드 확인과 T-0 측정 도구 도입은 GCP 프로젝트 결제 비활성으로 VM에 접근할 수 없어 보류했다. Mac에서 대신 빌드하지 않았다.

2026-11-17 [테스트 정책](TEST_POLICY.md)을 제정했다. 스펙 선작성(SDD), 테스트 선작성(TDD), 라인·분기 커버리지 95%가 기준이다. 측정 도구(JaCoCo, Vitest)는 아직 도입하지 않아 현재 커버리지는 미측정이다. 다음은 T-0 도구 도입과 baseline 측정이다.

2026-11-17 UI refresh 1차: 흰 배경 기본 테마, `brand-*` 팔레트(`#4154FF`), Pretendard 폰트를 적용했다 ([디자인 토큰](FRONTEND_SPEC.md#디자인-토큰-ui-refresh)). Mac에는 의존성이 설치되어 있지 않아 build/E2E를 실행하지 않았고, VM에서 검증해야 한다. 예매 새 창과 콘서트 등록 폼의 라이트 전환은 남아 있다.

2026-11-17 [콘텐츠 확장 명세](CONTENT_SPEC.md)와 PRD 5.5를 작성했다. 티켓팅 연습 게임은 엔진·화면 테스트를 먼저 작성했지만 구현이 없어 실행하지 않았고, 실행하면 red가 예상된다. 장르·오픈 예정·찜·랭킹은 수락 기준과 테스트 케이스 이름까지만 정했다.

위 테스트 정책의 미측정 기록은 작성 당시 상태다. 백엔드 JaCoCo baseline은 위 검증에서 측정했으며, 새 정책의 95% 목표와 baseline 비하락, diff coverage gate는 아직 충족하거나 구현하지 않았다. 프런트엔드 커버리지도 미측정이다.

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

2026-10-24 [새 active profile의 numeric/역사 guard fixture 수정·실패/VM 근거](evidence/phase7-single-pod/current-profile-fixture-validation-20261024/README.md)를 기록했다. 실제 target/앱 구현은 유지했고 same-target pin 상태에서 최종 PR head의 전체 CI를 확인한다.

2026-10-24 [게시 이미지의 실제 bound 선언 검증·same-target pin](evidence/phase7-single-pod/bounded-rollout-readiness-20261024/README.md)을 완료했다. 다음은 PR122 최종 head 검사/병합 뒤 새 보존 영수증을 사용하는 guarded rollout이다. 현재 dev는 기존 backend를 유지하며 최신 용량·전체 Phase 완료와 구분한다.

2026-10-24 [최종 VM417개/별도 mock20·Helm/workflow](evidence/phase7-single-pod/final-vm-validation-20261024/README.md)와 exact-head CI7개 뒤 [새 bounded 진단 이미지 게시/불변 pull](evidence/phase7-single-pod/bounded-image-publication-40095244884/README.md)을 완료했다. 실제 dev는 기존 profile2/Pod1을 유지하며 다음 active 선언/guarded rollout은 [실행 진입점](PHASE7_20261024_EXECUTION.md)을 따른다.

2026-10-24 [동일 JAR/JRE의 bounded numeric OFF·ON VM 검증](evidence/phase7-single-pod/bounded-image-validation-20261024/README.md)을 완료하고 게시 후보 source/JAR·근거 경로를 연결했다. [정제 CI 실패 근거](evidence/phase7-single-pod/pr122-ci-40093124391/README.md)로 두 fixture 기대값을 수정했다. 원래 실패/UNKNOWN은 보존하며, 개별 표본 역할 누락 보완·최종 회귀·게시/실제 rollout은 [현재 실행 순서](PHASE7_20261024_EXECUTION.md)를 따른다.

2026-10-24 bounded 최종 정합 gate를 보완했다. unknown trace/중복/partial/미회수·coverage/역할·실제 accepted/sent delta와 고유 span 수를 대조하고 누락은 UNKNOWN/FAIL로 유지한다. 새 Pod의 lazy counter는 세션 계정 준비 전 calibration/full 도구 gate로 실제 관측한 뒤 사용한다. [표본/전체 진단 계약](PHASE7_BOUNDED_TRACE_PLAN.md)을 따르며 신규6개 회귀/실제 적용은 이 commit 시점 미실행이다.

2026-10-24 [안전한 unittest 결과 기록](../scripts/ci/SAFE_UNITTEST.md)을 추가했다. 원시 FD출력/예외 메시지·subtest값을 버리고 test ID/고정 예외/소스 위치·UTC·원래 test exit/별도 저장 실패·skip/partial을 bounded JSON으로 남긴다. CI의 문서 helper/Phase7/인프라 회귀에 always artifact를 연결한다. 0개 테스트는 성공으로 쓰지 않는다. 이 commit 시점 신규 실제 canary 회귀/VM 실행은 미실행이다.

2026-10-24 독립 리뷰의 [#123](https://github.com/daven-park/IGotTicket/issues/123) 두 결함을 YAML 실구조 검사로 보완했다. quoted output과 실제 command/args·권한/volume 연결을 검증하고 주석 spoof·중복key/alias/파싱 budget 회귀 및 격리된 parser 의존성을 추가했다. [외부 영수증 계약](PHASE7_EXTERNAL_BINDING_PLAN.md)을 따르며 이 commit 시점 새 VM/CI 검증은 미실행이다.

2026-10-24 병합 후 병렬 실행의 현재 순서/종료 범위는 [오늘 실행 진입점](PHASE7_20261024_EXECUTION.md)을 따른다. 실제 성공·후보·중단/미실행을 구분하며 원래 Phase7 전체 조건은 유지한다.

2026-10-24 [외부 보존 영수증 opt-in 후보](PHASE7_EXTERNAL_BINDING_PLAN.md)를 구현했다. Git/CI의 배포 의도와 Sync 직전 operator의 실제 보존/독립 receipt를 분리해 #121의 TTL 결합을 보완한다. source target/전체 UID 기반 외부 CM명·named-Pod RBAC·승인 guard 게시/source13 proof를 검사하며 runtime13/TTL/기존 tracked 기본값은 유지한다. 이 commit 시점 신규7개 회귀·VM/CI/실제 외부 CM 적용은 미실행이며 static PASS는 runtime 영수증 PASS가 아니다.

2026-10-24 [새 guard 실제 UID 차단·fresh 정상 full sync/복구](evidence/phase7-single-pod/guard-live-recheck-20261024/README.md)를 완료했다. 수정 이미지의 실제 인증/exec와 UID exit2·fresh exit0/2,563byte/9span 보존 검증을 확인했다. 각 case 후 원래 App/Project·소유 hook 정리·같은 Pod/두 앱 Healthy/Synced 복구가 PASS다. 빈 현재 trace에 대한 VM calibration1계정/enter1·세션 반납/logout/access폐기와 원격 안전 결과 정리도 완료했다. 원래 FAIL/SDK loss/최신 capacity UNKNOWN은 보존한다. 다음 실제 rollout에는 새 영수증이 필요하며, CI/병합 시간과 TTL의 결합 결함은 [#121](https://github.com/daven-park/IGotTicket/issues/121)로 분리해 보완 중이다.

2026-10-24 [제한된 trace 표본·전체 요청 진단 후보](PHASE7_BOUNDED_TRACE_PLAN.md)를 구현했다. 기본 full 모드를 유지하며 opt-in에서만 공유 quota/시간 bucket·cleanup 비표본과 전체 enter 고정 진단 coverage를 분리한다. 기존 guard runtime13개는 변경하지 않는다. 이 commit 시점 VM 회귀·새 앱 JAR/이미지·실제 적용/C5·capacity 검증은 미실행이며, 기존 published profile의 capability 불일치에서는 계정 준비 전에 거부한다.

2026-10-24 PR #119 develop `85be4ef` 병합/필수7개와 #118/#120 Closed를 확인하고 [수정 guard CI 게시·불변 pull](evidence/phase7-single-pod/guard-ci-publication-40088977896/README.md)을 완료했다. 새 source13/native15/smoke7·manifest/config·정리는 PASS다. 현재 두 앱 Synced/Healthy·backend/Collector Ready/restart0를 읽었으며10월22일 교체된 Pod를 새 기준으로 고정한다. UID/fresh 실제 gate와 profile3/runner/부하 검증은 이어서 진행하며 #116/#108·기존 실패/capacity UNKNOWN은 유지한다.

> 기능 구현 완료 시 이 파일을 업데이트한다.
> 마지막 업데이트: 2026-10-25

2026-10-20 [Draft PR #119·Docker 시작 원인 확인/명시 subnet 수정·게시 OFF CI PASS](evidence/phase7-single-pod/guard-native-pr-119/README.md)를 완료했다. 실패 두 건과 VM/CI 차이·고정 진단·수정/정리 근거를 보존했다. #118/#120은 PR 종료 연결 후 병합을 기다리며 실제 gate가 남은 #116/#108은 Open이다. 다음은 PR 검토/병합 → 별도 새 guard 게시/digest·후보 proof 갱신 → UID/fresh 실제 gate/복구다. 실제 게시/GKE·계정/부하는 미실행, 기존 실제 FAIL/capacity UNKNOWN을 유지한다.

2026-10-20 수락한 [#118 안전 native 출력/시작 실패 진단·기존 VM 재현/회귀](evidence/phase7-single-pod/guard-native-diagnostics-20261020/README.md)를 완료했다. #117 병합을 반영하고 최초 timeout/시작 실패의 진단 결함과 수정·정리/기존 runner 보존을 기록했다. 원래 CI 실패는 VM에서 미재현·원인 UNKNOWN이다. 다음은 구현 push/Draft PR·정확한 head/게시 OFF CI 검토이며 실제 게시/GKE·계정/부하는 미실행, #118/#116/#108 Open·기존 FAIL/capacity UNKNOWN을 유지한다.

2026-10-19 [Draft PR #117·정확한 head 검사7개/게시 OFF CI 실패](evidence/phase7-single-pod/guard-client-pr-117/README.md)를 기록했다. 필수7개는 PASS지만 수동 CI의 native 출력 gate가 FAIL해 게시/실제 재검증을 중단했다. 구체 조건·원인은 UNKNOWN이며 #118의 안전 진단·기존 VM 재현/회귀·새 proof 보완이 다음이다. #116/#108 Open·원래 FAIL/capacity UNKNOWN을 유지하며 이번 GKE/VM 접속·게시·부하는 없다.

2026-10-17 수락한 [#116 명시 client 설정·안전 진단/native 회귀·새 guard 후보 VM 검증](evidence/phase7-single-pod/guard-client-validation-20261017/README.md)을 완료했다. 집중54개/전체364개·native TLS15개/기존 smoke7개와 source13개·소유 자원/기존 dev·runner/backup 보존을 확인했다. 최초 private umask build 실패와0444 복사 보완도 보존했다. 다음은 구현 push/Draft PR·head CI/게시 OFF CI 범위 확인이다. 새 CI 게시·권한/Argo 재실행·Pod/runner·부하는 미실행이고 #116/#108 Open·원래 FAIL/capacity UNKNOWN을 유지한다.

2026-10-17 수락한 [실제 guard 검증·중단/복구·VM 원인 재현](evidence/phase7-single-pod/guard-live-execution-20261017/README.md)을 수행했다. missing/stale은 예상 차단을 확인했지만 UID는 kubectl source 접속 실패로 FAIL, 정상 fresh는 미실행이다. 같은 native 바이너리 A/B에서 timeout override의 localhost fallback을 재현해 #116을 등록/#108에 연결했다. 원래 App/Project·소유 hook 정리·동일 Pod/Argo/runner·backup 복구는 PASS다. 다음은 [client 설정·안전 진단/native 회귀·VM 검증 후보](PHASE7_GUARD_LIVE_VALIDATION_PLAN.md#uid-실패-후-제안하는-client-보완) 수락 범위이며 실제 재시도·새 이미지/프로필·부하는 진행하지 않는다. #116/#108 Open·원래 FAIL/capacity UNKNOWN을 유지한다.

2026-10-16 [#115 병합 후 읽기 점검·적용/복구 diff](evidence/phase7-single-pod/guard-live-readiness-20261016/README.md)를 완료했다. develop 병합 tree/검사와 같은 Pod·두 앱 Synced/Healthy·VM runner/backup 보존을 확인했다. [실제 guard 검증 계획](PHASE7_GUARD_LIVE_VALIDATION_PLAN.md)에 Project/한 Pod exec·Application/전체 Sync·실패 판정과 조건부 복구를 준비했다. 다음은 사용자 요청의 계획→수락 순서에 따른 실제 검증 범위 확인이다. 실제 권한/Sync·새 trace 회수·부하와 validation ref 생성/push는 미실행이며 #108 Open·원래 FAIL/capacity UNKNOWN을 유지한다.

2026-10-16 후속 진행으로 [Draft PR #115·정확한 구현 head 검사7개/보안·부분 이슈 연결](evidence/phase7-single-pod/guard-check-pr-115/README.md)을 완료했다. #108 본문에 실제 PR 링크를 추가하고 Open을 재조회했다. 다음은 리뷰/병합 확인 후 별도 불변 validation revision·권한/Argo 차단/Pod 보존 범위 제시다. 이번에는 GKE/VM 조회·변경, 게시·계정/부하 없이 Git/GitHub와 정적 검사만 수행했다. 실제 gate NOT_RUN·원래 FAIL/capacity UNKNOWN을 유지한다.

2026-10-16 후속 수락의 [profile2 guard 후보·안전 관측 구현/기존 VM 검증](evidence/phase7-single-pod/guard-check-validation-20261016/README.md)을 완료했다. 별도 unarmed Application/Project/values와 operation/Job/Pod identity·Python 전/후 실패 분류·부분 근거 보존을 준비했다. 실제 사전/종료 읽기에서 같은 Pod·Argo/설정 유지와 기존 VM runner/backup 보존을 확인했다. 최초 수집기 준비 실패는 원인/보완과 함께 기록한다. 실제 권한/Sync·Pod/runner 적용·계정/부하는 미실행이며 다음은 구현 push/Draft PR·정확한 head CI 검토 제안이다. #108 Open과 원래 FAIL/capacity UNKNOWN은 유지한다.

2026-10-16 PR #114의 develop `dee1f97` 병합과 head 검사/동일 tree를 확인하고 [guard 전용 이미지 CI 게시·불변 pull/정리](evidence/phase7-single-pod/guard-ci-publication-38856163077/README.md)를 완료했다. 안전 summary5개·source/runtime/manifest/config와 인증/소유 tag 정리를 통과했다. 실제 권한/Argo/Pod/runner 적용·부하는 미실행이며 #108 Open과 원래 FAIL/capacity UNKNOWN을 유지한다. 다음 제안은 [profile2 target의 검증 후보/안전 수집기·기존 VM 검증 준비](PHASE7_GUARD_IMAGE_PUBLICATION_PLAN.md#게시-이후-실제-gate-전-준비)이며 live 권한/Sync 범위는 그 결과로 제시한다.

2026-10-16 후속 수락으로 [Draft PR #114·실제 게시 OFF CI/안전 artifact](evidence/phase7-single-pod/guard-ci-pr-114/README.md)를 완료했다. 구현a1bc3a3의 필수7개·수동run38848154516 native/smoke7개·source12개 대조·tag 정리를 통과했고 auth/SDK/publish·일반 앱 job은 skipped다. #108은 부분 구현으로 실제 연결/Open을 확인했다. PR은 Draft/미병합이며 실제 게시·권한/GKE/runner 적용·계정/부하는 없다. 다음은 PR 검토/병합과 별도 guard 게시/불변 pull 수락 범위이며 실제 Argo gate·원래 FAIL/capacity UNKNOWN은 유지한다.

2026-10-16 수락한 [guard CI 게시 경로 준비](PHASE7_GUARD_IMAGE_PUBLICATION_PLAN.md)를 완료했다. 기존 dispatcher에 전용 수동 선택·기본 게시 OFF·잘못된 입력/정확한 source/VM 근거의 인증 전 검사를 추가했다. [VM native/격리7개·전체327개·actionlint/Helm·source/종료 근거](evidence/phase7-single-pod/guard-image-validation-20261016/README.md)를 통과했다. 실제 CI dispatch/인증/push·PR·registry 게시·권한/Argo/Pod/runner 적용·부하는 미실행이다. 다음 제안은 구현 push/Draft PR·게시 OFF CI 검증 범위 확인이며 #108의 실제 강제 확인과 원래 FAIL/capacity UNKNOWN은 유지한다.

2026-10-16 후속 수락의 [guard 실행 이미지 VM build/smoke](../scripts/load/rollout-guard-image/README.md)를 완료했다. 불변 입력·모듈9개/native kubectl SHA·비root/read-only 및 synthetic 정상/차단7개를 통과했다. 소유 tag/context 정리·Docker 재중지를 확인했고 active profile/values·runner는 유지한다. 이 commit 단계에서 실제 CI 게시/권한/GKE 적용·계정/부하는 미실행이며 다음은 게시 경로/회귀 근거 정리다. #108의 실제 강제 gate는 남아 있다.

2026-10-16 후속 수락으로 [보존 영수증 guard·Argo PreSync/CI·profile3/rollback 후보](../scripts/load/PHASE7_ROLLOUT_GUARD.md)를 구현했다. [기존 VM 최종319개·최초 실패·source/종료 근거](evidence/phase7-single-pod/rollout-guard-validation-20261016/README.md)에서 회귀/mock HTTP·receipt 재열기·Helm lint와 기본 OFF의 기존 렌더링 대조를 통과했다. 최초 테스트/실행기 준비 실패는 별도 보존한다. 활성 profile2/values·기존 runner는 유지하며 실제 guard 이미지 build/게시·AppProject/RBAC/Argo 적용·부하는 미실행이다. 다음은 동일 VM의 guard runtime 이미지 검증/게시 경로 준비 제안이며 실제 강제 확인 전 #108은 Open이다.

2026-10-16 후속 수락으로 [수정 계약의 실제 trace 보존·독립 receipt/종료 검증](evidence/phase7-single-pod/trace-preservation-recheck-20261016/README.md)을 완료했다. 전체 byte·935nonce/8,066span과 조건부 counter 대조가 PASS이며 미회수0이다. raw failed=null과 원래 FAIL은 유지한다. snapshot PASS와 배포 강제를 분리해 #108은 Open이다. 다음은 보존 영수증을 실제 배포 진입 조건으로 연결하는 guard 구현/기존 VM 검증·후보 준비 제안이며 Pod/runner 적용·부하는 미실행이다.

2026-10-16 후속 수락으로 [동일 Collector VM 재현·조건부 counter 판정 보완](evidence/phase7-single-pod/counter-contract-validation-20261016/README.md)을 완료했다. 최종301개·실제 정상/쓰기 실패/새 lifecycle 재현·원래 실제 FAIL 재열기 검증을 통과했다. raw null은 유지하고 pinned runtime/config·strict series·전체 건수 대조로 제한한다. 초기 준비/label 실패와 최종 정리·기존 runner 보존도 기록했다. 다음은 fresh spec/전체 nonce의 실제 읽기 전용 보존 제안이며 GKE 재실행·적용/부하는 미실행이다. #108 Open과 원래 FAIL/capacity UNKNOWN을 유지한다.

2026-10-16 수락한 [실제 읽기 전용 trace 보존](evidence/phase7-single-pod/trace-preservation-read-20261016/README.md)을 한 번 실행했다. 전체 byte/935nonce·8,066span의 정제 자료 fsync/reopen·독립 receipt verify를 통과했으나 필수 exporter failed counter 미노출로 `preservation_counter_unknown` FAIL이다. 최초 FAIL을 보존하고 실제 재시도·Pod 교체/부하로 넘어가지 않았다. 다음은 같은 image의 기존 VM counter 재현/계약 보완 제안이며 #108 미해결·원래 FAIL/capacity UNKNOWN을 유지한다.

2026-10-16 사용자 수락으로 [현재 접속 지점 `/32` 유지·관리 API 복구](evidence/phase7-single-pod/control-plane-access-20261016/README.md)를 완료했다. 기존 항목과 기타 설정 보존·operation DONE·같은 Pod/Argo 조회 성공을 확인했다. 자주 쓰는 접속 지점의 추가 항목은 유지하며 다음 IaC 전 drift 검토가 필요하다. 후속은 이미 수락한 fresh spec/전체 nonce 대조·읽기 전용 trace 보존이다. 앱 용량·원래 FAIL과 #108 보존 gate는 이번 접근 복구로 바꾸지 않는다.

2026-10-15 후속 수락으로 실제 trace 보존 사전 점검을 시작했으나 [Pod metadata timeout·관리 API 접근 진단](evidence/phase7-single-pod/trace-preservation-access-20261015/README.md)에서 중단했다. 현재 출구 IP 미허용·TCP timeout을 확인했고 실제 보존 CLI/trace 본문 회수는 미실행이다. 다음은 기준 계획의 제한된 접근 복구 수락·검증 후 fresh spec 재점검이다. Pod/runner/네트워크 변경·부하는 수행하지 않았으며 #108 미해결과 기존 FAIL/capacity UNKNOWN을 유지한다.

2026-10-15 후속 수락으로 [#108 trace 보존 helper/읽기 전용 adapter·CLI](../scripts/load/PHASE7_TRACE_PRESERVATION.md)를 구현하고 [기존 VM 최종287개·source SHA/종료 점검](evidence/phase7-single-pod/trace-preservation-validation-20261015/README.md)을 통과했다. source/Collector lifecycle·정제 prefix/최초 실패·fsync/reopen/외부 receipt·lazy counter UNKNOWN을 분리한다. 다음은 [fresh spec 검토·실제 읽기 전용 회수 제안](PHASE7_JFR_PUBLICATION_ROLLOUT_PLAN.md)이며 실제 GKE trace 내용 회수·Pod/runner 적용·부하는 미실행이다. #108 Open과 원래 FAIL/capacity UNKNOWN을 유지한다.

2026-10-15 후속 수락으로 [profile3 진단 이미지 CI 게시·digest/JRE·종료 검증](evidence/phase7-single-pod/ci-publication-38704132391/README.md)을 완료했다. 실제 CI JAR 재현·tag/manifest·immutable pull/내부5개 파일·정리를 통과했고 현재 dev/VM runner·trace metadata는 유지했다. 다음은 [#108 보존 gate 코드·기존 VM 검증 제안](PHASE7_JFR_PUBLICATION_ROLLOUT_PLAN.md)이며 실제 trace 회수/Pod/runner 적용·새 계정/부하는 미실행이다. #112 Closed·#108 Open과 원래 FAIL/capacity UNKNOWN을 보존한다.

2026-10-15 #113의 develop `7408b9c` 병합·검사7개/후보 소스 동일성을 확인하고 #112를 해결 범위 대조 후 Closed로 재조회했다. [현재 dev/VM 읽기 점검](evidence/phase7-single-pod/jfr-postmerge-readiness-20261015/README.md)에서 같은 Pod/기존 이미지·runner/worker0를 확인했다. [다음 게시·보존·적용 계획](PHASE7_JFR_PUBLICATION_ROLLOUT_PLAN.md)을 작성했으며 다음 수락 범위는 진단 이미지 CI 게시·digest 검증만이다. 실제 새 진단 게시/적용·계정/부하·증량은 미실행이고 #108 보존 gate와 원래 FAIL/capacity UNKNOWN을 유지한다.

2026-10-15 수락한 [동일 JRE 진단 이미지·게시 후보 준비/종료 점검](evidence/phase7-single-pod/jfr-image-validation-20261015/README.md)을 완료했다. dev와 같은 JRE·agent의 격리 Boot+agent OFF/ON, 전체 backend/runner 회귀를 확인하고 별도 profile3 게시 후보와 JRE 검증 guard를 준비했다. 종료 후 trace metadata 조회 최초 실패의 구체 원인UNKNOWN과 재조회 성공을 구분해 보존했다. 후속 수락으로 push와 [Draft fix PR #113·검사](evidence/phase7-single-pod/jfr-fix-pr-113/README.md)를 진행했다. `Closes #112`/이슈 본문 연결과 병합 전 Open을 확인했으며, 다음은 PR 검토/병합 후 별도 게시·적용 계획이다. 게시/배포·실제 부하는 미실행이다.

2026-10-15 수락한 [#112 JFR 보완·기존 VM 검증·종료 점검](evidence/phase7-single-pod/jfr-repository-remediation-20261015/README.md)을 완료했다. 기존 설정의 초과를 재현하고 profile3 chunk 옵션·최초 실패/정상 pending prefix·독립 최종 집계를 보완했다. 실제 dev/runner·trace와 원래 C4R1 FAIL/capacity UNKNOWN은 유지한다. 다음은 [동일 JRE 이미지 검증·검토 준비 제안](PHASE7_JFR_REPOSITORY_REMEDIATION_PLAN.md)이며 PR/push·게시/배포·새 부하는 미실행이다.

2026-10-15 수락한 [C4R1 실제 실행·원인 확정·종료 점검](evidence/phase7-single-pod/phase7-20261015T044738Z-request-c4r1/README.md)을 완료했다. idle은PASS, VM5VU는 JFR 물리 repository 한도 초과의 numeric 관측 실패로 중단했고 원래 회복/최종 evidence는FAIL이다. request639/639·trace639nonce coverage를 별도 확인했다. 계정/세션·JWT/worker 정리와 같은Pod·서비스 정상은 종료 후 점검으로 보존했다. [#112/JFR 보완 제안](PHASE7_JFR_REPOSITORY_REMEDIATION_PLAN.md)이 다음 수락 범위이며 새 부하/배포·증량은 없다. #108과 capacity UNKNOWN은 유지한다.

2026-10-15 #111 develop `9bcc68c` 병합·검사7개 PASS와 실제 dev/VM18개 SHA·worker0를 확인했다. #110은 해결 범위 대조 후 Closed 재조회했고 #108은 Open이다. [읽기 점검·근거](evidence/phase7-single-pod/request-c4-recheck-readiness-20261015/README.md)를 보존하고 [다음 request 수집 C4 idle/VM5VU 재검증 계획](PHASE7_REQUEST_C4_RECHECK_PLAN.md)을 작성했다. 현재는 준비/문서 commit 단계이며 실제 idle·계정/부하 재실행은 미실행이다. 계획 설명→수락→실행 순서를 유지한다.

2026-10-15 구현 완료 당시 기록: 수락한 [#110 request 연속 수집 구현·VM 회귀/실제 runner 적용](evidence/phase7-single-pod/request-stream-validation-20261015/README.md)을 완료했다. 최종242개 회귀·Helm PASS, 동일 검증 source/archive의18개 runner atomic 교체·전체 hello SHA/credential 없는 EOF·worker0·private backup/정리를 확인했다. 최초 archive 준비 FAIL도 보존했다. [Draft fix PR #111](https://github.com/daven-park/IGotTicket/pull/111)에 `Closes #110`을 명시하고 이슈에 연결했다. 다음은 PR 검토/병합 후 별도 C4 계획이며 실제 부하/계정 재실행은 미실행이다. 원래 C4 FAIL·#108과 capacity UNKNOWN을 유지한다.

2026-10-15 수락한 [C4 실제 실행](evidence/phase7-single-pod/phase7-20261015T012230Z-numeric-c4/README.md)을 완료했다. idle은 PASS, VM5VU·원래 회복 gate는 request event 증거 누락으로 FAIL이었다. Cloud Logging에서 누락 요청의 BEGIN/END·201을 회수해 snapshot 노출 범위 단절을 직접 원인으로 확인했다. 종료 후 같은 Pod·서비스 정상/queue0·worker0·JWT 임시 정리를 별도로 확인했으며 재시도/증량은 하지 않았다. [#110 수집 보완 계획](PHASE7_REQUEST_EVENT_STREAM_PLAN.md)을 다음 수락 범위로 따른다. #108과 기존1250VU 원인·새 profile capacity UNKNOWN은 유지한다.

2026-10-15 C4 시작 당시 기록: 사용자 후속 수락으로 [C4 실제 실행](evidence/phase7-single-pod/phase7-20261015T012230Z-numeric-c4/README.md)을 진행했다. fresh preflight와 idle gate를 통과하고 기존 VM5VU 한 번을 시작했다. 이 시작 기록 시점의 부하/회복 최종 결과는 미확정이며 새 증량은 하지 않는다.

2026-10-15 C4 준비 당시 기록: #109의 develop `7b219dd` 병합·검사7개와 #107 해결 PR 연결/Closed를 확인했다. [C4 계획 사전 점검](evidence/phase7-single-pod/numeric-c4-plan-readiness-20261015/README.md)에서 같은 Pod/VM17개 source를 확인하고, 기본 Python의 빈CA로 발생한 관측 TLS 실패를 기존 정상CA 인터프리터로 재검증했다. [다음 idle/VM5VU 실행 계획](PHASE7_NUMERIC_C4_EXECUTION_PLAN.md)을 작성했다. 실제 idle/5VU·계정 생성은 미실행이며 계획 수락 뒤 진행한다. #108·기존 trace 미회수 FAIL/원인 UNKNOWN과 고부하 전 C5 gate는 유지한다.

2026-10-15 C3-B 완료 당시 기록: 후속 수락 범위의 follow timeout/실패 진단 수정·기존 VM 회귀·실제 numeric source 읽기·runner 교체를 완료했다. [실행·최초 FAIL 보존·동일 commit/archive·backup/hello/정리 근거](evidence/phase7-single-pod/numeric-c3b-fix-validation-20261015/README.md)를 따른다. [Draft fix PR #109](https://github.com/daven-park/IGotTicket/pull/109)는 미병합이다. 기존 trace 미회수 FAIL·#108과 capacity 원인 UNKNOWN을 유지하며 새 부하/증량은 미실행이다. 다음은 PR 검토/병합 뒤 C4 idle/5VU 계획 수락이며 고부하 전 C5 보존 gate를 따른다.

2026-10-14 후속 진행으로 #103 병합·develop `53fe06a` 실제 새 image/JAR·Ready/restart0·VM runner12개 source/backup·idle을 확인했다. [실행·최초 idle 미완료 진단·다음5VU 조건](evidence/phase7-single-pod/request-dev-rollout-20261014/README.md)을 따른다. 후속 [새profile VM5VU 도구 gate·정리/회복](evidence/phase7-single-pod/phase7-20261014T020200Z-newdiag-probe/README.md)까지 통과했다. [고부하 전 관측·보관 보완 계획](PHASE7_HIGH_LOAD_OBSERVABILITY_PLAN.md)을 작성했다. 사용자 수락 후 A→B 수치 관측·durable ACK 후보 구현/VM 검증을 완료했다. [backend102·runner/CI187·실제 JFR/Redis/Boot+agent·rotation/정리 근거](evidence/phase7-single-pod/numeric-retention-validation-20261014/README.md)를 보존한다. [C 적용 준비 계획](PHASE7_NUMERIC_DEV_ROLLOUT_PLAN.md)을 코드와 대조해 정리했다. 사용자 수락 후 C1 구현·기존 VM 검증을 완료했다. [backend103·최종 runner/CI201·JRE ON/OFF·연속 source/오류 요청 대조·최초 FAIL/정리 근거](evidence/phase7-single-pod/numeric-dev-c1-validation-20261014/README.md)를 따른다. 사용자 후속 수락으로 C2 게시·구현 PR 준비도 완료했다. [PR #104·run38572890377 digest/pull/정리 근거](evidence/phase7-single-pod/numeric-ci-publication-38572890377/README.md)를 따른다. 후속 #104 병합·develop `9ea7784`를 확인하고 [C3 구체 계획/읽기 점검](PHASE7_NUMERIC_C3_ROLLOUT_PLAN.md)을 작성했다. 후속 사용자 수락으로 [S0·C3-A 구현/VM223개·실패/복구 근거](evidence/phase7-single-pod/numeric-c3a-validation-20261015/README.md)를 완료했다. 관리 API 복구·기존 dev Healthy/UID 유지·worker0를 확인했고 후보/rollback·atomic runner 배치 도구를 준비했다. C3-A 완료 당시 실제 rollout은 기존 trace 미회수/partial UNKNOWN으로 보류했다. 이후 실제 상태와 남은 작업은 위 후속 점검을 따른다.

2026-10-14 준비 시점 기록: #102 develop 병합 `9259063` 후 [4단계 values 준비·VM 검증](PHASE7_DIAGNOSTIC_ROLLOUT_PLAN.md#2026-10-14-4단계-values-준비vm-검증-완료)을 완료했다. [VM33개 회귀·image1경로 diff·ON rollback·live 기존 artifact](evidence/phase7-single-pod/diagnostic-values-preparation-20261014/README.md)를 확인했고 [Draft values PR #103](https://github.com/daven-park/IGotTicket/pull/103)을 생성했다. 최신 CI는 PR checks를 따른다. 실제 runner source는 아직 불일치하며 배포·runner 교체·idle/5VU·부하는 미실행이다.

사용자가 수락한 정리 제어 [bounded-cleanup-v1](../scripts/load/PHASE7_RUNNER.md#bounded-cleanup-v1--2026-10-12)의 구현·기존 VM 회귀와 기본 policy mock 검증을 완료했다. [안전한 검증 근거](evidence/phase7-single-pod/cleanup-policy-validation-20261012/README.md)를 따른다. 후속 고정 실패 코드·trace 점진 회수 구현도 완료했다. 실제 새 부하·배포·확장은 미실행이고 아래 dev 상태는 마지막 실행 근거다.

[진단 구현 계획](PHASE7_DIAGNOSTIC_IMPLEMENTATION_PLAN.md)의 A→B 구현·VM 회귀·IO/flush mock·정리를 완료했다. [실행 근거와 다음 경계](evidence/phase7-single-pod/diagnostic-validation-20261012/README.md)를 따른다. 완료 당시 새 이미지/VM 실제 runner 적용·PR/push·추가 부하는 미실행이었으며 후속 상태는 아래 3단계 기록을 따른다.

[새 진단 이미지·VM runner 적용 계획](PHASE7_DIAGNOSTIC_ROLLOUT_PLAN.md)을 실제 publisher/profile/Helm guard와 대조해 준비했다. 사용자가 수락한 1~2단계 게시 후보 분리·VM 회귀/로컬 이미지·격리 timeout fixture 검증을 완료했다. [근거와 다음 게시 경계](evidence/phase7-single-pod/publication-candidate-validation-20261012/README.md)를 따른다. 1~2단계 완료 당시 게시·dev 적용·live 관측/부하는 미실행이었으며 후속 게시 결과는 아래 3단계 기록을 따른다.

2026-10-13 후속 진행 지시에 따른 [적용 계획 3단계](PHASE7_DIAGNOSTIC_ROLLOUT_PLAN.md#2026-10-13-3단계-완료)를 완료했다. [Draft 구현 PR #102](https://github.com/daven-park/IGotTicket/pull/102)의 실행 SHA 검사7개와 [새 진단 이미지 CI 게시·digest/pull·정리](evidence/phase7-single-pod/ci-publication-38269001485/README.md)를 통과했다. 구현 PR은 미병합이며 활성 dev profile/values·실제 runner·Pod·부하는 그대로다. 다음은 구현 PR 검토/병합 후 별도 values/runner 적용 계획4단계 준비다. 용량 목표와 확장 gate는 기준 계획을 따른다.

2026-10-08 develop `d358a2e` 새 request profile의 승인된 VM 1,250 VU 진단은 최초 enter의 JWT Redis timeout→503에서 중단했다. 직접 실패 경로는 확인했고 exclusive한 JVM/Redis 원인과 과거 timeout/500 원인은 남아 있다. 세션·JWT·worker 정리를 확인했으며 원래 부하·회복 FAIL과 종료 후 서비스 health 정상은 구분한다. [실행·한계·다음 구현 후보](PHASE7_REQUEST_DEV_ROLLOUT.md#2026-10-08-새-request-profile-1250-vu-진단-중단)를 현재 기준으로 따른다. 추가 부하·확장은 미실행이고 사용자 VM은 RUNNING 유지다.

선행 [새 profile VM 5 VU 도구 gate](PHASE7_REQUEST_DEV_ROLLOUT.md#2026-10-07-새-request-profile-vm-5-vu-도구-gate-pass)는 PASS 기록으로 보존한다. 후속 실패를 삭제하거나 capacity 보증으로 이월하지 않는다.

#98 반영·회복과 #101 준비/retarget 검증은 [과거 반영 기록](PHASE7_TROUBLESHOOTING.md#2026-10-07-pr-98-병합-반영과-pr-101-develop-전환)을 보존한다.

문서 진입점은 [문서 지도](README.md), 작업 규칙은 [AGENTS.md](../AGENTS.md)를 따른다.
2026-10-08 요청별 실패 경로 확인까지 반영한 [이력서·포트폴리오 초안](PORTFOLIO_PROJECT_STORY.md)을 작성했다. 프로젝트 성과와 미확정 범위를 구분하며 실행 상태를 변경하지 않는다.
2026-10-07 Argo CD 접속에서 현재 Mac IP와 관리 API 허용 목록의 불일치를 확인한 뒤 사용자 승인으로 기존 항목을 유지하고 현재 `/32`를 추가했다. API 복구·Argo Pod Ready/restart 0·두 앱 Synced/Healthy·localhost UI 200을 확인했다. [조사·복구 기록](PHASE7_TROUBLESHOOTING.md#2026-10-07-argo-cd-접속-시-관리-api-timeout-재발)을 따른다. 앱 rollout·부하는 수행하지 않았다.
2026-10-07 준비 당시 사용자 수락 후 #98 최신 head 검사 7개 통과를 확인하고 별도 [Draft values PR #101](https://github.com/daven-park/IGotTicket/pull/101)을 준비했다. 후속 브랜치의 VM Phase7 111개·CI 13개와 image/flag 두 경로·rollback 렌더 검증이 통과했다. #98 선행 반영과 #101 base 전환·재검증 전에는 두 PR 모두 미병합·dev 미배포였다. 후속 적용 상태는 위 현재 기준을 따른다.
Phase 7 착수 전 현재 기준·미래 계획·과거 기록을 분류하고 DB/API/리뷰 상태 안내를 코드와 재대조했다.
Phase 7 지속 queue runner와 5 VU mock/중단·회복 회귀 검증을 준비했다.
실제 dev 고정 조건과 읽기 전용 관측 경로를 점검하고 GKE adapter/환경 설정을 준비했다.
사용자 후속 지시로 비용 확인 gate를 해제하고 실제 5 VU 예비 검사를 시작했다.
첫 관측 중단은 회복했고 sampler를 수정했다. 이후 300 VU까지 부하·회복을 통과했다.
과거 Mac500 VU 관측 실패와 SQL 회복 오탐을 조사하고, 기존 VM 발생기로500→750→1,000 VU 부하·회복을 통과했다. 기존 load VM은 다시 중지했다.
완료 결과·실패·계정 보존은 [Phase 7 실행 기록](PHASE7_SINGLE_POD_CAPACITY_RESULTS.md)을 따른다.
[착수 기록과 남은 gate](PHASE7_SINGLE_POD_CAPACITY.md)를 따른다.

저장소 보안·문서·IaC 검사와 안내 전용 학습 스킬을 준비했다.
검증 범위와 결과는 [저장소 검사 기록](REPOSITORY_CHECKS.md)을 따른다. GitHub CI 실행은 아직 미검증이다.

---

## 프론트엔드

| 항목 | 상태 | 비고 |
|------|------|------|
| 프로젝트 스캐폴딩 (Vite 6 + React 19 + TS) | ✅ 완료 | `frontend/` |
| 타입 정의 (`src/types/`) | ✅ 완료 | common, auth, user, concert, booking, queue, inquiry, admin |
| Axios 인스턴스 + JWT interceptor | ✅ 완료 | `src/api/axios.ts` |
| Zustand 인증 스토어 | ✅ 완료 | `src/store/authStore.ts` |
| API 함수 (`src/api/`) | ✅ 완료 | auth, concert, booking, queue, inquiry, admin, user |
| `useQueueSSE` 훅 (SSE + polling fallback) | ✅ 완료 | `src/hooks/useQueueSSE.ts` |
| 라우터 설정 (`main.tsx`) | ✅ 완료 | 공개/인증/관리자 라우트 분리 |
| Layout (헤더 + 반응형 네비) | ✅ 완료 | `src/components/Layout.tsx` |
| ProtectedRoute / AdminRoute | ✅ 완료 | `src/components/` |
| ConcertList 페이지 | ✅ 완료 | 실제 API 연동, 검색, 에러 처리, 어드민 수정/삭제 버튼 |
| ConcertDetail 페이지 | ✅ 완료 | 실제 API 연동, 예매 버튼 → `window.open` 새 창, 어드민 수정/삭제 버튼 |
| ConcertForm 페이지 (관리자) | ✅ 완료 | 생성/수정 겸용, `/admin/concerts/new`, `/admin/concerts/:id/edit`, AdminRoute 보호 |
| BookingRoom 페이지 | ✅ 완료 (UX 재설계) | 5단계 플로우로 전환: DATE_SELECT→SEAT_SELECT→ORDER_CONFIRM→PAYMENT→COMPLETE. 대기열 진입(CHECKING→WAITING)은 ConcertDetail에서 분리 처리 |
| IGoTT icket 전체 UX 재설계 | ✅ 완료 | ConcertList·ConcertDetail·Login·Signup·BookingList·MyPage·Layout — 레드 단일 액센트, 다크 히어로, Pretendard |
| 백엔드 계약 검증 (BookingRoom) | ✅ 완료 | 하드코딩 목데이터 없음, seat.grade API 실제값 사용, 모든 API 계약 일치 |
| Login / Signup 페이지 | ✅ 완료 | JWT, 유효성 검사 |
| BookingList 페이지 | ✅ 완료 | `/api/bookings/me` 조회 + 취소 API 연동, 실패 시 오류 안내 |
| MyPage | ✅ 완료 | 이름/비밀번호 수정 |
| Inquiry 페이지 | ✅ 완료 | 더미 2개, 작성 form |
| Admin 대시보드 | ✅ 완료 | 통계, 설정 슬라이더, 대기열 초기화 |
| 빌드 검증 (`npm run build`) | ✅ 성공 | 에러 0 |
| 런타임 동작 확인 | ✅ 완료 | 콘서트목록/로그인/상세/대기창 스크린샷 확인 |
| 예매 대기열 E2E (Playwright) | ✅ 완료 | API 계약 모킹 브라우저 테스트: 일반 입장 및 `429 → enter → SSE READY → token → booking` |

---

## 백엔드

| 항목 | 상태 | 비고 |
|------|------|------|
| 프로젝트 초기 설정 (Spring Boot 4.0.6) | ✅ 완료 | `backend/` Gradle + Security/JPA/Redis 기본 설정 |
| PostgreSQL 연동 | ✅ 완료 | Spring Data JPA 운영 구성 및 Testcontainers PostgreSQL 16 통합 테스트 사용 |
| 인증 API (JWT) | ✅ 완료 | `signup/login/refresh/logout`, JwtFilter, `/api/users/me` |
| 콘서트 API | ✅ 완료 | 목록/검색/상세/좌석조회 + CRUD(ADMIN), Flyway `V2` 개발 시드 데이터, 리뷰 이슈(#8/#9) 개선 반영 |
| DB schema migration | ✅ 완료 | Flyway `V1` 초기 스키마 + `V2` 개발 시드 + `V3` concert inventory 보정/constraint, Hibernate `ddl-auto=validate`로 엔티티/스키마 불일치 검증 |
| 예매 API (Phase 2 — 좌석 비관적 락) | ✅ 완료 | `POST /api/bookings`에서 `SeatService.lockAvailableSeat()` + `PESSIMISTIC_WRITE` 적용, 로컬 Phase 1/2 게이트 통과 |
| Redis 좌석 선점 (Phase 3) | ✅ 완료 | `SET NX EX`/Lua 선점, DB 최종 확정, 취소 보상, 100 VU p95 308.89ms |
| 대기열 API (Phase 4) | ✅ 완료 | 콘서트별 Redis 대기열, Scheduler, SSE, READY 토큰, 예매 QueueFilter, availability 429 구현. Lua lifecycle 원자화, Testcontainers/MockMvc·실제 Tomcat SSE timeout ASYNC 통합 테스트, Playwright E2E 통과. 내부망 500 VU REST lifecycle·100 req/s×5초 spike·SSE 500 연결에서 enter/READY/exit 500/500/500, HTTP 실패 0 확인 |

---

## 부하 테스트

| Phase | 시나리오 | 결과 | 발견 문제 |
|-------|---------|------|----------|
| Phase 1 | API/단일 좌석 smoke | ✅ Smoke 통과 | VM baseline: 공개 API p95 199.62ms, 단일 좌석 201 1건/409 89건 |
| Phase 2 | 좌석 락 로컬 게이트 | ✅ 로컬 게이트 통과 / GCP 대규모 재테스트 대기 | `./gradlew test` 11개 통과, k6 script inspect 통과, 500/1000 VU는 dev VM 배포 후 실행 |
| Phase 3 | Redis 단일 좌석 선점 100 VU / 30초 | ✅ 통과 | 성공 1건·409 11,936건, 387.14 req/s, p95 308.89ms, Hikari pending/PG lock wait 0 |
| Phase 4 | 가상 대기실 L3/L4 admission | ✅ 완료 | login overload 보호: 의도된 429로 HTTP 실패 0%, p99 1.8s. 순수 queue 500 VU REST lifecycle·100 req/s×5초 spike·SSE 500 연결은 모두 enter/READY/exit 500/500/500, Redis/Hikari 오류·잔여 queue key 0. 상세: `docs/PHASE4_LOAD_TEST_TROUBLESHOOTING.md` |
| Phase 5 | VM 관측성·정합성·timeout 보상 재검증 | ✅ VM 기능 gate 완료 / ⛔ 다중 Pod capacity gate 보류 | `develop-0046bd3`: L0/L1 통과, L2에서 booking 6·SOLD 6·available 0 일치, 500 0건, Redis `PENDING` 0. e2-micro 1,000 VU p95 24.4초이므로 GKE에서 재측정. |
| Phase 6 | GKE 사전 인증 100 VU queue baseline | ✅ dev baseline 완료 | enter/READY/exit/삭제 확인 100/100/100/100, API p95 1021.06ms, READY 관측 p95 20.40초, 429/5xx=0. 단일 replica·단기 burst로 최대 capacity나 동시 예매 수치가 아님. |

---

## DevOps / SRE 문서

### Phase 6 GKE·GitOps dev baseline — 2026-10-03 완료

- PR #87 develop 병합 후 실제 앱·echo Argo CD 추적을 develop으로 전환했다.
  revision `6505959`, 두 Application Synced/Healthy, 앱 Pod UID 유지·restart=0, 공개 응답 정상.
  [브랜치 전환 기록](DEPLOYMENT_BRANCHES.md). 전환 시점에는 Phase 7 부하를 실행하지 않았으며 후속 결과는 Phase 7 실행 기록을 따른다.

- `infra/bootstrap/`: 2026-09-20 apply 완료(13 added), bucket 보안 설정 및 후속 plan 변경 없음 확인.
- `infra/modules/network/`, `infra/modules/gke/`, `infra/envs/dev/`: 실제 apply 완료. `virtual-room-dev` / `asia-northeast3-a`, private `e2-standard-2` 노드 1개 Ready, Cloud NAT, Workload Identity, 관리자 /32 API 접근 제한.
- Terraform validate 및 mock plan 테스트 4개 통과. 실제 dev 후속 plan도 변경 없음(exit 0). 생성 중 zone 중복 설정 오류를 보정했으며 결과는 `docs/PHASE6_GKE_DEPLOYMENT.md`에 기록.
- 2026-09-21 Helm echo 배포 및 GCE Ingress 외부 HTTP 검증 완료: Pod 1/1, backend HEALTHY, `http://34.49.101.79/`에서 고정 응답 확인. Chart/dev values 및 재검증 스크립트는 `deploy/`, 상세는 `docs/PHASE6_GKE_DEPLOYMENT.md`.
- 2026-09-21 Argo CD 설치·개인 비공개 repo 읽기 전용 Deploy Key 연결·echo 자동 sync 및 Git revert 복구 검증 완료. 상세: `docs/PHASE6_GITOPS_DEPLOYMENT.md`.
- 예매 앱의 GKE 배포와 Cloud SQL/Memorystore 연결 완료. Argo CD `Synced/Healthy`, 이미지 태그와 Helm values로 rollout/revert 검증.
- Calico NetworkPolicy 실제 적용·차단 검증, Managed Prometheus 앱 지표와 Terraform 대시보드 완료.
- CPU/Hikari/격리 Redis 장애·복구 기록 완료. 생존/의존성 probe를 분리해 Redis 장애 80초 이상에서도 restart=0 확인 후 dev 배포.
- 2026-10-03 사전 인증 100 VU lifecycle 및 삭제 확인 통과. 계정 100개는 7일 보존 정책에 따라 DB에 남기고 JWT 임시 파일·queue session은 정리.
- 완료 범위와 다음 단계: `docs/PHASE6_EXIT_CRITERIA.md`, 수치: `docs/PHASE6_GKE_LOAD_TEST.md`, 정책: `docs/PHASE6_TEST_DATA_POLICY.md`.
- 다음은 [Phase 7 단일 Pod 한계 측정](PHASE7_SINGLE_POD_CAPACITY.md). 단계별 지속 부하·병목·복구를 먼저 기록한 뒤 scheduler·SSE·login limiter 분산화, 2 Pod 검증, HPA 비교 순서로 진행한다. production 승격·MSA 분리·최대 capacity는 Phase 6 완료 범위가 아니다.

| 항목 | 상태 | 비고 |
|------|------|------|
| 운영형 플랫폼 상위 기획 | ✅ 완료 | `docs/PLANNING.md`, GKE MSA + GitOps + AX 장애 대응 워크플로우 |
| GCP DevOps 상위 설계 | ✅ 완료 | `docs/DEVOPS_SPEC.md` |
| VM Baseline Terraform | ✅ 완료 | `infra/vm-baseline/`, 단일 GCE VM + Docker Compose |
| VM Baseline 배포 | ✅ 완료 | GCE `ticketing-vm-baseline-app`, frontend/backend/PostgreSQL/Redis health 확인 |
| VM Baseline 배포 회고 | ✅ 완료 | `docs/VM_BASELINE_DEPLOYMENT_RETROSPECTIVE.md` |
| GitOps 상세 설계 | ✅ 완료 | `docs/GITOPS_SPEC.md` |
| GitHub Actions CI/image build + dev/production VM 배포 MVP | ✅ 완료 | develop→dev VM, main→production VM workflow 분리; Buildx cache + 병렬 image build 최적화; Secret Manager `.env`, health/API smoke gate, dev Postgres-only 및 Postgres+Redis clean reset 옵션, observability 배포 옵션 |
| Phase 1/2 트러블슈팅 리포트 | ✅ 완료 | `docs/PHASE1_PHASE2_TROUBLESHOOTING.md`, `scripts/test/phase1-phase2-gate.sh` |
| Docker image build 트러블슈팅 | ✅ 완료 | `docs/DOCKER_BUILD_TROUBLESHOOTING.md`; 변경 전 baseline 3m07s, 최적화 후 cold/warm cache 측정 슬롯 준비 |
| 관측성 설계 | ✅ 완료 | `docs/OBSERVABILITY_SPEC.md`, `docs/OBSERVABILITY_OPERATIONS.md`; Dev VM 검증과 GKE 관리형 관측성 전환 경계 정의 |
| Metric contract 및 애플리케이션 계측 | ✅ 완료 | `TicketingMetrics`; booking/queue Counter·Gauge 계약과 구현, Prometheus scrape, Grafana dashboard provisioning, alert rule 5개 로컬 runtime 검증 완료. Dev VM 부하 결과는 Phase 5 완료 gate로 별도 기록 |
| Phase 5 Dev VM 부하 검증 | ✅ VM 기능 gate 완료 | `develop-0046bd3`: clean reset, L0/L1, L2, recovery를 완료했다. JWT/queue/seat Redis timeout은 503으로 수렴하고 500은 0건이며 Redis pending key도 0. 1,000 VU p95 24.4초 capacity gate는 GKE에서 재검증한다. |
| 부하 테스트 설계 | ✅ 완료 | `docs/LOAD_TEST_SPEC.md` |
| 로컬 로그 대시보드 | ✅ 완료 | `docker-compose.observability.yml`, `observability/`; Grafana + Loki + Promtail로 `ticketing-*` 컨테이너 로그 수집. Phase 5부터는 부하 검증 시에만 실행 |
| 런북/AIOps 설계 | ✅ 완료 | `docs/RUNBOOK_SPEC.md` |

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

후속 관측 준비: backend 변경 없이 요청 구간·server JVM/GC/Lettuce·VM interval/TCP 진단을 구현했고
실제 5 VU 부하·회복 및 입장 871건 LB 대조를 통과했다. OpenTelemetry/JFR recording은 미적용이다.
[후속 검증 근거](PHASE7_SINGLE_POD_CAPACITY_RESULTS.md)를 따라 1250 VU 원인 조사 후 판정한다.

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
