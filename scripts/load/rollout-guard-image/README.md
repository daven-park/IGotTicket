# 보존 guard 실행 이미지

이 이미지는 backend 앱 대신 Argo PreSync의 자료 보존 검사를 실행한다.
검토한 Python·kubectl과 guard 모듈9개만 포함하며 앱 JAR/agent·cloud credential·fixture를 넣지 않는다.

- [Dockerfile](Dockerfile): 불변 build args 두 개로 구성하는 Linux/amd64 최소 이미지.
- [입력 lock](inputs.lock.json): VM public manifest/공식 checksum 대조로 고정한 Python·kubectl child digest.
- [builder](../build-phase7-guard-image.py): 소스 SHA 확인→최소 context→build→native probe/TLS mock15개→기존 fixture7개→소유 tag/context/network 정리.
- [native TLS fixture](../guard-native-client-fixture.py): test 이미지에서만 실행하며 production 이미지에는 포함하지 않는다.
- [후보](../../ci/phase7-guard-publication-candidate.json): Dockerfile·lock·builder·native fixture·모듈9개, 총13개 source SHA와 VM 근거 경로.
- [현재 VM 이미지 후보 검증](../../../docs/evidence/phase7-single-pod/guard-docker-start-validation-20261020/image-summary.json).

2026-10-17 #116의 명시 tokenFile/CA 참조 설정과 native 검증을 추가했다.
[검증·최초 umask build 실패·종료 근거](../../../docs/evidence/phase7-single-pod/guard-client-validation-20261017/README.md)를 따른다.
VM image ID는 새 registry digest가 아니며 기존 게시 image는 수정되지 않았다. 새 CI 게시/실제 GKE 재검증 전 사용하지 않는다.

```sh
# 기존 부하 VM의 검토 source와 private 작업 디렉터리에서만 실행한다.
python3 scripts/load/build-phase7-guard-image.py --work-dir /home/buschanny/phase7-guard-reviewed-work
```

Docker 시작은 이 CLI가 수행하지 않는다. worker0·기존 runner/backup과 Docker container/재시작 정책을 먼저 점검하고,
테스트를 위해 시작한 daemon만 종료한다. VM IAM/scope 변경이나 credential 복사는 필요 없다.
Dockerfile 자체에는 mutable base 기본값이 없다. CLI의 lock/SHA 검사를 생략해 임의 입력으로 게시하지 않는다.

2026-10-16 실제 VM 검증은 Python3.12.15·kubectlv1.35.9, 모듈9개/바이너리 SHA·uid/gid65532·read-only rootfs/EROFS를 확인했다.
GKE control plane은 읽기 조회한1.35.8-gke.1439001로 같은 minor였다. 실제 적용 직전 다시 대조한다.
격리 실행은 network none·capability drop·no-new-privileges·pids/memory/CPU/tmpfs 제한을 사용했다.
root 소유 ConfigMap 형태의 symlink fixture에서 정상/만료/UID 변경/증가/변조/권한 거부/파일 부재7개를 통과했다.

fixture는 synthetic4span과 fake kubectl를 별도 폐기용 파생 이미지에만 넣는다.
native kubectl의 client version/바이너리 검증과 실제 Kubernetes 인증/transport/RBAC 검증을 구분한다.
기록한 `local_image_id`는 registry manifest digest가 아니다. VM 검증 당시 registry 게시·GKE 적용·계정/부하는 미실행이었다.
후속 [전용 CI 게시·manifest/config·불변 pull 근거](../../../docs/evidence/phase7-single-pod/guard-ci-publication-38856163077/README.md)로
실제 `tag@digest`를 확정했다. 실제 GKE/권한/Argo·계정/부하는 여전히 별도 gate다.
소유 이미지 tag/private 디렉터리를 정리하며 공유 base/cache는 prune하지 않는다.
실행 실패의 stage·고정 code/diagnostic을 남기고 source/fixture 재실행이나 실제 게시로 자동 진행하지 않는다.

현재 native 검증은 임시 **internal Docker network**에서만 동작하며 외부 port를 게시하지 않는다.
가짜 ServiceAccount·일회용 CA/인증서·native kubectl로 legacy fallback, 명시 설정의 실제 TLS GET,
token symlink/교체·403·응답 canary 비노출·잘못된 CA·request/process timeout·입력 오류·정리를 확인한다.
기존 fake kubectl7개는 network none에서 guard lifecycle/hash 로직을 계속 검증한다.
비root·read-only·capability drop·pids/memory/CPU 제한을 유지하고 소유 network/인증서/파생 이미지도 finally에서 제거한다.
CI의 인증 전 검사는 VM 근거의 native15개·network 정리까지 요구하고 CI 재빌드에서도 같은 검증을 실행한다.
private umask에서도 이미지의 검토된 source 파일은0444로 복사해 비root 읽기를 보장한다. private context 부모는0700이다.
새 검증은 실제 GKE RBAC·exec/스트림 전송을 대체하지 않는다.

## native 출력 실패 진단 보완 — 2026-10-20

#118의 원래 CI는 stderr·stdout 크기·canary 중 구체 실패 조건을 기록하지 못했다.
새 builder의 `native_output`은 returncode/stdout·stderr byte count, `stderr_nonempty`/`stdout_oversize`/`stdout_canary`,
JSON 정제 가능 여부와 traceback/고정 exception class·기존 stderr indicator를 기록한다. 경고도 실패시키는 기존 조건은 유지한다.
원문/명령/주소/환경/헤더/응답은 보관하지 않는다. timeout 때도 부분 출력 byte count와 고정 진단만 남긴다.
`native_client`는 허용한 stage·active_case·순서가 일치하는 부분 case 결과·안전 진단/명시 client metadata만 남긴다.
fixture는 module/binding/endpoint/server/TLS/thread 시작도 예외·정리 경계에 넣고 최초 실패와 정리 오류를 따로 보존한다.
서버/스레드/디렉터리 정리와 stage=complete, native15개 및 안전 출력 증거가 없으면 인증 전 VM proof/게시 준비 검사를 통과하지 않는다.
새 source의 VM 검증과 proof 갱신 전에는 CI 게시 후보로 사용하지 않는다. 원래 실패 원인은 재현/CI로 확인하기 전 UNKNOWN이다.

Docker 시작 단계의 exit125에는 `docker_run_failed`와 고정 `docker_indicators`를 별도로 기록한다.
static IP의 사용자 지정 subnet 요구·endpoint 설정·주소 충돌/범위·network/runtime 생성·daemon 연결·image/CLI/cgroup 오류만 분류한다.
실제 주소/네트워크명/daemon 원문은 기록하지 않는다. build에는 Engine 버전과 값 없는 internal/owner/driver/static IP·명시 subnet/포함 여부를 남긴다.
이 metadata는 VM/CI 차이를 조사하는 근거이며 주소 설정 변경이나 검사 우회가 아니다.

CI Engine28.0.4에서 static IP/자동 subnet 조합이 거부된 결과에 따라, native network는 Docker allocator가 선택한 범위를 --subnet으로 명시한다.
소유·internal/bridge·비어 있음 확인 뒤 이번 소유 network만 재생성하며 같은 범위/주소·소유/격리를 재검증한다.
명시적 subnet/재사용 근거는 VM proof와 게시 준비 gate에도 필수다. 충돌 시 다른 범위 선택/fixture 재시도나 호스트/GKE network 변경을 하지 않는다.
