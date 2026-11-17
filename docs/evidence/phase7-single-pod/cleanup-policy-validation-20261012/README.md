# 2026-10-12 정리 재시도 제한 — 기존 VM 검증

사용자 수락 범위는 정리 재시도 제한·VM 회귀/mock·문서·로컬 커밋이다. 실제 GKE 부하,
계정 생성, 서버/이미지/values 배포, replica/HPA/IaC/DB·Redis reset은 실행하지 않았다.
[policy 계약과 검증 기준](../../../../scripts/load/PHASE7_RUNNER.md#bounded-cleanup-v1--2026-10-12)을 따른다.

## 소스와 실제 실행

- 구현 commit `44aeb3b57198c6af2cf3e85ad7f501042e65d680`의
  [첫 VM 회귀](initial-validation-summary.json)는120개·실패/오류/skip0이다.
- 중단 직후32개 finally worker의 공통 HTTP 제한을 검증하는 회귀를 추가한
  `19d09e1832afe9199532fbacc5bf338f556cc4a3`의 [최종 VM 회귀](validation-summary.json)는
  121개·실패/오류/skip0이다. 두 실행을 합산하지 않는다. queue/session/remote 런타임 SHA는 같다.
- Git 추적 `scripts/load`, `deploy`, 진단 Dockerfile만 archive했다. Git SHA·archive SHA·
  VM source/tool SHA를 기록했고, 개인 설정·cloud credentials·환경 파일을 복사하지 않았다.
- 별도 새 검증 폴더를 사용해 기존 `/home/buschanny/phase7-capacity-runner`를 덮어쓰지 않았다.
  실제 부하 발생기의 배포/동기화는 미실행이며 향후 source handshake를 다시 확인해야 한다.
- Python3.11.2, 기존 pinned Collector·Helm으로 전체 회귀를 실행했다. 테스트의 HTTP/OTLP는
  VM loopback/mock이며 실제 dev API·Cloud SQL·Memorystore로 부하를 보낸 것이 아니다.
  원시 테스트 stdout/stderr는 메모리에서 폐기하고 고정 testcase·숫자·검토한 source 위치만 허용했다.

## 검증한 동작

정리 HTTP의 공통 동시성·속도, 계정별3회 cap/backoff·첫 시도 우선, 공유 finally/recovery
deadline, hard cutoff 후 신규 HTTP 거부, lost enter/exit response의 snapshot404 확인,
관측 지속·민감 sentinel 비노출·최초 stop reason 보존을 검증했다. exhausted 계정은
pending/uncertain으로 남아 recoveryFAIL이 되며 성공으로 지우지 않는다.

[기본 policy mock](default-policy-mock-summary.json)은1,250개 uncertain mock 계정과
1ms fake 정상 transport를 사용했다. 기본8 workers·25 HTTP시작/초·3회 cap·300초 예산에서
155.033초에 전체 삭제를 확인했다. enter/exit/snapshot 각1,250·총3,750요청, 관측32회,
pending/uncertain/mock session0이다. 실제 mock HTTP동시 peak는1이며 상한8과 다른 값이다.
고속 시간 축소 회귀에서 공통 동시성 상한과 cap/failure를 별도로 검증했다.

이는 기본 제어가 정상 mock 정리를 기존 예산 안에 수행한 근거다. 실제 Redis timeout의
회복 성공, GKE capacity, 25RPS의 운영 적정값, 이전14,870건 실험 대비 개선율로 해석하지 않는다.
서버 failure code·trace 점진 회수·GC/Lettuce/Redis 근본 원인 관측은 후속 과제다.

## 정리·상태·보안

[VM preflight](vm-preflight.json)는 RUNNING·부하 worker0·기존 도구를 확인했다.
[종료 후 점검](remote-cleanup.json)은 소유 검증 프로세스/부하 worker0, source 전송 archive2개
회수, VM RUNNING 유지다. 검토용 source snapshot·안전한 summary는 VM에 보존했다.
다른 프로세스를 kill하거나 VM을 중지하지 않았다. Docker/Java build·registry push는 실행하지 않았다.

[통합 판정](completion-summary.json)과 위 파일에는 JWT·계정/session ID·Secret·원시
앱 로그/INFO/OTLP·테스트 출력·명령 stderr를 포함하지 않는다. source SHA는 재현성을 위한
허용 metadata이며 [보안 규칙](../../../../SECURITY.md)을 적용한다.
