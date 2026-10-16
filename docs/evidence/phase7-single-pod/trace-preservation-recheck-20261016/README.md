# 수정한 counter 계약의 실제 trace 보존 재검증 (2026-10-16)

사용자의 후속 진행 지시로 [VM 검증 후 제안한 실제 읽기](../counter-contract-validation-20261016/README.md)를 수행했다.
fresh runtime·전체 known nonce 검토 뒤 CLI를 한 번 실행하고 외부 receipt와 별도 프로세스의 독립 verify·종료 점검을 완료했다.
**관측 구간의 정제 snapshot 보존 gate는 PASS**다. ACK·파일 삭제·자동 rollout 허용은 false/0이며 #108은 아직 Open이다.
이번은 기존 요청 기록의 보존 검증으로 신규 VU/계정·실제 앱 부하·배포를 실행하지 않았다.

## 고정 조건·실행 순서

1. [source 대조](source-verification-summary.json): 실행 HEAD는 `ca25f21d470ec4fffef8587a94a9f3233064be6c`,
   구현은 `b7dd9bad8270169a2435f89770c0acf6ec86fd75`다. 기존 VM301개·실제 Collector probe를 통과한 변경9개 SHA가 모두 일치했다.
   이번에는 테스트/빌드/mock을 추가 실행하지 않았다. 실제 GKE 읽기는 승인된 기존 Mac 관측 예외를 사용했다.
2. [fresh metadata](fresh-metadata-summary.json): UID `3e39790e-aea6-40df-892c-357670a7de33`·기존 backend/Collector image,
   Ready/restart0/OOM0·backend1/HPA0과 두 Argo 앱의 develop `7408b9c` Synced/Healthy를 확인했다.
   Collector의 args/env/mount/checksum annotation이 pinned contract에 맞고, 실제 공유 config SHA도
   `aad0c21a44f94a5ff3d9cd12249503de4eb3c0c0496210e7de99772dee9c4ff3`이었다.
3. [전체 nonce 재검토](nonce-review-summary.json): 같은 Pod UID의 저장된5VU baseline을 다시 조사한 결과 C4·C4R1 두 개였다.
   각 client JSONL의296·639개를 재추출해935개로 합쳤다. 중복0·각 prior trace 집합 일치와 진단/baseline SHA를 확인했다.
   최초 C4 전 같은 Pod의 빈 inventory·원래 FAIL snapshot과 현재 inode/크기·epoch/전체 nonce 일치도 대조했다.
   source에서 읽은 미등록 nonce를 expected 목록에 추가하지 않았다. 목록이 달랐다면 임의 재사용하지 않는 조건이었다.
4. [controller receipt](controller-receipt.json): 새 private0700 빈 디렉터리에서 CLI 한 번, budget120초·외부 감독150초,
   실제28.635728초·exit0·stderr0bytes였다. 실행 marker로 같은 작업 폴더에서 중복 호출을 차단했다.
5. [별도 프로세스 verify](independent-verification-summary.json)와 [종료 metadata](post-read-summary.json)를 확인했다.
   같은 파일 inode/크기·Pod/Collector lifecycle·이미지/Ready/restart/OOM·config와 두 Argo 앱 상태가 유지됐다.

## 실제 보존 결과

| 항목 | 결과 |
| --- | --- |
| pinned source | `trace.jsonl`, inode `2049:664151`, 2,096,082bytes |
| read / validated / unpreserved source bytes | 2,096,082 / 2,096,082 / **0** |
| 정제 span / 전체 expected nonce | **8,066 / 935** |
| server/parent coverage·요청별 필수 role | true / true; missing/orphan/role 누락 nonce0 |
| accepted / sent | 8,066 / 8,066 |
| refused / receiver_failed / filtered | 각각0 |
| raw exporter failed | **null**, 관측한0으로 변환하지 않음 |
| counter assessment | `verified_conditional_absence`; failed 관측=false·수치 추정=false |
| gate / durable snapshot | PASS / true |
| atomic source snapshot / SDK loss | false / UNKNOWN |
| durable ACK / rollout ready / 삭제 | false / false / 0 |

실제 adapter에서 image/config·runtime/epoch, metrics 앞뒤 config SHA·strict component label/series,
failed 단독 미노출·나머지 실제 누적값과 전체 정제 span 수 일치를 검증했다.
동일한 파일·counter·provenance를 읽기/저장 전후에 반복 대조했다. 이는 [조건부 계약](../../../../scripts/load/PHASE7_TRACE_PRESERVATION.md)의 PASS이며
관측하지 못한 과거 exporter 실패·SDK 손실·동결되지 않은 writer의 미래 기록까지 절대적으로 부정하는 증거가 아니다.

## 영수증·자료와 이전 FAIL 보존

