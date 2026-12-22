# 문서 지도

[요청 시 가동하는 GKE dev 환경](GKE_ON_DEMAND_DEV.md)은 기존 서버와의 분리 기준을 설명한다.

[game 챌린지 결과와 core 포인트 지급 정합성 계획](GAME_CORE_TRANSACTION_PLAN.md)은 독립 DB에서의 제출, 지급 재시도, 정합성 검증을 다룬다.

[game과 core 포인트 정산 트러블슈팅](GAME_CORE_SETTLEMENT_TROUBLESHOOTING.md)은 기준 재현, outbox 비교, dev 검증 범위를 기록한다.

[게임 콘텐츠 로드맵](GAME_CONTENT_ROADMAP.md)은 연습 콘텐츠별 상태와 다음 작업의 시작점을 정리한다.

2026-12-07 [GKE develop 자동 배포와 main 검증](GKE_CICD_RUNBOOK.md)을 연결 중이다. develop만 기존 테스트에 배포하고 main 앱은 검증만 한다. AWS 자동 배포는 해제하고 원본 데이터는 보존한다.

2026-12-07 현재 GCP 테스트: [새 데이터로 GKE·igott DuckDNS 전환 결과](evidence/gke-fresh-start-20261207/README.md). AWS 데이터는 이전하지 않았고, 평일 09–18시 운영한다. [계약](GKE_CORE_GAME_SPEC.md)·[배포 절차](../deploy/gke-test/README.md)를 따른다.

2026-12-07 00시대 [GKE 기반 배포·인증 대기 기록](evidence/gke-test-cutover-20261207/README.md)은 이전 상태로 보존한다. 이후 취소된 AWS 데이터 이전과 완료한 주소 전환은 위 최신 결과를 따른다.

2026-12-05 [공통 Caddy 템플릿](CADDY_TEMPLATE_SPEC.md)으로 AWS/GCP 설정 생성을 정리하고 기존 출력 동등성을 검사한다.

2026-12-05 [GCP 테스트 배포 계약](GCP_TEST_DEPLOYMENT.md)과 [실제 배포 결과·현재 상태](evidence/gcp-test-release-20261205/README.md). 테스트 환경을 배포·검증한 뒤 운영 시간 밖 중지했다. Production은 후보 상태다.

