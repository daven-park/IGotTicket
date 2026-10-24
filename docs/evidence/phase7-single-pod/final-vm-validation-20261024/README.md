# Phase 7 최종 VM 검증 근거

고정 Git object `abeb77963f3d3621f24f9e96a5f9925be8d0c663`의 전체 tracked 1,364개 파일을 Git blob/SHA와 대조했다. 코드 검증과 마지막 Helm/actionlint 검증은 동일 archive SHA를 사용했다. 테스트·mock·도구 실행은 기존 부하 VM에서 수행했고 cloud 부하·계정 생성·Pod 증설·운영 rollout은 수행하지 않았다.

코드 검증은 CI51+load366=서로 다른 417개 PASS, skip0이다. safe runner9개는 CI51에, guard40/bounded22 focused 검증은 load366에 포함되므로 합계에 중복 가산하지 않는다. 별도 private controller20 mock도 PASS이며 당시 controller/test SHA와 현재 helper manifest가 일치한다.

첫 코드 세션은 위 테스트를 모두 통과했지만 마지막 actionlint 도구 부재 때문에 전체 completion이 FAIL이다. 이 원본을 PASS로 수정하지 않았다. 동일 source에서 미완료 Helm/actionlint 단계만 재검증했다. 마지막 결과는 Helm lint0, default/OFF 전체 렌더 byte SHA 동일, unarmed guard render 거부, active legacy CI PASS, 공식 actionlint1.7.12로 명시적 workflow7개 exit0/stderr0이다. 공식 archive/checksum SHA를 검증한 도구는 private 임시 경로에서만 사용하고 삭제했다.

보존한 실패는 ① Python venv의 ensurepip_failed 지표 ② safe unittest fixture의 AssertionError(114줄, 8개 중1개 FAIL) ③ actionlint 실행파일 부재(FileNotFoundError, 후속 예외.filename으로 확인) ④ private 도구 실행 후 actionlint exit3이다. ④의 stderr188byte 원문과 고정 indicator는 남기지 않아 메시지/단독 원인은 UNKNOWN이다. 명시적 workflow 파일 전달 뒤 통과한 사실을 기록하되 자동 발견 실패 원인이라고 단정하지 않는다. safe fixture는 수정 후 새 source의9개가 통과했다. 과거 두 실패 source는 e2c9471이며 최신 abeb779와 구분한다.

각 시도는 원본 completion/failure/cleanup을 남겼고, source/venv/private 도구·helper와 UID/inode로 소유한 원격 결과 디렉터리를 정리했다. 전후 runner18파일·backup 내용과 UID/inode·worker0·Docker/docker.socket/containerd inactive가 완전히 같았다. 정제된 보존 요약은 composite-summary.json에 있으며 원본 비밀값·raw test/log·stdout/stderr·토큰·OTLP/JFR는 포함하지 않는다.

`composite-summary.json`은 서로 다른 시도의 확인 결과를 묶은 근거이지, 과거 FAIL 결과를 덮어쓴 단일 실행 결과가 아니다. 각 하위 JSON은 회수한 원본 byte 그대로이며 SHA256을 composite에 기록했다.
