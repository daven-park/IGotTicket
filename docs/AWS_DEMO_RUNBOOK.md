# EC2 데모 실행과 운영

현재 데모 주소는 **https://igott.duckdns.org**다. [실제 HTTPS 전환 근거](evidence/aws-demo-readiness-20261117/https-activation.json)를 따른다. 소유자가 80/443을 직접 열었고 2026-11-18 기존5173/8080 공개 규칙도 직접 삭제했다. [후속 실제 점검](evidence/aws-demo-followups-20261118/live-operations.json)에서 외부 차단과 HTTPS 정상을 확인했다.

범위와 완료 판정은 [데모 수락 기준](AWS_DEMO_SPEC.md), 기존 이미지 배포와 rollback은
[배포 계약](AWS_EC2_RELEASE.md)을 따른다. 명령은 기존 EC2의 root 운영 세션에서 실행한다.
Mac에서 앱 테스트나 빌드를 실행하지 않는다. 아래 경로의 `<REVISION>`은 검증한 도구 커밋으로 바꾼다.

## 데모 데이터와 기능 확인

```sh
python3 /opt/virtual_room/demo-tools/<REVISION>/operations.py seed
python3 /opt/virtual_room/demo-tools/<REVISION>/operations.py seed --apply
python3 /opt/virtual_room/demo-tools/<REVISION>/journey.py --output /root/demo-journey-result.json
```

데모 데이터는 합성 공연 2개, 총 32좌석이다. 동일 marker로 재실행해도 기존 공연을 덮어쓰거나 중복 생성하지 않는다.
API journey는 EC2 loopback에만 credentials를 전달하며 합성 계정 1개로 순서대로 확인한다.
SSE와 queue grant를 사용한 API 예매를 검증하지만 브라우저 E2E나 실제 혼잡 부하를 검증한 것은 아니다.
예매 완료 시 queue session은 이미 소비되어 404일 수 있으며, snapshot도 없어졌음을 확인한 경우에만 정리 완료로 인정한다.
실행이 만든 계정과 취소된 예매만 ID와 이메일 hash로 확인해 정리한다. 미취소 예매가 남으면 사용자 삭제를 거부한다.
정리 실패 시 output 옆의 root 전용 `.ownership.json`을 보존한다. 이는 계정 ID와 hash만 포함하며 비밀번호와 토큰은 저장하지 않는다.

## 관리자 온보딩

1. HTTPS 전환을 확인한 뒤 본인이 화면에서 가입한다. 비밀번호와 JWT를 채팅이나 운영 명령 인자로 전달하지 않는다.
2. 운영자가 가입 계정의 ID와 정규화한 이메일 SHA256을 대조한다. hash는 `lower(email)`의 UTF-8 바이트 기준이다.
3. 먼저 아래 기본 점검을 실행한다. 일치한 계정이 USER인 경우에만 `--apply`를 붙여 승격한다.
4. 사용자가 새로 로그인해 ADMIN claim을 받는다. 승격 전 JWT가 자동으로 ADMIN으로 바뀌는 것은 아니다.

```sh
python3 /opt/virtual_room/demo-tools/<REVISION>/operations.py promote --user-id <USER_ID> --email-sha256 <EXPECTED_SHA256>
python3 /opt/virtual_room/demo-tools/<REVISION>/operations.py promote --user-id <USER_ID> --email-sha256 <EXPECTED_SHA256> --apply
```

기본 관리자 계정, 공유 비밀번호와 공개 권한 승격 API는 만들지 않는다. 계정 선택과 실제 승격은 소유자의 가입 정보 확인 뒤 수행한다.

## DB 백업과 복구 리허설

```sh
python3 /opt/virtual_room/demo-tools/<REVISION>/operations.py restore-check --apply --backup-directory /opt/virtual_room/backups/demo-readiness
```

최대 64MiB의 작은 데모 dump에 한해 UUID 이름의 임시 DB로 복원한다. 원본 DB의 행 fingerprint가 백업 중 바뀌면 중단하고,
복원된 5개 업무 테이블의 내용과 행 수를 비교한다. 실행이 만든 임시 DB만 finally에서 제거한다.
앱 DB의 drop이나 restore를 실행하지 않으며 backup dump는 root 전용 경로에 보존한다.
이것은 **같은 EC2의 논리 백업/복원 확인**이다. EC2 디스크 손실에 대비한 외부 백업이나 실제 재해 복구 훈련 완료를 의미하지 않는다.
raw dump와 실제 행 내용, fingerprint는 Git과 CI artifact에 저장하지 않는다.

