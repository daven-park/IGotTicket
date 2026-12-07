# GKE 테스트 배포 기반과 AWS 전환 대기

이 문서는 00시대 기반 배포 시점의 기록이다. 이후 사용자가 데이터 이전을 취소했고
[새 GCP 데이터로 GKE·DuckDNS 전환](../gke-fresh-start-20261207/README.md)을 수행했다. 현재 상태는 새 기록을 따른다.

2026-12-06~07 KST 사용자의 실제 GKE 배포, 기존 AWS 데이터 이전과 `igott.duckdns.org` 전환 요청으로
수행했다. [계약](../../GKE_CORE_GAME_SPEC.md), [실행 절차](../../../deploy/gke-test/README.md)를 따른다.
AWS native CLI 로그인이 만료돼 원본 데이터 이전과 DNS 변경은 아직 수행하지 않았다.
DuckDNS의 igott 관리 화면 로그인은 확인했다. AWS 원본 writer·자동 배포·서버·DB는 변경하지 않았다.

## 실제 확인한 범위

- project `igotticket-516502`, Seoul zonal Standard cluster `vr-test-gke`, GKE `1.36.4-gke.2377003`,
  `test-pool` e2-standard-2 1대로 생성했다. Dataplane V2, 새 VPC/ranges/private DNS, 전용 node SA와
  GAR repository reader, 별도 GCS state를 적용했다. 실제 Terraform apply 성공과 후속 plan drift 0을 확인했다.
- 고정 IPv4 `8.230.29.95`를 확보했다. 외부 LoadBalancer Service는 아직 생성하지 않았다.
  `igott.duckdns.org`가 기존 AWS IP를 유지하는 것을 확인했다. public HTTPS·DuckDNS 전환 검증은 미실행이다.
- API 접근, exec auth plugin만 사용하는 별도 kubeconfig, Secret Manager 고정 version 5개 주입,
  server dry-run과 실제 dormant manifest 적용을 확인했다. token/개인 key/Secret 값/state/dump는 기록하지 않았다.
- data StatefulSet 1 Pod의 PostgreSQL·Redis 컨테이너가 모두 Ready가 됐다. 20Gi Retain PVC는 Bound다.
  core용 edge-data 10Gi PVC는 WaitForFirstConsumer로 Pending이며 core를 기동하지 않았기 때문이다.
- PostgreSQL 실제 TLS·호스트명 검증, 잘못된 hostname/CA·평문 접속 거부, core/game 교차 DB 거부를 확인했다.
  Redis TLS+암호 연결, 잘못된 CA·평문·미인증 접속 거부와 AOF 활성화를 확인했다.
- game을 비공개로 잠시 실행해 실제 JDBC verify-full TLS, readiness 성공과 game DB의 Flyway V5/V6만을
  확인했다. 원본 이력/업무 행을 복사하지 않았으며 대상 practice_result/practice_best는 각각 0이다.
  game은 확인 후 다시 replica 0으로 복구했다. core는 아직 실행하지 않았다.
- Scheduler job은 평일 09/18시 Asia/Seoul, OAuth 방식으로 생성하고 PAUSED 상태를 유지한다.
  시작 job을 제한된 수동 검증에서 resume/run/pause하여 실제 GKE API HTTP 200을 확인했다.
  예약 시각의 미래 실행 성공을 뜻하지 않는다. 노드 중지·복구 검증 결과는 아래 상태 기록을 따른다.
- 중지 job의 실제 API HTTP 200과 worker 1→0→1을 확인했다. 재기동 후 PostgreSQL PVC와 Redis AOF의
  합성 표식이 모두 보존됐으며 표식을 삭제했다. 운영 시간 밖 대기를 위해 다시 0대로 중지했고,
  최종 node 객체 0개와 GKE worker VM 0개를 확인했다. 디스크/Secret은 보존하고 두 앱은 replica 0이다.

## 실패와 수정, CI

최초 red `8800c7f19fe0c0f48ad6056e2b9256d8d0ea9e05`에서 구현 파일이 없어 9 ERROR를 재현했다.
실제 game readiness가 필수 ranking query 없이 HTTP 400을 반환한 것을 발견했다. 스펙 보강 후
`20ebbc56756c81b5cdbfdaf23aacbf2345d100de`에서 새 테스트 1 FAIL을 재현하고, query를 포함하도록 고쳤다.
앱 소스 변경은 없으며 기존 검증된 digest를 사용했다.

- [GKE 후보 최종 코드 CI](https://github.com/daven-park/virtual_room_test/actions/runs/47667277576):
  원래 red 9건·readiness red 1건 재현, 현재 unit 10건, 공통 Caddy unit 8건, Terraform validate/mock 3건,
  실제 생성한 Caddy 설정 2종의 network-none parser 검증 PASS.
- [기존 GCP 후보 회귀](https://github.com/daven-park/virtual_room_test/actions/runs/47667277375): PASS.
- 새 GKE 선언·Secret 동기화·probe는 실제 GKE에서도 위 범위로 검증했다. 앱 build/부하 테스트를 로컬에서
  수행하지 않았다. 재사용 이미지 source는 [기존 manifest](../gcp-test-release-20261205/manifest.json)를 따른다.
- staged/history Gitleaks와 staged diff/수동 검토를 수행했다. GitGuardian 판정이나 전체 무유출 보증은 아니다.

## 남은 전환

AWS IAM native 인증 갱신 후 실제 source image/Flyway/schema와 데이터 범위를 확인해야 한다.
source writer·자동 배포 fence, DB/Redis 암호화 stream 이전, 행/sequence/권한 비교, core/game의 공개 기능
검증, DuckDNS 전환과 인증서·브라우저 재확인, 기존 GCE 예약 정리가 남아 있다. 새로운 실제 쓰기를 수락한
후에는 역방향 정합성 확인 없는 DNS rollback을 하지 않는다. AWS 서버·DB는 삭제하지 않는다.

상시 GKE 예약은 최종 전환과 복구 검증 후 활성화한다. 현재는 사용자 인증 대기 상태이며 서비스 이전
완료로 기록하지 않는다. 현황 수치는 [정제된 상태](summary.json)를 따른다.
