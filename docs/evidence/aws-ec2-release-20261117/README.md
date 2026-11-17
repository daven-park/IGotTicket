# AWS EC2 앱 배포 결과

2026-11-17 사용자의 실제 AWS 배포 요청에 따라 기존 EC2에서 앱을 교체했다.
앱 소스는 검증된 develop `6a410d7df1aba278d90e7502b4ce77e0dd743fb0`, 배포 실행기는 `bf69449`다.
수치와 판정은 [정제 결과](summary.json), 실행 계약은 [EC2 배포 문서](../../AWS_EC2_RELEASE.md)를 따른다.

| 검증 | 결과 |
| --- | --- |
| 이미지 빌드와 ECR 게시 | [AWS image run 44053173779](https://github.com/daven-park/virtual_room_test/actions/runs/44053173779) 두 서비스 PASS |
| 배포 코드 CI | `bf69449`의 검사 8개 모두 PASS, 배포 helper 회귀 11개 포함 |
| 독립 정적 검토 | 초기 baseline, 보존, rollback과 SDK 인증 함수 PASS |
| 독립 실제 관측 | [정제 결과](independent-validation.json)에서 별도 읽기와 외부 HTTP로 최종 PASS |
| 실제 배포 | SSM 명령 Success, exit 0, 두 이미지 digest와 revision 대조 PASS |
| DB | 기존 빈 schema를 version 2로 baseline, V3 적용, 개발 seed SQL 실행 0개 |
| 보존 | 기존 DB와 Redis container ID 유지, 볼륨 삭제와 DB 복원 없음 |
| 최종 설정 | Hibernate validate, SQL init never, baseline-on-migrate false |
| 외부 HTTP | frontend 200, frontend health 200, backend health UP, 공연 API 200과 CORS 정상 |
| 실제 화면 | Orca 브라우저 DOM에서 TICKETVAULT, 전체 공연, 로그인과 회원가입, 공연 0개 화면 확인 |

접속 주소는 [화면](http://43.200.227.2:5173), [API health](http://43.200.227.2:8080/actuator/health)다.
공연 0개는 기존 데이터가 없기 때문이며 데모 계정이나 관리자 계정을 생성하지 않았다.
이 검증은 가입부터 예매까지 전체 E2E, 실제 부하, TLS와 도메인, 실서버 rollback 또는 DB 복원 훈련 완료를 뜻하지 않는다.
실패 복구 분기는 CI mock 회귀로 검증했으며 이번 실배포에서 복구를 실행할 실패는 발생하지 않았다.

## 첫 시도의 실패와 복구

`f901f40` 첫 시도는 DB 백업 후 AWS CLI가 없어 `FileNotFoundError`로 중단됐다.
이미지 pull과 앱 교체 전에 실패했으며 기존 앱 컨테이너는 유지됐다. 이를 성공으로 덮어쓰지 않는다.
기존 Python boto3와 botocore가 있는 것을 확인하고 IMDSv2의 EC2 임시 역할 인증으로 보완했다.
새 도구 설치, IAM 권한 확대, Mac credentials 복사는 수행하지 않았다.
인증 단독 probe와 보완 회귀, 독립 재검토를 통과한 뒤 재시도하여 위 결과를 확인했다.

백업은 EC2의 root 전용 release 디렉터리에 남아 있다. 원시 dump와 앱 로그, 인증값은 Git과 CI artifact로 가져오지 않았다.
과거 Hibernate의 제약 이름은 V1 선언 이름과 다르지만 현재 V3는 그 이름에 의존하지 않는다.
향후 migration에서는 기존 schema의 실제 제약 이름을 다시 확인해야 한다.

별도 리팩토링 [PR #142](https://github.com/daven-park/virtual_room_test/pull/142)는 이 배포에 포함하지 않았다.
배포 실행기와 근거는 [PR #143](https://github.com/daven-park/virtual_room_test/pull/143)에서 검토한다.

## 독립 실제 점검의 범위

별도 검증자가 실행 중인 두 앱의 digest, image ID, revision, 최종 설정과 migration 수치를 다시 읽고 외부 HTTP를 직접 확인했다. DB와 Redis의 생성/기동 시각은 이번 배포 이전이고 앱만 이후 기동했다.
실행기의 전후 container ID 보존 판정과 독립 검증자의 기동 시각 근거를 구분한다. 독립 검증자가 배포 전 historical ID와 직접 대조한 것은 아니다.
관측 reader 준비 중 JSON 직렬화와 Python 3.9의 나노초 시각 파싱 2건을 보완했으며 앱 실패로 분류하지 않았다. 최종 관측 오류는 0개다.
