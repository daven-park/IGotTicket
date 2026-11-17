# 백엔드 테스트와 커버리지 AWS 검증

2026-11-17 최신 develop 기준 누락 테스트와 JaCoCo gate를 AWS 원격 서버에서 검증했다.
[현재 계약과 도메인별 표](../../BACKEND_TEST_COVERAGE.md), [수치형 실행 근거](summary.json)를 따른다.

## 소스와 실행 환경

- 기준 develop: `998698006a08ca4ba11beb804cb9c44f5d3122fa`.
- 최종 검증 소스: `7ac5a5b35175f46511139b961d7308f9061b7257`.
- backend tree: `80aa2ba288061adce34861943f378acd134d9653`. 이후 문서 커밋과 실행 소스를 구분한다.
- Git 추적 backend와 집계 도구만 archive로 전송했고 원격에서 SHA-256을 대조했다.
  archive와 보고서 SHA는 summary에 기록했다. 로컬 cloud credentials, 실제 설정과 운영 데이터는 전송하지 않았다.
- 사용자 승인 후 AWS 서울 리전의 임시 `c7i-flex.large`, 2 vCPU, 4GB, 암호화된 gp3 25GB를 사용했다.
  기존 기본 네트워크와 역할을 재사용했고 보안 그룹이나 IAM을 에이전트가 수정하지 않았다.
- JDK 21.0.13.0.3, Docker 29.1.3, Gradle wrapper 9.4.1, JaCoCo 0.8.16.
  JDK와 Docker는 Ubuntu 서명 패키지로 설치했고 binary SHA를 summary에 기록했다.
- Testcontainers PostgreSQL 16, Redis 7의 소유한 임시 컨테이너만 사용했다.
- 실행 명령: `./gradlew --no-daemon --console=plain --max-workers=1 check`.
  Mac은 편집, 원격 제어, 정적 검사와 보고서 회수만 수행했다.

## 실패와 수정, 최종 결과

| 실행 | 소스 | 전체 테스트 | 실패 | 오류 | skip | Gradle exit | 판정 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| run1 | b0c2eef | 258 | 1 | 0 | 0 | 1 | FAIL, CORS 테스트 요청이 same-origin이라 허용 헤더가 없음 |
| run2 | 7ac5a5b | 258 | 0 | 0 | 0 | 0 | PASS, 전체 줄과 분기 gate 통과 |

run1의 허용 Origin은 `http://localhost`이고 MockMvc 요청도 기본 localhost:80이라 교차 출처 요청이 아니었다.
production CORS 정책을 바꾸지 않고 테스트 요청의 서버 port를 8080으로 지정했다.
run1은 보고서를 생성하지 못했으므로 coverage UNKNOWN이며 최종 PASS로 소급하지 않는다.
run2는 전체 줄 1496/1620, 분기 376/459로 목표를 통과했다.

SSM command 성공은 결과 수집 wrapper의 성공이다. 실제 테스트 판정은 별도로 기록한 Gradle exit,
테스트 수와 실패, 오류, skip, JaCoCo counter를 함께 대조했다.
두 실행의 UTC 시작과 종료, 소요시간은 summary에 포함하며 처리량이나 성능 비교 근거로 사용하지 않는다.

## 정리와 한계

- 원시 Gradle 출력은 wrapper 메모리에서만 처리했고 SSM stdout이나 Git artifact로 내보내지 않았다.
  test ID, 소스 위치, 예외 유형, 숫자만 추출했다.
- JUnit XML과 HTML은 수치 추출 후 서버에서 제거했다. 남은 컨테이너 0개를 확인했다.
- source와 숫자로 구성된 JaCoCo HTML, XML은 SHA-256 확인 후 로컬 ignored build 경로로 회수했다.
  Git에는 원시 테스트 출력, 토큰과 응답, coverage execution data를 포함하지 않는다.
- 임시 EC2의 `terminated` 상태와 소유 EBS의 조회 불가 `InvalidVolume.NotFound`를 확인했다.
  기존 앱 서버, 보안 그룹, 역할과 다른 AWS 리소스는 변경하거나 삭제하지 않았다.
- 초기 GCP 결제 비활성화와 종료 확인, AWS 권한 부족, t3.medium 계정 제한,
  앱 가용 영역의 c7i-flex 미지원은 선행 준비 실패다. 사용자 정책 변경 뒤 지원되는 기존 영역에서 검증했다.
- GitHub Actions 자체 실행, 컨테이너 이미지 build와 게시, 배포, 실제 서비스 부하는 수행하지 않았다.
- 실제 JFR 전용 stream의 실행과 장시간 저장 한도, 다중 Pod 안전성, 최대 부하 capacity는 이번 PASS 범위에 포함하지 않는다.
