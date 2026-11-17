# 2026-10-24 Phase 7 실행과 종료 판단

2026-10-26 [#134 READY 원인 경로 재현·controlled WAITING 전체 VM 선행 검증/독립 보존·종료 점검](evidence/phase7-single-pod/retry-state-validation-20261026/README.md)을 통과했다. 실제 GKE 부하·최대 capacity·일반 C5·원래7-04/05 완료와 구분한다. 다음은 [변경 검토/병합→fresh 실제 한 단계 gate](PHASE7_BOUNDED_CAPACITY_ENTRY.md#현재-중단과-다음-순서)이며 과거 FAIL/누락 상태 UNKNOWN을 보존한다.

2026-10-26 [실제 bounded5 측정·회복·종료 점검·누적 읽기 전용 보존 하위 gate](evidence/phase7-single-pod/bounded5-readonly-20261026/README.md)를 통과했다. 다음은 [#134 유한 실험의 VM 저장 여유·중단 후 drain 검증](PHASE7_BOUNDED_CAPACITY_ENTRY.md)이며100VU 이상·일반 C5·원래7-04/05는 아직 남아 있다.

2026-10-26 [유한 무삭제 실험의 진입 조건과 남은 VM 검증](PHASE7_BOUNDED_CAPACITY_ENTRY.md)을 명시했다. bounded5/읽기 전용 누적 보존과 전체 C5 live 정리를 구분하며 #134의 저장 여유 검증 전100VU 이상은 보류한다.

2026-10-26 [보존 검증의 TTL·옛 schema 후속 보완](evidence/phase7-single-pod/preservation-negative-validation-20261025/README.md)을 기존 VM에서 통과했다. 최초 검증 한계와 후속 suite를 구분하며 bounded/C5 결합 검증을 이어간다.

과거 준비 시점 기록: 2026-10-25 [보존 도구 거부 경로 검증](evidence/phase7-single-pod/preservation-negative-validation-20261025/README.md)을 완료했다. bounded/C5 결합 후보는 최신 full5 PASS와 별도 failed 진단 집합에 맞춰 재검증 중이며 실제 bounded 부하는 아직 시작하지 않았다.

2026-10-25 [PR128 병합·진단 runner 적용/동일5VU 측정·회복·누적 보존 PASS](evidence/phase7-single-pod/numeric-diagnostic-retest-20261025/README.md)를 확인했다. 이전 numeric 오류는 미재현이며 과거 FAIL/원인 UNKNOWN을 유지한다. 다음은 bounded5/C5 후보 검증·실제 gate이며 증량과 원래7-04/05 확장 비교는 남아 있다.

> 아래에서 「목표와 범위」 전까지는 과거 각 시점의 기록이다. 당시의 미실행·확인 중 표현은 당시 상태이며 현재 판정은 최상단의 최신 실행 근거를 따른다.

앞선 새 runner 설치 전 준비 기록: 2026-10-25 KST [numeric 진단 보완·완전 VM 회귀와 읽기 전용 실관측](evidence/phase7-single-pod/full5-numeric-stop-20261025/README.md)을 완료했다. 기존 gate/이미지/실제 설치 runner는 유지하며 과거 full5 원인 UNKNOWN·원래 FAIL은 보존한다. 새 진단 runner VM 설치/동일5VU 원인 재현과 bounded/C5·증량은 미실행이다.

앞선 첫 full5 실패 기록: 2026-10-25 KST [full5 후속 결과/정리·보존](evidence/phase7-single-pod/full5-numeric-stop-20261025/README.md): 새 Pod에서 idle122초/13표본은 PASS였지만 VM5VU는 약118초에 `numeric_not_ready`로 중단했다. 마지막 heartbeat는 loop2/failure NONE/JFR 약0.92MiB이며 판정 시각 상한·RPC/세부 조건이 없어 원인 일부는 UNKNOWN이다. [#127](https://github.com/daven-park/virtual_room_test/issues/127)에 진단 공백을 기록하고5초 gate를 유지한 수치/고정 조건 로깅을 보완한다. bounded5/C5·100이상 증량은 실행하지 않는다. 최초 run/회복 결과와 종료 후 서비스 정상은 별도 기록한다.

2026-10-25 KST [실제 guarded 전환 후속 검증](evidence/phase7-single-pod/bounded-live-rollout-20261025/README.md)은 PASS다. 원래 제어기 FAIL/복구 UNKNOWN을 별도 보존했고 새 Sync 없이 동일 작업을 검증했다. 새 Pod 런타임·소유 hook/CM 정리를 확인하고 VM runner18 설치·hello·fresh preflight를 통과했다. idle·full5/C5·최신 단계별 capacity는 순차 확인 중이다.

2026-10-25 KST 후속: PR122의 exact head `02ef64f` 필수7개 성공과 develop merge `ef6ce97`을 확인했다. 새 실제 보존은9span/2,563byte·독립 receipt PASS다. 실제 적용 제어기는 `hook_not_in_owned_operation`에서 중단했고 작업 종료 명령도 exit1로 실패했다. 이후 같은 Argo operation은 Succeeded·네 PreSync hook Succeeded·새 Pod 생성으로 관측됐다. 최초 제어기 FAIL/복구 UNKNOWN을 유지하며, guard 실제 출력·새 Pod 런타임·소유 자원 정리를 별도 재검증한다. 아직 계정/부하는 시작하지 않았다.

최종 CI 후속: 새 active profile 전환에서 남아 있던 [numeric/역사 guard fixture 네 실패와 수정·VM 재검증](evidence/phase7-single-pod/current-profile-fixture-validation-20261024/README.md)을 보존했다. 실제 선언/target과 app 코드는 바꾸지 않았으며 최종 push head의 전체 CI를 별도로 확인한다. 현재 actual same-target pin은 유지하고, 새로운 rollout/계정·부하는 아직 미실행이다.

현재 병합 전 준비: [실제 bound 선언/관련 회귀·same-target pin](evidence/phase7-single-pod/bounded-rollout-readiness-20261024/README.md)을 완료했다. dev App은 같은 immutable85be/retry0, 같은 Pod/두 앱 Healthy를 유지한다. PR122 최종 head 검사 뒤 병합→새 실제 보존/CM→guarded Recreate가 다음이며, 새 rollout/계정/부하는 아직 미실행이다.

앞선 이미지 게시 완료 시점 기록: [최종 VM 회귀](evidence/phase7-single-pod/final-vm-validation-20261024/README.md)의 코드417개·별도 mock20개와 Helm/workflow 검증, exact head abeb779의 CI7개, [새 진단 이미지 게시/immutable pull](evidence/phase7-single-pod/bounded-image-publication-40095244884/README.md)이 PASS다. 당시 다음은 이 digest의 active profile·외부 guard 선언 검증과 병합 전 같은 target의 App pin이었다. 당시 dev는 profile2이며 새 rollout/계정/용량 부하는 미실행이었다.

사용자가 PR119 병합 뒤 남은 작업의 병렬 진행과 오늘 마무리를 요청했다. 독립 코드/문서 감사와 구현은 서브에이전트로 나누고, 실제 환경 변경·부하·같은 VM 사용은 한 소유자가 순서대로 통제한다. 이 문서는 현재 실행의 진입점이며 원래 Phase7 완료 조건을 임의로 바꾸지 않는다.

## 목표와 범위

기존 목표는 1000 VU의 지속 lifecycle 처리와 최초 문제 구간의 원인·중단·복구 근거다. 승인된 단계별 최대1500 VU 안에서 문제가 발생하면 증량을 멈춘다. VU/RPS/READY/예매 처리량, 과거 profile의 PASS와 최신 profile의 UNKNOWN을 구분한다. 요청을 429로 끝낸 비율을 실제 lifecycle 처리량 개선으로 쓰지 않는다.

원래 [Phase7](PHASE7_SINGLE_POD_CAPACITY.md)의7-04/05는 분산 제어·다중 Pod 안전성·확장 비교까지 포함한다. 실제 scheduler leadership/SSE fan-out/global login 제어와 HPA 선언은 아직 없다. 단일 Pod 한계 확인을 전체 확장 비교 완료로 표시하지 않는다. 오늘 단일 Pod 범위 종료 후 확장 비교를 다음 Phase로 분리할지 사용자에게 선택을 요청했으며, 답변 없이 범위를 축소한 것으로 간주하지 않는다.

IaC apply·노드 증설·전체 DB/Redis 초기화·종료한 redis-fault 재생성·안전 gate 전 replica/HPA 변경은 실행하지 않는다. Mac의 무거운 테스트/빌드/부하 전환과 VM scope/IAM 확대·cloud credential 복사도 없다. PR/정확한 head 검사·실제 적용 상태를 구분한다.

## 완료한 공통 선행 작업

- PR119 merge `85be4ef`와 필수7개를 확인하고 해결 범위를 대조해 #118/#120을 Closed로 재조회했다.
- [새 guard 게시/후보/VM 회귀](evidence/phase7-single-pod/guard-ci-publication-40088977896/README.md)를 완료했다. 이전 게시 이미지를 새 source의 근거로 재사용하지 않았다.
- [실제 UID 차단·fresh full sync/복구](evidence/phase7-single-pod/guard-live-recheck-20261024/README.md)를 통과했다. 빈 현재 trace에는 VM1회 calibration과 세션/인증 정리를 수행하고 실제 보존/독립 receipt를 확보했다.
- 이 결과는 현재 backend1·profile2에서 배포 도구를 검증한 것이다. profile3/새 bounded 앱의 용량·과거1250 VU 장애의 단독 원인을 확정한 결과가 아니다.

## 구현과 검증 중단 이력

[Draft PR122](https://github.com/daven-park/virtual_room_test/pull/122)에 다음 구현과 실제 근거를 모았다.

1. [전체 요청 진단/제한된 상세 trace](PHASE7_BOUNDED_TRACE_PLAN.md): 기본 full은 유지하고 opt-in에서만 표본·cleanup trace를 제한한다. 전체 enter의 고정 오류/HTTP·GC·Redis 관측은 계속 요구한다. 새00/01 filter의 이미지 검증과 capability가 없으면 계정 준비 전에 거부한다.
2. [고정 배포 의도/외부 fresh receipt](PHASE7_EXTERNAL_BINDING_PLAN.md): CI·검토·병합과5분 영수증의 결합을 푼다. 실제 guard의 TTL/source/hash와 승인 이미지/한 Pod 권한은 유지하며, 외부 binding 작성 operator의 독립 receipt 검증을 신뢰하는 경계를 명시한다.
3. 초기 외부 CI 구조 검사에서 정상 quoted 출력 거부/주석을 통한 실행 args 오판정을 독립 리뷰로 발견해 [#123](https://github.com/daven-park/virtual_room_test/issues/123)에 기록했다. 실제 YAML 구조·정확한 command/args/권한·중복key/alias/크기 검사와 회귀로 보완 중이다. 미적용 후보에서 발견했으며 dev를 배포한 뒤 발견한 장애로 쓰지 않는다.
4. 새 JAR은 backend105개와 dev 동일 JRE 대조를 통과했다. 추가 VM 통합 fixture에서 첫 OFF assertion의 상세 원인은 진단 누락으로 UNKNOWN이다. 보완한 같은 소스의 OFF 재검증은 통과했지만 ON assertion도 FAIL하여 새 이미지 게시/실제 부하를 중단하고 진단을 보강 중이다. JAR 단위검사 성공을 통합/C5 PASS로 쓰지 않는다.

첫 PR CI head410c332의 infrastructure/phase7-runner는 회귀 step에서 FAIL이고 backend/frontend/문서/보안은 PASS였다. 원시 CI 로그는 내려받지 않았다. 해당 step metadata와 코드 리뷰 결함을 구분하며, 원시 assertion 세부 사항은 UNKNOWN이다. 후속 CI에는 test ID·고정 오류/안전 위치·원래 결과를 남기는 summary를 추가해 진단 공백을 줄인다.

[후속 head e2c9471의 CI 실패 근거](evidence/phase7-single-pod/pr122-ci-40093124391/README.md)에서 실제 test ID/행을 확보했다. SystemExit fixture의 stdlib discovery 판정 가정과 guard fixture의 quoted YAML 표현 가정이 각각 원인이다. 서비스 부하 실패로 기록하지 않는다. 별도 VM ON 진단의 ASSERT_019는 parser64KiB 상한과 fixture256KiB tail 불일치 가능성이 있어 실제 ERROR 존재를 아직 확정하지 않았다. 원문 대신 입력 길이/observed/고정 카운트로 구분하는 최소 진단을 진행한다.

후속 [동일 JAR/JRE의 OFF·ON 검증](evidence/phase7-single-pod/bounded-image-validation-20261024/README.md)을 완료했다. private parser adapter로 전체 bounded tail을 나눠 관측한 ON은 PASS이며 기존 FAIL/UNKNOWN은 보존한다. 이 근거로 새 exact source/JAR의 CI 게시 후보를 준비했다. 별도 독립 리뷰에서 표본 전체 역할 union이 개별 trace 누락을 가리는 [#125](https://github.com/daven-park/virtual_room_test/issues/125)를 발견해 최종 runner 검사를 요청별로 보완한다. 실제 새 이미지 게시/활성화·용량 검증은 아직 미실행이다.

## 이어갈 순서

게시 이후 구체 diff·source UID/target/CM·병합 전 pin과 실제 적용/실패 복구는 [bounded 이미지 적용 절차](PHASE7_BOUNDED_ROLLOUT_EXECUTION.md)를 따른다.

1. PR122 최종 head의 필수7개 확인 → 사용자 병합/정확한 develop·선언 bytes 대조. 실제 bound 선언/관련 회귀·병합 전 same-target pin은 완료했다.
2. 새 실제 전체 trace 보존/독립 receipt → immutable 외부 binding CM → guarded Recreate. 성공 시 새 target 유지, 실제 target 변경/관측UNKNOWN에서 과거 revision으로 자동 rollback하지 않는다.
3. 새 Pod image/JAR/JRE/numeric·Ready/restart0/API를 확인한 뒤 runner18개 원자 설치/source hello → idle → full5VU → bounded5VU/C5·보존/회복 gate. 이전 단계의 누적 nonce와 신규 stage 정합을 구분한다.
4. 마지막 정상 단계부터 최신 profile의 단계별 지속 부하. 첫 오류·지연·Pod/OOM/restart·Redis/SQL·관측 실패에서 중단하고 원인/한계/복구를 기록한다. 재측정은 원인과 새 가설·고정 조건을 명시한 뒤 수행한다.
5. 측정/회복 근거를 기준으로 단일 Pod 유지 또는 분산 안전성 구현/다중 Pod 비교의 필요성을 판단한다. 기존 금지 범위와 원래 Phase 전체 완료 조건은 사용자 수락 없이 제거하지 않는다.

## 보고와 포트폴리오 근거

각 구현은 작은 task commit으로 나누고, 최초 실패·수정·재검증·cleanup을 같은 실행 근거에 보존한다. 계정은 run ID별 정책으로 관리하고 JWT/CSV/setup_data/원시 OTLP·JFR·stderr/응답은 Git에 저장하지 않는다. 재현된 실패 경로와 배타적인 근본 원인, 서비스 정상과 관측 정상, 도구 gate와 용량 PASS를 구분한다. 기존 과거 결과를 소급 수정하지 않는다.

최종 보고에는 실제 완료/검증 수치·처음 실패 원인·회복·남은 권한/병합 또는 외부 제약만 정리한다. 미실행 또는 실패를 오늘 완료 목표에 맞추어 PASS로 바꾸지 않는다.

## 과거 계획: 2026-10-25 동일5VU 재진단 이후 순서

아래 네 항목은 당시 계획이며 실제 bounded5·종료 점검·누적 보존 완료로 대체됐다. 재실행 지시가 아니다. 현재 다음 단계는 아래10월26일 절의 #134 VM 검증이며, 이 계획의3번만 보고100VU 이상을 실행하지 않는다.

PR128 exact head 검사7개와 develop842e7e 병합을 확인하고, 새18파일 설치/hello·실제 readiness·동일5VU full 측정/회복·종료 후 실제 worker0/서비스 점검·누적 보존을 완료했다. [실행 근거](evidence/phase7-single-pod/numeric-diagnostic-retest-20261025/README.md)에서 준비 실패·최초 실패와 새 PASS를 구분한다. 새 numeric 상세 로깅으로 과거 누락 수치나 원인이 확정된 것은 아니다.

1. bounded/C5 private 결합 후보의 PASS 선행 단계와 실패run 누적 nonce를 분리해 검토하고, 남은12개 VM mock·미결 config binding을 검증한다. 앞선 실패269개와 이번 정상843개 누적1,112개 보존은 확보했지만 C5 실제 gate PASS는 아니다.
2. 고정 조건·현재 Pod/Collector epoch·실제 최신 proof와 cleanup/회복 gate를 다시 읽고 bounded5/C5를 순서대로 실행한다. 과거 activation 시각을 고쳐 fresh proof로 재사용하지 않는다.
3. bounded5/보관/회복/진단 gate 통과 뒤 최신 profile100 이상 단계별 부하를 재개한다. 첫 문제에서 증량을 멈추고 구체 원인·복구를 검토한다.
4. 원래7-04/05 분산 안전성·확장 비교는 별도 남아 있다. 이 결과만으로 phase 완료나 replica/HPA 확장을 허용하지 않는다.

## 2026-10-26 남은 절차와 이슈 범위 재확인

보존 검증의 #131/#132는 실제 VM 실행·독립 검토 후 Closed를 재조회했다. #108은 실제 UID/fresh guard·기존 UID 자료 보존 후 Recreate가 원래 범위를 충족한 근거로 Closed를 재조회했다. 과거 미회수7span/SDK UNKNOWN·원래 FAIL은 보존하며 일반 C5와 #126 제어기 race는 별도다.

최신 full5 PASS843개와 과거 FAIL269개를 분리한 bounded/C5 private 후보의 run ID/고정 진단(#133)과 역사 백업 golden/proof pin(#135)을 보완했다. 첫 VM mock40PASS/4ERROR의 stub source map 누락을 정정하고 같은44개를 전부 통과했다. 앱/source/기준은 유지했다. 이 후보 지적과 mock 오류는 실제 서비스 장애가 아니다.

이후 [실제 bounded5·회복·post-stop·누적 읽기 전용 보존](evidence/phase7-single-pod/bounded5-readonly-20261026/README.md)을 통과했다. 전체 enter 진단과 상세 표본, 제어기 원판정과 실제 종료 후 관측을 구분한다. #133/#135는 해결 범위·VM/실제 결과를 확인해 Closed로 재조회했다. #134는 Open이고 추가 VM fixture는 설계 단계다.

다음은 [별도 유한 실험 조건](PHASE7_BOUNDED_CAPACITY_ENTRY.md)의 #134 추가 VM fixture 구현/검증이다. 저장 여유가 입증된 뒤100→200→300→500→750→1000(직전 결과에 따라1250/1500)을 각 단계별로 검토하며 첫 문제에서 증량을 멈춘다. 원래7-04/05 분산 안전성/확장 비교와 일반 C5 live retention은 별도 미완료다.
