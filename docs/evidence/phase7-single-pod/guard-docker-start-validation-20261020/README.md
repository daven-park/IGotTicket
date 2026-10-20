# Docker 시작 오류 고정 분류·VM 후보 검증 — 2026-10-20

[PR #119 첫 CI](../guard-native-pr-119/README.md)의 exit125·stderr275bytes/JSON 없음 이후, 같은 수락 범위의 CI 원인 조사를 위해 고정 Docker 분류와 Engine/network metadata를 보강했다.
주소·네트워크명·daemon 원문/명령·환경·인증정보를 보관하지 않는다. production 모듈9개·활성 선언/실제 GKE·부하는 변경하지 않았다.
[집중9개](focused-v1-result.json)와 [실제 VM build](build-v1-result.json)의 native15개/smoke7개·정리 PASS를 확인했다.
VM Engine은29.8.2이며 자동 subnet/static IP·internal·소유 label·주소 포함 조건에서 정상이다.
[현재 VM proof](image-summary.json)는 source13개/현재 후보 SHA와 일치한다. 이 VM 성공을 CI 원인 확정으로 쓰지 않는다.
이 checkpoint 뒤 전체 runner/CI 회귀와 종료/정리를 확인하고 변경된 exact SHA로 게시 OFF CI를 재검증한다.
