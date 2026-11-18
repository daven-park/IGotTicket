# EC2 데모 준비와 실제 검증 기록

[최종 journey 독립 판정](independent-journey-validation.json)은 원격 SSM 결과와 실행 명령, 소유 계정 삭제 조건을 직접 대조해 PASS다. DB 최종 집계는 운영자 기록과 대조했으며 독립 재조회나 브라우저 재실행은 수행하지 않았다.

2026-11-18 AWS 재로그인 후 [HTTPS 흐름 후속 검증](https-browser-journey.json)의 `followup`을 완료했다. 실제 HTTPS 대기열/SSE, 토큰, 예매/취소와 정리 PASS, 브라우저 검증 계정도 삭제했다. 최종 합성 계정 0, 미취소 데모 예매 0, 데모 32좌석 모두 가용이다. 정상 브라우저 흐름과 공개 HTTPS 대기열 API 검증을 구분하며, 가격 안내 불일치는 미해결이다. 아래 로그인 대기 상태는 당시 이력이다.

2026-11-18 [실제 HTTPS 브라우저 예매 검증](https-browser-journey.json)에서 가입, 로그인, 같은 좌석 2회 예매/취소, 이력과 로그아웃을 확인했다. 좌석은 16→15→16으로 복구됐다. 가격 안내 30,000원과 실제 VIP 좌석 50,000원 불일치를 발견했다. 혼잡 시 브라우저 대기열 분기는 미실행이며, 공개 HTTPS 대기열/SSE 확인과 임시 계정 삭제는 AWS 로그인 만료로 대기 중이다. 기존 공개 포트도 아직 접근 가능하다.

[HTTPS 독립 검증](independent-https-validation.json)은 실제 이미지/source, DB/Redis 보존, 공개 HTTPS 경로와 frontend API origin을 PASS로 판정했다. 검증자의 Python CA 저장소 실패는 원래 결과로 보존했고, TLS 검증을 우회하지 않은 OS curl 후속 확인으로 판정했다.

2026-11-17 후속 [HTTPS 전환 결과](https-activation.json): 소유자가 80/443을 개방한 뒤 신뢰 TLS 인증서와 HTTPS 이미지 전환을 완료했다. 공개 health/API 200, HTTP 308 전환, actuator 404, 브라우저 공연 2개와 회원가입 화면을 확인했다. 기존 5173/8080 공개 규칙 정리와 관리자 온보딩, HTTPS 브라우저 전체 흐름은 미완료다. 아래 미활성화 표시는 앞선 관측 시점의 기록이다.

수락 기준은 [AWS 데모 명세](../../AWS_DEMO_SPEC.md), 실행 순서는 [운영 절차](../../AWS_DEMO_RUNBOOK.md)를 따른다.
초기 실패와 후보 검증은 아래 시점의 기록으로 보존한다. 이후 backend 배포와 복구 리허설 결과는 다음 후속 기록을 따른다.

## 후속 실제 배포와 복구 확인

[배포와 복구 정제 결과](deployment-recovery.json), [독립 현재 관측](independent-live-validation.json),
[독립 CI 검증](independent-ci-validation.json)을 함께 확인한다.
PR #153을 병합한 source `c300762`의 두 앱을 배포했고 V4 migration과 부분 unique를 확인했다.
기존 실패에서 남은 소유 데모 좌석의 orphaned CONFIRMED cache 1개는 DB AVAILABLE, 활성 예매 0개와 소유 계정 부재를 확인하고 CAS로만 정리했다.
그 뒤 같은 좌석을 2회 예매하고 취소하는 흐름과 계정 정리를 통과했다. 캐시 정리는 Redis 전체 삭제와 DB 직접 수정을 사용하지 않았다. 기능 확인은 생성한 합성 계정과 그 취소 예매만 정리했다.

직전 `6a410d7` 이미지로 실제 복귀한 상태에서도 V4를 유지하면서 같은 좌석의 CANCELLED/CONFIRMED 이력 2개를 API에서 조회하고
2회 예매/취소와 정리를 통과했다. 이후 `c300762` 이미지로 재복귀했고 독립 검증자가 source, digest와 현재 상태를 직접 확인했다.
이것은 해당 버전과 이 API 흐름의 호환성 확인이며, 임의 과거 이미지의 전체 기능 호환을 의미하지 않는다.
V4 상태의 dump도 임시 DB에 복원해 업무 테이블 5개의 내용 일치를 다시 확인했다.

