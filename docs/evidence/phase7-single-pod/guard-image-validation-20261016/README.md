# 보존 guard 실행 이미지·CI 게시 경로 검증 — 2026-10-16

사용자 후속 진행 수락의 **기존 VM 이미지 build/실행 검증·CI 게시 경로 준비·문서/로컬 task commit**을 완료했다.
이미지 도구는 `8ad7fb2`, 게시 경로는 `4708a25`다. [source 검증](source-verification.json)의34개 SHA가 구현 commit Git object와 모두 같다.
실제 registry push/CI dispatch·PR·권한/Argo/Pod/runner 적용·계정/부하는 미실행이다.

## 문제 → 대응 → 결과

앞선 unit/HTTP fixture가 PASS여도 실제 PreSync 이미지에서 Python/kubectl·모듈·ConfigMap 읽기가 동작하는지는 별도 문제다.
공식 불변 Python/kubectl 입력으로 독립 이미지를 구성하고 실제 비root/read-only 실행과 source SHA 검사를 준비했다.
기존 VM에서 native probe·정상/차단7개와 전체327개 회귀·actionlint/Helm lint·기존 앱 job 본문 대조를 모두 통과했다.
실제 GKE/Argo 강제를 검증한 성과나 부하 처리량으로 사용하지 않는다.

| 항목 | 결과·근거 |
| --- | --- |
| GKE 버전 읽기 | [version](gke-version-summary.json): 1.35.8-gke.1439001. currentMasterVersion만 조회 |
| public 입력 | [resolution](input-resolution-summary.json): 공식 index/child manifest SHA·linux/amd64·kubectl 공식 checksum 대조 |
| 실제 VM build | [image](image-summary.json): Python3.12.15·kubectlv1.35.9·모듈9개와 바이너리 SHA·uid/gid65532 |
| 격리 실행 | 같은 image 근거: read-only rootfs 쓰기 EROFS·network none·cap drop·no-new-privileges·자원 제한 |
| 정상/차단 smoke | 같은 근거: 정상 exit0, 만료/UID/증가/변조/권한 거부/파일 부재 exit2·각 고정 code 일치 |
| 최종 회귀 | [validation](validation-summary.json): 327개·failure0/error0/skip0 |
| workflow/Helm | 같은 validation: actionlintv1.7.12 exit0·Helm lint exit0·metadata/backend/frontend job 본문 동일 |
| source | [source-verification](source-verification.json): image/candidate/CI source34개 Git object SHA 일치·두 archive SHA 고정 |
| VM 전후 | [before](vm-before-summary.json), [after](vm-after-summary.json): worker0·runner18개/설치 inode/backup 보존·Docker3개 service inactive·VM RUNNING |
| 원격/로컬 정리 | [remote](cleanup-summary.json): unknown0·소유 결과3개/작업 폴더 제거. [local](local-cleanup-summary.json): archive2개 제거 |

native image ID는 `sha256:966b42b85ae98804ea108c19a69938e75acd58028a70fccb1edf3808058e7206`이다.
**registry manifest digest가 아니며** 게시할 `tag@digest`는 아직 없다. 현재 후보의 guard image 빈값은 유지했다.
Dockerfile·입력·CLI는 [이미지 도구 계약](../../../../scripts/load/rollout-guard-image/README.md),
실행/게시·후속 순서는 [계획](../../../PHASE7_GUARD_IMAGE_PUBLICATION_PLAN.md)을 따른다.

## 검증 경계와 실패 진단

- 실제 운영 이미지는 모듈9개와 native kubectl만 포함한다. synthetic4span·fake kubectl·root 소유 ConfigMap 형태의 symlink는
  **폐기용 파생 fixture 이미지**에만 넣고 실행 뒤 소유 tag/private context를 제거했다.
- 권한 거부는 synthetic fixture의 고의 실패다. 실제 GKE/DB 권한 오류를 발견한 것이 아니다.
  원문 canary 대신 `command_failed`·returncode1·stderr24byte·고정 `permission_denied` 분류를 확인했다.
