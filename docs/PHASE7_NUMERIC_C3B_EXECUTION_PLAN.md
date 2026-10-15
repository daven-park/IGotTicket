# C3-B 잔여 작업: follow 중단 수정·VM runner 반영

> 2026-10-15 현재 실제 상태를 기준으로 다시 작성했다. 사용자의 “계획 설명 후 수락하면 구현” 순서를 따른다.
> 조사·읽기 probe 뒤 사용자 후속 “다음 진행해줘”로 아래 source 수정·VM 회귀·fix PR/push·운영 runner 교체 범위를 수락했다. 실제 부하/계정 생성은 포함하지 않는다.

## 현재 사실·목적

[실제 적용·EOF 원인·자료 손실·최초 오류 근거](evidence/phase7-single-pod/numeric-c3b-readiness-20261015/README.md)를 따른다.
#106은 developd34cdeb로 병합돼 imagef894979a…/Spring dev/numeric ON의 새 단일 Pod가 이미 실행 중이다.
두 앱 Synced/Healthy·Ready/restart0·API200이지만 실제 numeric consumer는3초 request deadline에서 FAIL이다.
기존 Pod는 사라졌고5VU7283span은 보존돼 있으나 마지막 기존 snapshot의probe7span 상세는 미회수다.
현재 VM은 기존12개 runner/worker0다. 이 상태를 C3-B 전체 완료/새 capacity 성공으로 기록하지 않는다.