현재는 사용자 0, 예매 0, 공연 2, 좌석과 가용 좌석 각각 32개다. V4 성공 1건, V2 seed SQL 0건이며 DB와 Redis 기동 시각은 유지됐다.
기존 배포 helper의 `development_seed_skipped`는 이번 baseline 여부를 표시하던 버그가 있어 원래 false를 보존했다.
실제 seed 실행은 Flyway history의 SQL count와 사용자 수로 판정하며, 후속 helper는 이 표시를 history 기반으로 수정했다.

HTTPS 설정 준비는 [검증된 Caddy 결과](https-preparation.json)를 따른다. DNS와 고객 관리형 SG 정책, 인증서/edge 활성화,
실제 소유자 계정 승격과 HTTPS 브라우저 전체 흐름은 아직 대기 상태다.

## 초기 실행과 발견

| 항목 | 실제 확인 |
| --- | --- |
| 합성 데이터 | 공연 2개, 총 32좌석. 실제 EC2에서 재실행해도 동일, 좌석 집계 일치 |
| 화면 | 실제 브라우저 DOM에서 두 데모 제목과 공연 2개 표시 |
| DB 복구 | 실제 EC2에서 반영 전후 dump를 임시 DB에 복원, 업무 테이블 5개의 행 수/내용 일치, 임시 DB 제거 |
| 관리자 온보딩 | 기본 계정 없이 ID/hash를 대조하는 승격과 오계정 차단을 CI에서 확인. 실제 소유자 승격은 미실행 |
| 기본 API journey | 합성 계정 1개의 signup/login/queue/SSE/token/booking/history/cancel PASS, 계정과 세션 정리 PASS |
| 재예매 회귀 | 같은 좌석 두 번째 예매 409, 첫 취소 이력의 전역 유일 제약이 원인. [#152](https://github.com/daven-park/virtual_room_test/issues/152)로 추적 |
| HTTPS 후보 | hostname과 이미지 출처 검사, 공식 Caddy digest에서 설정 validate PASS. 실제 인증서와 공개 포트 전환은 미실행 |
| 외부 제약 | 도메인/DNS 정보 대기, 기존 SG 변경 DryRun UnauthorizedOperation |

원래 EC2의 정제 판정은 [실행 결과](execution.json)에 보존한다. 최초 journey의 세션 정리 404는
검사기 계약 오류였으며, 실제 signup부터 cancel까지 동작한 뒤 실패로 분류된 원래 결과를 지우지 않았다.
검사기는 소비된 세션의 snapshot까지 404임을 확인한 경우에만 정리 완료로 인정하도록 보완했다.
이후 단일 journey는 통과했지만 같은 좌석 재예매는 실제 앱 결함으로 409였다. 두 실패를 구분한다.

## SDD와 원격 red 실행

- 명세 `d1cf955`, helper 테스트 `13520f3`의 run `44072269547`에서 미구현 파일 오류 1개를 확인했다.
  구현 `e201ba0`의 run `44072843322`에서 helper와 실제 PostgreSQL 검증을 통과했다.
- journey 경계 테스트 `00bc373`의 run `44073474782`는 미구현 helper 오류로 실패했고,
  구현 `a4ff9aa`의 run `44073893886`에서 통과했다. 소유 계정 복구 marker는 `c00f518`에서 보완했다.
- edge 테스트 `f991aa6`, 세션 정리 테스트 `95d2106`를 먼저 작성했다. 구현 `89725f2`의
  run `44074982483`에서 helper 18개와 PostgreSQL, Caddy validate를 통과했다.
- DEMO-08 계약 `eea762b`, 테스트 `ad0abfa`의 [원격 red](booking-red.json)는 테스트 2개 중 실패 1개, 오류/skip 0개다.
  재예매 구현 `e5c7345`는 전체 PR CI와 독립 검토로 검증하며, 실제 배포 완료와 구분한다.

원시 dump, DB 행, credential, API 본문과 테스트 stdout/stderr는 Git과 CI artifact에 저장하지 않는다.
기능 확인은 합성 계정 1개의 순차 요청이며 부하 시험이나 브라우저 전체 사용자 흐름 E2E를 대신하지 않는다.
복원은 같은 EC2의 논리 백업 검증이며 디스크 손실에 대비한 외부 백업은 아니다.
