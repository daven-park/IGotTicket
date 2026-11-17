# 최종 fixture 회귀 수정 근거

원본 f71 CI의 전체 runner는 367개 중362 PASS·4 FAIL·1 SKIP였다. numeric3개뿐이라고 추정하지 않고 원본 safe artifact를 확인해 historical guard candidate1개를 추가로 확인했다. infrastructure 실패 단계는 numeric-values이며 rollout/외부CI/check-infra 단계는 실행 전 SKIPPED다. Helm lint 실패로 분류하거나 check-infra를 수정하지 않았다. 전체 CI 원본 safe JSON은 private에 보존하고 Git에는 failure-only 요약과 infrastructure numeric 원본을 선택했다.

원인은 현재 schema3/profile/image/외부 guard ON을 과거 schema2/profile2 baseline과 비교하던 fixture 가정이다. numeric fixture는 current image의 유일한 게시 근거를 선택하고, tracing 비교에서는 guard OFF를 명시하며, schema2→schema3 JVM 옵션만 바뀌는 별도 baseline을 구성했다. 역사 rollback byte/SHA 및 거부 assertion을 유지했다. commit9f2864의 VM numeric6개는 PASS이고, 같은 source 전체367개는366 PASS·historical guard candidate1 FAIL·skip0이었다. 실패의 test ID/AssertionError/247줄을 원본에 보존했다.

historical guard candidate fixture는 계약의 profile2 byte를 현재 ROOT 파일에 요구하는 대신, 정책 SHA로 검증한 legacy sandbox에 적용해 동일 target/guard-only/미준비 기본값 차단을 검사하도록 수정했다. commitdfc4027은9f와 비교해 observer test 한 파일만 변경됐음을 Git object로 확인했다. VM은 같은 frozen9f archive에 그 dfc 파일의 정확 byte/SHA만 적용했고 observer 모듈24개가 모두 PASS·skip0이었다.

최종 dfc source 전체367개를 VM에서 다시 실행했다고 기록하지 않는다. 9f 전체366 PASS/1 FAIL과 단1파일 수정 후 해당 모듈24 PASS를 분리하며, 이후 최종 push CI의 전체 실행은 별도 근거다. numeric6개는367개의 부분집합이므로 합계에 중복 가산하지 않는다. backend105/CI51 및 이미 확인한 무관한 검증은 반복하지 않았다.

각 VM 시도에서 전체 Git source blob/SHA 검증과 private PyYAML6.0.3 환경을 사용했고, runner18/backup 내용·UID/inode/worker0/Docker·socket·containerd inactive의 전후 동일성 및 source/venv/helper/소유한 원격 JSON 디렉터리 정리를 확인했다. raw stdout/stderr/로그/개인경로 metadata/raw before-after는 선택하지 않았다. 이 검증은 actual Sync/부하 실험의 성공을 뜻하지 않으며 runtime_binding NOT_VERIFIED를 유지한다.