목적은 [#107](https://github.com/daven-park/virtual_room_test/issues/107)의 consumer 중단을 해결하고,
동일 revision/hash의17개 source를 기존 VM에 반영하는 것이다. 기존 backend750m/768Mi·replica1/HPA없음,
Cloud SQL/Redis·admission·현재 image/JAR·main production 경로를 보존한다. old trace의 미회수는 해결된 것으로 바꾸지 않는다.

## 개념·작은 예시

snapshot/fence는 끝나는 요청이라 deadline이 필요하다. follow는 계속 열리는 stream이므로 같은3초 deadline을
적용하면 정상 producer도 EOF가 된다. sampler의 신선도/용량/identity와 finally 종료로 별도 제한한다.

```python
# 구현 형태. 실제 검증/적용 결과는 완료 근거에 따로 기록한다.
follow_prefix = ["--request-timeout=0" if arg == "--request-timeout=3s" else arg
                 for arg in self.prefix]
# snapshot/fence self.prefix는3s 그대로 유지한다.
return follow_prefix + ["logs", self.pod, "-c", "backend", "--follow", "--since-time=" + since]
```

실제 연결 비교에서는3s가3.375초 후 timeout/EOF, 0이6초 동안계속 수신됐다.
follow만0인 RAM probe는sample3회/seq5223→5249·clock약2ms를 통과했다.
이 짧은 읽기 결과는 전체 회귀/idle/5VU/capacity 검증을 대체하지 않는다.

## 수락 후 실행 순서·파일·완료 기준

1. 최신 develop/actual Pod UID·image·health·worker0·runner source/backup을 다시 고정한다.
   이 Mac IP가 변하면 소유 임시 항목만 기존 승인 범위로 검토하고 다른 CIDR/VPC/IAM을 확대하지 않는다.
   이전 Pod/nonce artifact를 새 Pod로 바꾸어 과거 회수 PASS를 만들지 않는다.
2. [numeric source](../scripts/load/phase7-numeric-source.py)의 follow만 timeout0으로 분리한다.
   snapshot/fence3s·sample4s·heartbeat/flush5s·line/batch/window/seq/clock/identity·producer stop 조건은 유지한다.
   EOF/비정상 종료는 계속 sticky FAIL로 취급한다. 자동 reconnect로 공백을 숨기지 않는다.
3. source/observer 실패 기록에 UTC·단계/구성요소·process 종료코드·소유 종료 여부·stderr 고정 분류·수치 한계를 연결한다.
   raw stderr는 RAM의 bounded tail에서만 분류하고 command/인자/credential/원문은 저장하지 않는다.
   [observer](../scripts/load/phase7-numeric-observer.py)와 [로그 계약](../scripts/load/PHASE7_RUNNER.md)을 함께 갱신한다.
4. 기존 VM 소유 임시 source/archive에서 [source 회귀](../scripts/load/tests/test_phase7_numeric_source.py)·remote/observer·전체 관련 회귀를 수행한다.
   mock kubectl의3초 종료/timeout0 지속·진짜 EOF/권한 오류·Pod 교체·seq gap·finally 종료를 재현한다.
   API3s와 stream0이 분리되는지 검증하고4초 sample·5초 stale 기준은 완화하지 않는다.
   Mac으로 테스트/빌드/mock를 옮기지 않는다. 실제 GKE는 현재 Mac 읽기 예외로 짧은 지속 source만 대조한다.
5. 결과/최초 실패/cleanup을 기록하고 작은 task commit을 만든다. 최신 develop/충돌·staged/history Gitleaks·links 확인 후
   구현+회귀+문서를 묶은 별도 **Draft fix PR/push**를 준비한다. backend/새 JAR·image 재게시·values 재변경은 필요하지 않다.
6. 통과한 fixed commit/archive/SHA17개 manifest를 기존 VM의 private stage로 전송한다.
   [배치 helper](../scripts/load/deploy-phase7-runner.py)의 worker0·exclusive lease·directory exchange·전체 hash를 이용해 실제 runner를 교체한다.
   현재12개 set의0700 backup/원래 권한/inode/SHA와 install report를 보존한다. shared tools/cache는 유지한다.
7. 잠금 bootstrap의 hello17개 SHA를 controller와 대조하고 **JWT 없이 stdin EOF로 종료**한다.
   종료/worker0·실제 source SHA·owned stage/archive cleanup·VM RUNNING·Docker/socket/containerd inactive를 확인한다.
   source mismatch/새 worker/복구 실패면 중단한다. 성공 뒤 hello가 실패하면 install report로 이전 backup을 복원한다.
   Git fix PR 검토/병합은 별도 사용자 절차로 따르며 실제 app 값은 재배포하지 않는다.

제안 수락은 **#107 source/실패 로그 수정 → 기존 VM 전체 회귀·짧은 GKE read-only 지속 source → Draft fix PR/push →
검증한 동일 source의 운영 VM runner17개 교체/credential 없는 hello**다.
앱 값 재변경/강제 Pod 삭제·계정 생성·실제 idle/5VU/고부하·replica/HPA/node·IaC apply·DB/Redis reset·storage 생성은 포함하지 않는다.

## 중단·복구·기록

- 앱/Pod/UID/artifact/observer identity·source SHA가 다르면 해당 단계에서 중단하고 실제/기대/UTC를 기록한다.
- 수정 후에도EOF/seq/clock/budget·진짜 permission/producer 오류가 나면 이를 숨기거나 deadline 전체를 늘리지 않는다.
- runner 교체 전 실패는 기존12개를 보존한다. 교체 후 실패는 검증된 backup과 source를 복원하고 worker0를 대조한다.
  복구 실패는 두 set/증거를 보존하고 새 실행을 하지 않는다.
- cloud runtime 문제를 발견해도 직접 Helm/Pod/DB를 수정하지 않는다. 현재 이미지의 정확한 old ON Git 복구본과
  실제 발생·자료 손실을 검토한 후 별도 복구 절차를 정한다. rollback으로 old emptyDir를 되살릴 수 없다.
- source/helper/실행 commit·archive/hash·고정 조건·phase/code/class/허용 위치·actual/limit·clean up을 문서에 남긴다.

## 이후 순서

C3-B runner/source gate 이후 C4의idle/5VU를 별도로 준비한다.
[#108 보존 gate](https://github.com/daven-park/virtual_room_test/issues/108)와 C5의 durable ACK/동시 reclaim·적용 전 snapshot 검토 전에는
장시간 고부하로 진행하지 않는다. active 파일의읽기 snapshot은 삭제ACK가 아니며 Unknown/partial/미회수는 계속 기록한다.
기존1250VU exclusive cause와 새 numeric profile1000VU capacity는 아직 미확정이다. 다중 Pod 확장은 기존 safety gate 이후다.

## 2026-10-15 source 수정·회귀 완료

사용자 수락 범위의 source/고정 실패 진단 수정과 기존 VM227개·Helm lint·실제 GKE6sample 읽기를 통과했다.
[commit/archive·mock 실제 deadline/권한·finally·UNKNOWN 근거](evidence/phase7-single-pod/numeric-c3b-fix-validation-20261015/README.md)를 따른다.
후속 [Draft fix PR #109](https://github.com/daven-park/virtual_room_test/pull/109)와 실제 VM17개 atomic 교체·credential 없는 hello/EOF·worker0·backup/정리까지 완료했다.
실행 source는8a2a7a2, VM tests/배치 archive는d63d09d8…로 동일하다. 문서 commit은 별도이며17개 SHA를 계속 대조했다.
PR 검토/병합과 C4 idle/5VU는 다음 별도 절차다. old trace 미회수 FAIL·#108·capacity UNKNOWN은 유지한다.

## 2026-10-15 #109 병합 확인 이후

#109의 develop7b219dd 병합·head03d91ee 검사7개, #107 해결 PR 연결/Closed를 확인했다.
[C4 사전 읽기·TLS 실패와 재검증](evidence/phase7-single-pod/numeric-c4-plan-readiness-20261015/README.md)과
[다음 idle/VM5VU 계획](PHASE7_NUMERIC_C4_EXECUTION_PLAN.md)을 따른다. 앞의 Draft/미병합은 준비 당시 상태다.
실제 idle/계정/5VU는 아직 실행하지 않았으며 #108/자료 손실 UNKNOWN을 유지한다.