- [정제 payload](preserved-spans.json) SHA: `26353e4f80337f3f4908502518f5935c10c8a28508a5678349d464de6475f6b7`.
- [manifest](preservation-manifest.json) 외부 receipt SHA: `5020a160677cad2367d411d2a36cb612d60ebf42517b1e6f6ef83b7180eef8fa`.
- 반환 receipt를 별도 controller 파일에 atomic fsync/reopen하고 directory fsync했다.
  controller receipt SHA `113455ff172b028fe7d851175517705bc549df020c8763cb7e00184ff1ae5e15`를 외부 기준으로 고정한 뒤
  CLI를 재실행하지 않고 다른 프로세스에서 manifest·payload·byte/nonce/roles·counter/provenance를 재검증했다.
- 원시 OTLP를 저장하지 않고 허용한 span/시간/역할/수치·source metadata/hash만 기록했다.
- [원래 실제 FAIL](../trace-preservation-read-20261016/README.md)의 정제 span 행과 source 내용 SHA가 이번 결과와 같다.
  원래 manifest SHA `f42816ad7548cd2323e96f09cfcf47d10148481fb0c539d38e4d071f1e3d2686`와
  `preservation_counter_unknown` FAIL을 그대로 유지했다. 이번 새 조건의 PASS로 과거 결과를 덮어쓰지 않았다.
- 이전 Pod에서 소실된 sampled GET7개와 마지막 snapshot 이후의 UNKNOWN은 회수한 것으로 바꾸지 않았다.
  원래 C4/C4R1 FAIL·sticky JFR failure·1250VU 단독 원인/capacity UNKNOWN도 유지한다.

## #108 검토와 다음 구현 제안

[#108 해결 범위 대조](issue-scope-review-summary.json)에서 현재 snapshot 회수와 적용 조건의 강제를 분리했다.
실제 [Argo 선언](../../../../deploy/argocd/virtual-room-dev.yaml)은 develop automated sync이고,
[chart](../../../../deploy/helm/virtual-room/templates/backend.yaml)는 tracing ON에서 Recreate다.
이번 helper의 영수증을 필수 배포 gate로 연결하지 않았으므로 **이 PASS만으로 #108을 닫거나 다음 Pod 교체를 허용하지 않는다**.
근거가 없는 수동 merge를 docs 경고만으로 차단했다고 주장하지 않는다.
보조 source 조회의 존재하지 않는 경로1개도 고정 코드로 기록했다. 실제 검사/CLI 실패가 아니라 후속 guard 경로 조사 항목이다.

다음 제안은 **배포 전 보존 영수증 guard의 구체 경로·구현/기존 VM 검증과 적용 후보 준비**다.

1. 현재 source·영수증/독립 검증·Pod UID/epoch·파일/nonce 범위와 원하는 image/profile/values를 묶는 필수 조건을 구현한다.
   receipt 없음/변조·오래된 관측·다른 UID/source·미회수/UNKNOWN·잘못된 profile은 배포 진입 실패로 남겨야 한다.
2. guard를 실제 CI/Helm/Argo 경로와 대조해 강제할 위치와 필요한 읽기 범위를 명확히 한다.
   helper 단독 PASS를 자동 Recreate 차단 구현으로 간주하지 않는다. 실제 적용·권한/동기화 설정 변경은 이 읽기 결과로 실행하지 않는다.
3. 기존 VM에서 조건별 차단·receipt/파일 재열기·source 변화·첫 실패/정리와 기존 회귀를 검증한다.
   [이미 게시한 profile3 image](../ci-publication-38704132391/README.md)의 values/profile·정확한 rollback 후보도 같은 검증에 연결한다.
4. 완료 근거와 검토할 변경을 제시한 뒤 PR/push·실제 runner/Pod 적용·idle/VM5VU는 각각 수락 범위에 맞춰 이어간다.
   실제 적용 직전에는 당시 current Pod/전체 trace를 다시 검증해야 하며 이번 snapshot을 영구 허가로 사용하지 않는다.

이번에 코드/설정 변경·실제 trace 삭제/ACK·VM 작업·계정 생성·부하·PR/push·병합/배포는 수행하지 않았다.
[허용 필드·파일 SHA 검토](evidence-review-summary.json)를 통과한 자료만 저장했으며 원시 로그/예외 메시지·OTLP/JFR·JWT/CSV/credentials는 보관하지 않았다.

문서 링크1,341개/실패0·staged/history Gitleaks(이력338commits)·위험 패턴 검색·diff 공백 검사를 통과했다.
JSON10개 parse·검토 대상9개 파일의 SHA/Git stage 동일성과 정제8,066행의 정확한 필드 집합·신뢰한 receipt를 재대조했다.
실제 검증은 위 읽기/저장/독립 verify이며 이번에 새 회귀 테스트·빌드·GitHub CI는 실행하지 않았다.
