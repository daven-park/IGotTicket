# develop AWS CI 구현과 통합 검증

2026-11-18 사용자 승인과 권한 추가 후 [실제 develop CI 배포](live-deployment.json)를 완료했다. 최신 develop `c1d15c8`의 테스트, ECR 게시와 SSM 배포가 모두 성공했고 main은 변경하지 않았다. 새 UX의 실제 가입/로그인, 대기 창 인계, 5단계 예매와 취소/로그아웃을 확인한 뒤 임시 계정을 정리했다. DB/Redis와 edge를 유지했고 32좌석 모두 복구했다. 아래 IAM/배포 미실행 표시는 당시 이력이다.

main을 변경하지 않고 develop의 AWS CI/CD를 구성한다. [계약](../../AWS_DEVELOP_CI_SPEC.md)과 [정제 실행 근거](validation.json)를 따른다.
최신 UX PR #151의 develop 소스를 merge했고 frontend/backend와 UX E2E를 변경하지 않았다.

SDD와 테스트를 먼저 커밋하고 CI의 원래 red를 보존했다. 최초 helper 미구현, deadline 미구현, 일반 오류 시 rollback alarm 미해제 경로를 실제 CI에서 각각 확인했다.
협력적 deadline과 명령별 한도, rollback 진입의 alarm 해제와 원래 forward FAIL 유지를 구현해 독립 코드 검토에서 차단 사항 0개를 확인했다.
첫 전체 workflow의 테스트와 safety는 통과했지만 build-only digest 기록 단계가 실패했다. 실제 게시 시에만 ECR digest를 요구하도록 수정했다.
후속 전체 build-only pipeline run44259388403은 테스트와 safety 9개, 이미지 build 2개를 통과했다. 배포는 의도대로 SKIPPED이며 ECR 게시와 실제 앱 변경은 수행하지 않았다. helper146개가 PASS이고 새 UX 브라우저 E2E도 포함한다. source와 job별 판정은 validation.json을 따른다.

실제 CI EC2 배포, 별도 IAM 역할 생성과 자동 활성화는 미실행이다. 기존 앱은 이전 HTTPS 검증 이미지이며 새 UX를 실제 배포했다고 기록하지 않는다.
GCP 파일과 이전 수행 이력은 삭제하지 않았고 main의 기존 workflow도 이 작업에서 수정하지 않았다.
원시 로그, SSM 응답, credential과 실제 DB 행은 근거 파일에 저장하지 않는다.

## 남은 발견과 검증 한계

- 이전 push run44261308040은 backend 분기379/463으로 baseline380/463보다 낮아 실제 gate에서 차단됐다. 후속 배포 run44263164914는380/463을 충족했다. 기준을 낮추거나 검사를 생략하지 않았다.
- 독립 XML 비교의 유일한 차이는 `Phase7GcStream.java:99`의 일반 파일 분기다. `Phase7NumericContractTest.java`가 일반 파일과 symlink를 같은 directory에 둬 순회 순서에 따라 정상 분기에 도달하지 못하는 구조가 원인으로 강하게 추정된다. 실제 파일 순서 trace는 수집하지 않았다. 독립 정상 파일 합계 테스트 추가는 별도 후속 작업이며 이번에 수정했다고 기록하지 않는다.
- 새 UX에서도 VIP 안내30,000원과 실제 좌석/checkout50,000원 차이가 남아 있다. 결제는 학습용이며 실제 결제는 발생하지 않았다.
- 실제 브라우저의 저혼잡 입장과 예매를 검증했다. 혼잡 상태의 대기열 UI와 부하 시험, 소유자 ADMIN 승격은 별개다.
- 역할 생성용 `VirtualRoomDevelopRoleSetup`은 사용자에게 연결된 설정 권한이며 CI 실행 역할과 다르다. 역할 생성이 끝났으므로 이후 사용자가 해당 설정 권한을 해제해도 CI 역할은 유지된다.
