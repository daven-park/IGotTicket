# #108 실제 읽기 전용 trace 보존·counter UNKNOWN (2026-10-16 KST)

사용자가 [관리 API 접근 복구와 후속 진행](../control-plane-access-20261016/README.md)을 수락했다.
[보존 계약](../../../../scripts/load/PHASE7_TRACE_PRESERVATION.md)에 따라 기존 Pod의 trace를 한 번 읽고 안전한 자료만 저장했다.
보존된 자료의 독립 검증은 통과했지만 **전체 gate는 `preservation_counter_unknown` FAIL**이다.
결과를 PASS로 바꾸거나 Pod 교체·profile3 적용으로 넘어가지 않았다. #108은 미해결이다.

## 고정 조건과 실행

- 실행 source HEAD는 `6edd983`; helper/adapter·테스트·계약5개 SHA는 기존 VM287개 검증 source `447cbcc`와 모두 일치했다.
- 실제 dev는 develop `7408b9c`, active profile2와 기존 image `f894979a…`다. 새 profile3 이미지를 적용하지 않았다.
- [fresh metadata](../control-plane-access-20261016/fresh-metadata-summary.json): UID `3e39790e-aea6-40df-892c-357670a7de33`,
  backend/Collector Ready/restart0/OOM0, 같은 Collector containerID/시작 시각과 image를 고정했다.
- [전체 known nonce 근거](nonce-review-summary.json): 최초 C4 전 같은 Pod의 trace0bytes 근거 이후 기록된 두 run의 client nonce를 합쳤다.
  C4의296개와 C4R1의639개, 합935개는 중복이 없고 각 run의 prior trace nonce 집합과 일치한다.
  진단 JSONL·baseline UID와 SHA를 대조했다. 실제 파일에서 발견한 미등록 nonce로 expected 목록을 늘리지 않았다.
- canonical nonce SHA는 `81315505a7bcc3f67aa02090297cab3539be46f4623f0e4a2e5da5c1c324a68c`다.
- 기존 Mac GKE 읽기 관측 예외로 CLI 한 번, budget120초/외부 감독150초를 사용했다.
  [controller receipt](controller-receipt.json)의 실행 시간은8.594546초·exit2이며 stderr0bytes다. 재시도하지 않았다.

## 실제 보존 결과와 독립 검증

| 항목 | 결과 |
| --- | --- |
| pinned source | `trace.jsonl`, inode `2049:664151`, 2,096,082bytes |
| read / validated / unpreserved source bytes | 2,096,082 / 2,096,082 / 0 |
| 정제 span / expected nonce | 8,066 / 935 |
| server/parent coverage / 요청별 필수 role | 모두 true; missing/orphan/role 누락 nonce0 |
| accepted / sent 누적값 | 8,066 / 8,066 |
| refused / receiver_failed / filtered | 각각0 |
| exporter failed 누적값 | **null / UNKNOWN** |
| 최초 실패 phase / code | `counters` / `preservation_counter_unknown` |
| 정제 자료 내구성 / 전체 gate | prefix durable true / FAIL, durable snapshot false |
| ACK / rollout ready / 삭제 | false / false / 0 |

[정제 span payload](preserved-spans.json)와 [최초 실패 manifest](preservation-manifest.json)는 fsync/reopen 후 저장됐다.
원시 OTLP 바이트를 백업한 것이 아니라 허용한 nonce/span/role/시간/수치와 검증 범위/hash를 보존했다.
manifest receipt는 `f42816ad7548cd2323e96f09cfcf47d10148481fb0c539d38e4d071f1e3d2686`,
payload SHA는 `19e5b07b881ddaafedf38511a163aba75550ad31f2e8ed96e83f247b4028d0c4`다.
반환 receipt를 별도 controller 파일에 fsync/reopen하고 directory fsync를 수행했다.
controller receipt SHA `20daed3f346cc79e98d7918dc0111209d938611d2f64bb9e1458d9650b85ae0a`를 외부 기준으로 고정한 뒤,
CLI와 다른 프로세스에서 [독립 verify](independent-verification-summary.json)를 통과했다.
독립 verify의 PASS는 **원래 FAIL manifest와 보존 자료의 정합성**을 확인한 결과이며 전체 gate PASS가 아니다.
SDK loss·원자적 writer 동결은 UNKNOWN이며 과거 Pod에서 이미 소실된 자료도 이번 결과로 회수했다고 주장하지 않는다.

