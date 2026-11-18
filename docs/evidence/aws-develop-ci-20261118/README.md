# develop AWS CI 구현과 통합 검증

main을 변경하지 않고 develop의 AWS CI/CD를 구성한다. [계약](../../AWS_DEVELOP_CI_SPEC.md)과 [정제 실행 근거](validation.json)를 따른다.
최신 UX PR #151의 develop 소스를 merge했고 frontend/backend와 UX E2E를 변경하지 않았다.

SDD와 테스트를 먼저 커밋하고 CI의 원래 red를 보존했다. 최초 helper 미구현, deadline 미구현, 일반 오류 시 rollback alarm 미해제 경로를 실제 CI에서 각각 확인했다.
협력적 deadline과 명령별 한도, rollback 진입의 alarm 해제와 원래 forward FAIL 유지를 구현해 독립 코드 검토에서 차단 사항 0개를 확인했다.
첫 전체 workflow의 테스트와 safety는 통과했지만 build-only digest 기록 단계가 실패했다. 실제 게시 시에만 ECR digest를 요구하도록 수정했다.
후속 전체 build-only pipeline run44259388403은 테스트와 safety 9개, 이미지 build 2개를 통과했다. 배포는 의도대로 SKIPPED이며 ECR 게시와 실제 앱 변경은 수행하지 않았다. helper146개가 PASS이고 새 UX 브라우저 E2E도 포함한다. source와 job별 판정은 validation.json을 따른다.

실제 CI EC2 배포, 별도 IAM 역할 생성과 자동 활성화는 미실행이다. 기존 앱은 이전 HTTPS 검증 이미지이며 새 UX를 실제 배포했다고 기록하지 않는다.
GCP 파일과 이전 수행 이력은 삭제하지 않았고 main의 기존 workflow도 이 작업에서 수정하지 않았다.
원시 로그, SSM 응답, credential과 실제 DB 행은 근거 파일에 저장하지 않는다.
