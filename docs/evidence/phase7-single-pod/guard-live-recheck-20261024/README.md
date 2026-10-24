# 2026-10-24 — 수정 guard 실제 UID 차단·fresh full sync 재검증

새 guard 이미지로 **UID 불일치 차단과 fresh 보존 영수증의 정상 full sync를 실제 Argo CD에서 확인했다. 두 case 모두 기존 Application/Project 복구와 소유 hook 정리를 통과했다.** 이는 배포 전 인증·보존 gate의 검증이며 최신 profile의 1,000 VU 용량 또는 원래 고부하 장애 원인 해결을 의미하지 않는다.

이 폴더는 UTC 시각을 사용한다. 마지막 fresh 복구 점검은 `2026-10-24T11:31:05Z`이며, 두 Application은 develop `85be4ef5b81e3b70cd9ff166f8f31297c11ee389`에서 Synced/Healthy였다. 이 기록 이후 환경 상태는 별도로 확인해야 한다.

## 문제 → 수정 → 실제 결과

이전 [실제 UID 검증](../guard-live-execution-20261017/README.md)은 기대한 `preservation_identity_changed` 대신 kubectl source 접속 오류로 중단됐다. 같은 native 바이너리 A/B에서 request timeout override와 기본 client 설정의 조합이 in-cluster fallback을 건너뛰는 경로를 재현했다. [명시적인 projected token/CA 참조 client 보완](../guard-client-validation-20261017/README.md)과 native TLS 회귀로 이를 수정했다. 토큰 값은 config·인자·근거에 복사하지 않는다.

새 이미지를 검증하던 CI에서는 별도의 Docker exit125가 발생했다. [안전한 진단과 명시 subnet 수정](../guard-native-pr-119/README.md)으로 Engine별 static IP 시작 조건을 확인하고 새 게시 OFF CI를 통과했다. 최초 원시 진단이 없었던 CI 실행의 구체 원인은 여전히 UNKNOWN이며 후속 재현의 원인을 소급 적용하지 않는다.

PR #119 병합 뒤 [실제 새 이미지 게시·불변 pull 근거](../guard-ci-publication-40088977896/ci-publication-summary.json)를 확보했다. 이번 hook은 모두 다음 guard digest를 실제 실행했다.

`sha256:21027956c43fdade91f995a7ec9816aa2dea700836f5316100249bf1b2c0a77e`

| 실제 case | Argo·guard 결과 | 판정·복구 |
| --- | --- | --- |
| UID negative | Argo Failed, guard exit2·`preservation_identity_changed`·phase `source` | 의도한 차단 PASS, backend UID 유지, 복구 PASS |
| Fresh positive | Argo Succeeded, guard exit0·phase `complete`·2,563 bytes 읽기 | 정상 guard/full sync PASS, backend UID 유지, 복구 PASS |

두 case 모두 `explicit_projected_refs`의 endpoint/token/CA/namespace/config 확인과 임시 config 제거를 통과했다. 따라서 이번에는 실제 인증·Pod 읽기 경로를 거쳐 UID 차단과 정상 보존 검증에 도달했다. 기존 10/17 FAIL을 삭제하거나 당시 결과를 PASS로 변경하지 않는다. missing/stale case는 이번에 재실행하지 않았으며 이전 근거를 보존한다.

## UID fixture와 실제 fresh 근거의 구분

- UID negative는 **의도적으로 실제와 다른 UID를 넣은 test-only fixture**다. `fixture_pod_uid=98b1b62f-1064-4c19-b1d5-76495183ff52`, 실제 backend UID는 `3fa0a5a4-b485-4c18-99db-1ee407d87a1e`였다. 실제 Pod를 교체하여 만든 실패가 아니다. positive receipt를 검증했다는 주장이 없다.
- Fresh positive는 실제 현재 Pod에서 회수한 1개 nonce·9개 span·2,563 bytes의 정제 snapshot과 독립 CLI receipt를 사용했다. 전체 파일·nonce/역할·counter 계약·fsync/reopen 검증을 통과했다.
- 각 validation revision은 기존 profile2 렌더링을 유지하고 binding/검증 marker 두 파일만 바꾼 별도 ref다. develop/main에는 push하지 않았다. negative binding 원본을 이 폴더에 복제하지 않는다.

