# 독립 에이전트의 백엔드 검증

사용자 요청에 따라 테스트 작성에 참여하지 않은 `independent_coverage_verifier`가 별도 집계 코드와
새 AWS 서버로 실제 재실행했다. 최종 판정은 **PASS**이며 알려진 blocking 지적은 남지 않았다.
[원래 검증 근거](../backend-test-coverage-20261117/README.md), [고정 수치와 실행 기록](summary.json),
[현재 계약과 검증 역할](../../BACKEND_TEST_COVERAGE.md)을 함께 확인한다.

## 역할과 판정

구현자는 source 전송과 AWS 자원 수명을 관리했다. 독립 검증자는 직접 XML을 집계하고
실제 assertion, production 분모, source 해시와 AWS SSM 원본 결과를 대조했다.
기존 구현자의 결과 집계기는 재사용하지 않았다.
[독립 실행기](../../../scripts/test/verify-backend-coverage-independent.py)의 SHA-256은
`a651d9abd988f64d1b742efa17f6531fd23fffa3a2563a466c940aca2de972e4`로 실행된 파일과 일치한다.

| 실행 | 소스 | 테스트 | 실패 | 오류 | skip | Gradle exit | 판정 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| independent1 | cdd13d8 | 258 | 0 | 0 | 0 | 0 | 이전 커버리지 수치의 독립 재현 PASS, 동작 검토에서는 별도 계약 누락 발견 |
| regression1 | 21924b6 | 2 | 2 | 0 | 0 | 1 | 기존 코드의 snapshot query JWT 허용 재현 FAIL |
| independent2 | ad24933 | 260 | 0 | 0 | 0 | 0 | 수정 후 증거 gate와 동작 검토 gate PASS |
| source canary | ad24933 | 실행 안 함 | 해당 없음 | 해당 없음 | 해당 없음 | 실행 안 함 | 잘못된 source 해시를 검증기가 FAIL로 거부 |

독립 실행은 `--no-build-cache --rerun-tasks clean check`로 수행했다.
최종 clean, test, report, coverage verification, check는 모두 실제 실행됐으며 UP-TO-DATE나 cache 결과가 아니다.
첫 서버의 clean UP-TO-DATE는 지울 build가 없어서 생긴 것이고 첫 test와 report, gate는 실제 실행됐다.
42개 JUnit suite 헤더와 개별 testcase 260개를 대조했고 중복 식별자, 실패, 오류, skip이 없었다.
JaCoCo session 1개도 해당 실행 시각 안에 시작되고 종료됐다.
source 해시가 다르면 Gradle을 실행하지 않고 FAIL하는 canary도 실제 확인했다.

## 발견과 수정

독립 검토에서 [#139](https://github.com/daven-park/virtual_room_test/issues/139)를 발견했다.
기존 JWT 필터가 SSE 이외의 `/api/queue/status/{uuid}/snapshot`에도 query access JWT를 허용했다.
유효한 JWT는 필요하므로 무인증 접근으로 해석하지 않는다. SSE 경로만 예외로 허용하는 문서 계약 위반이다.

production을 바꾸기 전에 단위와 실제 HTTP 회귀 2개를 추가했다. 원래 코드에서 둘 다 실패했고
HTTP는 expected 401, actual 200이었다. 수정은 GET status 아래의 비어 있지 않은 단일 path segment에만
query JWT를 허용하고 snapshot, 다른 하위 경로, 빈 경로를 거부한다.
기존 SSE query JWT와 snapshot Bearer 인증도 최종 260개에 포함해 검증했다.
코드는 아직 병합하거나 배포하지 않았으므로 이슈를 조기에 닫지 않았다.

## 최종 소스와 측정

- 코드 commit: `ad249333f2520df2b32f6865d0c92e6207bfa429`.
- backend tree: `88e01a051ee90058ea57f431baa9c1b5d7e03cde`.
- backend 157개 파일의 path, NUL, content, NUL을 정렬하여 독립 계산한 SHA-256:
  `3be29f08f2de2f76fa0240bfb0c8aa320b68e929296f19a38e4205c156d8643a`.
- production Java 소스 95/95개가 XML에 포함됐다. 사용자 지정 coverage 제외는 없다.
- 전체 줄 1501/1625 = 92.4%, 분기 380/463 = 82.1%로 목표를 통과했다.
- Lua, SQL 본문의 직접 coverage나 모든 입력 조합 검증 완료를 뜻하지 않는다.
  관련 Redis, PostgreSQL 동작의 실제 통합 assertion은 별도로 존재한다.

## 보안과 자원 정리

사용자 승인 범위의 AWS `c7i-flex.large` 1개, JDK 21, Docker와 소유한 Testcontainers만 사용했다.
Mac은 편집, 정적 검사와 원격 제어만 수행했다. raw stdout, stderr는 메모리에서 고정 필드만 추출했고
원시 JUnit XML과 HTML은 추출 후 삭제했다. 컨테이너 0개를 확인했다.
source와 수치로 된 최종 JaCoCo 보고서만 SHA-256 대조 후 ignored build 경로에 회수했다.
이전 보고서는 별도 ignored 디렉터리에 보존했다.

임시 EC2의 terminated 상태와 소유 EBS의 InvalidVolume.NotFound를 직접 확인했다.
기존 앱 서버, 보안 그룹, 역할과 다른 AWS 리소스는 변경하지 않았다.
실제 GitHub Actions 실행, 이미지 게시, 병합, 배포, 서비스 부하는 수행하지 않았다.
