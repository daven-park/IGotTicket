# 챌린지 결과와 포인트 지급 불일치 트러블슈팅

## 증상과 원인

game은 결과와 최고 기록을 저장하는 트랜잭션 안에서 core의 HTTPS 지급 API를 호출했다. core의 원장 커밋과 game의 결과 커밋 사이에 응답이 끊기거나 game 커밋이 실패하면 포인트만 남는다. 제출 UUID는 기존 양수 원장 행을 중복 삽입하지 않게 하지만 game 결과에는 저장되지 않았다. core에서 0P를 결정하면 원장도 기록도 남지 않았다. [설계와 대안 비교](GAME_CORE_TRANSACTION_PLAN.md)

## 재현 조건과 결과

2026-12-23 Mac에서 기준 소스 `86312ff`의 실제 game JAR를 실행했다. PostgreSQL 16.16의 `practice`와 `ticketing` DB를 사용했다. core 대신 루프백 TLS fixture가 현행 core의 양수 원장 키, 300P KST 일일 한도, 0P 미기록을 모델링했다. 제안 방식은 같은 game 결과 테이블, core 원장 DDL, TLS fixture에 outbox와 지급 처리 기록을 추가한 SQL 모델이다. 실제 core 컨트롤러는 별도로 기존 통합 테스트 6건, game JAR는 단위 테스트 7건을 통과했다.

아래 각 조합을 독립 초기 상태에서 3회 실행했다. 현재 game 18회, outbox 모델 21회에서 같은 사례의 최종 결과가 일치했다. 원장 건수와 포인트는 대상 제출 키 기준이며, 일일 한도 재현을 위해 미리 넣은 행은 집계에서 제외했다.

| 장애와 관측 지점 | 현재 game과 core fixture | outbox 모델 |
| --- | --- | --- |
| 정상 제출 | HTTP 201, 결과 1건, 원장 1건, 20P, core 호출 1회 | 결과 1건, 원장 1건, 20P, core 호출 1회, 폴링 1회 |
| 인증 후 지급 API 일시 중단 | HTTP 503, 결과 0건, 원장 0건 | 첫 폴링 후 결과 1건과 대기 1건. 복구 후 두 번째 폴링에서 20P, 브라우저 재제출 0회 |
| core 원장 커밋 직후 응답 유실 | HTTP 503, 결과 0건, 원장 1건, 20P | 첫 폴링 후 결과 1건, 대기 1건, 원장 1건. 두 번째 폴링에서 20P를 확인하며 원장 1건 유지, 브라우저 재제출 0회 |
| game 커밋 실패 | HTTP 500, 결과 0건, 원장 1건, 20P, core 호출 1회 | 결과 0건, 대기 0건, 원장 0건, core 호출 0회 |
| 동일 UUID로 두 번 제출 | HTTP 201, 결과 2건, 원장 1건, core 호출 2회 | 두 제출이 같은 결과 ID를 반환. 결과 1건, 원장 1건, core 호출 1회 |
| 최초 0P 응답 유실 후 KST 자정 통과 | 최초 503, 다음 날 브라우저 재제출 1회 뒤 결과 1건, 원장 1건, 20P | 브라우저 재제출 0회. 결과 1건, 원장 0건, 정산 기록 1건, 최초 0P 유지 |
| core 커밋 뒤 작업자가 완료 기록 전 중단 | 해당 경로 없음 | 완료 기록을 건너뛴 뒤 임대를 만료시키면 두 번째 폴링에서 완료. 결과와 원장은 각각 1건, 브라우저 재제출 0회 |

두 지급 고아 시나리오 6회에서 현재 game은 매번 결과 없이 원장 행이 남았고, 모델에서는 0회였다. 응답 유실을 복구하는 모델은 core 전송이 1회에서 2회로 늘어도 양수 원장 행을 1건으로 유지했다. 임대 만료는 SQL로 앞당겼다. 폴링 횟수는 복구의 단계 수이며 운영 지연, 처리량, 장애 빈도를 측정한 값은 아니다.

## 재실행

```sh
bash backend/gradlew -p practice-game test bootJar --quiet
bash backend/gradlew -p backend test --tests '*InternalPointsControllerTest' --quiet
python3 practice-game/tests/settlement_comparison.py --baseline-jar "$BASELINE_JAR" --repeat 3
```

[비교 실행기](../practice-game/tests/settlement_comparison.py)는 임시 PostgreSQL과 앱 프로세스를 종료하고 합성 집계만 반환한다. 현재 방식을 재현할 때는 기준 소스 `86312ff`에서 먼저 game JAR를 빌드하고 그 경로를 `BASELINE_JAR`로 지정한다. 의존성은 현재 브랜치와 같다.

## 실제 앱 및 dev 확인 범위

비교 실험은 장애 효과를 수치화했다. 새 game과 core를 함께 빌드한 뒤에는 격리 환경에서 장애 시나리오를 앱 경로로 재검증한다. GKE dev는 DEV-07에 따라 머지된 정확한 SHA로 기동하고, 로그인, 챌린지 등록, 상태 조회, 지급액과 잔액, 동일 UUID 재제출, dev 종료를 확인한다. [DEV-07](GKE_ON_DEMAND_DEV.md#dev-07-에이전트의-자동-기동과-종료)

### GKE dev 기준 동작

2026-12-23 DEV-07로 기준 develop `86312ffb`를 기동하고 배포 SHA와 이미지 digest를 대조했다. Mac 기기 인증을 거쳐 합성 계정의 회원가입, 로그인, 동일 UUID 제출 2회, 원장과 잔액을 확인했다. 두 제출은 각각 `201`과 20P를 반환하며 결과 ID가 달랐다. 해당 계정의 양수 원장은 1건이고 잔액은 20P였다. 첫 제출 HTTP 왕복은 1,342ms였다. 한 건의 관측값으로 성능을 판정하지 않는다. 종료 후 세션 상태 `idle`을 확인했다. [기준 빌드](https://github.com/daven-park/IGotTicket/actions/runs/50762985153)

### 개선 구현의 로컬 검증

별도 game JAR의 PostgreSQL 및 HTTPS fixture 계약 13건과 JUnit 8건을 통과했다. 지급 브리지가 실패해도 결과 저장에 성공하고, 동일 UUID 재전송은 같은 결과를 반환했다. 입력이 달라지면 409, 타인 지급 조회는 404이며 계약 오류 응답은 확정하지 않았다. 실제 core 컨트롤러 검증에서는 처리 기록 실패 시 양수 원장 쓰기도 롤백되고, 자정 이후와 구버전 경로에서 최초 0P가 유지되는지 검사한다.
