# 구현 진행 현황

> 기능 구현 완료 시 이 파일을 업데이트한다.
> 마지막 업데이트: 2026-09-03

---

## 프론트엔드

| 항목 | 상태 | 비고 |
|------|------|------|
| 프로젝트 스캐폴딩 (Vite 6 + React 19 + TS) | ✅ 완료 | `frontend/` |
| 타입 정의 (`src/types/`) | ✅ 완료 | common, auth, user, concert, booking, queue, inquiry, admin |
| Axios 인스턴스 + JWT interceptor | ✅ 완료 | `src/api/axios.ts` |
| Zustand 인증 스토어 | ✅ 완료 | `src/store/authStore.ts` |
| API 함수 (`src/api/`) | ✅ 완료 | auth, concert, booking, queue, inquiry, admin, user |
| `useQueueSSE` 훅 (SSE + polling fallback) | ✅ 완료 | `src/hooks/useQueueSSE.ts` |
| 라우터 설정 (`main.tsx`) | ✅ 완료 | 공개/인증/관리자 라우트 분리 |
| Layout (헤더 + 반응형 네비) | ✅ 완료 | `src/components/Layout.tsx` |
| ProtectedRoute / AdminRoute | ✅ 완료 | `src/components/` |
| ConcertList 페이지 | ✅ 완료 | 실제 API 연동, 검색, 에러 처리, 어드민 수정/삭제 버튼 |
| ConcertDetail 페이지 | ✅ 완료 | 실제 API 연동, 예매 버튼 → `window.open` 새 창, 어드민 수정/삭제 버튼 |
| ConcertForm 페이지 (관리자) | ✅ 완료 | 생성/수정 겸용, `/admin/concerts/new`, `/admin/concerts/:id/edit`, AdminRoute 보호 |
| BookingRoom 페이지 (새 창) | ✅ 완료 | CHECKING→WAITING→SEAT_SELECT→PAYMENT→COMPLETE |
| Login / Signup 페이지 | ✅ 완료 | JWT, 유효성 검사 |
| BookingList 페이지 | ✅ 완료 | `/api/bookings/me` 조회 + 취소 API 연동, 실패 시 오류 안내 |
| MyPage | ✅ 완료 | 이름/비밀번호 수정 |
| Inquiry 페이지 | ✅ 완료 | 더미 2개, 작성 form |
| Admin 대시보드 | ✅ 완료 | 통계, 설정 슬라이더, 대기열 초기화 |
| 빌드 검증 (`npm run build`) | ✅ 성공 | 에러 0 |
| 런타임 동작 확인 | ✅ 완료 | 콘서트목록/로그인/상세/대기창 스크린샷 확인 |
| 예매 대기열 E2E (Playwright) | ✅ 완료 | API 계약 모킹 브라우저 테스트: 일반 입장 및 `429 → enter → SSE READY → token → booking` |

---

## 백엔드

