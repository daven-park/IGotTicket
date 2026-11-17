# JFR 물리 repository 보완·VM 검증 (2026-10-15)

상태: 사용자 수락 범위의 구현·기존 VM 검증·종료 점검을 완료했다. 기능별 커밋은 `181b1d4`, `5184541`이다.
[수락한 범위](../../../PHASE7_JFR_REPOSITORY_REMEDIATION_PLAN.md)와
[원래 C4R1 FAIL](../phase7-20261015T044738Z-request-c4r1/README.md)을 구분한다.
PR/push·이미지 게시·활성 values/Pod/실제 runner 교체·새 계정/HTTP 부하는 실행하지 않는다.

## 문제 → 원인 → 수정

원래 C4R1은 HTTP 오류가 아니라 repository16MiB 초과로 numeric 관측이 중단됐다.
작은 부하에서도 관측 도구가 먼저 실패하면 Pod의 처리 한계와 혼동할 수 있으므로 부하 증량 전에 수정한다.

기존 VM의 선택3 event/stack OFF·maxAge60초/maxSize8MiB fixture에서 기존 chunk 설정을 재현했다.
약152초에 파일 합계16,814,725bytes를 관측했다. 기존12,889,215bytes와 active3,925,510bytes가 함께 남았다.
[기존 설정 metadata 전체](legacy-default-chunk-metadata.jsonl)와 [요약](legacy-default-chunk-summary.json)을 보존한다.
첫 full-GC3분 fixture는543,917bytes/1chunk뿐이어서 [chunk 경계 재현 불충분](legacy-full-gc-summary.json)으로 기록한다.

