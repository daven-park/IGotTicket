# JFR 보완 병합 후 게시·보존·적용 순서

2026-10-24 [새 guard 실제 UID 차단·fresh 정상 full sync/복구](evidence/phase7-single-pod/guard-live-recheck-20261024/README.md)를 완료했다. 수정 이미지의 실제 인증/exec와 UID exit2·fresh exit0/2,563byte/9span 보존 검증을 확인했다. 각 case 후 원래 App/Project·소유 hook 정리·같은 Pod/두 앱 Healthy/Synced 복구가 PASS다. 빈 현재 trace에 대한 VM calibration1계정/enter1·세션 반납/logout/access폐기와 원격 안전 결과 정리도 완료했다. 원래 FAIL/SDK loss/최신 capacity UNKNOWN은 보존한다. 다음 실제 rollout에는 새 영수증이 필요하며, CI/병합 시간과 TTL의 결합 결함은 [#121](https://github.com/daven-park/virtual_room_test/issues/121)로 분리해 보완 중이다.

## 현재 상태

2026-10-15 후속 진행 지시로 아래1단계의 진단 이미지 CI 게시·manifest/digest/pull·내부5개 파일/JRE 검증을 완료했다.
[실행38704132391·종료 점검 근거](evidence/phase7-single-pod/ci-publication-38704132391/README.md)를 따른다.
현재 dev/VM runner·active profile2는 유지한다. 아래2단계의 #108 보존 helper/읽기 전용 adapter·CLI 구현과 기존 VM 검증을 완료했다.
[최종287개 회귀·source SHA·정리·현재 한계](evidence/phase7-single-pod/trace-preservation-validation-20261015/README.md)를 따른다.
최초 fresh spec 조회의 [관리 API 접근 실패](evidence/phase7-single-pod/trace-preservation-access-20261015/README.md)를 보존했다.
2026-10-16 사용자 수락으로 [현재 접속 IP 유지·접근 복구](evidence/phase7-single-pod/control-plane-access-20261016/README.md) 후
[실제 trace 회수·독립 receipt 검증](evidence/phase7-single-pod/trace-preservation-read-20261016/README.md)을 한 번 실행했다.
첫 실제 회수는 정제 자료를 보존했으나 필수 exporter failed metric 미노출로 `preservation_counter_unknown` FAIL이었다. 해당 원본은 유지한다.
후속 수락으로 [동일 Collector VM 재현·counter 판정 보완·최종301개/정리](evidence/phase7-single-pod/counter-contract-validation-20261016/README.md)를 완료했다.
후속 수락으로 [fresh runtime/전체 nonce·실제 보존/독립 receipt·종료 점검](evidence/phase7-single-pod/trace-preservation-recheck-20261016/README.md)을 한 번 수행해 관측 snapshot PASS를 확인했다.
후속 수락으로 [보존 영수증 guard/PreSync·CI·profile3/rollback 후보](../scripts/load/PHASE7_ROLLOUT_GUARD.md)를 구현했다.
기본 OFF이며 실제 guard runtime 이미지 build/게시·AppProject/RBAC/설치 Argo 차단 검증은 남아 있다.
다음은 동일 VM의 runtime 이미지 검증/게시 경로 준비 제안이며 실제 활성화 전 #108은 Open이다.
profile3 적용·부하는 진행하지 않았고 원래 실제 FAIL을 소급 변경하지 않는다.

## 계획 작성 당시 상태와 준비 범위

PR #113은 `develop` `7408b9cf6b26e28b5fe957fdf07c0b9450bb4dbc`로 병합됐다.
해당 PR head의 검사7개·병합 tree/후보 source 동일성·#112 Closed와 실제 dev/VM 읽기 점검을 확인했다.
[시각·revision·현재 환경·한계 근거](evidence/phase7-single-pod/jfr-postmerge-readiness-20261015/README.md)를 따른다.
이번은 병합 후 점검과 다음 계획/문서 commit이다. 새 진단 이미지 dispatch·실제 runner/Pod 적용·부하는 미실행이다.

이미지 게시란 검증한 앱/JRE/agent를 registry의 불변 digest로 확정하는 작업이다.
예를 들어 같은 JAR라도 JRE가 달라지면 앞선 VM의 JFR 보관 검증을 그대로 연결할 수 없다.
따라서 실제 publisher는 앱/agent/entrypoint뿐 아니라 JRE 파일 SHA까지 검사한다.
게시가 성공해도 현재 Pod는 values 변경 전까지 기존 이미지를 사용한다.

## 1. 수락·완료한 범위: 진단 이미지 CI 게시·digest 검증만

아래는 실행한 절차를 보존한 기록이며 자동 재실행 지시가 아니다.

1. 실행 직전 `origin/develop`과 PR/source/candidate/검증 근거를 다시 대조한다.
   기준 revision은 위 병합 SHA다. 대상이 달라지면 새 revision을 검토해 계획을 갱신하고 기존 수락을 임의 재사용하지 않는다.
   새 후보는 [profile3 candidate](../scripts/ci/phase7-jfr-publication-candidate.json)이며 기존 active profile2는 유지한다.
2. 사용자 수락 후 기존 [dispatcher](../.github/workflows/build-images.yml)의 진단 전용 입력을 한 번 실행한다.
   실행 예시는 다음과 같으며 **계획 작성 중에는 실행하지 않는다**.

   ```sh
   gh workflow run build-images.yml --ref develop -f phase7_diagnostic=true
   ```

   run의 event/ref/head SHA·run ID/attempt를 즉시 확인한다. 브랜치 이동으로 다른 SHA가 실행되면 승인된 결과로 사용하지 않고
   실행 상태·취소/게시 여부를 확인해 기록한다. 일반 build/production deploy 경로를 함께 실행하지 않는다.
3. 인증 전 candidate/profile3·VM104개 backend 검사·동일 dev JRE/base·source Git object를 대조한다.
   CI 재빌드 JAR가 기존 검증 JAR와 정확히 같아야 한다. 다른 SHA를 새 expected 값으로 바꾸며 통과시키지 않는다.
4. 기존 CI WIF만 사용해 새 태그404→build→내부5개 파일 SHA/label/linux-amd64→push를 확인한다.
   tag/digest manifest hash·config digest·immutable pull/RepoDigest와 내부5개 파일 SHA를 다시 검사한다.
   모든 gate가 성공해야 `diagnostic_image=tag@digest`와 `jre_verified=true`를 새 게시 근거로 확정한다.
5. context/preparation/publication의 안전한 summary와 정리 결과를 회수하고 allowlist·보안 검사를 적용한다.
   stage/최초 고정 코드·actual/expected hash·exit/HTTP·stderr byte 수/고정 indicator·push_attempted/pushed를 기록한다.
   실패하면 다음 단계로 넘어가지 않는다. push 진입 뒤 실패는 registry 상태를 따로 확인하며 자동 재시도·IAM 확대·credentials 복사로 우회하지 않는다.
6. 임시 인증/agent 정리와 dev values/profile/Pod·VM runner 미변경을 확인하고 task commit·PROGRESS/ROADMAP을 갱신한다.
   원시 로그·OTLP/JFR·Gradle 보고서·토큰은 Git 근거나 게시 artifact에 넣지 않는다.

계약·고정 검사/실패 의미는 [이미지 게시 계약](PHASE7_IMAGE_PUBLICATION.md)과 실제 publisher를 따른다.
이 단계는 GitHub CI에서 실행하며 Mac 테스트/빌드나 VM scope 변경이 필요하지 않다.

## 2. Pod 교체 전 #108 trace 보존 gate

현재 trace metadata의 크기/같은 inode만으로 회수·coverage·durable ACK를 주장하지 않는다.
#108의 0-offset bounded read·전체 schema/byte-range/hash·known nonce/counter 대조·안전 evidence fsync/reopen과
미회수/partial 범위 판정을 먼저 준비·검증해야 한다. 과거 Pod에서 이미 잃은 자료는 회수한 것으로 바꾸지 않는다.
현재 retention 도구의 unlink는 **writer가 종료된 소유 VM fixture** 전용이다. GKE live reclaim 구현으로 취급하지 않는다.
이 gate의 구체 구현/기존 VM 검증·실제 읽기 범위는 별도 계획·수락 단계이며 #108은 Open이다.
미회수/UNKNOWN을 숨기거나 active 파일을 truncate/delete해 적용 조건을 만들지 않는다.

수락·완료한 구현 범위는 **보존 gate 코드·기존 VM 회귀/mock 검증·문서/로컬 task commit**까지다.
실제 GKE trace 내용 회수·Pod/runner 쓰기·게시 재시도·계정/부하는 이 구현 제안에 포함하지 않는다.

1. `scripts/load/preserve-phase7-traces.py` 후보를 추가하고 기존 `phase7-trace-stream.py`의 bounded read,
   `collect-phase7-traces.py`의 strict schema와 `phase7-trace-retention.py`의 fsync/reopen 경계를 재사용한다.
   현재 EOF baseline skip과 달리0-offset부터 pinned byte-range를 확인하며 원문은 메모리에만 둔다.
2. Pod UID/inode·파일 집합/size·source revision·known nonce 근거/counter epoch를 고정한다.
   rotation/truncation/증가·partial tail·중복/미등록 nonce·coverage/roles·counter 불일치를 구체 코드로 중단하고
   첫 실패와 안전 prefix·미회수 byte/nonce 범위를 기록한다. 파일이 같다는 이유만으로 PASS하지 않는다.
3. 엄격히 정제한 자료만 소유 private evidence에 fsync/reopen/hash로 확인하고 최종 manifest를 만든다.
   trace/counter의 원자적 snapshot을 얻지 못한 범위는 UNKNOWN으로 남긴다. 실제 trace 파일 unlink/ACK는 구현하지 않는다.
4. 기존 VM에서 새 테스트 `test_phase7_trace_preservation.py`와 관련 runner 회귀를 실행한다.
   source 변경/회전/partial·손상/비밀 canary·정합성 실패·disk/sink/reopen 실패와 bounded 시간/메모리·finally 정리를 검증한다.
   Mac에서는 편집/Git/정적 검사만 수행한다. VM Docker 시작이나 추가 cloud 권한은 기본 요구 조건으로 두지 않는다.
5. 검증 결과·한계·구체 실제 읽기 명령/대상·복구 절차를 문서화한 뒤 GKE 읽기 회수 범위를 별도로 제시한다.
   과거 Pod에서 소실된 span과 현재 Pod의 보존 결과를 합쳐 과거 coverage PASS로 바꾸지 않는다.

### 수락한 읽기 범위와 재개 순서: fresh spec·실제 읽기 전용 보존

최초 사전 조회는 접근 gate에서 중단했고 후속 별도 수락으로 복구한 뒤 아래 절차를 한 번 수행했다.
실제 결과/새 제안은 상단 근거를 따른다. 아래는 수락한 실행 순서 기록이며 자동 재실행 지시가 아니다.
원래 metadata 실패와 실제 보존 FAIL을 독립 자료 검증의 성공으로 덮어쓰지 않는다.

1. 새 부하 없이 현재 Pod UID/backend image·Collector containerID/시작 시각/Ready/restart·file inventory를 읽기 점검한다.
   마지막 점검 UID `3e39790e-aea6-40df-892c-357670a7de33`와 다르면 과거 spec을 재사용하지 않고 변경 원인/소실 범위를 기록한다.
2. 같은 Pod의 각 run에서 검토한 nonce evidence를 합쳐 전체 expected_ids/canonical SHA를 만들고 actual profile/source와 대조한다.
   일부 run의 nonce만으로 나머지 trace를 unknown이라 버리지 않는다. 실제 사전 조회에서 비밀값·원시 trace를 저장하지 않는다.
3. [CLI 계약/예시](../scripts/load/PHASE7_TRACE_PRESERVATION.md)에 따라 새 private0700 evidence에0-offset 회수를 한 번 실행한다.
   Mac의 기존 GKE 읽기 관측 예외를 사용하며 VM scope/IAM/credentials 복사를 하지 않는다. Mac mock/build/부하는 없다.
4. stdout의 안전 결과/독립 receipt를 별도 fsync/reopen하고 CLI를 종료한 뒤 다시 verify한다. byte-range/hash·nonce/roles·counter/epoch·미회수 범위를 검토한다.
   lazy counter 미노출/null은 UNKNOWN/FAIL이다. prefix를 보존해도0으로 바꾸거나 전체 gate PASS로 승격하지 않는다.
5. 실패 시 첫 code/phase·diagnostic·prefix·미회수/UNKNOWN을 기록하고 멈춘다. 실제 trace 삭제/ACK·Pod 교체·자동 재시도는 없다.
   실제 source/counter 보존 검증이 끝나야 #108 해결 범위와 후속 profile3/values 적용을 별도 판단한다.

이 다음 제안은 읽기/정제 자료 기록만이며 PR/push·values/Pod/runner 쓰기·새 계정/부하는 포함하지 않는다.

## 3. digest 확정·보존 검증 후 별도 profile/values·runner 적용

- 새 `tag@digest`, image source/JAR/agent/entrypoint와 numeric profile3을 같은 values 변경으로 묶는다.
  기존 profile2 이미지와 새 `maxchunksize=1m` 옵션을 섞지 않는다. Helm lint/render·guard·rollback diff는 기존 VM에서 검증한다.
- backend1의 `Recreate`는 서비스 중단과 새 Pod UID/emptyDir 교체를 일으킨다. #108 보존 gate 전에는 values 병합/강제 rollout을 하지 않는다.
- worker0에서 검증한 전체 runner source/import/handshake를 대조하고 private backup·atomic 교체·전체 SHA를 확인한다.
  현재18개 파일의 보존 점검은 새 소스 설치 검증이 아니다. 이 계획 작성에서 실제 runner를 교체하지 않았다.
- rollback도 reviewed values/profile 단위로 준비한다. 현재 profile2의 producer failure가 있었으므로
  구 이미지로 돌아갔다는 이유만으로 관측 회복 PASS라고 기록하지 않는다. Pod 교체 전후 자료 보존·가용성도 다시 확인한다.

## 4. 적용 후 idle→VM5VU→보관 gate→용량 재측정

실제 새 이미지/JAR/entrypoint/JRE와 JFR 옵션·producer/flush/sequence/clock, API/Ready/OOM/restart·DB/Redis 관측을 확인한다.
별도 수락 후 idle→기존 VM5VU의 중단·finally 정리·회복 gate를 검증한다. app Healthy와 관측 정상은 구분한다.
고부하 전 live trace 보관 gate와 최신 profile의 직전 정상 단계를 확인하고, [단일 Pod 계획](PHASE7_SINGLE_POD_CAPACITY.md)에 따라 단계적으로 재측정한다.
관측 실패에서 증량하지 않으며 다중 Pod 안전성 gate 전 replica/HPA를 늘리지 않는다.
원래 C4/C4R1 FAIL·1250VU 단독 원인/capacity UNKNOWN은 그대로 보존한다.
