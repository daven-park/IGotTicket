# 다음 제안: JFR 물리 repository 예산 유지 보완

> 2026-10-15 사용자 후속 진행 지시로 구현·기존 VM 재현/검증 범위를 수락받았다.
> 구현/검증 진행과 과거 C4R1의 FAIL을 구분한다. 게시/배포·실제 runner 교체·새 부하는 별도다.

## 문제와 확정 범위

[C4R1 실행·producer/파일 metadata 근거](evidence/phase7-single-pod/phase7-20261015T044738Z-request-c4r1/README.md)를 따른다.
JFR repository가16,799,855bytes로16MiB(16,777,216bytes)를22,639bytes 초과했다.
`Phase7GcStream.repositoryBytes()`의 `REPOSITORY` fail/close → numeric reader의
`numeric_producer_repository` → `observation_failed` 부하 중단이 직접 원인이다.
이 저장량 gate를 완화하거나 앱 health 정상만으로 관측 PASS로 바꾸지 않는다.

소스는 RecordingStream에 maxAge60초/maxSize8MiB를 설정하지만, 실제16MiB 물리 예산을 유지하지 못했다.
측정 중 파일 metadata는 약12.60MB의 기존 chunk와 약4.02MB의 갱신 중 chunk가 함께 남았음을 보였다.
[RecordingStream API](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html#setMaxSize(long))는
chunk 단위 보관 제어를 설명한다. [Java21 JFR 옵션](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html#advanced-runtime-options-for-java)의
`maxchunksize` 기본값은12MB다. 이는 설정 불일치 가설의 근거이며 실제 JVM의 유효 chunk 설정/해제 조건을
VM에서 재현하기 전까지 단독 JDK 원인·정확한 해결값을 확정하지 않는다.

## 제안 범위·구현 순서

1. **기존VM에서 재현**: 동일 JDK21/가능하면 실제 dev와 같은 patch·JRE 구성으로 소유 전용 repository를 사용한다.
   현재 maxAge/maxSize·선택3개 event/stack OFF를 유지해 저속 idle과 event burst를 각각 확인한다.
   최소2개 chunk/경계의 생성·소비·보관/해제 시각과 물리 합계, flush/clock·consumer 지연·CPU/memory를 숫자로 기록한다.
   실제 dev의 새 recording/강제 rotation/JFR dump·Pod 재시작은 하지 않는다.
2. **원인 분리**: 논리 보관 한도와 실제 repository 파일을 구분한다. 과거 chunk/active chunk·reader가 보유한 파일,
   소비 지연·maxAge/maxSize·JDK 유효 maxchunksize의 관계를 같은 VM fixture에서 비교한다.
   원시 chunk는 VM 소유 임시 공간에서만 생성하고 내용/stack·원시 JFR를 Git/CI artifact나 Mac으로 복사하지 않는다.
   안전한 숫자/파일 metadata만 추출하며 finally에서 소유 recording/stream/repository를 닫고 정리한다.
3. **예산을 유지하는 후보 수정**: 작은 명시적 `maxchunksize`(예:1MiB)를 후보로 검증하되 실제 chunk/동시 보관 여유를 측정해 고른다.
   maxAge/maxSize와16MiB 물리 예산을 함께 검증한다. 보관된 파일을 임의 삭제하는 방식은 쓰지 않는다.
   현재 `Phase7GcStream.start()`는 repository JVM argument를 문자열 전체로 검사하므로 옵션을 추가하면
   entrypoint·JVM argument 검증·publisher/profile/Helm guard 계약을 함께 대조한다. 관측 OFF/default 동작도 보존한다.
4. **실패 진단 강화**: 상한을 넘은 최초 안전 heartbeat의 failure enum·repository actual/limit·seq/JVM/수신 시각을
   즉시 보존하도록 strict reader/source/observer 경계를 검토한다. 현재 C4R1은 원래 gate를 유지한 채 사후 strict heartbeat를 별도 회수했다.
   실패 row를 정상 sample로 변환하지 않는다. 첫 원인과 후속 generic recovery 오류·source close를 구분한다.
   실패 감지 시 아직 보존하지 않은 정상 pending row/seq gap과 request/trace/numeric의 독립 최종 결과도 보존하는 경계를 검토한다.
5. **VM 회귀·현실적인 장시간 검증**: 기존 backend/runner 관련 회귀와 실제 filesystem/동일 JDK soak를 수행한다.
   저속·burst·소비 지연·chunk 경계·예산 초과·의도적 close·새 옵션/중복/잘못된 경로·OFF 및 비밀 canary를 확인한다.
   짧은 mock PASS만으로 장시간 물리 예산이 보장된다고 기록하지 않는다. 처음 FAIL과 재검증 조건을 모두 보존한다.
6. **검토 가능한 결과 기록**: 코드/테스트·안전한 수치·원인/UNKNOWN·작은 task commit과 PROGRESS/ROADMAP을 갱신한다.
   PR/push·이미지 게시·values/Pod 적용과 실제 idle/5VU 재실행은 검증 결과를 제시한 뒤 별도 범위로 진행한다.

변경 후보는 `Phase7GcStream.java`, 진단 entrypoint/계약·관련 backend test,
`collect-phase7-numeric.py`/numeric source·observer 및 관련 runner test다. 실제 diff는 재현 결과로 최소화한다.
Mac은 편집/Git/원격 제어/정적 검사만 사용한다. VM scope/IAM 변경·credentials 복사·새 인프라는 없다.

## 완료 기준·뒤따르는 별도 gate

- 실제 VM filesystem에서 고정16MiB 예산과 heartbeat/flush·sequence/clock을 함께 유지하는 근거가 있어야 한다.
- 실패 주입에서는 최초 producer 원인이 안전한 event로 남고 중단/close/정리가 성공해야 한다.
- 현재 dev의 JFR producer failure는 sticky다. 파일이0bytes가 된 것만으로 복구로 간주하지 않는다.
  현 scope에서 강제 reset/Pod 재시작/임의 raw 파일 삭제로 회복시키지 않는다.
- #108의 기존 trace durable 보존·Pod 교체 전 gate를 먼저 충족해야 새 진단 이미지 적용을 논의할 수 있다.
- 원래 C4/C4R1 FAIL과 기존1250VU exclusive cause UNKNOWN을 보존한다. capacity 재검증·Pod/replica/HPA 확장은 별도다.

## 수락 후 구현·검증 완료 (2026-10-15)

- 최초 producer 실패의 strict heartbeat 보존, 정상 pending prefix/후속 identity·sequence 오류 구분,
  마지막 sink 성공 sequence와 최종 request/trace/numeric의 독립 집계를 구현했다.
- 새 producer는 JVM chunk1MiB를 요구한다. profile3에서만 새 옵션을 렌더링하고 기존 활성 profile2의
  옵션은 유지한다. 새 publisher는 profile3을 요구하며 기존 publication candidate는 새 게시 승인으로 재사용할 수 없다.
- 재현/회귀·물리 보관/지연 주입·최초 실패·정리/실행 한계는
  [완료 근거](evidence/phase7-single-pod/jfr-repository-remediation-20261015/README.md)를 따른다. 현재 dev producer failure와 기존 runner는 그대로다.

## 새 이미지 검증·검토 준비 (2026-10-15 후속 수락)

사용자 후속 진행 지시로 아래1~2단계 VM 이미지 검증·게시 후보 준비를 완료했다.
[동일 JRE/agent·전체 backend·OFF/ON·새 후보·최초 조회 실패/종료 근거](evidence/phase7-single-pod/jfr-image-validation-20261015/README.md)를 따른다.
3~4단계 push/PR·게시/적용은 이번 수락 범위에 포함하지 않는다.
JRE metadata 조회에서 JVM 환경 옵션을 제거하는 helper와 관련 VM3개 검사를 통과했다.
실제 JRE 이미지·격리 Boot+agent ON/OFF·전체 회귀도 위 근거로 확인했다.
종료 후 trace metadata 조회 최초1회 실패의 상세 원인은UNKNOWN이며, 원래3초와8초 재조회 성공과 구분해 보존했다.

1. 기존 VM에서 새 소스로 JAR를 만들고 같은 dev JRE patch/agent를 포함한 로컬 진단 이미지를 준비한다.
   격리 DB/Redis·Boot+agent의 numeric ON/OFF와 기존 회귀를 수행하고 현재20개 관측 테스트와 구분한다.
   Docker 서비스 시작·정지/소유 리소스 정리는 이 새 검증 범위에서 명시한다. GKE·SQL·Redis 실제 데이터는 변경하지 않는다.
2. 새 JAR/entrypoint/이미지 소스와 위 VM 근거를 결합한 publication candidate를 따로 만든다.
   publisher의 고정 validation 경로도 새 근거로 연결한다. 기존 C1 candidate/증거는 과거 기록으로 보존한다.
   현재 profile2 candidate는 새 publisher에서 거부하는 것이 정상이며 profile3만 새 게시 후보가 될 수 있다.
3. 변경 내용·한계·검사 결과를 정리하고 push/구현 PR 범위를 확인한다. 허용되면 `Closes #112`로 연결한다.
   PR 병합만으로 현재 dev의 관측이 복구됐다고 기록하지 않는다. #108은 닫지 않는다.
4. 이미지 CI 게시와 활성 profile3/values 적용은 그 뒤 별도 범위다. Pod 교체 전 #108 trace 보존 gate가 선행한다.
   실제 적용·회복을 확인한 뒤 새 idle→VM5VU gate를 다시 수락받는다. 관측 PASS 이전에는 증량하지 않는다.

최종 목적은1000VU 이상 단계 실험과1500VU까지의 중단 구간 기록이다.
이번 수정/VM 합성 fixture를 그 용량 측정 결과로 사용하지 않는다.


### 제안 당시 검토 범위: push와 Draft 구현 PR

- 제안 title: `fix: bound JFR repository and preserve producer failure evidence`
- base는 최신 `develop`, head는 이 기능 브랜치다. origin/develop 최신화·충돌 확인·보안/문서 검사를 다시 적용한다.
- PR 본문은 JFR 물리 budget 문제→profile3/최초 실패 보존→VM/동일 JRE 이미지 근거와 실제 dev 미적용을 명시한다.
  `Closes #112`로 해결 이슈를 연결한다. #108/기존 trace ACK·capacity UNKNOWN은 그대로다.
- push/PR은 구현 검토를 위한 범위이며 사용자 수락 뒤 진행한다. merge·이미지 게시·values/Pod/runner 적용은 포함하지 않는다.

### push와 Draft 구현 PR 진행 (2026-10-15 후속 수락)

사용자 후속 진행 지시로 최신 `origin/develop` `9bcc68c`를 fetch하고 충돌 없음·실제 구현 diff·보안/문서 검사를 확인했다.
구현 head `89f2690`을 push하고 [Draft fix PR #113](https://github.com/daven-park/virtual_room_test/pull/113)을 `develop` 대상으로 생성했다.
해당 구현 head의 PR CI·보안 검사7개가 모두 PASS이며, 이 기록을 추가하는 문서 commit의 검사와 구분한다.
PR 본문의 `Closes #112`와 이슈 본문의 실제 PR 링크를 모두 확인했다. 기본 브랜치가 `main`이므로
develop PR의 닫기 키워드만으로 이슈 자동 종료를 기대하지 않는다. #112는 병합/해결 검증 전 Open이며 #108도 Open이다.
[PR 검사·검토 경계 근거](evidence/phase7-single-pod/jfr-fix-pr-113/README.md)를 따른다.

다음은 PR 내용·검사 결과 검토와 사용자 병합이다. 병합 후 해당 revision/검사·#112 해결 범위를 확인하고,
새 이미지 CI 게시 계획을 별도 수락받는다. 실제 profile3/values·runner 적용 전 #108 trace 보존 gate를 확인하며,
관측 회복 뒤 idle→VM5VU를 다시 검증한다. 새 게시·적용·부하·증량은 이번 PR 준비 범위에 포함하지 않는다.

### #113 병합 후 점검·다음 게시 계획 (2026-10-15)

사용자 후속 진행 지시로 develop `7408b9c` 병합·해당 PR head 검사7개·후보/source 동일성을 확인했다.
#112는 해결 범위 검증 후 Closed로 재조회했고 #108은 Open이다.
[현재 dev/VM·일반 merge push workflow 근거](evidence/phase7-single-pod/jfr-postmerge-readiness-20261015/README.md)를 보존했다.
일반 build/push 성공은 새 profile3 진단 게시가 아니며 현재 Pod/기존 이미지/runner와 trace metadata는 유지됐다.
다음 구체 수락은 [진단 이미지 CI 게시·digest 검증](PHASE7_JFR_PUBLICATION_ROLLOUT_PLAN.md)이다.
이번은 계획/문서 commit까지이며 실제 dispatch·적용·부하는 수행하지 않았다.

### profile3 진단 이미지 CI 게시 완료 (2026-10-15 후속 수락)

사용자 후속 진행 지시로 [게시 실행38704132391·digest/JRE 검증·종료 점검](evidence/phase7-single-pod/ci-publication-38704132391/README.md)을 완료했다.
dev/VM runner·기존 trace metadata와 active profile2는 유지했다. #112 Closed는 코드 해결 범위이며 실제 producer 회복 판정이 아니다.
다음은 [#108 보존 gate 코드·기존 VM 검증 제안](PHASE7_JFR_PUBLICATION_ROLLOUT_PLAN.md)이다.
원래 C4/C4R1 FAIL·capacity/1250VU 단독 원인UNKNOWN과 #108 Open을 유지한다.
