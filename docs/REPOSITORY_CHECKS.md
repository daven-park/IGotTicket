# 저장소 검증과 스킬의 역할

## 경계

개인 스킬 `virtual-room-experiment`는 개념 설명·작업 순서·검증 선택·결과 기록만 안내한다.
검사 구현은 저장소 scripts/ci와 workflow가 담당한다. 스킬은 사용자 홈에 설치되므로 Git clone에
자동 포함되지 않는다. 스킬이 없어도 아래 검사를 직접 실행할 수 있다.

## 로컬과 PR 검사

검사는 Git index(스테이징된 내용)를 대상으로 한다. 검토한 파일을 경로별로 add한 후 실행한다.

```bash
python3 scripts/ci/check-doc-links.py
python3 -m unittest discover -s scripts/ci/tests
bash scripts/ci/check-secrets.sh staged
bash scripts/ci/check-secrets.sh history
bash scripts/ci/check-infra.sh
```

- 링크 검사: inline 상대 파일/디렉터리 링크의 추적 여부. 외부 URL·heading anchor·reference-style 링크는 제외.
- Gitleaks 8.30.1: staged diff와 전체 reachable history를 구분. redaction 활성화, 탐지 시 실패.
  탐지 없음은 무유출 보증이 아니며 민감 파일·이미지·artifact 수동 점검은 SECURITY.md를 따른다.
- IaC: index를 임시 경로에 내보내 fmt, backend 비활성 init/validate, mock plan test, Helm lint/render 실행.
  실제 tfvars/state·GCP backend를 사용하지 않으며 apply나 클러스터 변경을 하지 않는다.
  provider 다운로드에는 네트워크가 필요하다. mock 성공은 quota/API 권한·서버 admission 검증이 아니다.
- [CI](../.github/workflows/repository-checks.yml)는 develop/main PR과 수동 실행에 동작한다.
  required status 등록·branch protection은 별도 저장소 설정이며 이번 작업에서 변경하지 않는다.

선택적 로컬 hook은 [.githooks/pre-commit](../.githooks/pre-commit)에 있다.
기존 hook 설정과 다른 worktree 영향을 확인한 뒤 `git config --local core.hooksPath .githooks`로 활성화한다.
이번 작업은 사용자 hook 설정을 자동 덮어쓰지 않는다. hook 우회가 가능하므로 CI도 유지한다.

## 좁은 탐지 예외

전체 history 검사에서 과거 `.github/workflows/pr-ci.yml`의 고정 JWT 테스트 문자열이 탐지됐다.
해당 값은 임시 CI 서비스의 테스트용이며 GKE runtime Secret을 참조하지 않는다.
현재 workflow는 실행마다 무작위 JWT_SECRET을 생성하도록 바꿨다.
`.gitleaksignore`는 commit `796dbabe60cc29e6e2ab48a058907ecdf30e5082`의
`generic-api-key`, 해당 파일 52행 fingerprint 한 건만 제외한다. 경로·규칙 전체 제외는 하지 않는다.
GitGuardian 등 다른 검사 도구의 경고를 닫았다는 뜻이 아니며 실제 자격 증명은 예외 처리하지 않는다.

도구 사용 기준: [Gitleaks 공식 문서](https://github.com/gitleaks/gitleaks).

## 2026-10-03 로컬 검증 결과

- 스킬 quick_validate 통과. 역할·승인 경계를 수동 검토했다. 실제 부하 실행을 통한 스킬 행동 검증은 미실행.
- 문서 링크 160개 대상 파일 확인, 링크 검사 회귀 테스트 4개 통과.
- Gitleaks 8.30.1 staged 및 192개 commit history 검사 통과(위 fingerprint 1건 제외).
  무작위 합성 토큰 stdin 검사에서 exit 1을 확인했다. 값·원본 탐지 출력은 보관하지 않았다.
- Terraform fmt 및 6개 root/module validate, mock plan test 4개 통과. Helm chart 2개 lint/render 통과.
- workflow/스킬 YAML 파싱 및 shell 문법 검사 통과. 실제 GitHub Actions 실행은 아직 하지 않았다.
- 기존 누락 Terraform 소스·테스트·README·lock 파일을 검토해 Git 반영 대상으로 포함했다.
  실제 tfvars/backend.hcl/state/plan은 제외했다. 기존 클라우드 리소스는 변경하지 않았다.

## 다음 실행

[Phase 7 계획](PHASE7_SINGLE_POD_CAPACITY.md)에 따라 지속 부하 runner를 구현·검증한다.
현재 검사는 부하를 생성하지 않으며 클라우드 비용 상한·복구 gate를 대신하지 않는다.

## 안전한 unittest 진단

Frontend와 UX의 테스트별 허용 필드·비밀 패턴 대체·고정 실패 분류는
[CI-EVIDENCE 계약](../scripts/ci/SAFE_UNITTEST.md#frontend--ux-per-test-evidence-ci-evidence)을 따른다.
`documents` job의 `scripts/ci/tests/test_*.py` discovery가 해당 합성 fixture 회귀도 실행한다.

[실행기와 필드 계약](../scripts/ci/SAFE_UNITTEST.md)을 따른다. 현재 checkout source를 실행하므로 index 검사와 구분하며, 실제 테스트는 기존 VM/CI에서 수행한다. CI는 parser 의존성을 [고정 목록](../scripts/ci/requirements-rollout.txt)으로 job 전용 venv에 설치한다. 원시 테스트·subprocess 출력은 보관하지 않고 안전한 결과만 실패 시에도 artifact로 남긴다.

기본 skip 판정은 기존 unittest와 같으며 skip 수/식별자를 명시한다. Collector/Helm을 모두 준비한 VM 완전 회귀는 `--fail-on-skip`을 선택한다. 0개 discovery·출력 실패·진단 budget 초과는 exit2이며 원래 test exit는 별도 보존한다. 이 helper의 정상 동작이 실제 app 부하/guard PASS를 뜻하지 않는다.
