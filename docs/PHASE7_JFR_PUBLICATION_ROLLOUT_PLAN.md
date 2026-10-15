# JFR 보완 병합 후 게시·보존·적용 순서

## 현재 상태와 이번 준비 범위

PR #113은 `develop` `7408b9cf6b26e28b5fe957fdf07c0b9450bb4dbc`로 병합됐다.
해당 PR head의 검사7개·병합 tree/후보 source 동일성·#112 Closed와 실제 dev/VM 읽기 점검을 확인했다.
[시각·revision·현재 환경·한계 근거](evidence/phase7-single-pod/jfr-postmerge-readiness-20261015/README.md)를 따른다.
이번은 병합 후 점검과 다음 계획/문서 commit이다. 새 진단 이미지 dispatch·실제 runner/Pod 적용·부하는 미실행이다.

이미지 게시란 검증한 앱/JRE/agent를 registry의 불변 digest로 확정하는 작업이다.
예를 들어 같은 JAR라도 JRE가 달라지면 앞선 VM의 JFR 보관 검증을 그대로 연결할 수 없다.
따라서 실제 publisher는 앱/agent/entrypoint뿐 아니라 JRE 파일 SHA까지 검사한다.
게시가 성공해도 현재 Pod는 values 변경 전까지 기존 이미지를 사용한다.

## 1. 다음 수락 범위: 진단 이미지 CI 게시·digest 검증만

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
