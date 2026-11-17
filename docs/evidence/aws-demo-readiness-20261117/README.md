# EC2 데모 준비와 실제 검증 기록

수락 기준은 [AWS 데모 명세](../../AWS_DEMO_SPEC.md), 실행 순서는 [운영 절차](../../AWS_DEMO_RUNBOOK.md)를 따른다.
이 기록은 HTTPS와 새 backend 배포를 완료했다고 주장하지 않는다.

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
