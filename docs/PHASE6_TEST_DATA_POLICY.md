# Phase 6 — 테스트 데이터 보존·정리 정책

## 원칙

Git 반영 전에는 최상위 [비밀정보 유출 방지 체크리스트](../SECURITY.md)를 적용한다.

실제 예매 데이터와 테스트 데이터를 run ID로 구분한다. 부하 테스트는 예약 생성·좌석 변경 없이
대기열 진입/조회/퇴장만 실행한다. 기존 데이터베이스 전체 초기화, Redis FLUSHDB/FLUSHALL,
`queue:*` 일괄 삭제는 공유 dev에서 사용하지 않는다.

| 대상 | 보존과 정리 |
| --- | --- |
| JWT CSV | repo 밖 임시 디렉터리, 파일 권한 600. 실행 종료/예외 시 TemporaryDirectory로 삭제 |
| k6 원시 summary | `setup_data`에 JWT가 포함될 수 있어 repo 밖 임시 경로에만 저장. `metrics`, `root_group`만 추출하고 JWT 패턴 검사 후 보관 |
| 테스트 비밀번호 | 실행 시 무작위 생성, 프로세스 환경에만 전달. Git·로그·보고서에 저장하지 않음 |
| queue session | 각 VU의 finally에서 exit. 성공한 세션도 snapshot=404로 삭제 확인 |
| 비정상 중단 세션 | 해당 run 계정·UUID만 조사. WAITING 900초/READY 300초 및 scheduler cleanup은 보조 수단이며 정리 성공을 대신하지 않음 |
| dev 테스트 계정 | 마지막 run 종료 후 최소 7일 보존. 계정별 최근 변경·재사용이 있으면 보존 기산점을 늦춤. 기한 경과 후 명시적 정리 작업에서만 삭제 |
| 격리 Redis fault 데이터 | 실험 완료 후 전용 Application/namespace 삭제로 계정·Secret·emptyDir 전체 제거 |
| 수치·환경·run ID | 비밀값 없는 JSON 요약 및 Markdown을 Git에 지속 보관 |

JWT access/refresh의 현재 설정은 30분/7일이다. 토큰 파일 삭제는 서버에서 토큰을 즉시 폐기하는
작업과 다르다. 공유 dev 계정은 재사용하지 않고 자격 증명을 노출하지 않으며, 삭제 전에 보존 기간·
계정 재사용 여부·활성 세션·예약/문의/좌석 참조를 다시 확인한다. 이 정책은 자동 삭제 스케줄러가 아니다.

## 이번 실행의 정리 장부

| 항목 | 기록 |
| --- | --- |
| run ID | `gke-20261003-preauth-01` |
| 계정 | `queue-load-gke-20261003-preauth-01-{1..100}@load.test`, 100개 신규 생성 |
| 5 VU 예비 테스트 | 위 100개 중 앞의 5개 재사용. 별도 계정 추가 없음 |
| 본 실행 종료 | 2026-10-03 12:41:54.647 KST |
| queue 정리 | 100명 exit=204 및 삭제 조회=404; 직후 공연 1/2 waiting·active=0 |
| JWT CSV | runner 종료 시 임시 디렉터리와 함께 삭제 |
| 계정 상태 | dev DB에 100개 보존 중. 실제 삭제하지 않음 |
| 최초 정리 검토 가능 시각 | 2026-10-10 12:41:54.647 KST 이후. 재사용 시 연장 |

이전 `gke-smoke-*`, `queue-load-gke-20260921-*`, `queue-load-gke-20260922-*` 계정은 이번 작업에서
삭제하지 않았다. 개별 실행 기록과 DB 조회를 대조한 후 별도 명단으로 정리한다. 접두사만으로 일괄 삭제하지 않는다.

## 계정 정리 작업 순서

1. 대상이 dev Cloud SQL `virtual-room-dev-postgres`의 `ticketing` DB인지 확인한다.
2. 기록된 run ID와 정확한 계정 수로 대상 명단을 만든다. password/hash/JWT를 조회하지 않는다.
3. 마지막 실행 종료 후 7일, 최근 계정 변경 이후 7일 경과 여부를 모두 확인한다.
4. Redis 활성/대기 세션, `bookings.user_id`, `inquiries.user_id`, `seats.hold_user_id` 참조가 있으면 제외하고 조사한다.
5. 검토된 명단만 짧은 DB transaction에서 삭제하고 영향 행 수를 예상 수와 비교한다. 불일치 시 rollback한다.
   FK cascade·전체 reset을 추가하지 않는다. 실행자는 삭제 시각·run ID·행 수만 문서에 기록한다.
6. 사용자 삭제는 되돌릴 수 없으므로 DB 복구 수단을 확인한다. 같은 run ID의 자격 증명을 재사용하지 않는다.

아래는 이번 run의 **읽기 전용 후보 조회 예시**다. 삭제 명령이 아니며, 예약·문의·좌석 참조가 없는 USER만 반환한다.

```sql
WITH expected(email) AS (
  SELECT 'queue-load-gke-20261003-preauth-01-' || n || '@load.test'
  FROM generate_series(1, 100) AS n
)
SELECT u.id, u.email, u.created_at, u.updated_at
FROM users u JOIN expected e ON e.email = u.email
WHERE u.role = 'USER'
  AND CURRENT_TIMESTAMP >= TIMESTAMPTZ '2026-10-10T03:41:54.647Z'
  AND u.updated_at < (CURRENT_TIMESTAMP AT TIME ZONE 'UTC') - INTERVAL '7 days'
  AND NOT EXISTS (SELECT 1 FROM bookings b WHERE b.user_id = u.id)
  AND NOT EXISTS (SELECT 1 FROM inquiries i WHERE i.user_id = u.id)
  AND NOT EXISTS (SELECT 1 FROM seats s WHERE s.hold_user_id = u.id)
ORDER BY u.id;
```

서버 강제 종료(SIGKILL), 장비 전원 종료 시 Python finally도 실행되지 않을 수 있다.
이 경우 실행 로그에 나온 정확한 `virtual-room-queue-tokens-*` 임시 경로를 확인해 해당 파일만 제거한다.
실패 run은 바로 재실행하지 말고 계정/세션 정리부터 확인한다.
