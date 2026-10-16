# Phase 7 진단 이미지 CI 게시 계약

## 목적·현재 승인 범위

기존 load VM의 storage-ro scope가 이미지 게시를 막았다. 사용자 수락으로 기존 CI WIF/Artifact Registry
writer 경로를 활용하는 진단 전용 workflow를 구현한다. VM IAM/scope·Mac credentials·production 경로·
활성 dev values·replica/HPA는 변경하지 않는다. 이미지 게시와 dev rollout은 서로 다른 gate다.
현재 구현의 실행 결과·digest 확정 여부는 [트러블슈팅](PHASE7_TROUBLESHOOTING.md)을 따른다.

## 파일·진입점

- [전용 reusable workflow](../.github/workflows/phase7-diagnostic-image.yml): Linux/amd64에서 exact JAR/agent 검사·게시·pull 검증
- [기존 dispatcher](../.github/workflows/build-images.yml): `workflow_dispatch.phase7_diagnostic` 기본 false. true일 때 일반 build job을 생략하고 전용 경로만 호출
- [게시 제어기](../scripts/ci/publish-phase7-diagnostic-image.py): 문맥/source/artifact/hash·중단·안전한 실패 기록
- [현재 JFR 보완 게시 후보](../scripts/ci/phase7-jfr-publication-candidate.json): profile3·검토한 앱 source/JAR/agent/entrypoint와 동일 dev JRE 검증 근거. registry digest는 후속 게시 결과로 확정
- [이전 게시 후보](../scripts/ci/phase7-publication-candidate.json): 기존 C1 검증의 과거 계약. 현재 publisher의 입력으로 사용하지 않음
- [활성 request profile](../deploy/helm/virtual-room/files/phase7-request-profile.json): dev 검증에 쓰는 승인 image·source·JAR/agent SHA
- [tools lock](../deploy/helm/virtual-room/files/phase7-tools.lock.json): base digest·agent checksum 및 기존 rollback profile