- 새8개 회귀는 불변 입력/source 변조·main/자동 event/다른 ref/checkout·VM 근거 변조·격리 flag/timeout 소유 cleanup·
  임의 tag 정리 거부·token argv/summary 비노출·mock manifest/pull·push 뒤 실패 상태/인증 파일 정리를 검사한다.
  unit의 mocked push를 실제 registry 게시로 기록하지 않는다.
- 이번 실제 build/최종 회귀에서 예상 밖 실패는 없었다. 음성 검증의 exit2를 실제 서비스 장애와 구분한다.
  이전 guard 후보의 최초 테스트/준비 FAIL과 실제 보존 counter FAIL은 원래 근거 그대로 유지한다.
- Docker 시작 전 container0·restart policy0을 확인했다. 이번에 시작한 daemon을 다시 중지했다.
  공유 public base/cache는 prune하지 않았으므로 전체 Docker 저장공간을 비웠다는 뜻은 아니다.
- actionlint release archive SHA와 binary SHA를 검증하고 소유 binary를 제거했다. shellcheck/pyflakes는 실행하지 않았다.
  backend/JAR/IaC/compose가 이번 변경 대상이 아니므로 해당 build·전체 Terraform/legacy compose 검사는 실행하지 않았다.

원시 stdout/stderr·예외 메시지·OTLP/JFR·credentials는 Git/CI 근거에 저장하지 않는다.
Builder·publisher는 stage/고정 code·안전 diagnostic·SHA·`push_attempted/pushed`와 cleanup을 분리한다.
실제 push 진입 뒤 실패하면 registry 상태를 먼저 확정하며 자동 재시도·이름 덮어쓰기·이미지 삭제로 넘어가지 않는다.

## 커밋 전 보안 검사 오탐과 재검증

최초 staged 검사에서 generic-api-key2건을 탐지해 commit을 멈췄다. 두 위치 모두 unchanged `scripts/ci/check-secrets.sh`의 내용 SHA였고
구현 commit Git object를 다시 읽어 SHA256 일치를 확인했다. 값은 출력하지 않았다.
원래 경로를 JSON key로 쓴 표현에서 `source_digests` 배열의 별도 sha256/path 필드로 바꾸고 모든34개 값을 보존했다.
검사 예외/경로 제외를 추가하지 않았으며 source/실행 결과는 바꾸지 않았다. [최초 탐지·분류/표현 변경](security-scan-recheck-summary.json)을 보존한다.
재표현 뒤 staged 검사에서 탐지0/exit0을 확인했다. 실제 credential 유출/폐기를 수행한 사례로 해석하지 않는다.

## 다음 gate

1. 구현 push·Draft PR 생성·**게시 OFF 수동 CI 검증** 범위를 먼저 확인한다. 이번 작업에서는 실행하지 않았다.
2. 정확한 ref/SHA·필수 CI와 source 동일성을 확인하고 기존 dispatcher의 guard 전용 경로를 검증한다.
   main 앱 job 본문은 보존했고 잘못된 복수 모드/guard 없는 publish 입력은 실패하도록 준비했다.
3. 별도 게시 수락 후 기존 WIF의 실제 인증/업로드 권한·tag404·push/manifest/config/pull을 한 번 검증한다.
   현재 CI WIF/registry 권한은 새 경로에서 실제 실행하지 않았으므로 성공으로 가정하지 않는다.
4. 별도 Project/RBAC/Application 범위를 수락받고 기존 profile2 target에서 실제 PreSync 차단·Pod 유지를 검증한다.
   이후 fresh 보존/TTL→profile3 적용→runner/idle/VM5VU 순서다.

이번 작업의 GKE 읽기는 버전뿐이다. 실제 Pod UID/health·Kubernetes auth/transport/RBAC·Argo full sync는 새로 검증하지 않았다.
#108은 실제 강제 gate가 남아 있어 닫지 않았다. fence 이후 writer 경쟁·과거 소실/SDK loss·capacity UNKNOWN,
원래 C4/C4R1 FAIL은 유지한다. 상세 실행·보안 범위는 [review](scope-and-security-review.json)를 따른다.
