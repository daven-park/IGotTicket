# 2026-10-25 보존 도구의 거부 경로 VM 검증

[동일5VU 실제 측정·누적 trace 보존](../numeric-diagnostic-retest-20261025/README.md) 이후 남은 [#131](https://github.com/daven-park/virtual_room_test/issues/131)의 private consumer 거부 경로를 기존 부하 VM에서 검증했다. 원본 v1은 보존하고 실제 보존에 사용한 v2 source SHA `f032ad62a4e348450280c0a2a8df04c87ad8aa937cb50e944c2fb8df64ee484a`에서 대상 함수를 AST로 추출했다. 제품 코드·worker18·이미지·기준값 변경은 없다.

[실행 요약](summary.json): 합성107개 PASS, 정상 producer schema1개 수락·잘못된 입력106개 거부. 실제 UTC를 갱신한 과거 proof를 만들지 않고, fake clock·SYNTHETIC fixture에서 시간 경계를 검증했다. 이107개는 전체 runner/backend 회귀나 실제 C5 gate가 아니다.

- top 종료/보존/source/VM 일치 flag의 누락·false
- VM 전후 worker/SSH·source/inode/mode/hash·역사/신규 백업·서비스 변경
- live 고정21개 check의 누락·false·추가, Pod/container digest·Argo merge·API·queue/restart 변경
- session 종료 전/시각 역전·미래·900초 초과·시간 누락과 옛 consumer schema

실제 VM 전후 source18·세 백업17/18/18의 전체 해시/inode/mode·worker0·서비스 inactive3이 동일했다. 소유 임시 source와 결과를 제거했다. 실제 GKE/API·계정·부하 호출은0이며 원격 stderr 원문은 저장하지 않았다. 앞선 실제 누적 보존 CLI/독립 receipt PASS와 이번 거부 경로 검증을 함께 근거로 #131 해결 범위를 확인한다.

다음은 bounded/C5 후보를 최신 PASS full5와 이전 FAIL 진단 이력에 맞게 연결하고 VM mock을 통과시키는 것이다. 실패run269개는 PASS 선행 체인에 넣지 않고 보존 대상에만 포함한다. 이후 bounded5/C5 실관측·보관/회복 gate,100 이상 단계별 측정, 원래7-04/05 분산 안전성·확장 비교가 남아 있다.
