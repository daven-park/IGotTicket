# 2026-10-25 full5 numeric 관측 중단과 종료 점검

[실제 이미지 전환](../bounded-live-rollout-20261025/README.md) 뒤 같은 Pod·backend1/750m/768Mi·기존 Cloud SQL/Redis·입장 정책·VM을 유지했다. [idle](idle-summary.json)은122초/13표본 PASS다. source18 설치/hello를 확인한 뒤 전용5계정으로 full trace·모든 관측을 켜고 warmup60/measurement300초를 요청했다.

## 실제 결과

[5VU 요약](stage-summary.json)은 약118초에 observation_failed로 중단했다. 본 측정은58.53/300초만 실행되어 지속5분 PASS나 capacity 결과가 아니다. 총1328요청·5xx/timeout/429=0, 완료 lifecycle264개(본 측정137), 부분 본 측정11.69RPS/p95 28.05ms다. 마지막60초 window p95 28.34ms와 단계 부분 p95는 집계 범위가 다르다. 이 값을1000VU 성과나 예매 처리량으로 쓰지 않는다.

최초 원인은 [numeric_not_ready](failure-prefix.json)이며 이후 sticky observer_numeric_contract_failed33회·별도 observer_pod_command_failed1회도 보존했다. 준비 검사 시 실제 server upper와 heartbeat/flush의5초 범위 조건에서 실패했다. 마지막 seq2823/heartbeat547은 loop2/failure NONE/flush존재/queued4·repository962664byte였다. heartbeat observed와 flush 차이는663ms여서 heartbeat없음/loop0/flush0과 JFR16MiB 초과는 배제한다.

판정에 사용한 실제 upper·정수초 Pod date·RPC 왕복시간·실패 predicate가 기록되지 않았다. 정수초+1초+전체RPC상한이5초 경계를 넘긴 가설은 있지만 당시 exact 원인은 UNKNOWN이다. producer 종료·Pod 용량 포화·Cloud SQL 권한 문제를 확정한 결과가 아니다. [#127](https://github.com/daven-park/virtual_room_test/issues/127)에 안전한 수치/고정 조건 로깅 보완을 연결한다.5초/4초 budget과 실패 판정은 유지한다.

## 정리·회복·보존의 구분

원래 stage/recovery/final evidence는 FAIL이다. numeric 오류가 sticky여서300초 회복 감시도 통과하지 못했다.5계정 정리 시도/성공·pending0/uncertain0·임시JWT 삭제를 기록했고 계정은7일 보존 정책을 따른다. [상위 제어기](five-vu-controller-summary.json)는 소유 process group/pipe 종료를 확인하지만 remote completion UNKNOWN/worker0false를 임의로 PASS로 만들지 않았다.

별도 [종료 후 실조회](post-stop-readonly-summary.json)에서는 실제 VM worker0/source18 일치/서비스 inactive3·같은 Pod Ready/restart0·waiting/active0·두 Argo 앱 Synced/Healthy·Hikari timeout0을 확인했다. 이 서비스 정상 결과는 원래 회복 FAIL을 소급 변경하지 않는다.

요청 진단269/269와 trace269nonce/2324span·중복/미회수/partial0을 회수했다. 종료 후 동일 Collector epoch의 실제0-offset 보존 및 독립 검증도 별도 수행했다. 첫 보존 호출은 root 제어 스크립트가 출력 디렉터리를 만들지 않아 destination/ENOENT·읽기0byte로 차단됐다. 해당 준비 실패를 유지하고 디렉터리 준비를 수정한 별도 시도에서604593byte/2324span/269요청의 durable snapshot·독립 verify를 통과했다. ACK/rollout_readyfalse·삭제0·SDK loss UNKNOWN이며 실패run을 PASS 단계로 바꾸지 않는다.

bounded5/C5와100이상 부하·증설은 실행하지 않았다. 다음 동일 단계 진단에는 새 로깅 검증과 실제 source 확인이 필요하다. 재측정하더라도 실패run nonce를 누적 보존 집합에서 누락하지 않는다. 원시JWT/CSV/응답/stderr/OTLP/JFR는 Git에 저장하지 않는다.

## #127 진단 로깅 보완·VM 검증

commit `ea0d16e`는 실제 readiness 판정 upper/heartbeat·flush/각 age/고정 실패 bool과 같은 upper의 정수초 Pod clock·RPC 왕복/계산 upper를 허용 목록으로 기록한다. 기존5초 gate·4초 budget·clock 계산식·command 수·판정/이미지는 유지한다. bootstrap의 heartbeat 미확보 timeout에는 상세 값이 없을 수 있다. [완전 source VM 검증](diagnostic-vm-validation.json)은 전체 tracked1443경로의 immutable snapshot에 같은4파일을 적용해 load378+CI51=429개 PASS/fail0/error0/skip0이다. 집중11/10/20개는 전체의 부분집합으로 중복 가산하지 않는다. 최초 검증 복사본의 입력 파일 누락으로355실행/3FAIL/14ERROR가 난 결과도 보존했고, 테스트를 수정하지 않고 입력 복사본만 보완했다.

이 검증은 VM 전용 복사본이며 실제 설치 runner18/백업은 이전 source를 유지했다. 새 source의 VM 설치/5VU 재실행은 이 결과에 포함되지 않는다. 새 진단이 과거 누락 수치를 복원하거나 원래 실패 원인을 확정한 것은 아니다.

## 추가 VU 없는 실제 관측 확인

새 진단 코드로 기존 Mac의 GKE 읽기 관측 예외 경로에서 [300초 읽기 전용 probe](readonly-numeric-probe-summary.json)를 수행했다. 같은 Pod에서300.53초/191표본·계정0/queue lifecycle0·정리 PASS이며 readiness 오류는 재현되지 않았다. 실제 clock 숫자는 기록했으나 새 실패 event는 없었고, 실패 payload의 구분은 VM 음성 회귀 근거다. 이 idle 결과로 full5의 부하 중 원인·용량을 확정하지 않는다. 실제 설치 VM runner는 계속 이전 source이며 새5VU/증량은 실행하지 않았다.
