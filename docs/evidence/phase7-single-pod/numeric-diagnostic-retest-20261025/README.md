# 2026-10-25 동일5VU numeric 재진단·측정/회복/누적 보존

[첫 full5 관측 중단](../full5-numeric-stop-20261025/README.md)의 `numeric_not_ready` 상세 원인을 구분하기 위해 [PR #128](https://github.com/daven-park/virtual_room_test/pull/128)의 진단 소스를 실제 부하 VM에 적용했다. 실제 readiness와 동일5VU 전체 측정·회복·요청별 증거 수집을 통과했다. 이전 numeric 오류는 이번 실행에서 재현되지 않았다. 이전 실패의 원인 해결이나 용량 개선으로 해석하지 않으며, 원래 FAIL과 원인 UNKNOWN을 보존한다.

## 고정 소스와 실행 범위

- PR head: `c3b5dc8eff2505f76a4529d2926387316891a44a`.
- develop merge: `842e7e312b09172d86bf61cc06f040f42ab7baa1`; 필수 검사7개 SUCCESS 확인.
- controller20경로·VM worker18경로의 immutable Git 내용과 검토한 소스가 일치한다. 이전 적용본 대비 runtime 변경은 numeric 진단3파일이며 앱 이미지·시간 판정식·5초/4초 기준은 유지한다.
- 같은 Pod·backend1/750m/768Mi·기존 Cloud SQL/Redis·입장 정책·기존 부하 VM을 유지한다. 새100이상 부하·replica/HPA 확장·인프라 증설은 이 기록에 포함하지 않는다.
- 기존 rollout/activation 증거는 과거 기록으로 보존한다. 새 실행에는 실제 재조회한 Pod·두 container identity·Argo revision·VM source/inode/worker0·백업·UTC 관측 시각과 SHA를 별도로 사용한다. 과거 activation 시각을 새 시각으로 바꾸지 않는다.

## 준비 실패와 검증 결과

| 구분 | 관측·판정 | 범위와 한계 |
| --- | --- | --- |
| 준비 dispatch 미실행 | 00:39Z에 idle agent 메시지만으로 mock 작업이 시작되지 않았음을 확인하고 실제 task dispatch로 정정 | 해당 시점 mock·설치·부하 시작 모두 false. 테스트 FAIL이나 앱 장애로 합산하지 않는다. |
| 최초 준비 검증 | VM 합성22개 PASS/FAIL0, exit0 | null·과거/미래 시각·SHA 불일치·종료 flag4개·최종 요청0·중복 실행·181초 readiness·백업/서비스 mismatch·transport canary 검증. 실제 환경 전체 실행을 대체하지 않는다. |
| 실제 입력 preinstall gate 실패 | 00:42:42Z `preinstall_gate` / `backup_baseline` / `ValueError` | 모든 과거 백업을18파일로 가정해 로컬 gate에서 차단. VM 설치·계정·부하 시작은 모두 false이며 최초 실패를 보존했다. |
| 과거 백업 계약 보완 | 최근 백업18파일·더 오래된 백업17파일의 원래 전체 map을 proof SHA와 별도 golden SHA로 고정 | 파일 수 허용 범위를 넓히지 않는다. 실제 경로·전체 파일명/해시·inode·0700 권한이 원래 map과 정확히 같아야 한다. |
| 보완 집중 검증 | VM 합성4개 PASS/FAIL0, exit0 | 실제17+18 map 통과,17파일 중 누락·파일 hash/inode 변경·원본/golden SHA 불일치 거부. 기존22개가 실제17+18 조합을 놓친 한계도 유지한다. |
| 실제 입력 gate 재확인 | 00:45:15Z `preinstall_gate_actual_inputs` PASS, source18 | 실제 입력을 소비한 gate 검증이며 이 점검 자체의 VM 작업 시작은 false. 이후 실제 설치 결과와 구분한다. |

22개와4개 검증은 서로 다른 private helper 버전의 합성 검증이다. 모두 업무/GKE API 호출0·계정0·부하0이었고, 전후 실제 runner18·기존 백업2개 내용과 inode·worker0·Docker/socket/containerd inactive를 보존했다. 소유한 임시 source·안전 결과를 정리하고 VM 예약을 반환했다. 합성 PASS만으로 fresh 실제 gate나 원격 설치 완료를 주장하지 않는다.

준비 독립 검토에서는 readiness 종료 flag를 기록만 하고 false를 PASS 판정에 반영하지 않던 private 제어기 경로도 발견했다. 요청 follow/thread와 numeric follow/sampler 네 flag가 모두 true이고, 최종 request expected/arrivals/completions/pending이 모두0이어야 후속 실행을 허용하도록 보완했다. 과거 실제 실행에서 false PASS를 관측한 결과는 아니다. 이 보완은 [#129](https://github.com/daven-park/virtual_room_test/issues/129), 과거17/18 백업 검사 보완은 [#130](https://github.com/daven-park/virtual_room_test/issues/130)과 연결하며 실제 readiness 종료·설치/세 백업 보존까지 확인한 뒤 두 이슈를 해결 완료로 닫고 Closed를 재조회했다.

## 실제 VM 설치·hello·백업 확인

[초기 읽기 관측](preinstall-observation-summary.json)은00:29Z의 과거 준비 근거이며 실제 설치의 fresh 입력으로 재사용하지 않았다. [실제 설치 입력 요약](preinstall-latest-input-summary.json)은00:42Z에 새로 수집한 VM/live/collection SHA와 실제00:45Z gate를 연결한다. 원래 시각과 두 세트의 private 원본을 모두 보존한다.

00:45:20Z 실제 원자 설치는 새 source18개 SHA 일치·worker0으로 PASS했다. 설치 worker를 시작하지 않았고, 임시 source 제거·기존 백업 보존·새 백업0700을 확인했다. 설치 전후 Docker·docker.socket·containerd는 모두 inactive3이었다. 원본 검토된 install·hello·소유 프로세스 supervisor는 변경하지 않았다.

실제 hello는18개 SHA가 정확히 일치하고 예정된 stdin EOF 종료 code2를 확인해 PASS했다. 자격 증명/config 전송false·discarded stderr0byte·raw 저장false다. 별도 종료 후 읽기에서도 설치 source18·worker0을 확인했다.

hello 후 실제 read-only fence는 기존 백업2개의 inode·내용·권한 불변과 새 세 번째 백업의 이전 runner18 보존을 확인했다. 새 설치18개 일치·worker0·서비스 inactive3으로 PASS했다. 이 결과는 설치/복구 가능 자료의 보존을 확인한 것이며 부하·앱 성능 결과가 아니다.

## 실제 readiness·동일5VU 결과

[설치/관측 준비 요약](installation-readiness-summary.json), [full5 허용 필드 요약](full5-summary.json)을 기준으로 한다. 새 run은 `phase7-full5-20261025T004520Z-5vu`이며 PR128 source의 실제18개 VM 파일과 일치한다.

| 단계 | 실제 결과 |
| --- | --- |
| 무부하 readiness | 122.06초·13표본 PASS; 같은 container identity, request 최종4개 값 모두0, follow/thread/sampler 종료4개 모두true |
| VM 지속 lifecycle | warm-up60초 + 측정300초 완료, stage/recovery/evidence 모두PASS |
| HTTP 요청 | 전체4,205건, 측정3,556건 / 11.8533 RPS / HTTP p95 19.3739ms |
| lifecycle | 전체838회, 측정712회(약2.3733회/초); enter843회/cleanup 확인843회 |
| 실패·정리 | 429/5xx/transport 오류 각0, 관측 실패0, pending cleanup/uncertain enter 각0 |
| 요청별 진단 | client enter843 = server arrival843 = completion843 = trace nonce843;7,195 span·중복0·orphan0·coverage/필수 역할PASS |
| 종료 | run 계정5개 정책상 보존, 임시 JWT 제거, 소유 process group/pipes 종료 |

HTTP RPS와 lifecycle 처리량을 구분한다. 이5VU 실행에서는 429로 요청을 차단해 성공률을 만든 것이 아니며 반복 lifecycle712회를 측정했다. 실제 예매 성공량이나1000 동시 예매 수치는 아니다. 이전58.5초 부분 측정과 이번300초 측정의 p95 차이를 개선율로 쓰지 않는다.

최초 `numeric_not_ready`는 이번 실행에서 재현되지 않았다. 새 실패 상세 predicate가 기록된 사건도0이므로 과거 판정 수치를 복원하거나 과거 원인을 확정한 결과가 아니다. GC 배타적 원인·SDK loss는 UNKNOWN을 유지한다. summary의 `diagnostic_events_dropped=1208`은 제한된 내부 요약 ring의 절삭이며, 별도 정제 JSONL14,060행을 독립 검토해 client/server/trace843개 정합과 실패 사건0을 대조했다. 내부 요약만으로 전체 로그를 재구성할 수 있다고 주장하지 않는다.

## 실제 종료 후 점검과 누적 보존

[종료 후 읽기 요약](post-stop-summary.json)은 00:59:20~00:59:33Z의 실제 VM 전후 조회·live 점검이다. runner18 source/inode·역사17/18 백업2개와 새 백업18개·0700·서비스 inactive3을 유지했고 전후 worker0을 확인했다. 같은 Pod/두 container·이미지·자원·입장 정책·Cloud SQL/Redis·backend1/HPA OFF·restart0/OOM 없음·health UP·queue0·API200·Argo 두 앱 develop842e7e/Synced/Healthy를 확인했다. supervisor 자체의 `remote_completion=UNKNOWN`/worker 확인false는 변경하지 않고 별도 실제 조회 PASS를 연결한다.

회복 중 앱·세션은 먼저 정상화됐지만 Cloud SQL의 부하 종료 이후 sample을 기다렸고, 해당 새 sample까지 관측한 뒤 원래 recovery gate가 PASS했다. 종료 후 서비스 정상만으로 원래 recovery 판정을 덮어쓴 결과가 아니다.

후속 private 누적 보존 후보는 실제 post-stop producer와 필드명이 맞지 않던 [#131](https://github.com/daven-park/virtual_room_test/issues/131)을 실행 전 독립 검토에서 발견했다. v1을 보존하고 VM_before/VM_after/live/finished_at의 실제 schema로 정확히 대조하도록 보완했다. VM 두 번의 전체 inventory digest/inode·worker0, live 고정21개 check, 실제 session 종료 이후 시각을 검증한다. 독립 정적 대조에서 critical0을 확인했으며 새 후보의 합성 회귀는 실행하지 않았으므로 #131은 후속 거부 case 검증을 위해 Open으로 유지한다. 이 발견은 실제 보존 실패나 서비스 장애가 아니다.

[누적 보존 요약](cumulative-preservation-summary.json)은 실제 CLI1회 exit0·독립 재열기 검증PASS다. 원래 실패run269개와 이번843개의 client sampled nonce를 각각 원래 summary와 대조하고 교집합0인1,112개 union만 사용했다. 같은 Pod/Collector epoch의 파일을0-offset부터2,454,029byte/9,519span 모두 보존했다. unknown trace를 known ID로 역편입하지 않았으며 기존269개 실패 근거·원래 stage/recovery FAIL은 그대로다. durable ACK/rollout_ready는false, 삭제0이며 이 보존은 C5 live 보관 gate나 rollout 승인을 대신하지 않는다.

## 다음 gate와 해석 한계

1. 이번 full5와 실패 이력의 누적 nonce를 보존한 상태에서 bounded5/C5 후보의 실패run 이력 분리·결합 계약과 미실행12개 VM mock을 검증한다. 새 config의 미결 입력을 실제 근거에 연결한 뒤 실행 조건을 재확인한다.
2. bounded5·live 보관/회복 gate가 통과한 뒤 최신 profile의100 이상 단계별 지속 부하를 진행한다. 첫 오류·관측 실패에서 증량을 중단한다.
3. 단일 Pod 결과와 원래7-04/05 분산 안전성 구현·확장 비교를 구분한다. 현재 backend replica/HPA를 늘리지 않는다.

이번5VU와 관측/보존 PASS만으로 p99 개선·1000/1500VU 수용·최대 단일 Pod 한계·Cloud SQL/Redis 병목·Phase7 완료를 주장하지 않는다. 토큰 CSV·JWT·원시 응답/stderr·OTLP/JFR·개인 경로는 Git에 포함하지 않는다.

## 기록 검증

상대 파일 링크1,911개/실패0, staged diff 공백 검사, Gitleaks staged 및 reachable history400개 검사를 통과했다. 새 JSON 문법·허용 필드/비밀값·private 원본 SHA를 수동 및 독립 검토했고 critical0이었다. 위험 패턴의 문서 일치는 금지 대상 이름을 설명하는 정책 문구이며 실제 인증 자료를 포함하지 않는다. 이 변경은 문서/허용 필드 실행 근거만 포함하므로 backend/frontend 전체 회귀와 새 CI는 재실행하지 않았다. VM 합성22개/후속4개와 실제 실행 검증은 각각 위의 범위로 구분한다. 문서 전용 독립 PR은 만들지 않고 task commit으로 보관한다.
