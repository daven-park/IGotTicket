# Git 비밀정보 유출 방지 체크리스트

소스 코드뿐 아니라 문서, 테스트 결과, 스크린샷, 로그, CI artifact와 Git 이력에도 적용한다.
개인/private 저장소도 비밀정보 저장소가 아니다. 이 문서는 점검 절차이며 자동 차단 장치나
전체 Git 이력의 무유출을 인증하는 결과 보고서가 아니다.

## Git에 넣으면 안 되는 내용

| 대상 | 이 프로젝트의 주의 항목 |
| --- | --- |
| 비밀번호·토큰 | DB/Redis 비밀번호, JWT 서명 키, access/refresh JWT, GitHub PAT, Argo CD 초기 비밀번호·토큰 |
| 클라우드·접속 키 | GCP 서비스 계정 JSON, ADC 자격 증명, SSH/TLS 개인 키, kubeconfig 토큰·client key |
| Kubernetes Secret | `data`의 base64도 암호화가 아니다. Secret YAML 및 Secret 조회 출력 |
| Terraform 실제 값·상태 | 실제 `terraform.tfvars`, `*.auto.tfvars`, state/backup, 저장된 plan·plan JSON, `.terraform/` |
| 로컬 설정 | 실제 `.env*`, 비밀값이 있는 application YAML, 인증정보가 포함된 URL·backend 설정 |
| 테스트·운영 자료 | 토큰 CSV, k6 원시 summary의 `setup_data`, Authorization/Cookie 헤더, 민감한 응답 본문·DB dump |
| 개인정보 | 실제 이용자 이메일·전화번호·결제정보·세션 ID 및 이를 포함한 로그·화면 캡처 |

예제 파일에는 환경변수 참조 또는 `<REQUIRED_SECRET>` 같은 명확한 표시만 둔다.
동작 가능한 샘플 비밀번호를 하드코딩하지 않는다. Terraform의 `sensitive`는 출력 마스킹이지
state에서 값을 제거하는 기능이 아니다. 공개 프런트엔드 번들에도 비밀값을 넣지 않는다.

## 저장·기록 원칙

- 실제 비밀값은 승인된 Secret Manager/CI secret 등에서 주입한다. GitOps에는 비밀값 자체를 커밋하지 않는다.
- `.gitignore`는 보조 수단이다. 이미 추적된 파일·과거 커밋·다른 경로의 복사본은 보호하지 않는다.
- 디버깅 중 `set -x`, 환경변수 전체 출력, Secret 조회 결과 복사, 인증 헤더 로그를 피한다.
- 보고서는 필요한 수치만 허용 목록으로 추출한다. 일부를 마스킹했다는 이유로 원본을 보관하지 않는다.
- 검색 결과에는 값이 아닌 **파일명만** 출력한다. 발견한 값을 채팅·이슈·PR에 붙여넣지 않는다.

## 커밋 전 필수 점검

자동 검사 명령과 범위는 [저장소 검사](docs/REPOSITORY_CHECKS.md)를 따른다.
Gitleaks 검사가 GitGuardian 검토·수동 점검·자격 증명 교체를 대체하지 않는다.

1. `git status --short`와 `git diff --cached --name-only`로 대상 파일을 확인한다.
   `git add .` 대신 검토한 경로를 명시한다. 생성 파일·스크린샷·압축 파일도 확인한다.
2. `git check-ignore -v -- <검사할-실제-파일>`로 ignore 여부를 확인한다.
   `git ls-files -- <검사할-실제-파일>`에 나오면 이미 추적 중이다. ignore 추가만으로 해결되지 않는다.
3. 아래 보조 검색으로 **스테이징된 내용**의 위험 패턴을 확인한다. 결과는 파일명만 표시된다.

   ```sh
   git grep --cached -I -l -E 'eyJ[A-Za-z0-9_-]+\.|BEGIN ([A-Z]+ )*PRIVATE KEY|"private_key"[[:space:]]*:|Authorization:[[:space:]]*Bearer|setup_data' -- .
   ```

   일치 없음의 종료 코드 1은 정상이다. 문서·탐지 코드의 패턴 자체도 일치할 수 있으므로
   로컬에서 맥락을 확인한다. 임의 비밀번호·인코딩된 값·이미지·과거 이력을 모두 탐지하지 못한다.
   **검색 결과 없음은 안전 보증이 아니다.**
4. 설정된 GitGuardian 등 전용 검사 결과도 확인한다. 경고는 실제 유출인지 조사한 뒤 처리한다.
   예제라는 이유로 경로나 규칙 전체를 제외하지 않는다. 검사가 없다면 검사 완료로 기록하지 않는다.
