# AWS runtime Secret 일회성 주입

## 범위와 상태

상시 External Secrets/CSI 운영자를 추가하지 않고, 명시한 작업 시점에만
[주입 도구](sync-runtime-secret.py)를 실행하는 후보다. 실제 Parameter 생성이나
Secret 주입은 아직 수행하지 않았다. mock 테스트 결과와 실제 적용 결과를 구분한다.

Parameter Store Standard SecureString 한 개에 DB_PASSWORD, REDIS_PASSWORD, JWT_SECRET을
JSON object로 묶는다. immutable parameter version 하나를 선택해 세 값이 서로 다른
버전에서 섞이지 않게 한다. 값은 Terraform resource/data source로 관리하지 않는다.
RDS 생성의 ephemeral password_wo에도 같은 선택 버전의 DB_PASSWORD를 별도 안전 주입해야 한다.
현재 도구는 RDS 비밀번호 생성/회전이나 기존 DB 비밀번호 변경을 수행하지 않는다.

## 실행 계약

- AWS CLI profile은 `buschanny`, region은 `ap-northeast-2`다.
- EKS cluster, namespace는 `virtual-room-aws-dev`, Secret은 `virtual-room-aws-runtime`으로 고정한다.
- SSM parameter는 `/virtual-room/aws/dev` 같은 유사 경로가 아니라 정확히
  `/virtual-room/aws-dev/runtime` 한 개다. recursive path 조회는 사용하지 않는다.
- 예상 account ID, 명시한 context와 parameter version을 입력한다. root 신원은 거부한다.
- EKS DescribeCluster에서 ACTIVE, 예상 ARN과 HTTPS endpoint, CA를 확인한다.
  모든 kubectl 호출에 그 endpoint/CA/hostname과 TLS 검증을 명시해 context의 server 설정을 덮어쓴다.
- Namespace에 `virtual-room/environment=aws-dev` label이 있어야 한다.
  namespace 생성/label 변경은 이 도구가 하지 않는다.
- 기본 실행은 check다. namespace와 기존 Secret resourceVersion만 확인하고
  비밀값을 읽거나 쓰지 않는다. 실제 주입은 `--apply`가 있어야 한다.
- 이미 Secret이 있으면 기본 거부한다. 의도한 회전은 `--apply --replace-existing`을
  사용하며 resourceVersion을 넣은 replace로 동시 변경을 거부한다.
- Secret을 덮어쓰더라도 기존 Pod 환경변수는 자동 갱신되지 않는다. DB 비밀번호 회전,
  backend/Redis 재시작, rollback은 별도 순서를 검토해야 한다. 무작정 재실행하지 않는다.

값은 URL-safe ASCII로 제한한다. DB_PASSWORD는20~128자, REDIS_PASSWORD와 JWT_SECRET은
32~128자다. Redis config 줄바꿈 주입을 거부하고, JWT는 실제 앱의 UTF-8 최소32바이트
계약을 충족한다. 동일 key 중복, 누락/추가 key, String 타입, 버전 불일치,4KiB 초과도 거부한다.

## 사용 예시

실제 account ID와 context를 CLI 변수에 설정한다. 예제 자체에는 실제 접속 정보나 값이 없다.

```sh
python3 scripts/aws/sync-runtime-secret.py \
  --expected-account-id "$AWS_TARGET_ACCOUNT" \
  --context "$AWS_TARGET_CONTEXT" \
  --parameter-version 1
```

check 성공 후 검토한 주입 작업에만 `--apply`를 추가한다. Secret 값은 명령 인자가 아닌
kubectl stdin으로 보내고, client-side apply의 last-applied annotation을 만들지 않는다.
임시 파일에는 공개 CA만 보관하고 종료/실패 시 제거한다. 실제 Secret JSON, 비밀번호,
JWT 서명키, 원시 응답/오류는 파일이나 stdout/stderr에 남기지 않는다.
subprocess에 디버그 flag, shell tracing 또는 원시 출력을 저장하는 wrapper를 추가하지 않는다.
이것은 Python 메모리의 모든 복사본을 암호학적으로 지운다는 보장은 아니다.

write 요청 후 timeout/interrupt가 발생하면 서버에 저장됐을 가능성이 있어
`write_outcome=UNKNOWN`, `secret_written=null`로 기록한다. 자동 retry/삭제하지 않고
고정 대상의 metadata와 원하는 parameter version을 조사한 뒤 다음 조치를 결정한다.

## 권한과 비용 한계

Terraform의 runtime-read 정책은 정확한 parameter ARN의 `ssm:GetParameter`만 허용한다.
현재 기존 IAM 사용자, 노드, backend에 자동 연결하지 않는다. 실제 실행 주체에는
EKS DescribeCluster, Kubernetes namespace/Secret 접근과 해당 SSM/KMS 권한이 필요하다.
현재 사용자에 이미 연결된 ReadOnlyAccess 같은 다른 정책을 이 좁은 정책이 제한하지는 않는다.

비용 절감 후보인 AWS 관리 `aws/ssm` key는 계정 내 KMS 복호화 격리 수단이 아니다.
기존 SSM 읽기 권한이 있는 principal도 접근할 수 있음을 계정 전체 정책에서 검토해야 한다.
별도 KMS 격리가 필요하면 customer managed key의 권한과 비용을 다시 산정한다.
표준 저장/표준 throughput 외의 호출, KMS, 로그 비용은 별도로 확인한다.

- [Parameter Store 권한](https://docs.aws.amazon.com/systems-manager/latest/userguide/parameter-store-setting-up.html)
- [SecureString KMS 동작](https://docs.aws.amazon.com/systems-manager/latest/userguide/secure-string-parameter-kms-encryption.html)
- [AWS 이전 진입점](../../infra/aws/README.md)
