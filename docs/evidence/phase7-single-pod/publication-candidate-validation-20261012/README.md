# 게시 후보 분리·VM 이미지/오류 fixture 검증 — 2026-10-12

## 변경의 목적

새 JAR을 활성 request profile에 먼저 기록하면 기존 dev image의 artifact 검증과 Helm guard가
어긋난다. [고정 게시 후보](../../../../scripts/ci/phase7-publication-candidate.json)를 분리하고,
publisher가 후보 schema·VM backend 성공 근거·source/JAR·agent lock을 인증 전에 확인하도록 했다.
후보 byte SHA를 준비 summary에 기록하고 게시 단계에서 다시 대조한다. 임의 경로·미검증/skip된
근거·다른 source·main/자동 실행·다른 저장소는 거부하며 활성 profile/dev values는 그대로다.

[수락한 적용 계획 1~2단계](../../../PHASE7_DIAGNOSTIC_ROLLOUT_PLAN.md)에 따라 기존 VM에서 검증했다.
Mac은 코드/문서·Git·원격 제어와 가벼운 정적 검사만 수행했다.

## 최종 결과

- [전체 Phase7·CI/publisher 회귀](validation-summary.json): source `ba56f33`, 167 tests PASS,
  failure/error/skip 0. 실제 pinned Collector privacy·Helm과 후보 거부/게시 mock를 포함한다.
- [bootJar·Helm·로컬 이미지·격리 fixture](runtime-summary.json): 모두 PASS.
  새 bootJar는 이전 backend 95 tests 근거와 같은 SHA다. backend 소스가 바뀌지 않아 전체 backend
  테스트는 재실행하지 않고 새 source snapshot에서 bootJar를 재현했다.
- VM에서 reusable workflow YAML을 파싱했다. Helm lint와 9개 객체 렌더 결과가 develop baseline과
  같고, 활성 profile/tools lock/dev values bytes도 동일하다.
- local image `phase7-local:ba56f338937c`의 linux/amd64·source label·내부 JAR/agent SHA를 확인하고
  그 이미지로 앱을 실행했다. local image ID는 registry manifest digest가 아니며 `pushed=false`,
  `registry_digest=null`이다. JAR/agent는 Git에 넣지 않는다.
- 임시 PostgreSQL lock/풀 대기와 Redis 지연을 주입했다. JWT Redis timeout의 HTTP503·Retry-After1,
  `source=JWT_REVOCATION code=REDIS_TIMEOUT status=503`과 같은 nonce를 확인했다.
  client503에서 구성한 최초 stop nonce에 실제 서버 FAILURE를 `StopCauseLink`로 대조했다.
  이는 실제 GKE runner 실행을 뜻하지 않는다. 이후 정상 입장·퇴장과 snapshot404로 세션 삭제를 확인했다.
- known 요청6개/정제 span48개, HTTP·DB acquire/query·Redis 역할과 nonce/parent coverage PASS.
  실행 중/최종 점진 회수 2회, 미회수 byte·partial tail·orphan0이다. final 회수 elapsed0.0011초는
  VM 파일 읽기 수치이며 kubectl 네트워크 비용이나 GKE capacity를 측정하지 않았다.
- [source SHA 대조](source-verification.json)에서 현재 Python 소스와 검증본이 일치했다.

## ERROR 표시에서 발견한 문제와 보완

[초기 회귀](initial-validation-summary.json)는166개 PASS였고
[초기 runtime](initial-runtime-summary.json)도 기능 gate를 통과했지만 `agent_logs_mention_error=true`였다.
이 필드는 Collector와 backend의 전체 buffer에서 ERROR 문자열을 찾으므로 agent 오류라고 해석할 수 없었다.
초기 결과를 삭제하지 않고 fixed logger/type marker 분류를 추가해 새 snapshot으로 다시 검증했다.

최종 bounded backend tail에서는 지연 주입 전 ERROR header0, 이후 Spring scheduled-task
error header1과 RedisCommandTimeoutException/QueryTimeoutException 타입을 확인했다.
agent/미분류 ERROR header0, Collector/tool tail의 ERROR marker도 없었다. fixture의 제어된 Redis 지연과
함께 관측한 결과이며, 단순 시각 일치만으로 다른 환경의 exclusive 원인을 증명하지 않는다.
이 검사는 64KiB tail과 허용 marker에 한정하며 모든 로그의 무오류·무손실 보증이 아니다.
원문·SQL·Redis 키·계정/토큰·exception message는 기록하지 않았다.

임시 Redis에서 NOSCRIPT4·evalsha failed_calls4도 수치로 남겼다. 요청/복구 gate는 통과했다.
이 초기 스크립트 호출 구간의 서버 reply 수치를 JWT client timeout과 같은 원인으로 표시하지 않는다.
SDK loss는UNKNOWN, fixture Collector delta는 미수집이다. required coverage만으로 Collector 전체
counter/loss 검증을 대체하지 않는다. 실제 idle/5VU에서 이 관측을 검증해야 한다.

## 정리와 남은 경계

두 실행 모두 초기 Docker/socket/containerd inactive, container/volume0이었다. 마지막 runtime에서
소유 임시 DB/Redis/app·volume을 정리해 container/새 volume0과 service inactive 복원을 확인했다.
검토된 source/safe JSON·bootJar·로컬 후보 image는 VM private에 보관하며 runtime은 실행 중이지 않다.
[원격 archive/worker 점검](cleanup-summary.json)에서 archive4개 제거·worker0·service inactive/자동 시작 disabled를 확인했다. stdout/stderr와 렌더 YAML은 메모리에서 폐기했고
임시 credential·원시 trace/log와 Gradle report는 Git에 없다.

registry writer 인증/게시·PR/push·dev values/Pod 변경·실제 VM runner 디렉터리 교체·dev 계정 생성/
idle/5VU·고부하·replica/HPA/IaC/IAM/scope 변경은 미실행이다. 기존 Cloud SQL/Memorystore를 조작하거나
종료한 redis-fault를 재생성하지 않았다. 과거 FAIL/#96 UNKNOWN·20MiB gate는 유지한다.

다음은 최종 구현 diff/근거 검토→수락한 revision의 구현 PR/push·CI 게시→별도 values/runner 적용→
실제 idle/5VU tool gate다. 후보 JSON을 CI 게시 성공이나 dev 적용 완료로 해석하지 않는다.


## 커밋 전 검사

상대 파일 링크675개·staged whitespace 검사와 Gitleaks staged/history271개 commit 검사를 통과했다.
안전한 JSON 근거의 JWT/private key/header/setup data 보조 패턴 검사에도 일치가 없었다.
GitGuardian/원격 CI는 이번 범위에서 실행하지 않았다. 검사를 전체 무유출 보증으로 표현하지 않는다.