## 도메인과 HTTPS 전환

사용자는 DuckDNS 또는 저렴한 도메인을 사용할 계획이며, [DuckDNS](https://www.duckdns.org/)의
[`igott.duckdns.org`](../deploy/aws-demo/site.json)를 등록했다. DNS가 현재 EC2를 가리키는 것을 확인했다.
로그인 후 원하는 서브도메인을 등록하고 current ip를 `43.200.227.2`로 지정해 update ip를 실행한다.
사용자가 등록한 전체 주소만 전달하며 DuckDNS token은 공유하지 않는다. 갱신 API는 token이 포함되므로 명령 이력이나 Git에 넣지 않는다.

사용할 소유 도메인과 DNS 관리 서비스를 확인한다. A record는 현재 EC2 IP를 가리켜야 하며 잘못된 AAAA record를 함께 두지 않는다.
EC2를 stop/start하면 IP가 달라질 수 있으므로 그 경우 DNS를 다시 확인한다. 도메인 구매나 고정 IP 자원은 자동 생성하지 않는다.
도메인이 없으면 [sslip.io의 IP 기반 임시 이름](https://sslip.io/)을 별도 선택할 수 있지만 소유 도메인을 확보한 것으로 기록하지 않는다.

1. 현재 앱 보안그룹 한 개의 80/443 TCP 변경 권한을 준비한다. 기존 5173/8080 규칙은 전환 확인 전까지 유지한다.
   사용자 인라인 정책 합계 한도에 도달했으므로 `VirtualRoomDemoHttpsNetwork`를 고객 관리형 정책으로 생성해 연결한다.
   [범위 제한 template](../infra/aws/iam/demo-https-network-policy.template.json)의 실제 계정과 앱 SG를 확인한다.
2. [CI에서 검증한 공식 Caddy digest](../deploy/aws-demo/image.json)로 `edge-config.py`를 실행해 hostname과 이미지 고정 설정을 렌더링한다.
3. frontend API origin을 `https://<HOSTNAME>` 전체 origin으로 지정해 이미지를 빌드한다. 이 앱은 요청 경로에 `/api`를 이미 포함하므로 origin에 `/api`를 덧붙이지 않는다.
4. backend CORS에 새 origin을 반영하고, edge를 기존 `virtual_room_default` network에 연결한다. DB와 Redis는 재생성하지 않는다.
5. HTTP 전환, 인증서 hostname/신뢰 체인, 화면, API와 SSE를 외부에서 확인한다. 실패하면 기존 앱 경로를 보존한다.
6. 확인 후 이전 5173/8080의 public ingress를 제거하고 80/443만 공개한다. backend actuator는 edge로 공개하지 않는다.

```sh
python3 scripts/aws/demo/edge-config.py --hostname <HOSTNAME> --image caddy@sha256:<REVIEWED_DIGEST> --directory /opt/virtual_room/edge
docker compose -f /opt/virtual_room/edge/compose.json up -d
```

Caddy의 자동 HTTPS와 HTTP 전환은 [공식 계약](https://caddyserver.com/docs/automatic-https)을 따른다.
`/api` prefix를 보존하는 handle과 SSE flush는 [reverse proxy 계약](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy)을 따른다.
TLS key는 EC2의 private bind directory에 보존한다. query token이 로그에 남지 않도록 edge의 access/debug 출력을 보관하지 않는다.
현재 IAM DryRun은 보안그룹 변경에 UnauthorizedOperation을 반환했다. 정책 파일과 권한 반영, DNS 확인 전에는 HTTPS 완료로 기록하지 않는다.
위 준비 단계의 미변경 상태는 당시 이력이다. 후속 [실제 HTTPS 전환](evidence/aws-demo-readiness-20261117/https-activation.json)은 완료했으며, 현재 공개 포트 정리와 소유자 온보딩 상태는 최신 [브라우저 검증](evidence/aws-demo-readiness-20261117/https-browser-journey.json)을 따른다.

사용자 인라인 정책의 합계 한도와 고객 관리형 정책의 정책별 한도는 [IAM 공식 제한](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_iam-quotas.html)을 따른다.
