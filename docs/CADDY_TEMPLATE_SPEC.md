# 공통 Caddy 템플릿 계약

2026-12-05 사용자 요청: GCP renderer의 연속 문자열 치환을 제거하고 AWS/GCP가 같은 Caddy
템플릿에서 최종 설정을 직접 생성한다. 설정 생성의 리팩토링이며 실제 VM 배포·기동·edge reload는
이번 범위에 포함하지 않는다. 기존 [GCP 배포 결과](evidence/gcp-test-release-20261205/README.md)는 보존한다.

## 수락 기준

| ID | 동작과 오류 경계 | 검증 |
| --- | --- | --- |
| EDGE-01 | scripts/edge의 공통 renderer와 템플릿이 site 주소, core/catalog/game/frontend upstream, split 여부, private bridge 차단과 TLS 모드를 받아 Caddyfile을 한 번 생성한다. 완성한 Caddyfile의 replace 변환은 사용하지 않는다. 외부 template 의존성·클라우드/프로세스 호출은 추가하지 않는다. | `scripts/edge/tests/test_caddy.py`의 explicit_inputs, modes, exact_routes |
| EDGE-02 | 기존 CLI·함수 기본값과 Compose 구조를 유지한다. AWS legacy/split 두 경우, GCP test manual/automatic HTTPS와 두 routing mode 네 경우, production 세 role과 두 routing mode 여섯 경우의 전체 bundle은 수정 전 canonical JSON hash와 같고 Caddyfile도 원문과 같다. SSE, 관리 경로 차단, 로그 폐기·헤더를 유지한다. | `test_caddy.py`의 baseline_outputs 및 변경 전 fixture |
| EDGE-03 | site는 검증된 DNS hostname 또는 정확한 {$PUBLIC_HOST} 참조만 허용한다. upstream은 역할 네 개를 모두 지정한 host:port 또는 http(s)://host:port이며 개행·Caddy 문법·userinfo/path·잘못된 포트를 거부한다. TLS는 automatic/manual/tls-alpn만 허용한다. split 시 내부 bridge는 항상 공개 차단한다. AWS 공개 hostname/image 기존 검증과 GCP automatic HTTPS의 test-only guard도 유지한다. | `test_caddy.py`의 rejected_inputs, exact_routes; 기존 AWS/placement 회귀 |
| EDGE-04 | GitHub-hosted disposable runner에서 기존과 동일한 고정 Caddy image로 AWS/GCP의 서로 다른 Caddyfile 8개를 validate한다. GCP manual TLS에는 합성 일회성 인증서만 mount하고 --network=none을 사용한다. 실제 CA 발급·클라우드 인증·실서비스 요청은 하지 않는다. Compose parser는 GCP automatic HTTPS를 포함한 10개 조합을 검사한다. | `scripts/edge/check.py`, 후보 offline workflow; check_guard 테스트 |

## 생성 구조

공통 본문과 proxy route 템플릿은 Python 표준 라이브러리 string.Template으로 렌더링한다.
입력 값을 출력 문자열에 재귀적으로 치환하지 않으므로 Caddy의 {$PUBLIC_HOST} 문법도 보존한다.
TLS 모드는 공통 함수에서 선택한다. automatic은 기존 AWS 자동 HTTPS, manual은 기존 GCP 인증서
파일, tls-alpn은 테스트의 443 자동 인증서와 HTTP redirect 비활성화 설정이다.

AWS wrapper는 기존 서비스 이름·TLS 선택·Compose 네트워크와 ports를 전달한다. GCP wrapper는
환경별 TLS FQDN과 frontend 이름을 전달한다. 테스트의 Caddy 영속 volume은 기존대로 Compose가
관리한다. 공통 모듈/템플릿 파일을 함께 배포 controller checkout에 제공해야 한다.

## 검증 기록

스펙 `7514ec5` → 테스트 `86c8aba` → 구현 `47f1721` 순서로 작성했다.
수정 전 소스에서 8개 테스트 중 7개가 공통 모듈/검증기 부재로 error였고 기존 출력 검사는 통과했다.
기존 출력 fixture는 구현 전에 7514ec5에서 생성했으며 실제 비밀값·runtime 파일·cloud state를 포함하지 않는다.

[CI 47490649183](https://github.com/daven-park/virtual_room_test/actions/runs/47490649183)은 고정된 테스트
커밋을 별도 디렉터리에 checkout해 8개 중 7 error의 red를 재현하고, 현재 source에서 공통 템플릿 8개,
AWS demo 18개, 통합 라우팅 1개, placement 26개로 총 53개 unit test를 통과했다.
AWS 두 조합과 GCP 열 조합의 전체 bundle canonical hash 및 Caddyfile 원문이 기존 fixture와 같았다.
네트워크를 끈 컨테이너의 Caddy validate 8개와 Compose parser 10개를 통과했다.
기존 Terraform fmt·세 디렉터리 init/validate·plan mock 10개·합성 data 재시작/인증·Ansible syntax도 통과했다.

공통 renderer와 두 wrapper의 Caddy 생성에서 replace 호출을 제거했다.
설정과 예제의 파일 링크 2,620개, Actionlint 1.7.12, staged whitespace와 Gitleaks 8.30.1 검사를 통과했다.
운영 스크립트 변경이므로 앱 커버리지는 측정하지 않았다. 실제 VM·edge 설정은 재배포하지 않았고
기존 [GCP 실제 배포 근거](evidence/gcp-test-release-20261205/README.md)의 소스/상태는 그대로 보존한다.