| case | 검증 ref·revision | 관련 근거 |
| --- | --- | --- |
| UID | `validation/phase7-guard-uid-20261024T112322Z` · `3d73e6ee57287e87977cbe0803d8773351929c56` | [게시/source](uid/publication-summary.json), [binding 준비](uid/binding-preparation-summary.json), [실제 관측](uid/observation-summary.json) |
| Fresh | `validation/phase7-guard-fresh-20261024T112959Z` · `78e0ac6d2004de5f4d8cdae73a0fc710f30db3d9` | [게시/source](fresh/publication-summary.json), [binding 준비](fresh/binding-preparation-summary.json), [실제 관측](fresh/observation-summary.json) |

검증 base는 `eab21b4370bc54b9b8b339c3197f86305d27787a`다. validation ref는 실제 배포 기본 브랜치 병합이나 필수 PR CI 통과와 같은 뜻이 아니다. 두 [VM render](uid/render-summary.json), [fresh render](fresh/render-summary.json)는 guard 자원 5개를 제외한 나머지 bytes가 기존 profile2와 동일함을 확인했다.

## 현재 Pod와 calibration 범위

이번 시작 시 기존 10/17의 Pod와 다른 UID를 확인했다. 현재 backend 컨테이너 시작 시각은 `2026-10-22T01:01:35Z`이고, Collector 시작은 `01:02:13Z`다. **교체를 일으킨 주체·원인은 UNKNOWN**이며 restart0을 근거로 교체가 없었다고 해석하지 않는다. [초기 inventory](preparation/initial-trace-inventory-summary.json)는 현재 Pod의 trace 파일 0개/0 bytes를 확인했다. 과거 Pod의 trace가 이 fresh snapshot에 포함되었다고 주장하지 않는다.

비어 있는 현재 source에서 실제 receipt를 검증하기 위해 기존 `ticketing-k6-load` VM으로 **1개 계정·sampled enter 1회만 수행한 calibration fixture**를 실행했다. numeric 지속 부하 도구 gate나 성능 실험이 아니다.

- signup201 → login200 → enter201 → finally exit204 → 인증된 snapshot404로 세션 부재를 확인했다.
- logout200 뒤 같은 snapshot의 access401을 확인했다. refresh 폐기는 logout API 코드 계약에 근거하며 별도 refresh 호출 검증은 하지 않았다. refresh 검증 요청이 뜻밖의 새 access token을 발급하는 경로를 만들지 않았다.
- 정상 enter 1회, recovery enter0·cleanup attempt1, pending/uncertain0. 계정은 run ID로 추적해 7일 보존하고 삭제하지 않았다.
- JWT/비밀번호/이메일/세션 UUID/응답 본문·CSV·환경변수는 저장하지 않았다. 민감 참조 해제와 물리적인 Python 메모리 zeroization 주장을 구분한다.
- signup `2,672.085ms`, enter `617.969ms`는 **단일 요청** 관측치다. p95/p99·RPS·capacity 또는 성능 개선을 주장할 수 없다.
- runner18개와 Docker inactive 상태를 유지했고 종료 worker0를 확인했다. VM에 남긴 안전한 summary JSON 하나도 [owner·권한·SHA·inode 확인 후 제거](calibration/remote-cleanup-summary.json)했다.

[Calibration 전체 안전 요약](calibration/calibration-summary.json), [controller 결과](calibration/controller-summary.json), [정렬된 known nonce 배열](calibration/known-nonces.json)을 보존한다. controller의 `remote_safe_result_retained=true`는 수신 시점 기록이며 그 뒤 별도 cleanup이 완료됐다.

## 보존 근거의 독립 검증과 한계

[독립 receipt](preservation/controller-receipt.json), [manifest](preservation/evidence/preservation-manifest.json), [정제 payload](preservation/evidence/preserved-spans.json)를 받은 bytes 그대로 보관했다. SQL·URL/query·headers·원시 OTLP 속성이 없는 reader allowlist 결과만 포함한다.

