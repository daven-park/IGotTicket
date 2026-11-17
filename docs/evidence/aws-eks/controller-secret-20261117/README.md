# Controller 권한, runtime Secret 후보의 원격 검증

## 최종 결과와 범위

2026-11-17 사용자가 수락한 기존 Ubuntu EC2에서 후보를 검증했다.
[최종 실제 결과](final-validation.json)는 command/validator exit0, PASS다.
실행 source tree는 `238edc327ea263dadf825c4b7aaa805f85db0756`, 전달 archive SHA256은
`0aedddcedd33da36fd29b0ecd783b96eb15d722912e692e45ca7d2efe8a64921`이다.
문서/라이선스를 제외한 검증 입력35개를 Git index tree에서 전달했다. 실제 자격 증명,
state/plan, tfvars, kubeconfig는 전달하지 않았다. 원격 source는 각 tree별 새 private
디렉터리에 추출했고 기존 서비스 소스는 덮어쓰지 않았다.

| 검증 | 최종 결과 |
| --- | --- |
| Terraform mock | 5 PASS |
| AWS 사전 점검 helper | 6 PASS |
| 실패 보고서 보존 회귀 | 1 PASS |
| runtime Secret 주입 mock | 13 PASS |
| AWS 앱 Helm | 6 PASS |
| upstream Controller chart/integrity | 3 PASS |
| 합계 | **34 PASS, skip0** |

fmt, bootstrap/dev의 backend 없는 init/validate, Ansible syntax-check도 PASS다.
이들을 단위/mock 개수에 더하지 않았다. 최종 검증은05:17:36Z에 시작해약72.738초에 완료했다.
기존 provider6.73.0 lock을 사용했다. 새 Controller는 v3.6.3/chart3.6.3이며 공식 archive와
upstream policy SHA256을 검사했다. render 중 생성된 webhook TLS private key는 메모리에서만
취급하고 raw manifest를 출력/보관하지 않았다.

비밀값은 매 테스트에서 생성한 합성 값으로만 검사했다. 실제 AWS parameter를 읽거나
Secret을 생성/교체하지 않았다. Terraform mock, Helm render는 IAM 서버 정책 검증,
Pod Identity 인증, 실제 K8s admission, webhook/ALB health나 작은 노드의 배치 성공을 증명하지 않는다.
실제 cloud plan/apply, IAM 정책/role 생성, 앱/Controller 설치, 부하, CI, PR/push는 미실행이다.

## 최초 실패와 원인, 보완

### plan에서 아직 알 수 없는 mock ARN

[첫 회귀](initial-mock-failure.json)는 Terraform mock에서 중단됐다. 별도
[구조화 진단](mock-diagnosis.json)의 실제 test exit1과 `Unknown condition value`,
test source86행을 보존했다. 실행기 진단 명령 자체의 성공을 테스트 PASS로 바꾸지 않았다.

cluster ARN을 사용하는 trust 조건을 plan 시점에 검사했지만, mock의 computed ARN은
기본적으로 apply 시점에 생성되었다. 해당 cluster mock에만 `override_during=plan`을
명시했다. 실제 권한, trust 비교 조건, node 수와 중단 기준은 완화하지 않았다.
[Terraform 공식 mock 동작](https://developer.hashicorp.com/terraform/language/tests/mocking)을 확인했다.

### Controller chart의 Service mutator 제어 지점

그 뒤 [회귀](controller-suite-failure.json)는 Terraform5개와 Secret13개 등은 PASS했으나
Controller suite에서 중단됐다. 원래 실행기는 failed helper의 JSON을 읽기 전에 반환해
임시 디렉터리 정리 후 상세 unit 결과가 상위 보고서에서 빠졌다.
동일 source의 [보충 재현](controller-diagnosis.json)은3개 중2 PASS/1 FAIL과
`test_paid_features_and_replicas_are_bounded`의 AssertionError/45행을 확인했다.

chart는 enableServiceMutatorWebhook=false를 Deployment CLI flag가 아닌
MutatingWebhookConfiguration의 `mservice.elbv2.k8s.aws` 생성 여부로 반영한다.
테스트를 실제 webhook 부재 검사로 수정하고 WAF/Shield CLI OFF, Gateway feature OFF,
replica와 자원 검사는 유지했다. 설치된 Controller 장애를 재현한 결과가 아니다.

### 실패 보고서 소실 방지

검증기는 성공/실패 모두 helper의 안전한 JSON을 먼저 상위 보고서에 포함한 뒤
exit와 개수/skip을 판정하도록 수정했다. 실제 실패를 내는 가짜 helper를 이용해,
임시 디렉터리 제거 후에도 실패 수와 testcase 결과가 최종 JSON에 남는 회귀1개를 추가했다.
unknown plan 값에는 고정 진단 코드, 실패한 Terraform summary에는 PASS/FAIL 개수를
남기도록 보완했다. 원문 오류와 Secret을 포함한 출력은 보관하지 않는다.

### 제어 경로의 별도 실패

최초 공식 파일 조회는 Mac Framework Python3.9의 TLS chain 검증 오류로 실패했다.
검증을 끄지 않고 정상 TLS를 사용하는 curl/Homebrew Python 경로로 공식 source를 조회했다.
OS/계정의 인증 설정은 변경하지 않았다.

한 번의 SSM 제출은 receipt 없이 UNCLASSIFIED로 실패했다. 이후 최근 command 조회에
새 명령이 없음을 확인하고, source별 새 디렉터리의 no-overwrite 조건을 유지해 재제출했다.
후속 제출은 성공했다. 최초 세부 원인은 원문 미보관으로 UNKNOWN이며 네트워크/권한
문제로 단정하지 않는다. private 제어기의 후속 오류에는 CLI exit, stderr byte 수와
고정된 login/network/TLS/validation 범주를 추가했다.

## 남은 실제 적용 조건

[Controller 설정 계약](../../../../deploy/controllers/README.md),
[Secret 주입 계약](../../../../scripts/aws/RUNTIME_SECRET.md),
[AWS 이전 진입점](../../../../infra/aws/README.md)을 따른다.
Controller image digest 검증, 작은 노드의 실제 자원 배치, namespace marker,
CA/도메인/DNS, 생성 권한, 무료 플랜 허용과 크레딧 적용, 데이터 이전 범위를 확인한 뒤
전체 plan/비용을 검토한다. 상시 Secret 운영자를 추가하지 않는 방식이며 실제 쓰기는 별도다.
