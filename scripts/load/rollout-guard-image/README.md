# 보존 guard 실행 이미지

이 이미지는 backend 앱 대신 Argo PreSync의 자료 보존 검사를 실행한다.
검토한 Python·kubectl과 guard 모듈9개만 포함하며 앱 JAR/agent·cloud credential·fixture를 넣지 않는다.

- [Dockerfile](Dockerfile): 불변 build args 두 개로 구성하는 Linux/amd64 최소 이미지.
- [입력 lock](inputs.lock.json): VM public manifest/공식 checksum 대조로 고정한 Python·kubectl child digest.
- [builder](../build-phase7-guard-image.py): 소스 SHA 확인→최소 context→build→native probe→폐기용 fixture7개→소유 tag/context 정리.
- [후보](../../ci/phase7-guard-publication-candidate.json): Dockerfile·lock·builder·모듈9개 SHA와 VM 근거 경로.
- [실제 VM 이미지 검증](../../../docs/evidence/phase7-single-pod/guard-image-validation-20261016/image-summary.json).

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
