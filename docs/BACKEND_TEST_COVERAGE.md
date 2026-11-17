# 백엔드 테스트와 커버리지

## 범위와 현재 상태

기준은 2026-11-17 조회한 `origin/develop`, `998698006a08ca4ba11beb804cb9c44f5d3122fa`다.
이전 소스 감사의 JUnit 22개 클래스, 105개 테스트 메서드는 실행 커버리지 수치가 아니다.
이번 변경은 기존 기능의 누락 회귀 테스트와 커버리지 측정, CI gate를 추가한다.

현재 누락 테스트 작성과 정적 교차 검토를 완료했으며 원격 실행은 대기 중이다.
기존 `ticketing-k6-load` VM 조회는 프로젝트 결제 비활성화 오류로 실패했고,
사용자는 GCP 종료와 AWS 사용을 확인했다. 기존 AWS 앱 서버는 가용 메모리가 약 1GB이고
Java 빌드 도구가 없어 검증 대상으로 사용하지 않았다. 사용자가 별도 임시 검증 서버 생성을
승인했지만 현재 AWS 프로필의 EC2 생성 권한과 기존 역할의 PassRole 권한 부족으로 생성은 실패했다.
AWS IAM 정책은 사용자가 추가할 예정이며 현재 실제 서버 생성이나 테스트 실행은 완료하지 않았다.
Mac에서 테스트나 빌드로 대체하지 않았다.
현재 head의 전체 테스트와 커버리지 gate가 통과하기 전에는 목표 달성으로 기록하지 않는다.

## 목표와 측정 계약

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

현재 소스에는 JUnit 테스트 클래스 42개, `@Test` 메서드 248개, 매개변수 테스트 메서드 1개가 있다.
기존 대비 `@Test` 143개와 매개변수 테스트 1개를 추가했다. 매개변수 테스트의 실제 실행 건수는
별도로 집계한다. 아래 개수는 소스 소속 기준이며 다른 도메인에서 실행한 간접 검증을 중복 합산하지 않는다.

| 영역 | 기존 @Test | 현재 @Test |
| --- | ---: | ---: |
| 인증 | 2 | 31 |
| 사용자 | 0 | 14 |
| 공연, 좌석 | 8 | 19 |
| 예매 | 12 | 42 |
| 대기열 | 53 | 75 |
| 문의 Entity | 0 | 2 |
| 공통 | 29 | 64 |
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
