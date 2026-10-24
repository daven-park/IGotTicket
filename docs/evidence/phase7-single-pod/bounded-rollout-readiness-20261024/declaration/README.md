# Phase 7 실제 선언 및 관련 fixture 검증

VM은 고정 base `abeb77963f3d3621f24f9e96a5f9925be8d0c663`에 검토된 선언4개와 fixture2개의 원본 byte를 별도 SHA로 적용했다. 이후 최종 Git object `5040f5519c7fa8b73d51d0276cbf7c45f145720a`의 여섯 파일 및 chart 전체·active values가 실행한 byte와 일치함을 독립 확인했다. 그 외 두 commit 사이 변경은 문서뿐이며 guard runtime source13도 approved SHA와 일치한다. 새 commit 전체를 VM에서 다시 실행했다고 표현하지 않는다.

1단계는 placeholder 상태에서 guard OFF/inspectTarget을 사용해 target을 계산했고, 2단계는 그 target12·sourceUID12로 정한 외부 CM명으로 실제 선언을 검사했다. target은 `d816c629b2d8449808b6618ce72b530f29e061ecc75eeacd3473044363767a6c`이며 CM명은 `phase7-preservation-approved-d816c629b2d8-3fa0a5a4b485`다. 실제 외부 CI 구조·approved guard image/source13·hook4·named RBAC·Helm lint, enabled/OFF ordinary와 1단계 backend render 동일성, Project4kind만 추가/App retry0만 변경 및 production default byte 불변을 확인했다.

처음에는 실제 선언 CI가 통과했지만 기존 fixture가 active dev의 external guard ON 또는 과거 profile2 active 상태를 상속해 guard15개·tracing4개가 실패했다. 원본 AssertionError/test ID/위치 보고를 보존했다. guard 시나리오는 명시적으로 unarmed tracked 상태에서 시작하고 tracked/external을 각각 설정하며, legacy는 rollback.json의 과거 byte를 정책 SHA와 대조한다. 현재 active dev CI를 직접 확인하는 별도 test도 추가했다. tracing 전용 fixture는 guard OFF를 명시한다. 정책 완화·skip 없이 수정 후 guard41+tracing7 PASS이고, 같은 선언 byte에서 먼저 통과한 environment12를 재사용해 관련60개 PASS다. 전체 suite는 이 단계에서 반복하지 않았으며 이후 push의 CI와 구분한다.

1단계 target 계산 자체는 PASS였지만 로컬/원격 snapshot 결과 이름이 같아 O_EXCL이 회수를 거부했다. 파일을 덮어쓰지 않고 소유한 원격 결과를 재검증해 원본 byte로 회수·정리했으며 target을 재실행하지 않았다. retrieval-collision-summary.json은 이 FAIL을 그대로 남긴다.

모든 VM 시도 후 source/venv/helper/baseline chart 및 소유한 원격 결과를 정리했다. runner18·backup 내용/UID/inode·worker0·Docker/docker.socket/containerd inactive 전후가 같았다. raw before/after, 개인 절대경로 manifest, raw 로그/토큰/OTLP/JFR는 Git 선택에서 제외했다.

이 자료는 static declaration/fixture 검증이며 실제 external CM·receipt 검증이나 Sync 성공을 뜻하지 않는다. runtime_binding은 NOT_VERIFIED, rollout_ready는 false다. 실제 controller pin/activate 결과는 별도 main 소유 근거와 구분한다.