| 항목 | 상태 | 비고 |
|------|------|------|
| 프로젝트 초기 설정 (Spring Boot 4.0.6) | ✅ 완료 | `backend/` Gradle + Security/JPA/Redis 기본 설정 |
| PostgreSQL 연동 | ✅ 완료 | Spring Data JPA 운영 구성 및 Testcontainers PostgreSQL 16 통합 테스트 사용 |
| 인증 API (JWT) | ✅ 완료 | `signup/login/refresh/logout`, JwtFilter, `/api/users/me` |
| 콘서트 API | ✅ 완료 | 목록/검색/상세/좌석조회 + CRUD(ADMIN), Flyway `V2` 개발 시드 데이터, 리뷰 이슈(#8/#9) 개선 반영 |
| DB schema migration | ✅ 완료 | Flyway `V1` 초기 스키마 + `V2` 개발 시드 + `V3` concert inventory 보정/constraint, Hibernate `ddl-auto=validate`로 엔티티/스키마 불일치 검증 |
| 예매 API (Phase 2 — 좌석 비관적 락) | ✅ 완료 | `POST /api/bookings`에서 `SeatService.lockAvailableSeat()` + `PESSIMISTIC_WRITE` 적용, 로컬 Phase 1/2 게이트 통과 |
| Redis 좌석 선점 (Phase 3) | ✅ 완료 | `SET NX EX`/Lua 선점, DB 최종 확정, 취소 보상, 100 VU p95 308.89ms |
| 대기열 API (Phase 4) | ✅ 완료 | 콘서트별 Redis 대기열, Scheduler, SSE, READY 토큰, 예매 QueueFilter, availability 429 구현. Lua lifecycle 원자화, Testcontainers/MockMvc·실제 Tomcat SSE timeout ASYNC 통합 테스트, Playwright E2E 통과. 내부망 500 VU REST lifecycle·100 req/s×5초 spike·SSE 500 연결에서 enter/READY/exit 500/500/500, HTTP 실패 0 확인 |

---

## 부하 테스트

| Phase | 시나리오 | 결과 | 발견 문제 |
|-------|---------|------|----------|
| Phase 1 | API/단일 좌석 smoke | ✅ Smoke 통과 | VM baseline: 공개 API p95 199.62ms, 단일 좌석 201 1건/409 89건 |
| Phase 2 | 좌석 락 로컬 게이트 | ✅ 로컬 게이트 통과 / GCP 대규모 재테스트 대기 | `./gradlew test` 11개 통과, k6 script inspect 통과, 500/1000 VU는 dev VM 배포 후 실행 |
| Phase 3 | Redis 단일 좌석 선점 100 VU / 30초 | ✅ 통과 | 성공 1건·409 11,936건, 387.14 req/s, p95 308.89ms, Hikari pending/PG lock wait 0 |
| Phase 4 | 가상 대기실 L3/L4 admission | ✅ 완료 | login overload 보호: 의도된 429로 HTTP 실패 0%, p99 1.8s. 순수 queue 500 VU REST lifecycle·100 req/s×5초 spike·SSE 500 연결은 모두 enter/READY/exit 500/500/500, Redis/Hikari 오류·잔여 queue key 0. 상세: `docs/PHASE4_LOAD_TEST_TROUBLESHOOTING.md` |
| Phase 5 | VM 관측성·정합성·timeout 보상 재검증 | ✅ VM 기능 gate 완료 / ⛔ 다중 Pod capacity gate 보류 | `develop-0046bd3`: L0/L1 통과, L2에서 booking 6·SOLD 6·available 0 일치, 500 0건, Redis `PENDING` 0. e2-micro 1,000 VU p95 24.4초이므로 GKE에서 재측정. |

---

## DevOps / SRE 문서

| 항목 | 상태 | 비고 |
|------|------|------|
| 운영형 플랫폼 상위 기획 | ✅ 완료 | `docs/PLANNING.md`, GKE MSA + GitOps + AX 장애 대응 워크플로우 |
| GCP DevOps 상위 설계 | ✅ 완료 | `docs/DEVOPS_SPEC.md` |
| VM Baseline Terraform | ✅ 완료 | `infra/vm-baseline/`, 단일 GCE VM + Docker Compose |
| VM Baseline 배포 | ✅ 완료 | GCE `ticketing-vm-baseline-app`, frontend/backend/PostgreSQL/Redis health 확인 |
| VM Baseline 배포 회고 | ✅ 완료 | `docs/VM_BASELINE_DEPLOYMENT_RETROSPECTIVE.md` |
| GitOps 상세 설계 | ✅ 완료 | `docs/GITOPS_SPEC.md` |
| GitHub Actions CI/image build + dev/production VM 배포 MVP | ✅ 완료 | develop→dev VM, main→production VM workflow 분리; Buildx cache + 병렬 image build 최적화; Secret Manager `.env`, health/API smoke gate, dev Postgres-only 및 Postgres+Redis clean reset 옵션, observability 배포 옵션 |
| Phase 1/2 트러블슈팅 리포트 | ✅ 완료 | `docs/PHASE1_PHASE2_TROUBLESHOOTING.md`, `scripts/test/phase1-phase2-gate.sh` |
| Docker image build 트러블슈팅 | ✅ 완료 | `docs/DOCKER_BUILD_TROUBLESHOOTING.md`; 변경 전 baseline 3m07s, 최적화 후 cold/warm cache 측정 슬롯 준비 |
| 관측성 설계 | ✅ 완료 | `docs/OBSERVABILITY_SPEC.md`, `docs/OBSERVABILITY_OPERATIONS.md`; Dev VM 검증과 GKE 관리형 관측성 전환 경계 정의 |
| Metric contract 및 애플리케이션 계측 | ✅ 완료 | `TicketingMetrics`; booking/queue Counter·Gauge 계약과 구현, Prometheus scrape, Grafana dashboard provisioning, alert rule 5개 로컬 runtime 검증 완료. Dev VM 부하 결과는 Phase 5 완료 gate로 별도 기록 |
| Phase 5 Dev VM 부하 검증 | ✅ VM 기능 gate 완료 | `develop-0046bd3`: clean reset, L0/L1, L2, recovery를 완료했다. JWT/queue/seat Redis timeout은 503으로 수렴하고 500은 0건이며 Redis pending key도 0. 1,000 VU p95 24.4초 capacity gate는 GKE에서 재검증한다. |
| 부하 테스트 설계 | ✅ 완료 | `docs/LOAD_TEST_SPEC.md` |
| 로컬 로그 대시보드 | ✅ 완료 | `docker-compose.observability.yml`, `observability/`; Grafana + Loki + Promtail로 `ticketing-*` 컨테이너 로그 수집. Phase 5부터는 부하 검증 시에만 실행 |
| 런북/AIOps 설계 | ✅ 완료 | `docs/RUNBOOK_SPEC.md` |
