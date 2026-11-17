# GCP 이력을 보존한 AWS 실행 기준 전환

2026-11-17 사용자가 이전 GCP 수행 내용을 지우지 않고 AWS로 진행하도록 요청했다.
[현재 실행 기준](../../CLOUD_TRANSITION.md), [고정 항목 관측과 전환 근거](summary.json)를 따른다.

## 수행한 작업

- 기존 AWS 준비 브랜치 `a754266`을 백엔드 검증 작업에 통합했다. AWS와 UI worktree는 변경하지 않았다.
- 서울 AWS EC2와 ECR 상태를 읽었고 EKS 클러스터와 RDS instance가 없음을 확인했다.
  기존 EC2에서는 container 이름, 이미지, 상태만 읽었다. 환경변수, 비밀값, 응답 본문은 수집하지 않았다.
- GitHub repository의 현재 cloud를 aws로 지정하고 legacy GCP 실행을 false로 설정했다.
- GCP Build and Push Images, Deploy Dev VM, Deploy Production VM을 disabled_manually로 전환했다.
  PR CI와 Repository safety checks는 active로 유지했다.
- 기존 GCP workflow와 reusable 정의의 모든 job에 cloud와 legacy 실행 opt-in 조건을 추가했다.
  원래 inputs, steps, 의존성과 조건 본문을 보존했는지 원본과 직접 대조했다.
- GCP 준비 helper는 외부 cloud 명령 전에 기본값에서 종료하도록 했다.
- AWS image workflow를 수동 build-only로 준비했다. ECR 게시에는 통합 브랜치, OIDC 역할과
  명시적 frontend API 값이 필요하며 앱 배포나 Terraform apply를 수행하지 않는다.
- README와 문서 지도, PROGRESS, ROADMAP, 분야 명세, Git 규칙, 환경별 README에 현재 AWS와 과거 GCP를 구분했다.

## 보존한 이력

GCP Phase 6, Phase 7 evidence와 기존 아키텍처 파일은 검증 전 기준 `6050ac2`와 byte 수준에서 동일했다.
대조한 파일 수와 원래 GCP workflow 정의 보존 결과는 summary에 기록한다.
이전 PASS, FAIL, UNKNOWN, 처리량과 당시 미완료 작업을 수정하거나 AWS 성과로 옮기지 않았다.
GCP Terraform, GKE Helm과 Argo 선언을 삭제하거나 현재 AWS state로 재사용하지 않았다.

## 검증과 남은 작업

로컬은 문서 링크, AST, shell과 YAML 구문, 비밀정보 같은 가벼운 정적 검사만 수행한다.
테스트와 build는 Mac에서 수행하지 않는다. 통합 검증은 PR CI와 저장소의 Linux CI에서 진행하고
결과와 실제 검사 head를 summary에 기록한다. GCP source의 static mock 검증은 GCP 자원 접근이 아니다.

GitHub OIDC 게시 역할과 실제 frontend API origin은 미설정이며 ECR 게시를 실행하지 않았다.
현재 AWS EC2 이미지는 관측한 태그일 뿐 이번 작업 코드를 이미 배포했다는 근거가 아니다.
EKS, RDS, ALB 생성, 데이터 이동, GCP destroy, 앱 배포와 서비스 부하는 수행하지 않았다.
GCP의 실제 종료와 전체 잔존 비용 검증을 이번 문서 전환으로 완료했다고 기록하지 않는다.