새 workflow는 default branch에 없으면 직접 수동 dispatch할 수 없다. 기존 등록된 dispatcher의 작업 브랜치
revision에서 호출하므로 main 병합 없이 검증한다. [GitHub 수동 실행 조건](https://docs.github.com/actions/managing-workflow-runs/manually-running-a-workflow)을 따른다.
일반 push 또는 수동 기본값 false에서 develop/main 동작과 concurrency group은 유지한다. 진단 모드는 별도 group을 사용해 일반 빌드를 취소하지 않는다. 진단은 수동·동일 저장소·develop 또는
현재 Phase 7 브랜치만 허용하며 main/PR/다른 저장소·Mac 실행은 인증 전에 명시적 failure로 거부한다. 금지 요청이 모든 job SKIPPED인 success가 되어 production workflow_run에 연결되지 않도록 한다. 체크아웃 SHA와 실행 SHA를 대조한다.

## 순서·검증 기준

1. 게시 실행은 사용자가 수락한 revision에서 별도로 dispatch한다. PR CI는 이미지를 게시하지 않는다.
2. 고정 게시 후보의 schema·VM 전체 검증 성공/skip·source/JAR SHA·agent lock을 인증 전에 대조한다. 활성 request profile을 새 후보로 덮어쓰지 않는다. 후보 backend source와 실제 main source/build 설정·wrapper Git object를 대조한다.
3. CI에서 bootJar를 다시 만들고 기존 VM 검증 JAR SHA와 정확히 같아야 한다. 다르면 expected/actual hash와
   `publication_jar_checksum_mismatch`로 중단한다. 후보 SHA를 임의로 바꾸지 않는다. 준비 summary에 candidate SHA를 기록하고 게시 전에 다시 일치하는지 검사한다.
4. 공식 agent URL을 메모리로 받아 checksum을 검사한다. 앱/agent 검사가 통과한 뒤 기존 CI WIF로 인증한다.
5. pinned base에서 현재 검증 JAR/agent를 넣고 내부 SHA·source label·linux/amd64를 검사한다.
6. run ID/attempt가 붙은 새 태그가 HTTP 404인지 확인하고 게시한다. 기존 태그는 덮어쓰지 않는다.
7. registry tag와 digest의 manifest를 각각 조회해 응답 body SHA·config digest를 확인한다. immutable digest로
   pull한 이미지의 RepoDigest·내부 JAR/agent/entrypoint 및 JRE `release`/`lib/server/libjvm.so`의 SHA·label/platform도 대조한다.
   pinned base와 동일 dev JRE 검증 근거를 함께 검사하며 local image ID와 manifest digest를 구분한다.
8. 모든 검증이 통과해야 새 `diagnostic_image=tag@digest` 게시 결과를 확정한다. 활성 request profile·dev values의 변경은 별도 values 검토에서 같은 단위로 반영한다.
9. 종료 뒤 임시 Docker 인증/agent를 정리한다. 실제 dev values/rollout, idle 관측/5 VU 도구 gate는 별도 수락 후다.

예시(수락한 revision을 브랜치에 push한 뒤):

```sh
gh workflow run build-images.yml --ref daven-park/phase7-single-pod-capacity -f phase7_diagnostic=true
```

CI 계정의 writer role/provider 신뢰 조건을 읽기 확인하는 것은 실제 인증·게시 성공과 다르다.
WIF 또는 업로드가 실패하면 해당 stage/고정 reason을 기록하고 IAM 확대·다른 credential 복사로 자동 우회하지 않는다.
기존 [VM scope 차단 근거](evidence/phase7-single-pod/registry-publication-20261006T141508Z/publication-summary.json)는 보존한다.

## 실패·보안·정리

제어기는 단계 진입 checkpoint와 최종 summary를 저장한다. 시각·경과 시간·공개 source/hash/digest·
숫자 종료/HTTP/errno·고정 오류 indicator만 기록한다. stdout/stderr·인증 token·manifest/inspect 원문·
JAR/agent·Gradle 보고서는 CI evidence artifact에 업로드하지 않는다. 준비 실패를 게시 성공으로 상속하지 않는다.

`push_attempted=true`는 게시 명령 진입이고 `pushed=true`는 해당 명령 완료를 관측했다는 뜻이다.
강제 취소/timeout 시 checkpoint가 남지만 server side 게시 완료 여부는 별도 registry 조회로 확인해야 한다.
실패한 push가 일부 layer/manifest를 남길 수 있으며, `passed=false`만으로 미게시를 단정하지 않는다.
인증 action 등 제어기 밖의 실패는 고정 workflow stage fallback으로 기록한다.

Docker login은 token을 stdin으로 넘기고 private TemporaryDirectory를 finally로 제거한다.
WIF는 기존 계정을 사용하며 action의 생성 credential 파일은 Git ignore 및 job post cleanup 대상이다.
Docker build context에는 JAR·agent·진단 Dockerfile만 복사한다. CI artifact는 context/preparation/publication의 안전한 `*-summary.json`에
한정하고 7일 보존한다. Git 근거에는 allowlist·SECURITY.md 검사를 통과한 JSON만 추가한다.

이미지 gate 성공은 1,250 VU timeout 원인 확정이나 단일 Pod capacity 측정 성공을 뜻하지 않는다.

2026-10-12 후속 사용자 수락은 [게시 후보 분리와 VM 검증 1~2단계](PHASE7_DIAGNOSTIC_ROLLOUT_PLAN.md)에 한정한다. [현재 후보 연결·VM 검증 근거](evidence/phase7-single-pod/publication-candidate-validation-20261012/README.md)를 완료했으며 새 CI 게시·registry writer 인증·PR/push·dev 적용은 미실행이다.

## 2026-10-13 새 후보 게시 완료

후속 진행 지시로 적용 계획3단계를 수행했다. [PR #102](https://github.com/daven-park/virtual_room_test/pull/102)의
exact 실행 SHA에서 후보/VM 근거·CI JAR 재현·새 태그404·게시·registry manifest·immutable pull·내부
SHA/label/platform과 인증 정리를 통과했다. [새 게시 근거](evidence/phase7-single-pod/ci-publication-38269001485/README.md)를 따른다.
현재 active profile/values는 이전 이미지이며 새 후보 digest의 적용은 별도 values 경계다. 이전 게시·실패
근거와 후보의 pending 계약은 보존한다. pending은 후보의 계약 값으로, 이 CI 게시 결과는 별도 근거로 확정했다.

## 2026-10-15 JFR 보완 병합 후 게시 준비 당시

#113의 병합·검사/소스 대조와 #112 Closed를 확인했다. 현재 publisher는 위 profile3 후보와
`jfr-image-validation-20261015/backend-summary.json`을 사용한다. 실제 dispatch와 새 digest 확정은 아직 수행하지 않았다.
[다음 게시·보존·적용 계획](PHASE7_JFR_PUBLICATION_ROLLOUT_PLAN.md)과
[현재 읽기 점검 근거](evidence/phase7-single-pod/jfr-postmerge-readiness-20261015/README.md)를 따른다.

## 2026-10-15 profile3 진단 이미지 게시 완료

후속 수락으로 develop `7408b9c`의 [CI 실행38704132391](https://github.com/daven-park/virtual_room_test/actions/runs/38704132391)을 완료했다.
후보/source·CI JAR 재현·태그404·manifest/config digest·immutable pull·내부 JAR/agent/entrypoint/JRE SHA와 정리를 통과했다.
[새 tag@digest·검사/정리·dev/VM 보존 근거](evidence/phase7-single-pod/ci-publication-38704132391/README.md)를 따른다.
기존 candidate의 pending 계약과 active profile2/values는 보존했다. 다음은 #108의 Pod 교체 전 trace 보존 gate이며
실제 profile3 적용·관측 회복/idle·VM5VU·capacity 재측정은 후속 범위다.
