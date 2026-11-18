# 백엔드 테스트와 커버리지

## 범위와 현재 상태

기준은 2026-11-17 조회한 `origin/develop`, `998698006a08ca4ba11beb804cb9c44f5d3122fa`다.
이전 소스 감사의 JUnit 22개 클래스, 105개 테스트 메서드는 실행 커버리지 수치가 아니다.
이번 변경은 기존 기능의 누락 회귀 테스트와 커버리지 측정, CI gate를 추가한다.

2026-11-17 AWS 임시 검증 서버에서 전체 테스트 260개, 실패 0개, 오류 0개, skip 0개와
`check`의 커버리지 gate를 통과했다. 전체 줄 커버리지 92.4%, 분기 커버리지 82.1%다.
검증 소스는 `ad249333f2520df2b32f6865d0c92e6207bfa429`이며, 이후 결과 문서 변경과 구분한다.
[최초 실행과 정리 근거](evidence/backend-test-coverage-20261117/README.md)는 보존하며,
[독립 검증과 계약 누락 수정](evidence/backend-test-coverage-independent-20261117/README.md)에 최종 재실행을 기록한다.
임시 서버와 소유 디스크 삭제를 확인했다. Mac에서 테스트나 빌드는 실행하지 않았다.

## STAB-01 저장소 측정의 순서 독립 회귀

2026-11-18 develop push run44261308040에서 `Phase7GcStream.repositoryBytes()`의 일반 파일 분기가
순회 순서에 따라 빠져 분기379/463으로 baseline380/463을 충족하지 못했다. 기존 symlink 거부 테스트는 보존한다.
`Phase7NumericContractTest.STAB_01_regularRepositoryBytesCountsFilesWithoutDependingOnWalkOrder`는
symlink가 없는 전용 임시 디렉터리에 일반 파일 2개와 하위 디렉터리를 만들고 정확한 byte 합계,
`Failure.NONE`, 파일과 디렉터리 보존을 독립 검증해야 한다. 파일 생성/순회 순서를 가정하지 않는다.
production 코드, 측정 분모와 coverage threshold를 변경하지 않는다. 기존 실패를 지우지 않고 후속 CI 수치와 비교한다.

## 실제 측정 결과

| 영역 | 줄 covered/total | 줄 커버리지 | 분기 covered/total | 분기 커버리지 |
| --- | ---: | ---: | ---: | ---: |
| 인증 | 81/83 | 97.6% | 23/26 | 88.5% |
| 사용자 | 36/36 | 100.0% | 8/8 | 100.0% |
| 공연, 좌석 | 188/188 | 100.0% | 31/32 | 96.9% |
| 예매 | 181/182 | 99.5% | 37/38 | 97.4% |
| 대기열 | 431/487 | 88.5% | 114/149 | 76.5% |
| 문의 Entity | 11/11 | 100.0% | 0/0 | 해당 없음 |
| 공통 | 572/635 | 90.1% | 167/210 | 79.5% |
| 전체 production Java 클래스 | 1501/1625 | 92.4% | 380/463 | 82.1% |

전체 합계에는 애플리케이션 진입점의 줄 1/3도 포함한다. 관리자 API는 미구현이므로 도메인 커버리지로 표시하지 않는다.
문의 Entity 100%는 문의 API 구현 완료를 뜻하지 않는다. 이 수치는 JaCoCo의 Java bytecode 측정이며
Lua, SQL, Flyway 본문의 직접 분기 커버리지는 아니다. Redis와 PostgreSQL 동작은 별도 통합 assertion으로 검증한다.

남은 미검증 코드는 실제 JFR stream 시작과 이벤트 처리, 일부 numeric 설정과 Netty 위임,
대기열 scheduler 정리와 실패 분기, 애플리케이션 main 진입점 등이다. 100% 달성이나
모든 장애와 다중 Pod 경쟁 검증 완료를 의미하지 않는다.

## 목표와 측정 계약

아래 80%/60%는 이번 측정에 사용한 기존 실행 gate다. 이후 develop에 합쳐진
[테스트 정책](TEST_POLICY.md)의 95% 목표와 baseline 비하락, diff coverage 95% gate는
별도 후속 작업이며 현재 달성 또는 구현 완료로 기록하지 않는다.

