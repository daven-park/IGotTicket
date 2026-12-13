# 외부 공연 수집 파이프라인 명세 (AGG)

> 2026-11-24 작성. [테스트 정책](TEST_POLICY.md)의 SDD 기준 문서다. 구현 상태는 [PROGRESS](PROGRESS.md)를 따른다.
> 이 문서의 수락 기준과 테스트 이름이 다르면 코드 리뷰에서 반려한다.

## 1. 목적과 범위

국내 티켓 판매 사이트의 공개 공연 목록을 주기적으로 수집해 자체 DB에 저장하고, 출처별로 조회하는 읽기 전용 API를 제공한다.

| 포함 | 제외 |
| --- | --- |
| 출처 enum, 수집기(멜론티켓·YES24), 주기 실행, 분산 락, 저장(upsert), 조회 API, frontend 출처별 조회 화면(10장) | 외부 공연의 예매·좌석·대기열, 상세 페이지 수집 |

**저장 모델 결정 (2026-11-24 사용자 확인):** 기존 `concerts`는 좌석 재고·예매·대기열·Phase 7 부하 경로가 읽는
예매 가능 공연 테이블이다. 외부 공연은 좌석이 없고 예매할 수 없으므로 별도 테이블 `external_concerts`에 저장한다.
`concerts`, 예매, 대기열 코드는 변경하지 않는다.

## 2. 출처와 수집 대상

출처 enum `ConcertSource`: `NOL_TICKET`, `INTERPARK`, `MELON_TICKET`, `YES24`, `INTERNAL`.

| 출처 | 수집기 | 근거 (2026-11-24 확인) |
| --- | --- | --- |
| `MELON_TICKET` | 있음. JSON 목록 API | `ticket.melon.com/robots.txt` 404. 목록 화면은 JS로 `performance/ajax/prodList.json`을 호출 |
| `YES24` | 있음. HTML fragment(Jsoup) | `ticket.yes24.com/robots.txt` 없음(HTML 오류 페이지). 목록 화면은 `New/Genre/Ajax/GenreList_Data.aspx`를 호출 |
| `NOL_TICKET` | **없음** | `tickets.interpark.com`이 NOL(`nol.interpark.com` → `nol.yanolja.com`)로 redirect. robots.txt `User-agent: *` → `Disallow: /` |
| `INTERPARK` | **없음** | 위와 같은 사이트. 사용자 결정으로 enum 값만 유지한다 |
| `INTERNAL` | 해당 없음 | 자체 예매 공연(`concerts`)을 뜻하는 표시용 값. `external_concerts`에 저장하지 않는다 |

robots.txt가 없다는 것은 이용약관 허용을 뜻하지 않는다. robots.txt가 수집을 금지하는 출처는 수집기를 만들지 않는다.
이후 허용으로 바뀌면 이 표를 먼저 갱신한다.

### 이용약관 검토 (2026-11-25 사용자 검토)