## 중단 원인·확정한 범위

필수6개 counter 중 `otelcol_exporter_send_failed_spans`만 실제 표본에서 없었다.
reader는 `_total` suffix를 제거하므로 suffix 처리 누락으로 단정하지 않는다. 기존 Collector 설정은 metrics normal이다.
배포 버전과 같은 [Collector v0.159.0 exporterhelper의 endOp](https://github.com/open-telemetry/opentelemetry-collector/blob/v0.159.0/exporter/exporterhelper/internal/obs_report_sender.go#L130-L143)는
실패 항목 수가 양수일 때만 failed counter를 기록한다. 이 조건은 [source SHA·검토 요약](counter-source-review-summary.json)으로 남겼다.
이 구현은 관측된 metric 미노출과 일치하지만 **실제 런타임의 모든 미노출 원인을 배제하거나 failed=0을 증명하지 않는다**.
동일 image의 성공/실패 경로 VM 재현은 아직 수행하지 않았다. 실제 exporter 오류나 Pod 용량 초과가 발생했다고 기록하지 않는다.
직접 중단 원인은 필수 실패 지표의 UNKNOWN이며, 없는 값을0으로 대체하지 않는 계약대로 중단했다.

## 종료·다음 보완 제안

[종료 읽기 점검](post-read-summary.json)에서 같은 Pod/Collector lifecycle·image·Ready/restart/OOM과 파일 inode/크기 유지를 확인했다.
승인한 ACL5개도 그대로다. 새 trace 읽기 재실행·파일 삭제/ACK·Pod/runner 변경·계정/부하·PR/push/배포는 없다.
원래 C4/C4R1 FAIL·1250VU 단독 원인/capacity UNKNOWN과 sticky JFR failure를 보존한다.

다음 제안은 **counter 계약 보완 설계·기존 VM 검증**이며 이번 실행에서는 구현/VM 재현하지 않았다.

1. 같은 digest의 Collector를 기존 `ticketing-k6-load` VM 격리 fixture에서 검증한다.
   실제 dev exporter에는 장애를 주입하지 않고, 민감값 없는 fixture로 성공/실패·재시작·metrics 조회 실패를 구분한다.
2. failed metric 최초 미노출과 실제 exporter 실패 후 노출/증가, `_total`/label·SDK aggregation/cardinality·정적 config 영향을 대조한다.
   absent와0을 일반적으로 합치지 않고, 검증한 image/config/lifecycle의 provenance를 갖춘 판정 또는 명시적인0 관측 경로를 설계한다.
3. 변한 identity/counter·누락/중복/부분/증가·sink 실패·전체 nonce/byte 대조를 유지한 회귀와 실제 filesystem/receipt 검증을 수행한다.
   기존 FAIL 자료를 그대로 두고 수정 전후를 비교한다. 새 결과는 별도 빈 evidence와 새 실행 ID를 사용한다.
4. 실제 보존 재검증과 #108 해결 범위를 검토한 뒤에만 별도 profile3/values·runner 적용을 제시한다.
   이 문서는 다음 구현·서비스 시작·부하·배포의 자동 실행 지시가 아니다.

[허용 필드·전체 파일 SHA 검토](evidence-review-summary.json)를 적용했다. 원시 OTLP/JFR·stderr·credentials·token CSV·setup data는 저장하지 않았다.

## 기록 검증

정제8,066행의 정확한 필드 집합·신뢰한 controller receipt·private source의 manifest 검증과 Git stage7개 파일의 byte/SHA 동일성을 확인했다.
문서 링크1,296개/실패0·staged/history Gitleaks(이력335commits)·위험 패턴 검색·diff 공백 검사를 통과했다.
이번은 실제 읽기/저장 검증과 기록 변경이며 새 회귀 테스트·빌드·VM mock/부하는 실행하지 않았다.