2026-12-05 [테스트 예약 가동](GCP_TEST_COMPACT_SPEC.md#예약-가동-계약--2026-12-05)을 한국시간 평일 09–18시로 선언했다. 실제 GCP 활성화와 부팅 검증은 배포 단계다.

2026-12-05 [테스트 환경 비용 절감 구성](GCP_TEST_COMPACT_SPEC.md)을 작성했다. 단일 VM·로컬 데이터 컨테이너 후보이며 실제 GCP 적용 전이다.

2026-12-02 offline proposal for review: [GCP test and production VM placement](GCP_VM_PLACEMENT.md).

See the [offline integrated rollout acceptance](services/integrated-rollout.md) for the combined candidate.

The [standalone practice contract](services/standalone-practice.md) covers the game image, private core interface and database reconciliation.

- [GCP MSA 1단계 외부 콘서트 조회 후보](GCP_CONCERT_CATALOG_SPEC.md)

게임 백엔드의 현재 통합 검증 범위와 실행 근거는 [practice 전 구간 통합 검증](services/practice.md#백엔드-전-구간-통합-검증-2026-11-24)을 따른다.

2026-11-18 [AWS 후속 보완](evidence/aws-demo-followups-20261118/README.md)을 순서대로 진행한다. STAB-01의 순서 독립 회귀를 원격과 독립 검토로 확인했고 PRICE-01~03은 red 후 구현해 PR 검증 중이다. 공개 포트/관리자와 PR150 검증은 후속 단계다.

2026-11-18 사용자 승인과 권한 추가 후 [실제 develop CI 배포](evidence/aws-develop-ci-20261118/live-deployment.json)를 완료했다. 최신 develop `c1d15c8`의 테스트, ECR 게시와 SSM 배포가 모두 성공했고 main은 변경하지 않았다. 새 UX의 실제 가입/로그인, 대기 창 인계, 5단계 예매와 취소/로그아웃을 확인한 뒤 임시 계정을 정리했다. DB/Redis와 edge를 유지했고 32좌석 모두 복구했다. 아래 IAM/배포 미실행 표시는 당시 이력이다.

2026-11-18 [develop AWS CI 통합](evidence/aws-develop-ci-20261118/README.md)을 커밋하고 최신 UX develop을 merge했다. main과 앱 소스는 변경하지 않았고, 테스트 선행 gate와 제한된 EC2 배포를 구현했다. 독립 검토의 rollback 지적을 수정했고 전체 build-only CI를 통과했다. 별도 IAM 역할과 실제 자동 배포 활성화는 대기 상태다.

2026-11-18 [develop AWS CI 계약](AWS_DEVELOP_CI_SPEC.md)을 구현 중이다. main을 변경하지 않고 테스트와 저장소 검사 후 고정 EC2 배포를 연결한다. 별도 IAM 배포 역할과 명시적 활성화가 필요하며 현재 실제 자동 배포 완료를 의미하지 않는다.

2026-11-18 AWS 재로그인 후 [HTTPS 흐름 후속 검증](evidence/aws-demo-readiness-20261117/https-browser-journey.json)의 `followup`을 완료했다. 실제 HTTPS 대기열/SSE, 토큰, 예매/취소와 정리 PASS, 브라우저 검증 계정도 삭제했다. 최종 합성 계정 0, 미취소 데모 예매 0, 데모 32좌석 모두 가용이다. 정상 브라우저 흐름과 공개 HTTPS 대기열 API 검증을 구분하며, 가격 안내 불일치는 미해결이다. 아래 로그인 대기 상태는 당시 이력이다.

2026-11-18 [실제 HTTPS 브라우저 예매 검증](evidence/aws-demo-readiness-20261117/https-browser-journey.json)에서 가입, 로그인, 같은 좌석 2회 예매/취소, 이력과 로그아웃을 확인했다. 좌석은 16→15→16으로 복구됐다. 가격 안내 30,000원과 실제 VIP 좌석 50,000원 불일치를 발견했다. 혼잡 시 브라우저 대기열 분기는 미실행이며, 공개 HTTPS 대기열/SSE 확인과 임시 계정 삭제는 AWS 로그인 만료로 대기 중이다. 기존 공개 포트도 아직 접근 가능하다.

2026-11-17 [igott HTTPS 실제 전환](evidence/aws-demo-readiness-20261117/https-activation.json)을 완료했다. 기존 앱 포트 정리와 관리자 온보딩, HTTPS 브라우저 전체 예매 검증은 [실행 절차](AWS_DEMO_RUNBOOK.md)를 따른다. 아래 상태는 앞선 시점의 이력이다.

2026-11-17 AWS 데모 공연과 실제 반복 예매/취소, V4, 이전 이미지 복귀와 재복귀, 임시 DB 복원을 확인했다. [후속 실행과 독립 검증](evidence/aws-demo-readiness-20261117/README.md)을 따른다. [HTTPS와 관리자 온보딩](AWS_DEMO_RUNBOOK.md)은 DuckDNS 주소와 SG 정책 연결 후 진행하며 아직 완료로 기록하지 않는다.

2026-11-17 [기존 AWS EC2 배포](AWS_EC2_RELEASE.md)를 완료했다. 검증된 develop 소스로 실제 화면과 API, DB migration과 기존 데이터 컨테이너 보존을 확인했다. [실행 결과와 첫 실패 이력](evidence/aws-ec2-release-20261117/README.md)을 따른다. 리팩토링은 별도 하위 에이전트 작업이며 이번 앱 이미지에는 포함하지 않았다.

현재 실행 기준은 AWS다. 이전 GCP 수행 내용과 전환 배경은 [클라우드 전환 기준](CLOUD_TRANSITION.md)을 따른다.
AWS EC2의 실제 상태, EKS 후보와 다음 작업은 구분하며 GCP 기록을 AWS 성과로 바꾸지 않는다.

- [AWS 데모 실행과 운영](AWS_DEMO_RUNBOOK.md)
- [현재 AWS 실행과 전환 기준](CLOUD_TRANSITION.md)
- [AWS 인프라와 검증 진입점](../infra/aws/README.md)
- [AWS EKS 준비 계획](AWS_EKS_MIGRATION_PLAN.md)
- [AWS 전환 작업과 보존, CI 근거](evidence/cloud-transition-20261117/README.md)

## AWS 준비와 검증 기록

2026-11-17 [Controller 권한과 runtime Secret 후보의 원격 검증](evidence/aws-eks/controller-secret-20261117/README.md)을 기록했다. [Controller 설정](../deploy/controllers/README.md), [Secret 주입](../scripts/aws/RUNTIME_SECRET.md) 계약과 실패 보고서 보존 회귀를 추가했으며 실제 설치/주입은 미실행이다.

2026-11-17 [AWS 검증 VM 도구 준비와 원격 회귀](evidence/aws-eks/20261117/README.md)를 완료했다. 최초 ensurepip 실패와 복구, 단위/mock16개 PASS, 설정 재적용 changed0, provider lock을 기록했다. 실제 AWS 자원 생성과 앱 배포는 미실행이다.

2026-11-17 [AWS EKS 노드2대 비용 절감 이전](AWS_EKS_MIGRATION_PLAN.md)을 사용자 수락 후 별도 워크트리에서 구현 중이다. [AWS 구현/검증 진입점](../infra/aws)을 따른다. 실제 생성·부하·GCP 전환은 미실행이며 과거 Phase7 실행 지시를 재개하지 않는다.

## 이전 GCP 시기의 진입 기록

아래 내용은 GCP에서 진행하던 당시 단계다. 현재 AWS에서 실행하라는 지시가 아니다.

현재 #134의 [READY 전제 재현·controlled WAITING VM 선행 검증/보존·종료 근거](evidence/phase7-single-pod/retry-state-validation-20261026/README.md)를 확인한다. 실제 증량 전 절차는 [현재 진입 조건](PHASE7_BOUNDED_CAPACITY_ENTRY.md#현재-중단과-다음-순서)을 따른다.

앞선 #134의 [격리 VM 통합 실패·진단 보완·회귀/정리 이력](evidence/phase7-single-pod/bounded-capacity-validation-20261026/README.md)은 보존한다. 당시 저장 경계 미완료 상태와 위 후속 조건부 선행 검증을 구분한다.

2026-10-26 [#134 첫 실제 VM 통합의 drain FAIL·직접 원인·수정 검증](evidence/phase7-single-pod/bounded-capacity-validation-20261026/README.md)을 기록했다. 원래 실패·별도 보존/정리 PASS를 유지하며 수정 통합은 재검증 중이다.100VU 이상은 보류한다.

2026-10-26 [#134 격리 VM fixture 후보](PHASE7_BOUNDED_CAPACITY_ENTRY.md)를 구현하고 VM 단위 회귀를 통과했다. 실제 고정 이미지의 통합·저장 경계 검증과100VU 이상 진입은 아직 완료하지 않았다.

2026-10-26 [실제 bounded5 측정·회복·종료 점검·누적 읽기 전용 보존 하위 gate](evidence/phase7-single-pod/bounded5-readonly-20261026/README.md)를 통과했다. 다음은 [#134 유한 실험의 VM 저장 여유·중단 후 drain 검증](PHASE7_BOUNDED_CAPACITY_ENTRY.md)이며100VU 이상·일반 C5·원래7-04/05는 아직 남아 있다.

2026-10-26 [유한 무삭제 실험의 진입 조건과 남은 VM 검증](PHASE7_BOUNDED_CAPACITY_ENTRY.md)을 명시했다. bounded5/읽기 전용 누적 보존과 전체 C5 live 정리를 구분하며 #134의 저장 여유 검증 전100VU 이상은 보류한다.

2026-10-26 [보존 검증의 TTL·옛 schema 후속 보완](evidence/phase7-single-pod/preservation-negative-validation-20261025/README.md)을 기존 VM에서 통과했다. 최초 검증 한계와 후속 suite를 구분하며 bounded/C5 결합 검증을 이어간다.

2026-10-25 [보존 도구의 거부 경로 VM 검증](evidence/phase7-single-pod/preservation-negative-validation-20261025/README.md)을 완료했다. 다음은 최신 PASS/과거 FAIL 이력을 분리한 bounded/C5 후보 검증이다.

2026-10-25 [PR128 병합·진단 runner 적용/동일5VU 측정·회복·누적 보존 PASS](evidence/phase7-single-pod/numeric-diagnostic-retest-20261025/README.md)를 확인했다. 이전 numeric 오류는 미재현이며 과거 FAIL/원인 UNKNOWN을 유지한다. 다음은 bounded5/C5 후보 검증·실제 gate이며 증량과 원래7-04/05 확장 비교는 남아 있다.

앞선 실행/진단 준비 시점 기록: 2026-10-25 [idle PASS·full5 numeric 중단/종료 후 점검·실패 trace 보존](evidence/phase7-single-pod/full5-numeric-stop-20261025/README.md)을 기록했다. 원래 stage/recovery/evidence FAIL과 별도 worker0·세션0·서비스 정상을 구분한다. #127 진단 로깅·VM 회귀·읽기 전용 실관측을 완료했으며 새 VM 진단 실행과 증량은 보류한다.

- [2026-10-25 실제 bounded 이미지 전환·중단/후속 검증](evidence/phase7-single-pod/bounded-live-rollout-20261025/README.md)

> 2026-10-03 정리. [프로젝트](../README.md) · [에이전트 규칙](../AGENTS.md) · [보안](../SECURITY.md)

## 사용 원칙

PROGRESS는 현재 상태, ROADMAP은 순서, Phase 기록은 검증 근거다.
실제 코드·migration·배포 선언과 문서가 다르면 근거를 확인해 문서를 수정한다.
목표와 과거 기록을 구현 완료로 해석하지 않는다. 전체 문서의 런타임 재검증을 뜻하는 정리는 아니다.

## UX 검증

- [UX 재설계 회귀 검증](evidence/ux-validation-20261118/README.md): 팝업·대기열·예매·공통 화면, red/green과 CI gate.

## 현재 기준·규칙

- [백엔드 테스트와 커버리지](BACKEND_TEST_COVERAGE.md): 누락 회귀 보완, 전체 production 측정과 CI gate, 실행 제약
- [백엔드 AWS 검증 근거](evidence/backend-test-coverage-20261117/README.md): 최초 실패와 수정, 전체 회귀와 커버리지, 임시 자원 정리
- [독립 에이전트 검증](evidence/backend-test-coverage-independent-20261117/README.md): 별도 실행기의 실제 재현, 계약 누락 발견과 수정, 최종 gate와 정리

- [진행 현황](PROGRESS.md), [로드맵](ROADMAP.md), [미구현 기능](PENDING_FEATURES.md)
- [Git 규칙](GIT_RULES.md), [코딩 규칙](CODING_CONVENTIONS.md), [아키텍처 안내](ARCHITECTURE_READINESS.md)
- [API](API_SPEC.md), [DB](DB_SPEC.md), [Backend](BACKEND_SPEC.md), [Frontend](FRONTEND_SPEC.md), [Flyway](FLYWAY_MIGRATION_GUIDE.md)
- 서비스 계약: [공통](services/common.md), [인증](services/auth.md), [사용자](services/user.md),
  [공연](services/concert.md), [예매](services/booking.md), [대기열](services/queue.md),
  [문의](services/inquiry.md), [관리자](services/admin.md), [연습 게임](services/practice.md),
  [찜](services/wishlist.md).
  계획 API의 구현 여부는 별도 확인한다.
- [실전 개인 모드 계약](services/real.md#결정-2026-12-12): 2026-12-12 결정과 남은 확인. [API](API_SPEC.md#실전-개인-모드-api-p5), [V9](DB_SPEC.md#실전-개인-모드-v9), [P5 수락 기준](UI_RESTRUCTURE_PLAN.md#p5-실전-개인-모드-core-프론트).
- [P7 포인트 서비스 계약](services/points.md), [API와 프론트 mock](API_SPEC.md#포인트-api-p7), [V11 원장](DB_SPEC.md#포인트-원장-v11), [수락 기준과 테스트 이름](UI_RESTRUCTURE_PLAN.md#p7-포인트-core-프론트)
- [P9 펫 키우기 명세](services/pet.md)
- [R-1 auth/user 계획](R1_AUTH_USER_PLAN.md): 소스 조사, 계약 불일치와 후속 수락 기준, 구현 미착수
- [T-0 최초 원격 측정](evidence/test-tooling-20261117/README.md): red와 green, frontend 최초 baseline, 미완료 범위
- [테스트 도구 계약](TEST_TOOLING_SPEC.md): T-0 측정 분모, baseline 비하락과 변경 줄 gate
- [테스트 정책](TEST_POLICY.md): 모든 코드 변경의 SDD·TDD·커버리지 95% 기준과 기존 기능 리팩토링 계획
- [에이전트 작업 지시문](AGENT_WORK_RULES.md): 에이전트가 실제로 저지른 실수를 반복하지 않기 위한 실행 규칙(지시서·커밋 순서·리베이스·로컬 CI·시간 의존 테스트·결정 표기)
- [화면 구조 개편 계획](UI_RESTRUCTURE_PLAN.md): 티켓팅 연습장 방향 개정(2026-12-11). 내비게이션 2탭, 연습 홈, 서버 시계, 빠른 클릭, 실전 모의 티켓팅(개인·공용), 포인트·배수 도전·펫 기획
- [티켓팅 연습 게임 명세](PRACTICE_GAME_SPEC.md): 예매와 분리된 독립 게임 서비스(프론트 라우트 + 게임 전용 백엔드, 서버 기록·랭킹, 인증 공유)의 단일 기준
- [연습 게임 TDD 가이드](PRACTICE_GAME_GUIDE.md): PRAC 구현을 ID 단위 red→green으로 진행하는 순서와 검증 기준
- [콘텐츠 확장 명세](CONTENT_SPEC.md): 장르·오픈 예정·찜·랭킹의 SDD 기준(요구사항·수락 기준·테스트). 연습 게임은 위 분리 명세로 이동
- [외부 공연 수집 명세](CONCERT_AGGREGATOR_SPEC.md): 멜론티켓·YES24 수집, 출처 enum, ShedLock 주기 실행, 외부 공연 조회 API의 SDD 기준
- [외부 공연 수집 독립 검증](evidence/concert-aggregator-independent-20261124/README.md): 새 AWS 서버 clean check와 커버리지 독립 재계산, 임시 자원 정리

## 환경별 운영·실행

- [배포 브랜치 기준](DEPLOYMENT_BRANCHES.md): develop=dev, main=production 및 이미지 승격 경계

- [DevOps](DEVOPS_SPEC.md), [GitOps](GITOPS_SPEC.md): MSA/prod 예시는 목표 설계
- [CI/CD](CI_CD_SPEC.md): VM workflow와 GKE 전환 경계
- [배포](../deploy/README.md), [Argo CD](../deploy/argocd/README.md), [VM IaC](../infra/vm-baseline/README.md)
- GKE IaC: [bootstrap](../infra/bootstrap/README.md), [dev](../infra/envs/dev/README.md).
- [저장소 검사·스킬 역할](REPOSITORY_CHECKS.md): 로컬과 CI의 보안·문서·IaC gate.
- [관측 설계](OBSERVABILITY_SPEC.md), [환경별 운영 정책](OBSERVABILITY_OPERATIONS.md), [로컬 관측](../observability/README.md)
- [AWS EC2 관측성 구축 명세](AWS_OBSERVABILITY_SPEC.md) · [현재 기능 관측성 개편안](AWS_OBSERVABILITY_SPEC.md#6-현재-기능-관측성-개편안)
- [부하 명세](LOAD_TEST_SPEC.md), [Gatling 실행](../load/gatling/README.md)

## Phase 6 — 완료 기준·실험 근거

먼저 [완료 기준](PHASE6_EXIT_CRITERIA.md)을 읽는다. 날짜별 기록의 IP·버전·다음 작업은 당시 기준이다.

- 생성: [bootstrap](PHASE6_TERRAFORM_BOOTSTRAP.md), [GKE·echo](PHASE6_GKE_DEPLOYMENT.md)
- 전환: [초기 GitOps](PHASE6_GITOPS_DEPLOYMENT.md), [관리형 데이터·앱](PHASE6_MANAGED_DATA_AND_APP_DEPLOYMENT.md)
- 운영: [NetworkPolicy](PHASE6_NETWORK_POLICY.md), [GKE 관측](PHASE6_GKE_MONITORING.md)
- 검증: [부하](PHASE6_GKE_LOAD_TEST.md), [Redis 장애](PHASE6_REDIS_FAULT.md), [probe 분리](PHASE6_HEALTH_PROBES.md)
- [테스트 데이터 보존 정책](PHASE6_TEST_DATA_POLICY.md): 기한 경과는 자동 삭제가 아님

## Phase 7 GCP 실행 기록과 당시 남은 계획

- [새 active profile의 fixture 회귀 수정](evidence/phase7-single-pod/current-profile-fixture-validation-20261024/README.md): 안전 CI artifact의 네 실패·과거 numeric/guard 가정 분리·같은 코드의 VM 재검증

- [게시 이미지 선언 검증·same-target pin](evidence/phase7-single-pod/bounded-rollout-readiness-20261024/README.md): 실제 target/CM/권한·관련 회귀와 기존 Pod/두 앱 유지, 새 rollout은 병합 이후

- [게시된 bounded 이미지 적용 절차](PHASE7_BOUNDED_ROLLOUT_EXECUTION.md): exact target/CM·same-target pin→병합→fresh guarded Recreate·새 Pod gate·후속 idle/5VU/C5

- [새 bounded 진단 이미지 CI 게시](evidence/phase7-single-pod/bounded-image-publication-40095244884/README.md): exact source/JAR/JRE·manifest/config/pull·정리, 실제 적용과 구분
- [최종 VM 회귀·실패 보존](evidence/phase7-single-pod/final-vm-validation-20261024/README.md): 코드417개·별도 mock20·Helm/workflow·소유 정리, 원래 FAIL/UNKNOWN 유지

- [bounded 앱 OFF·ON VM 검증/실패 보존](evidence/phase7-single-pod/bounded-image-validation-20261024/README.md): 동일 JAR/JRE·표본/전체 진단·로그 parser 입력 계약 보완, 실제 capacity와 구분
- [PR122 안전한 CI 실패 근거](evidence/phase7-single-pod/pr122-ci-40093124391/README.md): test ID·위치로 특정한 fixture 두 원인, 원래 FAIL/SKIP 보존

- [안전한 CI unittest 결과/실패 기록](../scripts/ci/SAFE_UNITTEST.md): 원시 로그 없이 test ID·예외·위치/원래 판정·별도 저장 실패, bounded artifact

- [2026-10-24 실행 진입점/종료 판단](PHASE7_20261024_EXECUTION.md): 병렬 소유권·실제 완료·검증 중단·다음 순서와 원래 전체 범위

- [외부 보존 영수증/GitOps 적용 후보](PHASE7_EXTERNAL_BINDING_PLAN.md): 고정 배포 선언과 Sync 직전 receipt 분리·operator 신뢰 경계·보존된 복구, 실제 검증 전 후보

- [수정 guard 실제 UID/fresh 재검증](evidence/phase7-single-pod/guard-live-recheck-20261024/README.md): 실제 차단/정상 full sync·각 복구·calibration과 1nonce/9span 보존, capacity와 구분

- [제한된 trace 표본·전체 요청 진단 후보](PHASE7_BOUNDED_TRACE_PLAN.md): opt-in quota/cleanup 비표본·전체 고정 오류 coverage·새 이미지 선행 조건, 실제 검증 전 후보

- [수정 guard 게시·불변 pull/현재 baseline](evidence/phase7-single-pod/guard-ci-publication-40088977896/README.md): #119 병합·안전 summary5개/source13/native15·새 digest, 실제 gate와 구분

- [#120 명시적 native subnet 수정·VM 검증](evidence/phase7-single-pod/guard-network-ipam-validation-20261020/README.md): 자동 할당 범위 재사용/소유·격리·명시 subnet gate, 실제 GKE 변경 없음
- [Docker 시작 고정 분류·VM 후보 검증](evidence/phase7-single-pod/guard-docker-start-validation-20261020/README.md): CI exit125 후 보강한 분류/Engine·network metadata, 원문 비노출
- [Draft PR #119·Docker 원인 확인/수정·게시 OFF CI PASS](evidence/phase7-single-pod/guard-native-pr-119/README.md): native Docker 명시 subnet 요구·수정 전후/안전 artifact·이슈 연결, 실제 게시/부하 없음
- [#118 native 출력 진단·기존 VM 재현/회귀](evidence/phase7-single-pod/guard-native-diagnostics-20261020/README.md): 분기/부분 case/시작·정리 기록·새 후보 proof, 원래 CI 원인 UNKNOWN
- [Draft PR #117·필수 CI7개/게시 OFF CI native 실패](evidence/phase7-single-pod/guard-client-pr-117/README.md): 최초 실패/정리·#118 진단 공백·원인 UNKNOWN과 다음 VM 보완
- [#116 client 설정/native 회귀·새 guard 후보 VM 검증](evidence/phase7-single-pod/guard-client-validation-20261017/README.md): explicit projected refs·전체364개/native TLS15개·초기 umask 실패/복구·source/종료 근거, 실제 재실행 별도
- [실제 guard missing/stale 차단·UID 접속 FAIL/복구·VM A/B](evidence/phase7-single-pod/guard-live-execution-20261017/README.md): #116 timeout/in-cluster client 원인·정상 case 중단·원래 Pod/Argo/runner 유지
- [실제 Argo guard 검증 계획](PHASE7_GUARD_LIVE_VALIDATION_PLAN.md): 적용/복구 diff·Project/한 Pod exec 권한·누락/만료/UID/정상 판정·중단/정리, 실제 실행 전 검토 범위
- [#115 병합 후 dev/VM 읽기 점검·검토용 patch](evidence/phase7-single-pod/guard-live-readiness-20261016/README.md): 같은 Pod/runner 보존·실제 CRD schema, 권한/Sync 미실행
- [profile2 guard 구현 Draft PR #115·CI/보안·부분 이슈 연결](evidence/phase7-single-pod/guard-check-pr-115/README.md): 정확한 구현 head 검사7개 PASS, 실제 gate 별도
- [profile2 guard 후보·관측 VM 검증/최초 실패·종료 근거](evidence/phase7-single-pod/guard-check-validation-20261016/README.md): 실제 읽기·소스/회귀·Pod/runner 보존, live 적용 별도
- [profile2 guard 검증 후보·안전 관측 계약](../scripts/load/PHASE7_GUARD_CHECK.md): operation/Job/Pod identity·Python 전/후 실패 분류·unarmed 후보, 실제 권한/Sync는 별도
- [guard 전용 이미지 CI 게시·불변 pull](evidence/phase7-single-pod/guard-ci-publication-38856163077/README.md): #114 병합·전용 tag/digest·source/runtime/정리, 실제 Argo gate 전 준비
- [Draft PR #114·실제 게시 OFF CI 근거](evidence/phase7-single-pod/guard-ci-pr-114/README.md): 구현 SHA/필수7개·native/smoke7개·인증/게시 skipped·cleanup, #108 Open

- [guard 이미지/게시 준비 VM 검증·종료 근거](evidence/phase7-single-pod/guard-image-validation-20261016/README.md): native/격리7개·전체327개·workflow/Helm·source/정리, 실제 게시/Argo 검증은 별도
- [guard CI 게시 경로·후속 실행 계획](PHASE7_GUARD_IMAGE_PUBLICATION_PLAN.md): 기존 수동 dispatcher의 전용 선택·인증 전 SHA/VM 근거 검사·기본 게시 OFF, 실제 게시/적용은 별도
- [보존 guard 실행 이미지](../scripts/load/rollout-guard-image/README.md): 불변 입력·기존 VM 실제 build/native probe·정상/차단7개, 게시/실제 GKE 검증은 별도

- [배포 guard 후보 VM 검증·최초 실패/종료 근거](evidence/phase7-single-pod/rollout-guard-validation-20261016/README.md): 최종319개·OFF 렌더링 대조·실제 활성화 전 gate
- [배포 전 보존 영수증 guard 후보](../scripts/load/PHASE7_ROLLOUT_GUARD.md): fresh receipt/target·PreSync/최소 RBAC·CI 검사·profile3/rollback 후보와 실제 적용 전 gate
- [수정 계약의 실제 trace 보존 PASS·독립 receipt/종료 근거](evidence/phase7-single-pod/trace-preservation-recheck-20261016/README.md): 전체935nonce/8,066span·원래 FAIL 보존·#108 배포 강제와 다음 guard 경계

- [동일 Collector counter 재현·판정 보완/종료 근거](evidence/phase7-single-pod/counter-contract-validation-20261016/README.md): 정상/쓰기 실패/새 lifecycle·최종301개·초기 FAIL과 원래 실제 FAIL 보존, 다음 실제 읽기 범위

- [실제 trace 보존·counter UNKNOWN](evidence/phase7-single-pod/trace-preservation-read-20261016/README.md): 정제 자료/독립 receipt 검증과 전체 FAIL 구분·최초 원인·종료/다음 VM 보완 제안

- [현재 접속 지점 `/32` 유지·관리 API 복구](evidence/phase7-single-pod/control-plane-access-20261016/README.md): 기존 ACL 보존·동일 Pod/Argo 조회 성공·장소 사용 선호와 IaC drift 경계

- [#108 실제 회수 사전 접근 중단](evidence/phase7-single-pod/trace-preservation-access-20261015/README.md): 현재 출구 IP 미허용·TCP timeout, CLI 미실행과 제한된 접근 복구 제안

- [#108 보존 후보·adapter VM 검증/종료 근거](evidence/phase7-single-pod/trace-preservation-validation-20261015/README.md): 최종287개·source SHA/receipt·lazy counter UNKNOWN, 실제 GKE 회수는 별도
- [Pod 교체 전 trace 보존 후보 계약](../scripts/load/PHASE7_TRACE_PRESERVATION.md): 0-offset 정제 snapshot·외부 receipt·실패 prefix/UNKNOWN·읽기 전용 adapter/CLI, 실제 회수는 별도
- [JFR profile3 CI 게시·digest/JRE·종료 근거](evidence/phase7-single-pod/ci-publication-38704132391/README.md): develop7408b9c·불변 pull/내부5개 파일·정리 PASS, dev/runner 유지와 다음 #108 경계
- [JFR 보완 병합 후 게시·보존·적용 계획](PHASE7_JFR_PUBLICATION_ROLLOUT_PLAN.md): CI 게시 완료·다음 #108 보존 gate 구현/VM 검증 제안, 이후 별도 values/runner·도구 gate
- [#113 병합·#112 Closed·현재 dev/VM 점검](evidence/phase7-single-pod/jfr-postmerge-readiness-20261015/README.md): develop7408b9c·동일 Pod/runner 보존, 새 게시/부하 미실행
- [동일 JRE 이미지·새 게시 후보 검증](evidence/phase7-single-pod/jfr-image-validation-20261015/README.md): 격리 Boot+agent OFF/ON·JRE 파일 SHA·전체 회귀·별도 후보/게시 guard·최초 조회 실패와 종료 근거
- [JFR 보완 Draft PR #113·검사 근거](evidence/phase7-single-pod/jfr-fix-pr-113/README.md): 구현 push·#112 연결·정확한 head 검사와 병합/게시/적용 경계
- [JFR 물리 repository 보완 계획](PHASE7_JFR_REPOSITORY_REMEDIATION_PLAN.md): #112의 저장량 gate 직접 원인·동일 JDK VM 재현/수정·실패 진단 보완, 수락한 구현/VM 검증 완료, 다음 이미지 검증 경계
- [JFR 보완 VM 검증·최초 실패·정리 근거](evidence/phase7-single-pod/jfr-repository-remediation-20261015/README.md): 기존 초과 재현·chunk 보관/소비 지연·실패 경계·소스 SHA 대조와 실제 환경 유지
- [C4R1 실제 request+numeric idle/VM5VU](evidence/phase7-single-pod/phase7-20261015T044738Z-request-c4r1/README.md): #110 수정 후 수락한 재검증의 단계별 실제 결과·오류·정리/회복

- [#111 병합 후 C4 재검증 계획](PHASE7_REQUEST_C4_RECHECK_PLAN.md): request+numeric idle120초→기존VM5VU 한 번, 신규 실행 수락 전
- [#111 병합·#110 Closed·현재 읽기 점검](evidence/phase7-single-pod/request-c4-recheck-readiness-20261015/README.md): dev9bcc68c/VM18개 일치·API/SQL/Redis·queue0, 실제 부하 미실행

- [C3-B 실제 후속 점검·관측 중단 원인](evidence/phase7-single-pod/numeric-c3b-readiness-20261015/README.md): #106 반영·old trace 미회수·3초 follow deadline 확정·임시 RAM probe 결과
- [#110 request event VM 구현·회귀 근거](evidence/phase7-single-pod/request-stream-validation-20261015/README.md): 연속 수집·고정 실패 진단·최초 준비 FAIL/최종242개 회귀, 실제 부하 재시도 별도
- [#110 request event 수집 보완 계획](PHASE7_REQUEST_EVENT_STREAM_PLAN.md): snapshot 범위 단절 원인·bounded follow/VM 회귀·fix PR/runner 적용 제안, 부하 재시도 별도
- [C4 실제 idle·VM5VU 실행 근거](evidence/phase7-single-pod/phase7-20261015T012230Z-numeric-c4/README.md): 동일 numeric profile의 단계별 관측·중단/정리·회복 기록
- [C4 idle/VM5VU 실행 계획](PHASE7_NUMERIC_C4_EXECUTION_PLAN.md): #109 반영·정상CA controller·수락한 idle/5VU 범위와 실제 중단·후속 계획
- [C4 준비 읽기·TLS 실패/재검증](evidence/phase7-single-pod/numeric-c4-plan-readiness-20261015/README.md): #107 해결 PR 연결/Closed·같은 Pod/runner·Python CA0 원인과 최초 FAIL/기록 한계
- [C3-B follow 수정·VM227개·실제 source 검증](evidence/phase7-single-pod/numeric-c3b-fix-validation-20261015/README.md): 고정 stderr 진단·동일 source runner 적용 근거, 실제 부하 별도
- [C3-B 잔여 수정/VM runner 계획](PHASE7_NUMERIC_C3B_EXECUTION_PLAN.md): #107 source deadline/실패 로그→VM 회귀→fix PR/runner17개 반영, 실제 부하 별도

- [Phase 7](PHASE7_SINGLE_POD_CAPACITY.md): 진단 profile 중단 원인 조사·로컬 경합 재현과 다음 실행 gate. 현재 결과와 과거 실험은 실행 기록·트러블슈팅을 따른다.
- [Phase 7 진단 이미지 CI 게시](PHASE7_IMAGE_PUBLICATION.md): 전용 workflow·exact artifact gate·실패/정리·digest 확인
- [Phase 7 다음 진단 구현 계획](PHASE7_DIAGNOSTIC_IMPLEMENTATION_PLAN.md): 고정 실패 코드/stop 연결·trace 점진 회수 구현과 VM 검증 완료 범위
- [게시 후보·로컬 이미지·VM timeout 검증](evidence/phase7-single-pod/publication-candidate-validation-20261012/README.md): 후보/활성 profile 분리, 실제 JWT503·trace·회복·로그 분류·정리
- [숫자 로그·JRE C1 VM 검증](evidence/phase7-single-pod/numeric-dev-c1-validation-20261014/README.md): schema2/연속 source·JRE ON/OFF·최초 FAIL/정리 보존, 최종 runner/CI201·publisher local/거부 gate PASS
- [숫자 관측 C2 CI 게시](evidence/phase7-single-pod/numeric-ci-publication-38572890377/README.md): PR #104·run38572890377·manifest/pull/script·정리 확인, 실제 dev/runner/부하 미적용
- [S0·C3-A 구현/VM223개·실패/복구 근거](evidence/phase7-single-pod/numeric-c3a-validation-20261015/README.md): 현재IP/32 접근 복구·atomic source 배치/정확 ON rollback·VM223 PASS, 실제 적용은 trace gate 보류
- [C3 numeric 적용 구체 계획](PHASE7_NUMERIC_C3_ROLLOUT_PLAN.md): #104 병합·API 접근 실패 원인·VM source 점검, S0 복구/C3-A 준비/C3-B 실제 적용 분리
- [숫자 관측 dev 적용 준비 계획](PHASE7_NUMERIC_DEV_ROLLOUT_PLAN.md): profile/sequence/clock/coverage 연결→VM JRE 검증→게시/values→idle/5VU→live 보관 gate→용량 재검증, C1/C2·#104 병합 확인, C3 구체 계획/수락 경계
- [GC·Lettuce·durable ACK VM 검증](evidence/phase7-single-pod/numeric-retention-validation-20261014/README.md): backend102/runner187·실제 JFR/Redis/Boot+agent·rotation/정리와 원래 FAIL 보존
- [수치 관측·durable ACK 후보 계약](../scripts/load/PHASE7_NUMERIC_RETENTION.md): 기본 OFF·정제 수치/버퍼·VM 전용 정리 경계
- [고부하 전 GC·Lettuce·trace 보관 보완 계획](PHASE7_HIGH_LOAD_OBSERVABILITY_PLAN.md): 숫자 이벤트/JFR repository·native latency/loop·durable ACK/closed backup, 다음 A→B VM 구현 범위
- [새profile VM5VU 도구 gate](evidence/phase7-single-pod/phase7-20261014T020200Z-newdiag-probe/README.md): 846개 요청/span7283 대조·점진 읽기·정리/종료 후 회복·보존 한계
- [새 image 실제 반영·runner·idle](evidence/phase7-single-pod/request-dev-rollout-20261014/README.md): #103 merge·artifact/UID·12개 source/backup·첫 trace 파일 진단·5VU 조건
- [새 진단 values 준비·ON 복구 기준](evidence/phase7-single-pod/diagnostic-values-preparation-20261014/README.md): #102 병합 이후 image/profile 동시 변경·VM 검증·별도 적용 경계
- [새 진단 후보 CI 게시·digest 검증](evidence/phase7-single-pod/ci-publication-38269001485/README.md): PR #102 실행 SHA 검사·JAR 재현·registry/pull·정리, dev 미적용
- [새 진단 이미지·VM runner 다음 적용 계획](PHASE7_DIAGNOSTIC_ROLLOUT_PLAN.md): 게시 후보/활성 profile 분리→VM 검증→PR/게시→별도 values/runner→idle/5 VU, 1~3단계 구현·VM 검증·PR/게시 완료, 실제 dev 적용은 이후 경계
- [요청 진단 dev values 검토·적용 순서](PHASE7_REQUEST_DEV_ROLLOUT.md): 두 PR의 역할·후속 변경·VM 검증·merge/rollout·rollback 경계
- [#98 병합 후 실제 dev 회복 근거](evidence/phase7-single-pod/dev-values-retarget-20261007/post-pr98-dev-check.json): develop revision·Pod 교체·기존 image/request OFF·공개 응답 확인
- [#101 develop 기준 VM Helm 재검증](evidence/phase7-single-pod/dev-values-retarget-20261007/validation-summary.json): 6개 회귀·두 경로 diff·rollback·기존 SHA 보존
- [Phase 7 서버 내부 추적](PHASE7_SERVER_TRACING.md): 진단 이미지·agent/Collector·요청 event·Redis 숫자 관측·민감값 제거와 적용 gate
- [Phase 7 runner](../scripts/load/PHASE7_RUNNER.md): 실행 인터페이스·환경 준비·관측 계약·로컬 검증
- [Phase 7 실패 진단 계약](../scripts/load/PHASE7_RUNNER.md#실패중단-진단-로그-계약): JSONL 이벤트·안전한 오류 분류·회복 조건·트러블슈팅 기록 절차
- [Phase 7 트러블슈팅](PHASE7_TROUBLESHOOTING.md): 문제·원인 근거·기술 선택 이유·수정 전후 검증과 확장 판단
- [Phase 7 실제 실행 기록](PHASE7_SINGLE_POD_CAPACITY_RESULTS.md): 정상/실패·관측 수정·회복·정리 근거
- [Phase 7 환경 사전 점검](evidence/phase7-single-pod/20261003-environment-preflight.json): 읽기 전용 유휴 관측, 부하 결과 아님
- [2026-10-07 관리 API·Argo CD 접속 복구](evidence/phase7-single-pod/20261007-control-plane-access/access-restored.json): 승인된 현재 IP 추가·기존 항목 보존·API/UI 검증, 앱 rollout·부하 없음
- [Phase 7 CI 게시·digest 검증 근거](evidence/phase7-single-pod/ci-publication-37483356577/publication-summary.json): 동일 JAR 재현·registry/pull·인증 정리의 게시 시점 근거
- [Phase 7 새 진단 profile 실제 dev·idle 준비 근거](evidence/phase7-single-pod/request-dev-idle-20261007/preparation-summary.json): #101 실제 적용·관측·VM source의 준비 시점 근거, 당시 부하는 미실행
- [Phase 7 새 request profile VM 5 VU 완료 근거](evidence/phase7-single-pod/phase7-20261007T131746Z-request-probe/completion-summary.json): 실제 event/trace·부하·정리·종료 이후 회복, capacity/과거 원인은 미확정
- [2026-10-08 새 profile 1,250 VU 진단 근거](evidence/phase7-single-pod/phase7-20261008T025130Z-request-1250/README.md): 최초 JWT Redis timeout→503의 요청별 연결, 정리·회복 FAIL과 종료 후 health 구분, 전체 안전한 로그·미확정 범위
- [2026-10-12 정리 제어 VM 검증](evidence/phase7-single-pod/cleanup-policy-validation-20261012/README.md): bounded cleanup 구현·회귀·기본 policy mock·정리 근거, 실제 새 부하/배포/확장 없음
- [Phase 7 게시 profile VM 회귀](evidence/phase7-single-pod/ci-publication-37483356577/profile-validation-summary.json): 실제 Collector·Helm 포함 전체 suite, exact image/비활성 기본값·정리
- [Phase 7 main 진단 guard VM 근거](evidence/phase7-single-pod/ci-publication-37483356577/main-guard-validation-summary.json): 인증 전 main 실패·기본 production 선언 보존, live production 미실행
- [Phase 7 CI 게시 준비 VM 근거](evidence/phase7-single-pod/ci-publication-preparation-20261006T145458Z/validation-summary.json): publisher 실패/비노출 회귀·workflow 문법·기본 분기 검증
- [Phase 7 registry 게시 실패 근거](evidence/phase7-single-pod/registry-publication-20261006T141508Z/publication-summary.json): VM storage-ro 차단·단계별 실패/정리, digest 미확정
- [Phase 7 새 이미지·관측 연결 VM 검증 근거](evidence/phase7-single-pod/vm-preparation-20261006T061502Z/preparation-summary.json): local build·source/hash·요청/Redis 관측·실패 코드·정리
- [Phase 7 VM 회귀 검증 근거](evidence/phase7-single-pod/vm-validation-20261006T054628Z/validation-summary.json): 도구/source hash·전체 회귀·지연 주입·정리 수치
- [제품·MSA 목표](PLANNING.md), [Runbook/AX](RUNBOOK_SPEC.md), [포트폴리오 후보](PORTFOLIO_READINESS.md)
- [이력서·포트폴리오 프로젝트 정리](PORTFOLIO_PROJECT_STORY.md): 검증한 성과 문장·문제와 기술 선택·실험 조건·현재 한계

## 과거 실험·회고 — 삭제하지 않는 근거

- [Phase 1/2](PHASE1_PHASE2_TROUBLESHOOTING.md), [Phase 3](PHASE3_REDIS_RESERVATION.md)
- [Phase 4 부하](PHASE4_LOAD_TEST_TROUBLESHOOTING.md), [Testcontainers](PHASE4_TESTCONTAINERS_TROUBLESHOOTING.md)
- [VM 회고](VM_BASELINE_DEPLOYMENT_RETROSPECTIVE.md), [VM 장애](DEV_VM_DEPLOYMENT_TROUBLESHOOTING.md), [이미지 빌드](DOCKER_BUILD_TROUBLESHOOTING.md)
- [리뷰 기록·재대조](REVIEW_ACTIONS.md), [이전 아키텍처](archive/ARCHITECTURE_READINESS_LEGACY.md), [초기 DB 설계](archive/DB_SPEC_LEGACY.md)

## 함께 갱신할 문서

API·DB 변경은 관련 SPEC과 services 문서, 운영 변경은 환경 README와 실행 기록을 갱신한다.
완료·단계 변경은 PROGRESS/ROADMAP과 Phase gate를 갱신한다.
새 문서·이동은 이 지도와 링크 검사를 갱신한다. 상태·수치·규칙을 진입점에 중복 복제하지 않는다.

후속 승인 실행은 1,250 VU 초기 enter의 5초 timeout 2건에서 중단했고 회복을 통과했다. 1,500 VU는 미실행이며 VM은 다시 중지했다. 지연 경로와 증설 효과는 미확정이다. 선행 성공·회복 검토와 첫 문제 구간 중단·기록 기준은 [Phase 7](PHASE7_SINGLE_POD_CAPACITY.md)을 따른다.

- [고정 실패 코드·점진 trace 회수 VM 검증](evidence/phase7-single-pod/diagnostic-validation-20261012/README.md)
