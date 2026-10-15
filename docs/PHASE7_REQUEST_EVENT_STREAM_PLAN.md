# 다음 수정 계획: request event 수집의 로그 범위 단절

> 2026-10-15 실제 C4 중단 이후 계획이다. 사용자 후속 수락으로 구현·VM 회귀242개/Helm PASS·Draft PR #111·검증된18개 runner 적용/hello를 완료했다.
> [실행 근거·최초 FAIL·다음 적용 절차](evidence/phase7-single-pod/request-stream-validation-20261015/README.md)를 따른다. 원래 실패 run은 재시도하지 않았다.

## 문제·원인·기술 선택

[C4 원래 FAIL·Cloud Logging 사후 회수·종료 점검](evidence/phase7-single-pod/phase7-20261015T012230Z-numeric-c4/README.md)을 따른다.
[bug #110](https://github.com/daven-park/virtual_room_test/issues/110)은 `RequestEvents.__call__`의 반복 snapshot이
로그 노출 범위가 앞으로 이동하는 사이 놓친10개 request event 때문에 발생했다.
대상10건은 실제HTTP201/BEGIN·END/trace가 확인됐다. Pod 다운·capacity 한계로 해석하지 않는다.

현재 `kubectl logs --since-time`은 현재 파일에서만 읽는다.2초 overlap·40초 grace를 두어도 이전 파일을
다시 읽을 수 없다. byte cap은 이번 원인이 아니므로 이를 키우거나 grace/관측 gate를 완화하지 않는다.
Cloud Logging은 기존 managed 로그로 누락 증거를 사후 회수하는 데 유효했지만, 수집·게시 지연이 있으므로
이를 실시간40초 gate의 무조건 fallback으로 넣지 않는다. 원래FAIL과 사후 회수의 출처·시각을 분리한다.

## 제안하는 변경·작은 예시

첫 부하 요청 전에 identity-fenced bounded follow를 열고 snapshot과 겹친 **검증된 구조화 이벤트**를 대조한다.
실제 코드의 parser/레코드·resource budget을 재검토해 결정하며 raw 로그는 RAM에서만 처리한다.

```python
# 개념 예시. 실제 구현·검증·적용은 아래 실행 근거를 따른다.
start_owned_request_follow()  # Pod/container/image/start identity 고정
register_expected_client_nonce(nonce)
match_validated_begin_end(nonce)  # 중복 일치·순서·40초 coverage 검증
# EOF/권한/overflow/identity/coverage 실패 → 중단, finally close
```

numeric의 seq는 request 이벤트의 server sequence가 아니다. producer seq를 새로 만들지 않고
request별 BEGIN/attempt/FAILURE/END·known nonce의 정합성으로 검증한다. 새로운 nonce의 서버 event가
클라이언트 응답 event보다 먼저 도착하는 경합도 bounded RAM에서 처리하고 임의의 누락 skip을 하지 않는다.

## 수락 후 작업 순서·파일·검증 기준

1. 최신 develop·Pod/runtime/VM worker0·source/hash·기존 backup과 trace 보존 상태를 다시 고정한다.
   [request adapter](../scripts/load/phase7-evidence-observer.py), [strict reader](../scripts/load/collect-phase7-request-diagnostics.py),
   [numeric source](../scripts/load/phase7-numeric-source.py)의 현재 계약을 대조한다.
2. request 전용 follow 수집·동시 register/receive·중복/부분 event·first/last 관측 시각을 구현한다.
   follow만 장시간 연결을 허용하고 finite API/snapshot/수집 예산·기존40초 coverage는 유지한다.
   raw byte/line/행/buffer·unknown nonce 대기·배치 상한을 명시하고 overflow는 실패로 드러낸다.
   현재 17개 import set 안의 변경 또는 신규 module 추가 여부를 확정해 SOURCES·handshake·배치 manifest를 함께 맞춘다.
3. 실패 JSONL에 UTC/component/phase·고정 code/class·허용 source file/function/line·process exit·owned termination·
   stderr 고정 분류/byte 수·first/last log 시간·earliest pending age·각 actual/limit을 연결한다.
   argv·원문·JWT·일반 app log·raw OTLP/JFR를 저장하지 않는다. 시도별 새 출력 파일을 사용한다.
4. 기존 `ticketing-k6-load`의 private source/archive에서 회귀를 수행한다.
   mock rotation에서 snapshot 이전10건이 사라져도 follow는 검증된 BEGIN/END를 보존하는지 재현한다.
   진짜 누락/EOF·권한·snapshot cap·느린 reader/overflow·늦은 client nonce/중복/부분 row·identity/restart·finally를 확인한다.
   기존 request/remote/정리·회복/numeric·전체 관련 회귀와 로그 canary 비노출을 검사한다. Mac에서 테스트하지 않는다.
5. task commit과 실제 검증/evidence·계약 문서를 갱신한다. 최신 develop 충돌·staged/history Gitleaks·links를 확인한 뒤
   **실제 수정+회귀+근거를 묶은 Draft fix PR/push**를 만든다. 본문에 `Closes #110`을 넣는다.
   미해결#108은 닫기 키워드에서 제외한다. 이슈 종료는 해결 검증과 실제 병합 뒤 확인한다.
6. 같은 검증 commit/archive/SOURCES manifest로 기존 VM runner를 worker0·exclusive lease·atomic directory exchange로 적용한다.
   기존 전체 source/권한/inode/hash의 private backup/report를 보존하고 hello 전체 SHA·JWT 없는 EOF·worker0·정리를 확인한다.
   변경 때문에 신규 source가 생기면 실제 handshake 개수도 대조하며 과거17개 수를 그대로 성공 조건으로 복제하지 않는다.
   후속 hello 실패는 검증된 install report로 기존 backup을 복구하고 source/worker를 재검증한다.

제안 수락 범위는 **#110 수집/고정 실패 진단 구현 → 기존VM 회귀 → Draft fix PR/push →
검증된 VM runner 전체 교체·credential 없는 hello/종료**다.
backend/JAR/image/values·Pod/replica/HPA·IaC/DB/Redis·새 저장소는 변경하지 않는다.
실제 부하/계정/idle·5VU 재실행은 이 수정 검토/병합과 source gate 이후 별도 C4 실행 범위다.

## 남은 한계

#110 해결은 request stdout 수집 경로의 문제를 다룬다. source 시작 이전 범위와 새 연결 공백은 UNKNOWN이며,
원래 C4 부하/회복 FAIL·기존1250VU exclusive cause UNKNOWN은 유지한다.
#108·C5 live Collector retention/동시 reclaim·Pod 교체 전 보존은 별도로 필요하다.
그 실제 gate 전에는100~1500VU나 replica/HPA 확장으로 넘어가지 않는다.

## 2026-10-15 후속 병합 확인

#111은 develop9bcc68c에 병합됐다. [7개 검사·실제 dev/VM18개·#110 Closed 근거](evidence/phase7-single-pod/request-c4-recheck-readiness-20261015/README.md)를 확인했다.
다음은 [request 수집 C4 재검증 계획](PHASE7_REQUEST_C4_RECHECK_PLAN.md) 설명·수락이며 실제 새 부하는 아직 미실행이다.
