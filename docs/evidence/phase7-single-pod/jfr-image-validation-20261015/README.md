# 동일 JRE 진단 이미지·게시 후보 준비 (2026-10-15)

[수락한 이미지 검증1~2단계](../../../PHASE7_JFR_REPOSITORY_REMEDIATION_PLAN.md)를 완료했다.
기존 VM에서 새 소스를 빌드하고 dev와 같은 JRE·agent의 격리 Boot+agent numeric OFF/ON을 검증했다.
새 publication candidate를 별도로 준비했다. PR/push·이미지 게시·활성 profile/values/Pod·실제 runner 교체와 새 GKE 부하는 미실행이다.

## 목적·변경

[이전 JFR 파일 보관 검증](../jfr-repository-remediation-20261015/README.md)은 VM host JDK21.0.12에서 수행했다.
dev는 JRE21.0.12.1이므로 소스 단위 PASS와 실제 이미지 실행 환경을 구분해야 했다.
이번 검사는 같은 base 이미지의 release/libjvm SHA와 agent SHA를 dev 기준과 대조하고
그 이미지에서 앱을 실제 시작해 tracing/request/numeric 연동을 확인했다.

기존 fixture의 `docker exec … java --list-modules`는 앱 `JAVA_TOOL_OPTIONS`를 상속해
agent/JFR 옵션을 metadata JVM에 다시 적용할 수 있었다.
새 [JRE helper](../../../../scripts/load/phase7-jre-runtime.py)는 고정 release 필드/파일 SHA만 추출하고,
모듈 조회는 다음처럼3개 JVM 주입 변수를 제거한다. 실제 dev에서는 child JVM을 실행하지 않았다.

```sh
env -u JAVA_TOOL_OPTIONS -u JDK_JAVA_OPTIONS -u _JAVA_OPTIONS java --list-modules
```

새 [게시 후보](../../../../scripts/ci/phase7-jfr-publication-candidate.json)는 numeric profile3이다.
바깥 candidate 문서 schema2와 numeric profile3은 서로 다른 계약이며 heartbeat row schema2는 그대로다.
기존 [C1 candidate](../../../../scripts/ci/phase7-publication-candidate.json), C1 근거, 활성 profile2/values는 수정하지 않았다.
publisher는 새 고정 후보/검증 경로를 읽고 same-JRE 검증·profile3·고정 base·JRE 파일 SHA가 없거나 다르면 거부한다.
준비 결과의 base/JRE 값이 다르면 cloud 인증 전에 중단한다. 향후 로컬·pull image 검증에서도 JRE 파일 SHA를 비교한다.
이번에는 실제 CI 게시/pull이나 registry 인증을 실행한 것이 아니다.

## 실행 순서·검증 근거

소스 commit은 `acbb1a7b2b991a1c4dbf3c1cf43cb16edddc45c0`이고, 해당 Git archive SHA를 검증한 뒤 VM에서 실행했다.
[전체 실행 판정](image-validation-summary.json), [backend/JAR 근거](backend-summary.json),
[artifact/후보 SHA](artifact-summary.json), [소스/후보 검사 archive 대조](source-verification.json)를 따른다.

| 순서 | 실제 결과 |
| --- | --- |
| JRE metadata helper | 기존 VM 대상3개 회귀 PASS |
| 전체 runner/CI 회귀 | 이미지 실행 소스257개 PASS, [게시 guard 추가 뒤258개 PASS](candidate-regression-result.json) |
| 전체 backend+bootJar | 104개, failure/error/skip0, Gradle exit0 |
| base/JRE 대조 | Temurin21.0.12.1+1-LTS, dev release/libjvm SHA와 일치 |
| agent | 2.31.1·lock SHA와 일치, 이미지 내부 파일 재검증 |
| 새 이미지 | JAR/agent/entrypoint SHA·소스 label/entrypoint 검증. local image ID는 registry digest가 아님 |
| numeric OFF | [129.604초 전체 fixture](jre-numeric-off-summary.json), numeric row0, request/trace6건 coverage |
| numeric ON | [126.226초 전체 fixture](jre-numeric-on-summary.json), numeric tail126행·실패 enum0 |
| ON live source | baseline205→289 연속, sampler21회, clock bracket 일관성 약2.002ms. 이전 sequence/요청별 coverage·exclusive cause는UNKNOWN |
| ON 실행 조건 | repo0700, uid/gid0, jdk.jfr 존재, restart0/OOMfalse, backend750m/768MiB |
| Helm | 기존 dev values lint PASS. 활성 profile/values SHA는 그대로 |