[RecordingStream API](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html#setMaxSize(long))와
[Java21 JFR 옵션](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html#advanced-runtime-options-for-java)은
논리 보관 정책/chunk 동작과 기본 chunk12MB를 설명한다.
VM 재현은 논리8MiB/60초만으로 실제 repository 파일 size 합계16MiB가 유지되지 않음을 확인했다.
특정 reader의 reference 해제 내부 조건까지 단독 원인으로 확정한 것은 아니다.

새 producer는 `maxchunksize=1m`인 전용 JVM 옵션 하나를 요구한다. 16MiB 예산과 초과 시 fail/close는 유지한다.
Helm/profile3만 새 옵션을 선택하고 활성 profile2는 기존 옵션을 유지한다.
새 publisher는 profile3을 요구하므로 예전 publication candidate를 새 게시 근거로 재사용할 수 없다.
최초 실패 heartbeat/actual·limit/seq/JVM·수신 시각과 정상 pending prefix/미보존 gap을 남기며,
numeric FAIL 뒤에도 request·trace의 독립 허용 집계를 보존한다.
[수치·실패 계약](../../../../scripts/load/PHASE7_NUMERIC_RETENTION.md)을 따른다.

## 검증 조건·구체 범위

Mac은 편집/Git/가벼운 정적 검사/원격 제어만 사용했다.
기존 `ticketing-k6-load` VM에서 JDK21.0.12+8을 사용했다. dev JRE는21.0.12.1+1이므로 patch가 다르다.
격리 fixture는 heap32MiB·young1MiB·SerialGC, HTTP 대신 메모리 할당으로 GC 이벤트를 만든다.
선택 event는 `jdk.GCPhasePause`, `jdk.GarbageCollection`, `jdk.DataLoss`뿐이며 stack은OFF다.
JFR chunk 내용을 읽거나 dump/export/다운로드하지 않고 inode·size/mtime·CPU/heap/flush/전달 지연 수치만 남긴다.
repository는 VM 소유 private 임시 폴더이며 stream/recording 종료 뒤 finally에서 제거한다.

최종 runner/CI 회귀254개와 backend 관측 관련20개가 실패·오류·skip0으로 통과했다.
backend 전체 DB/Testcontainers suite·새 Boot+agent/JRE 이미지 ON/OFF 통합은 이번 검사 범위와 구분한다.
실제 producer의 bounded 시작/의도적 close, legacy 옵션·중복 옵션 거부,
17MiB synthetic 소유 파일에 의한 REPOSITORY fail/close,120초 drain/flush/sequence 검증5개가 통과했다.
현재 profile2의 변경 전/후 Helm 렌더 SHA는 같았다.
실제 follow 실패/canary와 JDK configure 형식 검증도 최종254개에 포함했다.
[전체 판정](validation-summary.json), [runner](runner-summary.json), [backend](backend-summary.json),
[코드27개 SHA 대조](source-verification.json)를 따른다. 두 archive 검증 후 최종 커밋의 코드와 대조했다.
물리 검증 archive와 최종본의 차이는 JDK `Max. chunk size` 숫자 추출 형식·compile 환경의 JVM 옵션 제거와 추가 Python 회귀뿐이다.
backend/실제 GC producer/물리 Java fixture는 동일하다. 최초 결과의 null 설정 값은 덮어쓰지 않고
[소유 probe JVM의 직접 설정 조회](owned-jfr-configuration.json)와 [기본값 조회](default-configuration-result.json)로 보완했다.

| 검사 | 실제 관측·판정 |
| --- | --- |
| bounded600초, idle65초 뒤 allocation burst | [최대9,036,919bytes](bounded-soak-summary.json),16MiB 이내·여유7,740,297bytes |
| chunk 소비·해제 | 서로 다른 inode13개, 마지막 sample에서 과거 inode7개가 없어짐. inode 재사용으로 추가 세대를 놓칠 수 있어 총생성/삭제량의 하한이다 |
| 전달·flush | 약418만 event, DataLoss0/stream error0, startup 뒤 최대 flush 지연1,947ms |
| 단일 파일 | 최대1,608,325bytes. `maxchunksize=1m`도 정확한 파일 hard cap은 아니므로16MiB 감시를 유지한다 |
| callback당2ms 지연 주입 | [5.139초에 flush_stale](delayed-consumer-summary.json), flush0/전체 관측FAIL. 의도한 지연 감지·stream 종료/정리는PASS |
| 유효 설정 조회 | 소유 fixture에서 default12.0MB·bounded1.0MB. dev JVM에는 attach/configure하지 않음 |

전체 숫자 metadata는 [정상 soak](bounded-soak-metadata.jsonl), [지연 실패](delayed-consumer-metadata.jsonl),
[실제 producer 사례별 행](production-probe-metadata.jsonl)으로 보관한다.
[VM 정리](cleanup-summary.json)는 소유 Java0/JFR 파일0/임시 workspace0/archive0을 확인했다.
제어 변수 충돌로 남은 검증 archive2개도 SHA 확인 뒤 수동으로 정리했다.
[실제 runner/backup 종료 점검](vm-final-state-summary.json)은 설치된18개 SHA·inode/backup 유지·worker0,
공유 Collector SHA 보존·Docker 관련 서비스inactive·VM RUNNING을 확인했다.
[05:47Z dev 읽기 점검](dev-readonly-summary.json)은 기존 revision/Pod UID·image/JAR·restart0과
기존 trace inode/2,096,082bytes 보존을 확인했다. 내용을 읽거나 회수·삭제하지 않았고 coverage/ACK는UNKNOWN이다.

## 최초 실패·재검증 기록

[최초 시도별 결과](initial-attempts.json)는 삭제하거나 최종 PASS로 덮어쓰지 않는다.

| 시도 | 결과와 원인 | 수정/판정 |
| --- | --- | --- |
| 첫 probe launch | 생성한 원격 Python 프로그램의 문자열 줄바꿈 SyntaxError | AST로 확인. Java는 실행되지 않았고 독립 실행 파일 방식으로 변경 |
| diagnostics-v1 | 업로드 완료 전 archive 읽기로 ReadError, tests0 | 업로드 완료와 SHA 검증을 실행 전 선행 |
| diagnostics-v2 | VM Python의 미지원 tar `filter` 옵션 TypeError, tests0 | 검증한 member를 일반 파일/디렉터리로만 수동 해제 |
| diagnostics-v3 | 247개 중 새 테스트 helper의 AttributeError1 | 테스트 모듈 참조 수정 |
| candidate-v1 | 249개 중 stale schema2 publication fixture로 fail2/error1 | 새 publisher용 profile3 fixture와 legacy 거부 회귀 분리 |
| candidate-v2 | 251개 PASS | 이후 identity 경계 회귀를 추가한252개도 PASS |
| candidate-v4 | 제어 프로그램의 SHA placeholder 인용 오류, archive gate FAIL | 문자열 AST/실제 SHA 검증 후 v5 실행. JVM 검사 시작 전 중단 |

v5 제어 프로그램에서는 template 반복문의 변수명이 보고서명과 겹쳐 checkpoint 이름이 바뀌었다.
검사는 정상 실행됐으며 실제 checkpoint 이름을 읽어 결과를 확인했다. 종료 후 소유 archive/임시 디렉터리를 별도 정리·재점검했다.
이 제어 오류는 애플리케이션 실패나 JFR 관측 PASS로 바꾸어 기록하지 않는다.

## 해석·다음 경계

이 검증은 수치 관측기의 보관/실패 진단 검증이다.1000/1500VU 처리 능력이나 실제 Pod 한계 측정이 아니다.
짧은 격리 soak로 장기 hard cap을 보장하지 않는다. 실제 JDK/JRE·agent·앱 부하와 다른 조건은 다음 이미지 검증에서 대조한다.
기존 dev producer REPOSITORY failure는 sticky이고, 파일0bytes/앱UP는 관측 회복 PASS가 아니다.
#112는 구현 검토/후속 적용 검증 전까지 Open이고 #108 trace 보존 gate·기존1250VU exclusive cause UNKNOWN도 유지한다.


후속 실행 제안은 [동일 JRE 이미지 검증·검토 준비](../../../PHASE7_JFR_REPOSITORY_REMEDIATION_PLAN.md)를 따른다.
[실행 범위](scope-summary.json)대로 이번 작업에서는 PR/push·이미지 게시·GKE 적용·실제 부하를 수행하지 않았다.
