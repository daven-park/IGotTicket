# bounded 진단 이미지 CI 게시

2026-10-24 [수동 실행40095244884](https://github.com/daven-park/virtual_room_test/actions/runs/40095244884)이 정확한 source `abeb77963f3d3621f24f9e96a5f9925be8d0c663`에서 성공했다. [게시 전 필수7개](prepublication-checks.json), [같은 source의 VM 회귀](../final-vm-validation-20261024/README.md), [앱 OFF·ON/JAR/JRE 근거](../bounded-image-validation-20261024/README.md)를 대조했다.

- 게시 image: `asia-northeast3-docker.pkg.dev/virtual-room-504602/virtual-room/backend:phase7-observe-abeb77963f3d-request-ci-40095244884-1@sha256:058524b0ca3b1647aed3621bc928345d22c9e4d12e1a7dd75163bda197dac571`
- backend source26cb, JAR `a945f1af88f9f03217d9c4c8b77f8aefd7ac36fd1802bf5c624d06743051b37c`를 재빌드해 정확히 대조했다. image source와 backend source는 서로 다른 의미다.
- tag 사전404, immutable manifest 재열기/digest hash, config/platform·내장 JAR/agent/entrypoint/JRE 두 파일, digest pull 검증과 임시 registry config 정리를 통과했다.
- 기존 production 이미지 게시 job은 SKIP이며 diagnostic 전용 job만 실행했다. 게시 성공은 실제 dev 적용·C5·1000VU 검증이 아니다.

[context](context-summary.json), [재빌드 준비](preparation-summary.json), [게시](publication-summary.json)는 CI artifact의 정확한 bytes다. [수신 검증](artifact-verification-summary.json)에 artifact12560905663의 ZIP/checksum과 개별 파일 SHA를 남겼다. ZIP은 메모리에서 검증 후 저장하지 않았고 원시 CI 로그·토큰/인증 파일·JAR/agent/JFR/OTLP는 Git에 넣지 않았다. 기존 VM/클라우드 계정·Pod·부하를 이 게시 작업으로 변경하지 않았다.
