# 2026-10-08 새 request profile 1,250 VU 진단

기존 VM·backend1·동일 request profile에서 승인된 실패 재현 진단이다. 초기 동시 진입에서
워밍업10.068초에 중단됐으므로 300초 지속 capacity 결과나 Pod다운 임계치가 아니다.
원래 부하·회복FAIL, 세션/JWT/worker 정리 완료와 별도 서비스 health 정상을 구분한다.
[실험 조건·해석·다음 후보](../../../PHASE7_REQUEST_DEV_ROLLOUT.md#2026-10-08-새-request-profile-1250-vu-진단-중단)를 따른다.

## 판정과 최초 요청

- [통합 판정](completion-summary.json): 실제 실행·정리·보존·검사 범위, 원래 FAIL 유지.
- [원인과 한계](incident-summary.json): 확정된 직접 실패 경로와 JVM/Redis/네트워크의 미확정 원인.
- [최초 실패 요청](first-failure.json): client503, LB backend503, 서버BEGIN/END, Redis/HTTP span,
  JWT revocation Redis timeout 고정 코드의 같은 nonce 연결.
- [runner summary](1250-summary.json), [전체 진단 JSONL](1250-diagnostics.jsonl): summary에서
  제외된 선두event도 JSONL에 보존한다. 전체 transport 수치에는 정리 재시도도 포함된다.
- [manifest](1250-manifest.json), [baseline](1250-baseline.json), [fresh preflight](preflight.json),
  [VM preflight](remote-preflight.json): revision·image·자원·입장 정책·실행 위치·source SHA.

## 요청별 안전한 증거

- [서버 event](request-events.json): 전체 JSONL의 bounded streaming reader 결과.
- [정제 trace](trace-coverage.json), [역할·coverage 집계](trace-gate.json): nonce별 span ID·parent·
  역할·duration·error만 보관한다. JWT에서 종료된86건의 DB 역할 부재는 코드 경로와 일치한다.
- [LB 대조](ingress-correlation.json): nonce·status·latency·고정statusDetails. 원시 Cloud Logging
  entry·URL/query·headers는 저장하지 않는다.
- [첫 시간 구간 고정 실패 코드](failure-codes-first-window.json): 원시 로그를 시간 구간/2MiB
  제한 stream으로 읽고 같은 thread의 BEGIN~END 사이 warning을 known nonce에 연결했다.
  JWT Redis86·controller Redis54건이 서버enter503 전체140건과 일치한다. 미매핑7건은 전체 요청
  원인으로 추정하지 않는다. thread·cause 원문·응답 본문은 저장하지 않는다.
- [조기 event](request-events-early.json), [조기 trace](trace-coverage-early.json),
  [조기 trace 집계](trace-gate-early.json): 정리 중 저장 상한에 도달하기 전에 회수한 snapshot.
  조기 role 부재와 최종 coverage를 구분한다.

## 수집 실패·회복·정리

- [전체 로그 수집 거부](failure-code-collection-failure.json):2MiB 초과, 원시 출력 폐기.
- [trace 회수 실패](trace-collection-failure.json), [후속 strict reader 진단](trace-collection-diagnostics.json):
  whole-read contract_error2회 원인은UNKNOWN. 후속 reader의98,288spans·최종nonce coverage 통과를
  별도 기록한다. 실패를 삭제하거나 원시 입력의 구체 내용으로 추측하지 않는다.
- [Collector 최종 숫자](collector-final.json): accepted/sent 일치, storage gateFAIL·lazy 미생성UNKNOWN.
  저장 상한은 위험 gate이며 이번에는 reader에서 전체span을 확인해 실제 eviction/loss로 단정하지 않는다.
- [Redis 최종 숫자/interval](redis-final.json): 누적 오류와 이번 구간 증가를 구분한다. 원시INFO는 없다.
- [종료 후 service health](post-run-check.json), [별도 회복 metric 판정](post-run-recovery-metrics.json):
  health 정상과 메모리 상한 초과FAIL을 구분하며 원래 recoveryFAIL을 소급 변경하지 않는다.
- [VM 정리](remote-cleanup.json), [JWT·forward·프로세스](process-status.json), [계정 장부](session.json):
  worker0·JWT 임시 디렉터리0·소유forward회수·사용자VM RUNNING, 계정은7일 정책으로 보존한다.

안전한 JSON/JSONL만 포함한다. JWT CSV·setup 데이터·rawbackend로그·rawINFO·rawOTLP·stderr·
비밀번호·Secret·실제 이용자 정보는 보관하지 않는다. 큰 JSON은 요청 하나를 한 줄로 유지하며
reader 원래 스키마·필드·수치를 생략하지 않는다. [보안 규칙](../../../../SECURITY.md)을 적용했다.
