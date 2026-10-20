# 명시적 native network subnet 수정·VM 검증 — 2026-10-20

[PR #119의 직접 원인](../guard-native-pr-119/docker-root-cause-summary.json)과 [#120](https://github.com/daven-park/virtual_room_test/issues/120)에 따라 test 전용 network를 수정했다.
Docker allocator로 빈 범위를 선택한 후 소유 label/internal/bridge/비어 있음을 확인하고 같은 소유 network를 --subnet으로 명시해 재생성한다.
같은 subnet/주소·소유/격리를 재검증하며 다른 owner/사용 중인 network는 삭제하지 않고 충돌 시 다른 범위로 재시도하지 않는다.
명시 subnet/재사용 근거도 인증 전 VM proof·게시 준비 gate에 요구한다. 실제 GKE/daemon/IaC·replica/HPA/DB/Redis는 변경하지 않았다.

[집중11개](focused-v1-result.json), [실제 VM build](build-v1-result.json)의 native15개/smoke7개 및 owned network/context/tag 정리·container0/Docker3서비스 inactive를 통과했다.
[현재 VM proof](image-summary.json)는 source13개/현재 후보 SHA와 일치하고 static_ip_requested/subnet_explicitly_requested/allocator_selected_subnet_reused가 모두 true다.
[전체 회귀375개](full-v1-result.json)가 실패/오류/skip0으로 통과했다. [시작 전](vm-before-summary.json)/[종료 후](vm-after-summary.json)의 worker0·runner18개/backup/Collector 유지·VM RUNNING·Docker3서비스 inactive를 확인했다.
[전송 manifest](vm-source-manifest.json)·[Git blob 대조](source-verification-summary.json)·[전용 원격 자료 정리](remote-cleanup-summary.json)를 보존했다. 변경된 exact SHA의 필수 CI 및 게시 OFF CI로 CI Engine28.0.4에서도 검증한다.
원래 CI FAIL들을 덮어쓰거나 실제 이미지 게시/GKE·부하로 넘어가지 않는다.
