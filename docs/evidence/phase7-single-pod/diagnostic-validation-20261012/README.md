# 고정 실패 코드·trace 회수 VM 검증 — 2026-10-12

## A: 고정 실패 코드와 최초 중단 원인

- [backend 전체·bootJar](a-backend-summary.json): source `0545460`, 95 tests PASS, failure/error/skip 0.
- [A Python 전체 회귀](a-python-summary.json): source `46765ad`, 126 tests PASS, failure/error/skip 0.
  중간 125개 결과와 합산하지 않는다. 두 snapshot 사이 backend 소스는 동일하다.
- JWT/controller의 503·Retry-After 유지, 타입 기반 분류, 순환·깊이 초과 cause의 UNKNOWN,
  nonce 진단 OFF/invalid/context clear, privacy, 최초 stop 보존, 후속 원인 대조와 transport 분류를 검증했다.
- 새 코드와 JAR은 현재 dev에 미배포다. 과거 FAIL과 #96의 UNKNOWN을 변경하지 않는다.

## B: 점진 회수와 최종 완전성 검사

- [최종 VM 전체 회귀](b-python-summary.json): source `b8e1e38`, 146 tests PASS, failure/error/skip 0.
  중간 140/142/144/145개 결과와 합산하지 않는다. 실제 Collector 0.159.0 privacy→점진 reader와
  Helm gate, VM shell stat/dd 경계, partial tail, rotation/truncate, 중복·충돌, parent/coverage/역할,
  counter reset, 읽기·집계·로그 budget, sink 실패, privacy와 최초 원인 보존을 검증했다.
- [IO/flush mock](trace-overhead-summary.json): source `4f3a121`, 합성 요청 1,000개/정제 span 4,000개.
  입력 919,000 bytes, 출력 1,176,970 bytes, 한 회차 0.1319초/전체 0.1437초,
  process CPU 0.1329초, peak RSS 22,684 KiB다. coverage/필수 역할은 true,
  미회수 byte·partial tail·orphan은 0이며 SDK loss는 UNKNOWN이다.
- mock은 VM 파일 IO·strict parsing·JSONL flush를 확인한 것이다. kubectl/API 네트워크 비용,
  실제 GKE 부하와 1,000 VU capacity를 증명하지 않는다. 이후 ID/시간 인코딩 거부와 집계·로그 budget을
  강화했으며 최종 전체 회귀는 별도 snapshot으로 수행했다.
- [소스 SHA 대조](source-verification.json)로 최종 회귀 Python 소스와 현재 편집본을 확인했다.
  backend는 A 빌드 이후 변경하지 않았다. dev 이미지와 기존 VM 실제 부하 디렉터리는 갱신하지 않았다.

## 테스트 자원 정리에서 발견한 문제

backend harness가 컨테이너 삭제 시 anonymous volume을 함께 지우지 않아 두 volume이 남았다.
[첫 점검](volume-cleanup-summary.json)에서 생성 시각·PG_VERSION·미사용 상태로 PostgreSQL fixture
1개를 정리하고, 아직 분류하지 못한 1개는 보존했다. [빈 volume 확인](empty-volume-cleanup-summary.json)은
file_count 1로 삭제하지 않았다. 이후 실제 IntegrationTestSupport의 Redis 7 `--appendonly yes`와
같은 appendonlydir, 테스트 시간대 생성과 미사용 상태를 확인해
[Redis AOF fixture](redis-volume-cleanup-summary.json)를 정리했다.
최종 container/volume 0, Docker/socket/containerd inactive다. DB/Redis 전체 reset이나
과거 redis-fault 환경 재생성은 하지 않았다. 다음 harness는 초기 container/volume 목록과
`rm -fv`를 함께 기록해야 한다.

[나머지 정리](final-cleanup-summary.json): worker 0, 원격 archive와 Gradle 원시 report/test-results/
tmp-test 제거를 확인했다. 검토된 source·safe JSON과 새 bootJar는 VM private에 보관한다.
JAR·원시 로그는 Git에 넣지 않는다. CLI stdout/stderr는 메모리에서 폐기했다.
Gradle 자체 report/test-results는 생성됐고 안전 수치 추출 후 삭제했다. JSON의 raw_output_stored=false는 CLI capture 원문을 별도 보관하지 않았다는 뜻이다.
[추가 snapshot 정리](additional-cleanup-summary.json)까지 원격 archive 총 7개를 제거했다.
Docker 자동 시작 disabled 설정은 변경하지 않았고 사용자 VM은 RUNNING을 유지했다.

## 한계와 다음 순서

Cloud SQL/GKE/Redis live 재관측, 계정 생성, 추가 부하, registry/PR/push/배포,
replica/HPA/IaC/IAM 변경은 미실행이다. 20MiB gate와 과거 FAIL/#96 UNKNOWN을 보존한다.
정상 rotation도 poll 사이 발생 후 사라진 미관측 byte의 무손실을 증명하지 못한다.

다음은 새 진단 image/VM runner 반영 범위 계획→사용자 수락→구현 PR/CI·별도 values 검토→
idle/5 VU tool gate 순서다. GC/Lettuce 직접 관측과 저장 공간 운영은 별도 검토가 필요하다.
도구 gate 전 고부하·확장은 보류한다. [구현 범위·gate](../../../PHASE7_DIAGNOSTIC_IMPLEMENTATION_PLAN.md)를 따른다.


## 커밋 전 검사

문서 상대 파일 링크 641개와 staged whitespace 검사를 통과했다. Gitleaks 8.30.1의 staged diff와
기존 reachable history 265개 commit 검사에 탐지가 없었다. GitGuardian/원격 CI는 이번 범위에서
실행하지 않았으며, 검사 통과를 전체 무유출 보증으로 표현하지 않는다.