위 fixture 시간은 설정·startup·장애 주입·정리를 포함하며 지속 부하 시간이나 capacity가 아니다.
JAR 빌드 host JDK는21.0.12이며, 앱 실행/파일 대조는 이미지의21.0.12.1 JRE에서 했다.
이전10분 allocation soak와 이번 짧은 이미지 연동 검증을 합쳐 같은 이미지에서10분을 실행했다고 표현하지 않는다.
Cloud SQL/Memorystore의 실제 데이터·계정은 건드리지 않았다. DB/Redis·계정은 소유한 임시 Docker fixture 안에서만 만들고 제거했다.

## 오류·의도한 실패·조회 한계

각 OFF/ON fixture는 격리 SQL lock/Redis pause를 주입해 지연/실패를 확인했다.
`JWT_REVOCATION` → `REDIS_TIMEOUT` → HTTP503 한 건의 서버 증거와 중단 원인 연결을 각각 확인했다.
Redis pause 뒤 scheduler error header1과 Redis/query timeout type marker가 있었고
agent/unknown error header는0이었다. 원시 로그/토큰·원시 OTLP는 보관하지 않는다.
이 marker의 동시 발생을 GC 단독 원인으로 해석하지 않으며 recovery session exit/404와 cleanup을 확인했다.
ON의 실패 요청 numeric 상관 기록은1건이며 exclusive cause/coverage는UNKNOWN이다.

| 추가 점검의 실패 | 확인/재검증과 남은 한계 |
| --- | --- |
| 종료 직후 중간 fixture 상태 조회 exit1 | 소유 source가 이미 정리되어 조회 모듈을 읽지 못했다. [같은 조건의 FileNotFound 재현](inspection-race-summary.json)을 남겼다. 원래 stderr 원문은 회수하지 않았으며 이미지/앱 검증 FAIL과 구분한다 |
| 보고서 취합 FileNotFoundError | [VM에만 있던 조회 진단을 Mac에서 읽으려 한 오류](report-collection-summary.json)를 보존했다. VM 원본을 별도 전송한 뒤 취합을 완료했으며 원본/앱 결과를 변경하지 않았다 |
| 종료 후 dev trace metadata 조회 CalledProcessError | [원래 읽기 점검 FAIL](dev-post-readonly-summary.json)을 보존한다. [3초·8초 재조회](trace-metadata-recheck-summary.json)는 모두 성공했고 동일 UID/inode/크기를 확인했다. 최초 stderr가 회수되지 않아 정확한 최초 원인은UNKNOWN이다. timeout/권한 문제로 단정하지 않는다 |

추가 재조회는 exit·실제 경과·budget·stderr byte 수/고정 분류를 즉시 기록했다.
3초 원래 budget으로도 재확인했으며 실제 runner의 timeout·실패 gate를 완화하지 않았다.
현재는 배포/부하 없이 종료한 준비 작업이고 다음 실제 실행에서는 fresh preflight가 다시 필요하다.

## 종료·보존

컨테이너0, volume 집합 유지, 소유 local image·source/archive·fixture tmp 제거,
소유 잔여 프로세스 강제 종료0, Docker/socket/containerd inactive를 확인했다.
[실제 VM runner/backup 종료 점검](vm-final-state-summary.json)은 기존18개 SHA/inode·backup/공유 Collector 보존·worker0·VM RUNNING이다.
[초기 dev 읽기 점검](dev-readonly-summary.json)과 종료 snapshot/재조회에서
revision `9bcc68c`, 같은 Pod UID/image/JAR·restart0, trace inode `2049:664151`/2,096,082bytes를 확인했다.
trace 내용을 읽거나 삭제·회수하지 않았고 durable ACK/coverage를 얻은 것이 아니다.
기존 dev numeric REPOSITORY failure는 sticky이며 이번 VM 이미지 PASS가 실제 dev 관측 복구는 아니다.

원래 C4/C4R1 FAIL·기존1250VU 단독 원인UNKNOWN과 #108 보존 gate는 유지한다.
다음은 [push/Draft fix PR 검토 범위](../../../PHASE7_JFR_REPOSITORY_REMEDIATION_PLAN.md) 수락이다.
허용되면 구현 PR을 `Closes #112`로 연결하고 #108은 Open으로 둔다.
새 이미지 CI 게시·dev profile3/values·실제 runner 적용·idle/VM5VU 재실행은 그 뒤 별도 단계다.
