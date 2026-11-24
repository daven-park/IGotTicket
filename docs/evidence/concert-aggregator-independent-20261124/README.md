# 외부 공연 수집(AGG) 독립 커버리지 검증

2026-11-24 사용자 승인에 따라 테스트·구현에 참여하지 않은 `independent_coverage_verifier`(Codex 워커)가
[독립 검증 역할](../../BACKEND_TEST_COVERAGE.md#독립-검증-에이전트)대로 PR #163을 검증했다. 최종 판정은 **PASS**(gate 1~6)다.
고정 수치는 [summary.json](summary.json)에 허용 목록 필드만 남겼다. 원시 Gradle 출력·JUnit XML은 보관하지 않았다.

## 판정

| gate | 내용 | 판정 | 근거 |
| --- | --- | --- | --- |
| 1 실행 소스 | CI head와 브랜치 일치, 1차 실패 수정 커밋은 테스트만 변경 | PASS | CI run 45378273028·45383639280 head 대조 |
| 2 실제 테스트 | CI 448건 통과, 실패·skip 0 | PASS | CI job 로그 개별 결과 집계 |
| 3 측정 분모 | 컴파일 클래스 161 = 보고서 클래스 161, aggregator 29 = 29, 제외 없음 | PASS | 새 실행의 class·XML 직접 대조 |
| 4 목표 | aggregator 라인 350/350, 분기 134/134. 변경 줄 라인·분기 100% | PASS | XML counter 직접 재계산, CI와 차이 0 |
| 5 테스트 의미 | 1차 검증의 공백 3건(공용 스케줄러 bean 부재, 응답 전 필드·페이지, 설정 연결)을 `70ccb35` 테스트로 보강 | PASS | 해당 assertion 대조 |
| 6 새 서버 재실행 | 새 AWS 서버에서 캐시 없는 `clean check` | PASS | 아래 실행 |

## 새 서버 실행

| 항목 | 값 |
| --- | --- |
| 소스 | `70ccb350c5d2a7d0dabdcf29e6c696e6b2aa4631`의 `git archive ... backend`, 파일 234개 |
| source digest | `76fc01e04d8a477ef06df6e2f36fbcf5c64db69dd2992b474bd79c9538772ec1`(원격 일치) |
| 독립 실행기 SHA-256 | `a651d9abd988f64d1b742efa17f6531fd23fffa3a2563a466c940aca2de972e4`(2026-11-17과 같은 파일) |
| canary | 잘못된 digest로 실행 → Gradle 실행 없이 `source_digest_mismatch` FAIL |
| 실행 | `--no-build-cache --rerun-tasks clean check`, Gradle exit 0 |
| task | test·jacocoTestReport·jacocoTestCoverageVerification·check EXECUTED. clean은 빈 새 소스라 UP-TO-DATE |
| 결과 | suite 69개, testcase 448개, 실패·오류·skip 0. AGG 테스트 클래스 17개·103건 |
| 커버리지 | aggregator 라인 350/350·분기 134/134, 모듈 라인 1966/2090·분기 582/665 |

## 자원과 정리

- 사용자 승인 범위: IAM 사용자 프로필(`virtual-room-iam`)로 서울 리전 `c7i-flex.large` 1대. 기존 임시 커버리지 실행 정책의 태그
  `Purpose=temporary-backend-test-coverage` 조건과 기존 역할 `ticketing-aws-baseline-ec2`(SSM·ECR 읽기)를 사용했고 IAM은 변경하지 않았다.
- 기본 VPC의 미사용 기본 보안 그룹, 외부 인바운드 없음, 키 페어·SSH 없음. 접속은 SSM만 사용했다. 자체 종료 안전장치(150분)를 두었다.
- 첫 시도는 ap-northeast-2c에서 `Unsupported`로 인스턴스 없이 실패했고 2b에서 1대만 생성했다.
- 인스턴스는 약 9분 뒤 terminated, root volume은 `InvalidVolume.NotFound`, 같은 태그의 남은 인스턴스 0개를 검증자와 조정자가 각각 확인했다.
- 운영 앱 서버 `ticketing-aws-baseline-app`은 변경하지 않았고 running 상태를 확인했다.

## 검증 범위 밖

TDD red의 CI 실행 기록은 이 검증 대상이 아니다(develop 충돌로 PR CI 미시작, [명세 9장](../../CONCERT_AGGREGATOR_SPEC.md#9-검증-상태)).
실제 사이트 수집, 다중 Pod 실행, 부하는 수행하지 않았다. 수집 활성화 전 사이트 이용약관 확인은 남아 있다.