| 출처 | 확인한 약관 | 수집 관련 내용 | 결정 |
| --- | --- | --- | --- |
| `MELON_TICKET` | [멜론티켓 이용약관](https://ticket.melon.com/common/ticketAgreement.htm), [멜론 이용약관](https://info.melon.com/terms/web/terms1_1.html)(2026-11-02 시행) | 멜론티켓 제26조 제2항 제2호: 크롤러 등 자동화 수단의 허용되지 않은 이용·불법 데이터 수집 제한, 제3호: 과도한 서버·API 호출 제한, 제13조 제7항: 사전 승낙 없는 정보 복제·송신·배포. 멜론 제17조·제20조 제1항 제2호: 취득 정보의 영리 이용, 사전 승낙 없는 복제·유통·상업적 이용 금지 | **사전 허락(데이터 이용 허락·제휴) 전 활성화 금지** |
| `YES24` | [YES24 서비스 이용약관](https://www.yes24.com/notice/service.aspx) | 본문 확보 실패. 자동 접근 시 접속 제한 화면 확인 | **약관 본문 확보·검토 전 활성화 금지** |

약관 위반 여부와 법률상 위법 여부는 별개이며, 이 표는 법률 의견이 아니다. 데이터베이스 보호([저작권법 제93조](https://www.law.go.kr/LSW/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1025203395))도 함께 검토 대상이다.
요청 간격 조절이나 출처 표시는 수집·재이용 허락을 대신하지 않는다. 따라서 `concert-aggregator.enabled`(`CONCERT_AGGREGATOR_ENABLED`)와
`VITE_ENABLE_EXTERNAL_CONCERTS`는 모든 환경에서 기본값 false를 유지한다. 허락을 받으면 허락 범위(수집 항목, 주기·호출량, 보관 기간, 표시 방식, 포스터 사용)를
이 절에 먼저 기록하고 설정을 바꾼다. 수집기와 화면 코드는 학습·포트폴리오 구현으로 유지하며 실제 사이트 수집은 하지 않는다.

## 3. 수집 필드와 매핑

공통 결과 `ScrapedConcert(source, externalId, title, venue, startDate, endDate, posterUrl, detailUrl)`.

| 필드 | 멜론티켓 (JSON `data[]`) | YES24 (HTML) | 제약 |
| --- | --- | --- | --- |
| externalId | `prodId` | `onclick='jsf_base_GoToPerfDetail(ID)'`의 ID | 필수, 최대 50자 |
| title | `title` | `p.list-b-tit1` | 필수, 공백 제거, 최대 300자 |
| venue | `placeName` | 두 번째 `p.list-b-tit2` | 없으면 null, 최대 200자 |
| startDate / endDate | `periodInfo` | 첫 번째 `p.list-b-tit2` | 4장 기간 규칙 |
| posterUrl | `posterImg`. `/`로 시작하면 `https://cdnticket.melon.co.kr` 접두 | `img[data-src]`. `//`로 시작하면 `https:` 접두 | 없으면 null, 최대 500자 |
| detailUrl | `https://ticket.melon.com/performance/index.htm?prodId={prodId}` | `https://ticket.yes24.com/Perf/{ID}` | 필수, 최대 500자 |

문자열은 앞뒤 공백을 제거하고 빈 문자열은 null로 본다. 접두 붙이기·URL 조립은 공백 제거 **뒤에** 한다. 필수값(externalId, title, detailUrl)이 없거나 길이 제약을 넘는 항목은 잘라내지 않고 건너뛴다.
출처 사이트의 YES24 목록 요청 키는 `genre=15456`(콘서트 전체), 멜론은 `perfGenreCode=GENRE_CON_ALL`이다.

## 4. 기간 규칙

- 형식: `yyyy.MM.dd`, 범위는 `yyyy.MM.dd - yyyy.MM.dd` 또는 `yyyy.MM.dd ~ yyyy.MM.dd` (구분자 앞뒤 공백 허용).
- 단일 날짜는 시작일=종료일이다.
- 형식이 다르거나, 존재하지 않는 날짜이거나, 종료일이 시작일보다 앞서면 그 항목은 건너뛴다.

## 5. 요구사항과 수락 기준

테스트 경로 접두 `backend/src/test/java/com/ticketing/backend/domain/aggregator/`.

| ID | 수락 기준 | 테스트 |
| --- | --- | --- |
| AGG-01 | `ExternalConcert`는 `INTERNAL` 출처로 만들 수 없다(`IllegalArgumentException`). DB도 CHECK로 막는다 | `entity/ExternalConcertTest.create_internalSource_throwsException`, `ExternalConcertApiIntegrationTest.insert_internalSource_rejectedByCheckConstraint` |
| AGG-02 | 수집기가 없는 출처(`NOL_TICKET`, `INTERPARK`) 실행은 외부 요청 없이 `SKIPPED_NO_COLLECTOR` | `service/ConcertAggregationServiceTest.run_sourceWithoutCollector_skips` |
| AGG-03 | 4장 기간 규칙: 범위 2종·단일 날짜 파싱, 잘못된 형식·없는 날짜·역순은 empty | `collector/PerformancePeriodTest.*` |
| AGG-03b | 3장의 공통 정규화: 공백 제거, 빈 값 null, 필수값(detailUrl 포함) 누락·길이 초과·기간 오류 → empty | `collector/ScrapedConcertTest.*` |
| AGG-04 | 멜론 JSON을 3장대로 매핑한다. 필수값 누락·기간 오류 항목은 건너뛴다. ID·포스터 경로의 앞뒤 공백은 URL 조립 전에 제거한다. `result != 0`, `data` 배열 없음, JSON 아님 → `SourceCollectionException` | `collector/MelonTicketParserTest.*` |
| AGG-05 | YES24 HTML을 3장대로 매핑하고 페이지 결과(유효 항목, 불량 포함 원본 항목 수, `#ListTotalCnt` 전체 건수)를 준다. 필수값 누락·기간 오류 항목은 건너뛴다. `#ListTotalCnt`가 없거나 숫자가 아니면 구조 변경으로 `SourceCollectionException` | `collector/Yes24TicketParserTest.*` |
| AGG-06 | YES24 수집기는 1~`maxPages` 페이지를 차례로 요청하고, 원본 항목 0개 페이지이거나 `페이지 × 20 ≥ 전체 건수`이면 멈춘다. 항목이 모두 불량인 중간 페이지에서는 멈추지 않는다. 중간 페이지의 구조 오류는 예외로 전파되어 부분 결과를 저장하지 않는다. 멜론 목록 API는 한 응답에 전체 목록을 주므로(2026-11-24 확인) `maxPages`와 관계없이 1회 요청한다. 모든 요청은 pacer를 먼저 거친다 | `collector/MelonTicketCollectorTest.*`, `collector/Yes24TicketCollectorTest.*` |
| AGG-07 | pacer는 같은 인스턴스의 직전 요청 뒤 `requestInterval`이 지나기 전이면 남은 시간만 기다린다 | `collector/RequestPacerTest.*`, `config/ConcertAggregatorConfigTest.collectors_haveSeparatePacersWithConfiguredInterval` |
| AGG-08 | fetcher는 설정한 User-Agent와 timeout으로 GET한다. 2xx 아님·I/O 오류·timeout(헤더 뒤 본문 읽기 중 포함) → `SourceCollectionException`(응답 본문을 메시지에 넣지 않음) | `collector/JsoupPageFetcherTest.*`, `config/ConcertAggregatorConfigTest.pageFetcher_usesConfiguredUserAgentAndTimeout` |
| AGG-09 | 동기화는 `(source, externalId)` 기준으로 새 항목은 insert, 기존 항목은 필드와 `lastSeenAt`을 갱신한다. 이번 수집에 없는 기존 항목은 삭제하지 않는다. 같은 배치의 중복 externalId는 첫 항목만 쓴다 | `service/ExternalConcertSyncServiceTest.*`, `ExternalConcertApiIntegrationTest.sync_upsertKeepsMissingRows` |
| AGG-10 | 수집 중 예외(사이트 다운·구조 변경)는 해당 출처만 `FAILED`로 끝내고 DB를 바꾸지 않는다. 결과 0건은 구조 변경 의심으로 `FAILED_EMPTY`, DB를 바꾸지 않는다. 출처 설정이 비활성이면 `SKIPPED_DISABLED`. 한 출처가 실패해도 다른 출처 실행은 정상 진행한다 | `service/ConcertAggregationServiceTest.*` |
| AGG-11 | 수집은 Spring 공용 스케줄러(`@Scheduled`, 기본 1 스레드, 대기열 입장 스케줄러가 사용)를 쓰지 않고 수집 전용 스레드 풀(설정된 출처 수만큼, 이름 `concert-aggregation-`)에서 출처별 cron(Asia/Seoul)으로 실행한다. 공용 `TaskScheduler` bean을 추가하지 않는다. `concert-aggregator.enabled=false`(기본)면 스케줄러 bean이 없고, cron `-`인 출처는 등록하지 않는다 | `scheduler/ConcertAggregationSchedulerTest.*`(공용 `TaskScheduler`·`ScheduledExecutorService` bean 부재 포함), `config/ConcertAggregatorPropertiesTest.*` |
| AGG-12 | 출처별 실행은 ShedLock(JDBC) `LockingTaskExecutor`로 락 `concert-aggregation-<SOURCE>`(lockAtMostFor=`lock-at-most-for`, lockAtLeastFor=PT5M)를 잡고 실행한다. 다른 곳이 락을 쥔 동안에는 수집을 호출하지 않고, 해제 뒤에는 호출한다 | `ShedLockIntegrationTest.*`, `scheduler/ConcertAggregationSchedulerTest.*` |
| AGG-13 | `GET /api/external-concerts?source=&page=&size=`는 인증 없이 조회한다. 선택 `startFrom`·`startTo` 시작일 필터는 [UIR-HOME-06](UI_RESTRUCTURE_PLAN.md#p2-홈과-접근-프론트-구현-완료)을 따른다. `startDate` 오름차순, 같으면 id 오름차순. `source` 생략 시 전체. `size`는 1~50. 알 수 없는 출처·`INTERNAL`·범위 밖 page/size → 400. 숫자가 아니거나 int 범위를 넘는 page/size도 400(전역 `MethodArgumentTypeMismatchException` 처리, 다른 API의 같은 형식 오류도 500 대신 400) | `ExternalConcertApiIntegrationTest.*`(응답 전 필드·0이 아닌 페이지 포함), `service/ExternalConcertQueryServiceTest.*` |

AGG-13을 독립 프로세스에서 검증하는 계약은 [GCP MSA 1단계 조회 후보](GCP_CONCERT_CATALOG_SPEC.md)를 따른다.

## 6. 스케줄과 설정

`concert-aggregator` 접두. 비밀값은 없다. 운영 값은 환경변수로 덮어쓴다.

| 키 | 기본값 | 의미 |
| --- | --- | --- |
| `enabled` (`CONCERT_AGGREGATOR_ENABLED`) | `false` | 수집 스케줄러 생성 여부 |
| `user-agent` | `VirtualRoomConcertAggregator/1.0` | 요청 User-Agent |
| `timeout` | `10s` | 연결·읽기 timeout |
| `request-interval` | `3s` | 같은 출처 요청 사이 최소 간격 |
| `lock-at-most-for` | `PT10M` | 락 최대 보유 시간(Pod 중단 대비). 고정 최소 보유 `PT5M`보다 짧으면 기동 실패(AGG-11, `ConcertAggregatorPropertiesTest`) |
| (고정) lockAtLeastFor | `PT5M` | 모든 Pod가 같은 cron에 깨어나므로, 빨리 끝난 실행 직후 시계가 조금 늦은 Pod가 다시 실행하지 않도록 최소 보유 |
| `sources.<SOURCE>.enabled` | 멜론·YES24 `true` | 출처별 실행 여부 |
| `sources.<SOURCE>.cron` | 멜론 `0 0 */6 * * *`, YES24 `0 30 */6 * * *` | 출처별 주기(Asia/Seoul) |
| `sources.<SOURCE>.max-pages` | `3` | 1회 실행의 최대 목록 페이지(YES24만 사용) |

1회 실행당 멜론은 1회, YES24는 최대 3회 요청한다. 서로 다른 출처는 30분 차이로 실행한다.

## 7. 에러 처리 계약

| 상황 | 결과 | DB | 로그 |
| --- | --- | --- | --- |
| 연결 실패·timeout·non-2xx | `FAILED` | 변경 없음 | WARN: 출처, 결과, 예외 분류(클래스명). 본문·URL 쿼리 원문 미기록 |
| JSON/HTML 구조 불일치(YES24 `#ListTotalCnt` 없음 포함, 중간 페이지 포함) | `FAILED` | 변경 없음 | WARN, 위와 같음 |
| 결과 0건 | `FAILED_EMPTY` | 변경 없음 | WARN |
| 일부 항목 불량 | 나머지 저장, `SUCCESS` | upsert | INFO: 수집·insert·update 건수 |
| 다른 Pod가 락 보유 | 실행 안 함 | 변경 없음 | ShedLock 기본 동작 |

한 출처의 실패는 다른 출처 실행에 영향을 주지 않는다(출처별 독립 스케줄과 락). 수집 전용 스레드 풀을 쓰므로 느린 사이트가 대기열 입장 스케줄러를 막지 않는다.

## 8. 다중 Pod 안전성

ShedLock은 같은 출처 수집의 중복 실행만 막는다. [AGENTS](../AGENTS.md#상태와-권한)의 다중 Pod 안전성 gate를 통과한 것이 아니며
이 기능을 근거로 backend replica 증가나 HPA 확장을 하지 않는다. 기존 `QueueAdmissionScheduler`는 이 락을 쓰지 않는다.

## 9. 검증 상태

| 항목 | 상태 |
| --- | --- |
| 스펙·테스트·구현 커밋 순서 | 브랜치 `feature/concert-aggregator` |
| red/green 실행 | red는 CI 미실행(develop 충돌로 PR CI 미시작). green: PR #163 CI run 45378273028(`4cc00e3`) backend `check` 통과. 1차 run 45377514741의 ShedLock 테스트 1건 실패는 테스트 정리 문제로 수정 |
| 커버리지(라인·분기, diff) | aggregator 라인 350/350·분기 134/134, diff-cover 100%. [독립 검증](evidence/concert-aggregator-independent-20261124/README.md) gate 1~6 PASS(새 AWS 서버 `clean check` 448건 통과, 2026-11-24) |
| frontend AGG-14~19 | 최초 red: run 45411655434(`96da696`) 새 테스트 파일 4개·10건 실패; 최초 green: run 45412775848(`9e83418`) 253건 통과, 변경 줄 154/154·분기 46/46. 2026-11-25 독립 검토 후 보완 red: [45521253145](https://github.com/daven-park/virtual_room_test/actions/runs/45521253145)(`61af896`) 271건 중 8건 실패, 실패 파일 `ExternalConcerts.test.tsx`; green: [45521969015](https://github.com/daven-park/virtual_room_test/actions/runs/45521969015)(`09a2cf6`) 271/271 통과. PR 변경 라인 166/166·분기 48/48(모두 100%, 기준 95%), `ExternalConcerts.tsx` 라인 153/153·분기 44/44. 최초 독립 검토의 개별 실행 원본 미보존 한계는 아래와 같이 유지 |
| 실제 사이트 응답 대조 | 2026-11-24 목록 응답 1회 구조 확인. fixture는 그 구조를 따른 합성 데이터 |

2026-11-25 frontend 보완은 명세 `6fde120` → 테스트 `61af896` → 페이지 표시 수정 `6c884d4` → 포스터 방어 `09a2cf6` 순서다.
red의 8건 실패는 CI 요약에서 확인했다. 소스로 예상한 실패는 AGG-17 로딩·실패 중 페이지 표시,
AGG-18 page > 0 재시도 중 표시, AGG-15 비허용 포스터 5종과 이미지 로딩 실패 1건이다.
기존 CI는 개별 테스트명·실패 원인을 보존하지 않으므로 이 이름별 대응은 정적 추론이며 실행 원본 확인으로 기록하지 않는다.
AGG-19 on/off route는 구현 변경 없이 red 단계부터 기존 예매 4건과 합쳐 E2E 6건 통과했다.
늦은 resolve/reject와 출처 탭·전체 복귀·query 직렬화는 기존 행동을 고정하는 특성 테스트로 추가했다.
API 구현은 Axios가 전체 조회의 undefined source를 실제 query에서 생략하므로 변경하지 않았다.
green PR CI는 frontend 테스트·baseline/diff gate·앱/이미지 빌드, UX browser journeys 6건,
backend 테스트·coverage gate·이미지 빌드를 모두 통과했다. 저장소 검사 run `45521968971`의 documents·secrets·
phase7-runner·aws-candidate·infrastructure·aws-demo-operations와 GitGuardian도 통과했다.
이번 검증은 승인된 GitHub PR CI에서만 실행했으며 로컬 테스트·빌드·mock 서버와 클라우드 자원 생성은 하지 않았다.
측정 base는 `72b2818e0a0568780f18999984db00ee8cb86e53`이며 frontend 모듈은 라인 3907/4878·분기 1144/1187로 baseline 비하락을 통과했다.
당시 PR CI에서는 모듈 전체 라인 95%를 달성하지 못했고 개별 실행 증거 형식은 기존과 같았다.

### 개별 테스트 증거 재실행 (2026-11-25)

[CI 증거 보관 PR #164](https://github.com/daven-park/virtual_room_test/pull/164)의 `ff8b183`을
PR #163의 원래 red `61af896`과 최신 검증 대상 `3825b05`에 각각 적용했다.
실행기 충돌은 예매와 외부 공연 E2E 두 파일을 모두 실행하도록 풀었다. 앱 소스와 테스트 본문은
해당 원래 커밋과 동일하다. 원격 수동 실행에서 이미지 게시와 배포를 끄고 검증했다.

| 실행 | frontend 단위·컴포넌트 | UX E2E |
| --- | --- | --- |
| [red 재실행](https://github.com/daven-park/virtual_room_test/actions/runs/45572371482) (`8c28a07`) | 263/271 통과, 8건 실패. 페이지 표시·재시도 2건, 비허용 포스터 5건, 이미지 오류 대체 표시 1건 | 외부 공연 플래그 on/off 2건과 예매 4건 각각 첫 Chromium 시도 통과 |
| [green 재실행](https://github.com/daven-park/virtual_room_test/actions/runs/45572383826) (`6e14e72`) | 271/271 통과 | 같은 6건 각각 첫 Chromium 시도 통과 |

`frontend-coverage`의 테스트 집계와 테스트별 JSON, `ux-test-evidence`의 경로·제목·상태를
원래 테스트 소스 및 각 CI job 판정과 대조했다. 최초 독립 재검증에서 미확인이었던 개별 E2E 결과와
red/green 테스트 식별자를 재실행 근거로 확인했다. 최초 실행의 개별 증거 미보존 이력은 그대로 남는다.
Green LCOV에서 변경 라인·분기를 다시 계산해 보완분 16/16·7/7, 전체 PR 166/166·48/48을 확인했다.
이때 사용한 Vitest 기본 reporter는 구조화된 오류 이름이 없어 red 8건을 모두 `OTHER`로 분류했다.
오류 메시지·stack은 저장하지 않는다.

PR #164의 후속 reporter `69521ef`로 실행한 [red](https://github.com/daven-park/virtual_room_test/actions/runs/45572910519)
(`265abf9`)에서도 같은 8건이 실패하고 E2E 6건이 각각 통과했다. 포스터 6건은 `ASSERTION`,
페이지 표시 2건은 `OTHER`로 기록됐다. 비허용 포스터 5건의 입력값은 제목에서 제거됐으며
동일 파일의 `case_index`로 각 실패를 구분했다.
[후속 green](https://github.com/daven-park/virtual_room_test/actions/runs/45572923662) (`6ef2d5f`)은
frontend 271건과 E2E 6건의 개별 통과를 확인했다. 두 재실행 모두 Vitest 매개변수 제목 105개를 대체했다.

## 10. Frontend 출처별 조회 화면 (AGG-14~19)

외부 공연 모아보기는 읽기 전용 화면 `/concerts`("다른 예매처 공연")다. 예매는 각 사이트에서 하며
화면에 "외부 예매처 정보이며 예매는 각 사이트에서 진행됩니다"를 표시한다. 수집이 기본 비활성이므로 화면도 feature flag 뒤에 둔다.
테스트 경로 접두 `frontend/src/`.

| ID | 수락 기준 | 테스트 |
| --- | --- | --- |
| AGG-14 | `getExternalConcerts({ source, page, size })`는 `GET /api/external-concerts`에 `source`(전체면 실제 query에서도 생략)·`page`·`size`를 보내고 `data`를 돌려준다. 실패는 호출자에게 전파한다 | `api/externalConcert.test.ts`: `출처·페이지·크기를 보내고 data를 돌려준다`, `전체 조회는 실제 query에서 source를 생략한다`, `요청 실패는 호출자에게 전파한다` |
| AGG-15 | 공연마다 출처 이름(멜론티켓·YES24·NOL티켓·인터파크), 제목, 장소(없으면 "장소 미정"), 기간(같은 날이면 한 날짜, 아니면 `yyyy.MM.dd ~ yyyy.MM.dd`)을 보인다. 포스터는 `http(s)` URL만 img로 렌더링하며 null·빈 값·다른 scheme·상대 URL 또는 이미지 로딩 실패 시 "포스터 없음"으로 대체한다. "예매처에서 보기"는 `http(s)` 주소일 때만 새 창(`target=_blank`, `rel="noopener noreferrer"`) 링크로 만들고, 그 밖의 주소는 링크를 만들지 않는다 | `pages/ExternalConcerts.test.tsx`: `출처·제목·장소·기간·포스터와 새 창 예매처 링크를 보인다`, `단일 날짜·장소 없음·포스터 없음을 표시하고 출처 이름을 바꿔 보인다`, `http(s)가 아닌 주소 %s에는 링크를 만들지 않는다`, `허용하지 않는 포스터 %s는 대체 표시한다`, `http(s) 포스터 %s를 표시한다`, `이미지 로딩 실패는 포스터 없음으로 대체한다` |
| AGG-16 | 출처 탭 각각은 MELON_TICKET·YES24·NOL_TICKET·INTERPARK로 page 0을 요청하고 전체 복귀는 source 없이 page 0을 요청한다. 선택한 탭은 `aria-pressed=true`. 이전 요청의 늦은 성공·실패는 최신 결과·오류·페이지 수를 덮어쓰지 않는다 | `pages/ExternalConcerts.test.tsx`: `처음에는 전체를 조회하고, 탭을 고르면 그 출처로 첫 페이지부터 다시 조회한다`, `%s 선택과 전체 복귀는 첫 페이지를 요청한다`, `먼저 보낸 요청이 늦게 도착해도 마지막으로 고른 출처의 결과만 보인다`, `이전 요청이 늦게 실패해도 최신 결과를 유지한다`; `api/externalConcert.test.ts`: `전체 조회는 실제 query에서 source를 생략한다` |
| AGG-17 | 한 페이지 20건. "이전"은 첫 페이지에서, "다음"은 마지막 페이지에서 비활성이며 누르면 해당 페이지를 조회한다. `현재/전체` 페이지를 보인다. 다음 페이지 로딩·실패·재시도 중에는 마지막으로 확인한 전체 페이지 수를 유지한다. 로딩 중 양쪽 이동을 막고 실패 후에는 유지한 페이지 수에 따라 이동을 허용한다. 출처 변경 시 page 0·전체 1로 초기화한다 | `pages/ExternalConcerts.test.tsx`: `첫 페이지와 마지막 페이지에서 이동 버튼을 막고 현재/전체 페이지를 보인다`, `다음 페이지 로딩과 실패에도 마지막 전체 페이지 수를 유지한다`, `출처 변경 시 이전 출처의 전체 페이지 수를 초기화한다` |
| AGG-18 | 조회 중 "불러오는 중", 결과 0건 "수집된 공연이 없습니다", 실패 "공연을 불러오지 못했습니다"와 "다시 시도"를 보인다. 재시도는 page > 0에서도 같은 출처·페이지·크기를 유지한다. 늦은 이전 요청 실패가 최신 성공 화면을 오류로 바꾸지 않는다 | `pages/ExternalConcerts.test.tsx`: `조회 중에는 불러오는 중을 보인다`, `실패하면 안내와 다시 시도를 보이고, 다시 시도는 같은 조건으로 조회한다`, `0이 아닌 페이지의 재시도는 출처와 페이지를 유지한다`, `이전 요청이 늦게 실패해도 최신 결과를 유지한다` |
| AGG-19 | `VITE_ENABLE_EXTERNAL_CONCERTS`가 문자열 `true`일 때만 외부 공연을 보인다. 2026-12-12부터 진입점은 로그인 사용자의 `/concerts`다([UIR-HOME-02~04](UI_RESTRUCTURE_PLAN.md#p2-홈과-접근-프론트-구현-완료)). `/external-concerts`는 `/concerts`로 이동하고, 비로그인은 로그인으로 간다. flag off면 "준비 중"이며 외부 공연 API를 호출하지 않고, flag on이면 목록과 5일 캐러셀을 조회한다. 주 메뉴의 "콘서트"로 진입한다. 사용자 메뉴에는 "다른 예매처" 링크가 없다. 기본값 false | `config/features.test.ts`: `AGG-19 activates the external concert screen only with the literal true`, `does not activate nonliteral value %s`; `components/Layout.test.tsx`: `AGG-19 external concert entry > keeps the concert entry in the main menu when the external flag is on`; [`frontend/e2e/external-concerts.spec.ts`](../frontend/e2e/external-concerts.spec.ts): `UIR-HOME-02 guest: /concerts 진입은 로그인으로 보낸다`, `UIR-HOME-03 flag off: 로그인 사용자의 /concerts는 준비 중이며 API를 호출하지 않는다`, `UIR-HOME-04 flag on: 로그인 사용자의 /external-concerts 진입은 /concerts 목록과 캐러셀을 조회한다` |

AGG-19 E2E는 기존 PR CI의 UX browser journeys에서 예매 E2E와 함께 실행한다. Playwright의 5173 Vite 서버는
`VITE_ENABLE_EXTERNAL_CONCERTS=false`, 5174 서버는 `true`로 기동하여 실제 `import.meta.env`와 route 조립을 검증한다.
브라우저 런타임에서 플래그를 덮어쓰지 않으며 API만 Playwright routing으로 대체한다.