5. 비밀값이 없음을 확인한 후 로컬에서 staged diff를 검토하고 `git diff --cached --check`를 실행한다.
   변경하지 않은 파일, 바이너리, 외부 링크·첨부 파일은 별도로 확인한다.
6. push 후 CI/보안 경고를 확인한다. 기록에는 검사 범위·방법·결과만 남기고 탐지된 값은 기록하지 않는다.

## 발견·유출 시 대응 순서

1. 커밋/push/로그 공유를 중단하고 노출 범위를 파악한다. 값 대신 경로·커밋 ID·시각을 기록한다.
2. 커밋 또는 외부 공유된 실제 자격 증명은 발급처에서 **폐기·교체**한다.
   JWT 파일 삭제는 토큰 무효화가 아니다. 서명 키 교체는 사용자 로그아웃 등 서비스 영향을 확인한다.
3. 안전한 주입 경로에 새 값을 반영하고 연결·서비스 정상 동작을 확인한다.
4. 작업 파일과 stage에서 값을 제거한다. 최신 파일 삭제만으로 과거 커밋에서 사라지지 않는다.
   이력 재작성·force push는 협업자 영향과 승인 범위를 확인한 뒤 별도로 진행한다.
5. PR diff, CI 로그/artifact, 캐시, 릴리스 첨부, 공유 문서·스크린샷도 조사하고 접근 제한·삭제한다.
   포크나 타인의 clone까지 회수됐다고 단정하지 않는다.
6. 재검사 후 원인·노출 범위·폐기/교체 여부·재발 방지·남은 조치를 비밀값 없이 기록한다.

## Phase 6 적용 사례

2026-10-03, k6 summary에 `setup_data.tokens`가 포함되는 것을 커밋 전 검사에서 발견했다.
해당 실행의 요약 파일은 커밋·push 전에 인증 데이터를 제거했다. 실행기는 원시 summary를
repo 밖 임시 디렉터리에 저장하고 `metrics`, `root_group`만 추출하며, 추출 결과에 JWT 패턴이
있으면 저장을 거부하도록 수정했다. 허용 필드 안에도 다른 형태의 비밀값이 생길 수 있으므로
수동·전용 검사를 계속 적용한다.

- [Phase 6 부하 테스트 결과](docs/PHASE6_GKE_LOAD_TEST.md)
- [테스트 데이터 보존·정리 정책](docs/PHASE6_TEST_DATA_POLICY.md)
- [Phase 6 완료 기준](docs/PHASE6_EXIT_CRITERIA.md)

새로운 실행 결과에도 이 체크리스트를 적용한다. 자동 검사 도입 여부와 보안 조치 기록은
실제 구성·검증 결과에 맞춰 계속 갱신한다.

Phase 7 실패 진단은 [로그 계약](scripts/load/PHASE7_RUNNER.md)을 따른다.
명령 stderr는 메모리에서 고정 분류만 추출하고 원문·명령 인자·인증 헤더·응답 본문은 보관하지 않는다.
안전한 JSONL도 검토·비밀정보 검사를 통과한 파일만 Git 근거에 포함한다.

Phase 7 서버 trace는 [정제·관측 계약](docs/PHASE7_SERVER_TRACING.md)을 따른다.
원시 OTLP·agent/Collector 디버그 로그·SQL·HTTP 속성은 Git에 저장하지 않는다.
Collector 정제 후 파일도 reader의 allowlist 검사를 통과한 nonce/시간/역할/수치형 상태만 근거로 사용한다.
선행 준비에서는 원시 JFR recording을 수집하지 않았다. 2026-10-14 수락한
[GC 후보 VM 검증](docs/evidence/phase7-single-pod/numeric-retention-validation-20261014/README.md)은
VM 소유 전용 repository에서 선택한3개 이벤트의 임시 raw chunk를 생성하고 숫자만 추출했다.
선택 event/stack OFF·canary·물리 budget을 검증하고 close/finally에서 소유 chunk를 제거한다.
원시 JFR dump/업로드·Git/CI artifact 저장은 금지하며 실제 dev 활성화는 별도 적용 경계다.

CI unittest 실패는 [안전한 실행/기록 계약](scripts/ci/SAFE_UNITTEST.md)에 따라 test ID·고정 예외 분류·저장소 소스 위치·원래 판정/출력 byte 수만 artifact로 남긴다. 원시 stdout/stderr·예외 메시지·skip 사유·subtest parameter repr은 보관하지 않는다. artifact 파일 존재만으로 PASS를 판단하지 않고 실행 exit·CI job 결과·저장 성공을 함께 확인한다.
