# #116 client 설정·native 회귀/새 guard 후보 VM 검증 (2026-10-17 KST)

수락 범위의 client 설정·안전 진단·native 회귀·기존 VM 이미지 후보 검증을 완료했다.
[원래 실제 UID FAIL](../guard-live-execution-20261017/README.md)은 그대로이며 새 이미지의 GKE 재실행은 하지 않았다.
UTC 검증일은2026-10-16, 한국 날짜는2026-10-17이다. 기준 로컬 revision은 `f9622d33e277eef7b02aa854679cc13f9da84d1f`다.

- [명시 client 계약](../../../../scripts/load/PHASE7_ROLLOUT_GUARD.md#명시적-in-cluster-client-계약--116):
  kubeconfig는 projected tokenFile/CA 경로만 참조한다. 파일0600·디렉터리0700, fsync/reopen·메타데이터 대조 후
  `--kubeconfig`를 명시하고 request3초/프로세스 최대10초/남은 budget을 적용한다. 토큰 값을 복사하지 않는다.
- 잘못된 환경/IP/port/namespace·projected file·설정 오류는 `rollout_guard_client_config`와 fixed reason/file_error·errno로 남긴다.
  원래 명령 실패·cleanup 실패를 분리하고 관측기에도 허용한 client bool/고정 분류만 전달한다.
- 빌더/게시 인증 전 gate는 동일 소스의 native15개·기존 smoke7개·network/context 정리를 요구한다.
  production 이미지는 모듈9개만 포함하고 native driver·가짜 자료는 파생 test 이미지에만 둔다.

## 실행 근거

| 구분 | 결과 | 근거 |
| --- | --- | --- |
| 집중 회귀 v1/v2/v3 | 53 / 53 / 최종54개, 각각 실패·오류·skip0 | [v1](targeted-v1-result.json), [v2](targeted-v2-result.json), [v3](targeted-v3-result.json) |
| 최초 이미지 build | runtime_probe 권한 실패. guard client 검증 전 중단 | [최초 결과](build-v1-result.json), [원인/보완](initial-build-failure-summary.json) |
| 수정 후 이미지 build | runtime·native15개·smoke7개와 소유 자원 정리 PASS | [최종 이미지 proof](image-summary.json), [제어기 결과](build-v2-result.json) |
| 전체 Phase7/CI 회귀 | 364개, 실패·오류·skip0, Helm/Collector/mock 포함 | [전체](full-v1-result.json) |
| 최종 source 대조 | 이미지13개와 VM 전체 non-document302개가 현재 byte SHA와 같음 | [source 검증](source-verification-summary.json), [VM archive manifest](vm-source-manifest.json) |

첫 build는 private umask077을 사용한 복사 파일이 root 소유 이미지에서 비root 사용자에게 읽히지 않아 실패했다.
private 부모는0700으로 유지하고 이미지의 검토된 source 복사본만0444로 명시하는 구현과 회귀를 추가했다.
최초 FAIL과 당시 source/candidate/image ID는 보존했다. 같은 실패 실행을 PASS로 바꾸지 않았다.

## native 검증의 의미

[최종 proof](image-summary.json)의 cases는 legacy timeout localhost fallback 재현, 옵션 없는 in-cluster 선택,
명시 config의 실제 TLS GET·projected symlink/토큰 교체·403·응답 canary 비노출·wrong CA,
request/process timeout·잘못된 endpoint/파일/namespace·scratch 정리다. TLS mock은 Docker internal network에 있고
host port를 게시하지 않는다. 가짜 token/CA·일회용 인증서만 사용했으며 실제 kubeconfig/ADC/클러스터 credential은 복사하지 않았다.
네트워크·테스트 컨테이너·인증서/임시 context·소유 tag를 정리했다. 공유 public base/build cache는 prune하지 않았다.

Python3.12.15·kubectl v1.35.9·linux/amd64·uid/gid65532·read-only rootfs/EROFS·module/binary SHA를 확인했다.
최종 VM image ID는 `sha256:aff4b4c6e26a0d93c01a780b3d24ee9a0ad0f1b9dc2c750f00f7254a19fd92b4`다.
이는 새 GAR digest/게시 결과가 아니다. 기존 게시 이미지와 active values·검증 후보의 image는 이번에 바꾸지 않았다.

## 종료 상태와 남은 gate

[사전](baseline-summary.json)·[종료](baseline-post-summary.json)·[비교](baseline-comparison-summary.json)에서 같은 backend Pod,
Deployment·두 앱 develop Synced/Healthy·Project/NetworkPolicy/설정이 유지됐다.
[VM 전](vm-before-summary.json)·[후](vm-after-summary.json)에서 worker0·runner18개/디렉터리 identity·private/이전 backup·공유 Collector 보존,
Docker/docker.socket/containerd inactive를 확인했다. 실제 GKE에는 읽기만 수행했다.
원시 stderr/argv/환경·token/응답·인증서 개인키·OTLP/JFR를 Git에 저장하지 않았다.

다음은 구현 push/Draft PR·정확한 head CI와 게시 OFF guard CI 검증 범위 제시다.
그 뒤 별도 새 이미지 게시/digest·후보/관측기 publication proof 갱신·UID→fresh 실제 gate/복구를 확인해야 한다.
현재 #116/#108은 Open이며 실제 GKE 인증/RBAC·WebSocket/SPDY exec·Argo 성공/단일 Pod 용량을 이 VM 결과로 대신하지 않는다.
기존 FAIL·SDK loss/capacity UNKNOWN을 유지한다.

[구현 source/Git blob 대조](source-verification-summary.json)와 [#116 진행 기록/Open 재조회](issue-progress-summary.json)를 보존했다.
