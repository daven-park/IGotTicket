# C4 numeric profile idle → VM5VU — 2026-10-15

사용자 후속 “다음 진행해줘”로 [C4 실행 계획](../../../PHASE7_NUMERIC_C4_EXECUTION_PLAN.md)의
fresh preflight→idle120초→기존VM5VU 한 번→정리/회복·기록 범위를 수락했다.
원래1250VU 단독 원인·old trace 미회수/#108·새 profile1000/1500VU capacity는 UNKNOWN으로 유지한다.

## 고정 조건·실행 위치

[준비 metadata](execution-preparation-summary.json): sourcea128000·develop7b219dd,
정상CA Python3.14.5/CA188로 controller를 명시했다. 비용 금액 상한은 다시 묻지 않았다.
[실제 runtime](live-readonly-summary.json): 두 앱 Synced/Healthy,
같은UID3e39790e…/imagef894…/JAR5fb…·backend/Collector Ready/restart0,
backend1/HPA없음·750m/768Mi·admission max50/rate5를 유지했다.
[사전 점검](preflight-01-summary.json)은 UP/API200·queue0·Hikari pending/timeouts0·SQL/Redis 준비를 통과했다.
[VM](vm-readonly-summary.json)은17/17 SHA·worker0·기존inode/서비스 상태를 유지했고
[시계](vm-clock-summary.json)는 현재Mac 전후 interval±5초 안에서 일치했다.
회귀/mock/빌드는 새로 실행하지 않았다. 실제 반복 부하는 기존 ticketing-k6-load VM,
GKE/SQL/Redis 읽기와 계획에 명시한5개 계정의단계 전 인증 제어만 기존Mac 예외다.

## idle 도구 gate PASS

[원래 idle summary](idle-summary.json): 실제122.045초/환경13표본, 신규계정0·queue lifecycle0.
독립 numeric sampler63회, baseline seq40024→40642·numeric625행을 기록했다.
[정제 JSONL](idle-events.jsonl)·[수치 요약](idle-analysis-summary.json)을 보존한다.
clock consistency max약2.000329ms, CPU0.01968~0.04864core, cgroup memory539447296~542580736bytes,
JFR repository6269247~6375719bytes(<16MiB), trace storage max4KiB(<20MiB),
Redis error reply interval 증가0이다. pause3/cycle3/heartbeat125/native245/loop249를 관측했다.
GC cycle과pause를 더하지 않으며 관측 표본을 전체GC coverage/인과로 해석하지 않는다.
instrumentation 추가 overhead의ON/OFF 대조도 하지 않았다. GC coverage·단독 원인·추가 overhead는UNKNOWN이다.

끝에 follow/sampler·owned port-forward context 종료를 확인했다.
이PASS는 관측의idle 연결 gate이며 용량 성공·원래 장애 해결·durable ACK가 아니다.

## 다음 단일5VU

idlePASS 이후 승인된 기존VM5VU를 진행한다. warmup60초·측정300초·회복최대300초/기존660초hard deadline,
--target-vus5로 자동증량을 차단한다. 이 idle snapshot 작성 시점의 실제5VU 최종 결과는 아직 미확정이다.
부하/관측/cleanup·recovery 결과와 최초 실패는 별도 후속 파일/절에 추가하고 이 idlePASS는 보존한다.
계정7일 보존·JWT 임시 삭제와 서버폐기를 구분하며 원시stderr/JFR/OTLP·비밀번호/JWT·CSV는 Git에 저장하지 않는다.