- 전체 production 클래스의 줄 커버리지 80% 이상, 분기 커버리지 60% 이상을 목표로 한다.
- [Gradle 설정](../backend/build.gradle)의 `jacocoTestCoverageVerification`이 목표 미달을 실패로 처리한다.
  `check`와 PR CI에 연결하며 기준을 낮춰 실행 실패를 숨기지 않는다.
- JaCoCo 보고서에서 DTO, Entity, config, diagnostics 등 production 클래스를 수동 제외하지 않는다.
  도메인별 수치는 관측값이며 전체 합계 gate와 구분한다.
- JaCoCo 버전은 0.8.16으로 고정한다. 설정 근거는
  [Gradle JaCoCo 안내](https://docs.gradle.org/current/userguide/jacoco_plugin.html)와
  [JaCoCo 변경 기록](https://www.jacoco.org/jacoco/trunk/doc/changes.html)을 따른다.
- API마다 HTTP assertion이 있다는 사실은 모든 입력, 권한, 실패, 병렬 경로가 검증됐다는 뜻이 아니다.
  테스트 개수도 실행 횟수나 커버리지 비율을 대신하지 않는다.

## 보완하는 동작

현재 소스에는 JUnit 테스트 클래스 42개, `@Test` 메서드 250개, 매개변수 테스트 메서드 1개가 있다.
기존 대비 `@Test` 145개와 매개변수 테스트 1개를 추가했다. 매개변수 테스트의 실제 실행 건수는
별도로 집계한다. 아래 개수는 소스 소속 기준이며 다른 도메인에서 실행한 간접 검증을 중복 합산하지 않는다.

| 영역 | 기존 @Test | 현재 @Test |
| --- | ---: | ---: |
| 인증 | 2 | 31 |
| 사용자 | 0 | 14 |
| 공연, 좌석 | 8 | 19 |
| 예매 | 12 | 42 |
| 대기열 | 53 | 76 |
| 문의 Entity | 0 | 2 |
| 공통 | 29 | 65 |
| 애플리케이션 진입점 | 1 | 1 |

공통 예외 HTTP 계약의 매개변수 테스트 1개는 위 `@Test` 개수와 별도다.

| 영역 | 회귀 테스트 범위 |
| --- | --- |
| 인증, 사용자 | 가입, 로그인, 갱신, 로그아웃, 토큰 폐기, 로그인 제한, 내 정보 조회와 변경, 입력과 인증 실패 |
| 공연, 좌석 | 공개 조회, 검색과 페이지, 생성과 정상 수정, 삭제, 관리자 권한, 좌석 계획과 입력 검증 |
| 예매 | 사용자별 목록 격리, 취소 권한과 멱등성, 선점과 DB 실패 보상, 동일 좌석과 동일 예매의 경쟁 |
| 대기열 | 교체와 인계 HTTP 계약, 소유권과 claim 충돌, Redis 실패, 동일 사용자 입장과 token claim 경쟁, scheduler rate window |
| 문의 | 현재 구현된 Entity의 초기 상태와 답변 전환. 미구현 API는 테스트 완료로 분류하지 않음 |
| 공통 | JWT 인증과 토큰 종류, CORS와 인가, 예외 HTTP 응답, 진단 버퍼와 출력 실패 |

기존 Phase 7 VM probe와 부하 스크립트는 JUnit JaCoCo 실행 데이터에 자동 합산하지 않는다.
특히 실제 JFR stream 시작과 장시간 물리 저장 한도 검증은 전용 VM probe 범위로 남는다.

## 독립 검증 에이전트

2026-11-17 사용자 요청에 따라 테스트 작성자와 분리된 검증 역할을 구성했다.
검증자는 `independent_coverage_verifier`이며 production 코드나 테스트를 수정하지 않고 결과를 먼저 판정한다.

| 검증 항목 | 확인 방법 | 실패 또는 미확인 조건 |
| --- | --- | --- |
| 실행 소스 | commit, backend tree, archive SHA와 원격 확인값 대조 | 소스 불일치, dirty 또는 미검토 파일 혼입 |
| 실제 테스트 | 새 AWS 검증 서버에서 독립 실행기로 `clean check`, JUnit suite와 testcase 수 대조 | 실행 실패, skip, 수 불일치, 결과 없음 |
| 측정 분모 | compiled production 클래스와 JaCoCo class, report counter 직접 비교 | 임의 제외, 낡은 execution data, 분모 축소 |
| 목표 달성 | 보고서 counter로 줄과 분기 비율을 독립 계산하고 Gradle exit 대조 | 기준 미달, test 실패를 wrapper 성공으로 바꿈 |
| 테스트 의미 | 핵심 성공, 실패, 소유권, 병렬 경로의 assertion을 실제 코드와 대조 | assertion 없는 호출, mock만으로 실제 경로 검증을 주장 |
| 보안과 정리 | 고정 수치와 소스 위치만 보존, 임시 서버와 디스크 삭제 확인 | 비밀값 출력, 원시 테스트 로그 보관, 소유 자원 정리 미완료 |

증거 gate와 동작 검토 gate를 분리한다. 수치 재현이 PASS여도 실제 계약 결함이 남아 있으면 전체 독립 검증을 PASS로 보고하지 않는다.
검증자는 구현자의 PASS 결론이나 기존 집계 도구에 의존하지 않고 원본 XML의 counter를 직접 계산한다.
기존 보고서 읽기와 새 실행 재현은 구분해 기록한다. 추가 원격 실행은 기존 사용자 승인 범위에서 수행하고,
다른 자원 생성이나 실제 서비스 부하가 필요하면 그 범위를 먼저 확인한다.
Mac에서 테스트와 빌드는 수행하지 않는다.

별도 실행기 [독립 clean check 검증 도구](../scripts/test/verify-backend-coverage-independent.py)를 보존한다.
원격의 검토된 source에 대해 소스 해시를 대조하고, cache를 사용하지 않은 clean check와 JUnit, JaCoCo의 교차 대조를 수행한다.
이 도구가 출력하는 wrapper 성공과 내부 Gradle exit, 최종 verdict는 구분한다. 잘못된 source 해시를 주면 Gradle을 실행하지 않고 FAIL한다.

역할 지시 예시는 다음과 같다.

```text
당신은 테스트 구현에 참여하지 않은 독립 검증자다.
SECURITY와 실행 위치 정책을 적용하고 실제 코드, 테스트, Gradle 설정과 원격 실행 근거를 읽는다.
새 검증 환경에서 clean check를 실행하고 JUnit suite와 testcase 수, 실패와 skip, Gradle exit를 대조한다.
JaCoCo의 전체 production 분모와 counter를 직접 계산하고 목표 달성 주장을 검증한다.
테스트의 핵심 assertion과 남은 미검증 경로를 확인한다.
production과 테스트를 수정하지 말고 PASS, FAIL, 검증 불가를 구분해 근거와 함께 보고한다.
```

## 실행과 결과 확인

[현재 실행 위치 정책](../AGENTS.md)에 따라 AWS 원격 환경을 사용한다.
Testcontainers는 소유한 임시 PostgreSQL, Redis만 사용한다.
PR CI의 GitHub hosted runner도 동일한 검사 명령을 사용한다.
IAM, VM scope, 로컬 cloud credentials를 변경하거나 복사하지 않는다.

```sh
./backend/gradlew -p backend clean check
python3 scripts/test/backend-coverage-summary.py \
  backend/build/reports/jacoco/test/jacocoTestReport.xml
```

- HTML: `backend/build/reports/jacoco/test/html/index.html`
- XML: `backend/build/reports/jacoco/test/jacocoTestReport.xml`
- [도메인 집계 도구](../scripts/test/backend-coverage-summary.py)는 covered/total과 비율만 출력한다.
- [PR CI](../.github/workflows/pr-ci.yml)는 `check`를 실행하고 도메인별 표를 job summary에 남긴다.
  source와 수치로 구성된 JaCoCo 보고서만 `backend-coverage` artifact로 7일 보관한다.
  원시 JUnit stdout, stderr, 테스트 응답과 토큰은 artifact에 포함하지 않는다.
- 실패한 테스트 뒤 생성된 보고서는 일부 실행의 측정값일 수 있다. artifact 존재만으로 PASS를 기록하지 않는다.
- 최종 판정에는 동일 head의 실행 exit, 테스트 실패와 skip 수, coverage gate 결과가 모두 필요하다.
  측정 결과가 없으면 UNKNOWN으로 남긴다.

빌드 산출물과 coverage execution data는 Git에 넣지 않는다. 검사와 결과 기록은
[보안 규칙](../SECURITY.md), [저장소 검사](REPOSITORY_CHECKS.md)를 따른다.
