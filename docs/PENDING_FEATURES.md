# 미구현 기능 목록

> 현재 미구현 기능과 AWS 전환 후 필요한 작업. 이전 GCP 수행 이력은 삭제하지 않는다.
> 현재 환경과 작업 순서는 [AWS 전환 기준](CLOUD_TRANSITION.md)을 따른다.
> 작업 시작 시 이 목록을 확인하고 사용자에게 고지한다.

---

## 프론트엔드

| 기능 | 현재 처리 | 우선순위 |
|------|----------|----------|
| 실제 결제 PG 연동 | 더미 결제 플로우 | 중 |
| 소셜 로그인 (카카오 / 구글) | 이메일 로그인만 지원 | 하 |
| 이메일 인증 | 미구현 | 하 |
| 비밀번호 찾기 / 재설정 | 미구현 | 하 |
| 콘서트 카테고리 / 필터 | 검색만 지원. [GENRE 명세](CONTENT_SPEC.md#genre--장르-카테고리필터) | 중 |
| 티켓팅 연습 게임 (분리 서비스) | 스펙 확정, 테스트 일부 재작성 대상, 미구현. [연습 게임 명세](PRACTICE_GAME_SPEC.md) | 상 |
| 티켓오픈 예정 / 찜 / 예매 랭킹 | 스펙 초안. [콘텐츠 명세](CONTENT_SPEC.md) | 중 |
| 문의 등록·조회 및 답변 기능 | 프론트 route는 준비 중 화면 표시, backend Inquiry controller/service/repository 및 권한 정책 미구현 | 하 |
| Push 알림 (대기 완료 시) | 미구현 | 중 |

## 백엔드

| 기능 | 현재 처리 | 우선순위 |
|------|----------|----------|
| 실제 결제 API 연동 | 더미 처리 | 중 |
| 이메일 인증 발송 | 미구현 | 하 |
| 문의 답변 API | 미구현 | 하 |
| 관리자 큐 API (`/api/admin/queue/stats`, `config`, `flush`) | 준비 중 화면 표시. backend 통계 집계, 설정 변경 검증·감사 로그, flush 권한/안전장치와 프론트 실제 연동 미구현 | 하 |
| 다중 Pod 분산 제어 | 이전 GCP에서는 backend 1 replica로 검증. AWS EKS는 아직 후보이며 전역 login limiter, SSE fan-out, scheduler leadership과 다중 인스턴스 검증 전 확장하지 않음 | 상 |
| 운영 DB migration 절차 | GCP Cloud SQL dev 연결과 Flyway 적용은 과거 완료 이력. AWS는 현재 EC2 PostgreSQL과 향후 RDS를 구분해 backup, 복구와 migration gate를 별도 검증 | 중 |

## 운영·CI

| 작업 | 현재 상태 | 우선순위 |
|------|----------|----------|
| AWS 이미지 게시 연결 | GitHub OIDC 역할과 frontend API origin 미설정. build-only와 ECR 게시, 앱 배포를 구분해 확인 | 상 |
| production 자동 배포 보호 | Phase 4 PR 범위에서 분리. `chore/production-deploy-gate` 브랜치에 workflow와 CI/CD 문서 변경을 보관했으며, 이전 GCP 당시 보관 이력. 현재 GCP workflow는 비활성화됐으며 AWS 운영 배포 보호는 대상에 맞춰 별도 검증 | 중 |

---

## 완료된 항목

| 기능 | 완료일 | 비고 |
|------|-------|------|
| 콘서트 CRUD + 좌석 조회 API | 2026-05-24 | ADMIN CRUD, 공개 조회 API, 시드 데이터, 리뷰 이슈 개선(#8/#9) 반영 완료 |
| Prometheus metric contract 및 수집 endpoint | 2026-10-03 | VM 관측에 이어 GKE Managed Prometheus scrape와 HTTP/Hikari/queue 대시보드 검증 완료. Phase 6 완료 기준 참조 |