- 1개 nonce의 필수 역할과 9개 span, 파일 전체2,563 bytes를 대조했고 미보존 bytes0이었다.
- accepted/sent9, filtered/refused/receiver_failed0을 확인했다. exporter failed의 원시 값 `null`은 그대로 유지하며 pinned Collector/config의 `verified_conditional_absence` 계약으로 판단했다. 관측하지 않은 값을0으로 만들지 않았다.
- `sdk_loss=UNKNOWN`, `atomic_source_snapshot=false`, `durable_ack=false`, `rollout_ready=false`를 유지한다. snapshot과 실제 guard/full sync 성공을 무손실 SDK 보장으로 확대하지 않는다.
- [독립 offline 감사](preservation/independent-audit-summary.json)는 TTL 안인11:33:01에 receipt/manifest/payload를 다시 열고 `g.prepare`가 검토 binding과 일치함을 확인했다.
- [복사 후 재검증](evidence-verification-summary.json)에서는 받은34개 파일의 원본 bytes/SHA를 대조하고, 같은 receipt·payload 및 당시 TTL 시각으로 binding을 재검증했다. 이미 지난 TTL을 갱신하거나 현재 배포 권한으로 재사용한 것이 아니다.

## 최초 준비 실패와 보완

1. [짧은 revision 입력](preparation/short-revision-failure.json)은 full40hex 검사에서 사전 차단됐다. `git rev-parse`로 정확한 SHA를 고정하여 새 준비를 수행했다. 이 실패 때 VM/cloud mutation은 없었다.
2. [안전한 ingress 근거의0644 모드 거부](preparation/input-mode-failure.json)를 보존했다. owner 소유 regular·단일 hardlink의 안전 입력만0600/0644로 허용하고 config/출력/remote 결과는0600을 유지했다. 당시 계정 생성·VM 실행은 없었다.
3. [VM helper 준비 SyntaxError](vm-validation/initial-helper-syntax-failure.json)는 placeholder가 `stat.S_IMODE`와 충돌한 원격 실행 전 오류였다. bitmask 검사로 수정하고 최종 원격 프로그램 compile gate를 추가했다. 제품 guard 오류와 구분한다.

## 회귀·복구·다음 경계

[기존 VM 집중24개](vm-validation/focused-result.json)와 [전체375개](vm-validation/full-result.json)는 failure/error/skip0이었다. 독립 Helm 검사도 unarmed 차단·synthetic binding 성공·기존 ordinary bytes/profile 보존을 확인했다. [source manifest](vm-validation/source-manifest.json)는 실제 전송한321개 파일의 해시이며 비문서314개가 검증 시점 작업 파일과 일치했다.

[UID 복구](uid/recovery-summary.json)와 [fresh 복구](fresh/recovery-summary.json)는 원래 Application/Project·retry3 복원, 소유 hook 제거, 같은 backend UID를 확인했다. [종료 baseline](fresh/baseline-post-summary.json)에서 backend1·backend/Collector Ready·restart0, 두 Application develop85be4ef5 Synced/Healthy, 원래 hook 권한 복원을 확인했다. VM 검증의 [전](vm-validation/vm-before-summary.json)/[후](vm-validation/vm-after-summary.json)와 [소유 결과 정리](vm-validation/remote-cleanup-summary.json)도 별도 보존한다.

다음은 **새 fresh 보존 receipt 확보 → profile3/JFR 보완 후보와 runner 적용 → idle/VM5VU·보관/정리/회복 gate → 최신 profile 용량 재측정**이다. 이번 TTL이 지난 receipt로 다음 rollout을 진행하지 않는다. 원래1250VU FAIL·exclusive root cause 미확정·최신 capacity UNKNOWN을 유지한다. 다중 Pod 안전성 gate 이전 replica/HPA·노드 증설은 하지 않는다. [현재 순서](../../../PHASE7_JFR_PUBLICATION_ROLLOUT_PLAN.md), [실제 guard 기준](../../../PHASE7_GUARD_LIVE_VALIDATION_PLAN.md)을 따른다.

[받은 파일별 SHA와 제외 범위](received-source-manifest.json)에 수집 범위를 기록했다. 원시 stderr/로그·Secret·토큰·binding 원본은 포함하지 않는다. 각 실제 실행 JSON은 사후 설명을 위해 수정하지 않았다.
