# AWS EC2 관측성 구축 명세

2026-11-27 작성. 기준 소스는 `develop`의 `44e81cd`다. 첫 목표는 API 오류와 지연, 예매 충돌, 대기열 정체, DB 연결 풀 포화를 Grafana에서 확인하고 수집 장애를 구분하는 것이다. AWS 격리 환경에서 검증했으며 실제 서비스의 상시 수집은 후속 단계다.

## 1. 기존 자산과 조사 결과

| 구분 | 확인한 내용 | 첫 단계에서 확인할 사항 |
| --- | --- | --- |
| 백엔드 | Actuator, Micrometer Prometheus registry, 예매·대기열 메트릭을 사용한다. [애플리케이션 설정](../backend/src/main/resources/application.yml), [메트릭 계약](OBSERVABILITY_SPEC.md#metric-contract) | AWS에서 사용하는 이미지와 프로필의 실제 series, label, histogram bucket |
| 대시보드 | Application SLI에 요청률·HTTP p95·5xx·예매·대기열 패널이 있다. [Application SLI](../observability/grafana/dashboards/application-sli.json) | HTTP p95 쿼리에 필요한 bucket 발행 설정은 소스에서 찾지 못했다. 정상 요청만 있을 때 5xx 분자가 빈 벡터가 될 수 있다. HikariCP 패널은 기존 부하 대시보드에서 재사용한다. |
| 수집과 규칙 | 기존 Compose는 Grafana, Prometheus와 로그 수집기·exporter를 함께 기동한다. 경보 규칙은 정의돼 있다. [Compose](../docker-compose.observability.yml), [경보 규칙](../observability/prometheus/alerts.yml) | AWS 전용 최소 구성을 만들고 Application SLI만 프로비저닝한다. 경보의 대기·발화·해제를 검증한다. |
| AWS 앱 경로 | EC2 배포기는 호스트 `127.0.0.1:8080`에서 health를 확인한다. 저장소의 일반 Compose는 8080을 호스트에 바인딩하며 데모 런북에 공개 규칙 정리 이력이 남아 있다. [EC2 배포기](../scripts/aws/deploy-ec2-release.py), [일반 Compose](../docker-compose.deploy.yml), [데모 런북](AWS_DEMO_RUNBOOK.md) | 실제 바인딩, SG, Caddy 경로, 배포 이미지·프로필을 읽기 전용으로 확인한다. |

## 2. 구성과 운영 경계

```text
격리 AWS 검증 VM
  합성 Actuator fixture / 검증용 백엔드 → Prometheus → Grafana
  운영자 브라우저 → SSM 포트 포워딩 → Grafana 호스트 loopback

실제 AWS 수집 후보
  앱 EC2의 전용 메트릭 경로 → 사설 TLS 연결 → 별도 관측 호스트의 Prometheus
```

- 검증 VM에서 스택과 synthetic fixture를 실행한 뒤, 동일 VM의 테스트용 백엔드 및 합성 PostgreSQL·Redis 데이터로 실제 메트릭 계약을 확인한다. 정상 요청은 읽기 API로 발생시키고 예매·대기열 검증에는 격리 데이터를 사용한다. 실제 서비스에는 부하를 보내지 않는다.
- Grafana는 `127.0.0.1:3000`에 바인딩한다. Grafana만 포트 바인딩을 위한 전용 bridge에 추가로 연결하고, Prometheus UI/API와 fixture는 내부 네트워크에 둔다. Grafana 익명 접근과 가입을 끄고 초기 자격 증명은 승인된 주입 경로에서 받는다. Grafana 접속은 기존 권한으로 SSM Session Manager 사용 가능 여부를 검증한다. [AWS Session Manager 포트 포워딩](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-sessions-start.html#sessions-start-port-forwarding) · [Docker 내부 네트워크의 포트 바인딩](https://github.com/moby/moby/discussions/53256)
- 실제 수집은 사설 TLS 전용 경로와 관측 호스트 SG만 소스로 허용하는 방안을 후보로 둔다. 정확히 `GET /actuator/prometheus`만 전달하는 접근 경계, TLS 검증, 정상 앱 요청 회귀와 운영 영향이 함께 확인돼야 한다. 현재 공개 edge와 8080을 수집 경로로 사용하지 않는다. 앱 호스트에 수집·저장·시각화 컨테이너를 추가하지 않는다. 실제 경로와 변경 범위는 읽기 점검 후 확정한다.
- 1차 검증용 초깃값은 30초 scrape/evaluation, 5초 scrape timeout, 24시간/256MB TSDB 보존이다. Prometheus는 256MiB·0.30 vCPU, Grafana는 192MiB·0.20 vCPU를 초기 컨테이너 상한으로 검증한다. 보존 크기 설정 외에 볼륨 여유와 WAL 포함 실제 사용량을 확인한다. 비용 상한·런타임·종료 시각은 VM 생성 전에 정한다. [Prometheus 저장소](https://prometheus.io/docs/prometheus/latest/storage/)
- 첫 단계는 메트릭과 Prometheus 내 경보 상태까지다. 알림 수신 채널, Loki 로그, OpenTelemetry trace, exporter 및 장기 보존은 수집 결과와 운영 요구를 바탕으로 후속 단계에서 정한다.

## 3. 수락 기준과 테스트 계획

### AWS 배포 계약

| ID | 수락 기준 | 테스트 |
| --- | --- | --- |
| OBS-17 | 앱 배포는 기존 이미지 쌍과 보존 검증을 사용한다. 관측성은 같은 develop 리비전의 앱 배포 성공과 전용 활성화 설정이 필요하다. 대상은 앱 EC2와 달라야 하며 서울 리전의 지정 역할만 사용한다. 오래된 리비전과 잘못된 대상은 SSM 호출 전에 거부한다. | `test_aws_observability_release.py`의 `test_obs_17_context`, `test_obs_17_workflow` |
| OBS-18 | 관측 호스트에 버전화한 설정을 전송하고, 비밀값과 사설 TLS 설정은 해당 호스트에서 주입한다. 사설 IPv4의 TCP 9443에 CA 검증을 강제한다. 앱 TLS edge는 `GET /actuator/prometheus`만 전달하고 공개 경로와 분리한다. Blackbox의 두 공개 HTTPS probe를 유지한다. | `test_obs_18_bundle_and_private_target`, `test_obs_18_edge`, AWS 격리 TLS fixture |
| OBS-19 | Compose 및 promtool 사전 검증 후 후보를 적용한다. Grafana DB, 사설 backend scrape, Blackbox 수집 및 공개 probe 결과 시계열을 확인한다. 실패하면 직전 릴리스로 복귀하고 첫 배포 실패 시 컨테이너만 내린다. named volume 및 검증된 리비전 표식을 보존하며, 앱 배포를 되돌리지 않는다. | `test_obs_19_activation`, `test_obs_19_ssm_result`, AWS 격리 적용/실패·복귀와 Prometheus 경보 규칙 테스트 |

아래 테스트는 앱 서버와 분리된 AWS 환경에서 실행한다. 합성 검증 스크립트는 `scripts/aws/observability/tests/smoke.py`에 둔다. 검증용 백엔드와 실제 앱 연결 테스트는 각각 별도로 판정한다.

| ID | 수락 기준 | 예정 테스트 |
| --- | --- | --- |
| OBS-01 | 최소 Compose에 Prometheus와 Grafana만 구성된다. 합성 Actuator가 200과 유효한 메트릭을 반환하면 두 번 연속 정상 scrape가 기록된다. 이후 timeout 또는 500이면 실패한 scrape부터 대상이 DOWN으로 표시되고, 복구 후 UP으로 돌아온다. | `test_aws_observability.py`의 `test_obs_01_minimal_compose`, 합성 검증의 `OBS-01` |
| OBS-02 | 실제 검증용 백엔드에 읽기 API 요청을 보내면 요청률과 유한한 HTTP p95를 조회할 수 있다. 정상 트래픽에 5xx series가 없어도 5xx는 0%로 표시된다. 무트래픽 구간은 오류율 0% 판정과 구분하고, 합성 정상·5xx 혼합 series에 대해서는 기대 비율을 계산한다. 격리 예매·대기열 시나리오 후 예매 성공·충돌, 대기·입장과 HikariCP active/max를 조회한다. | `test_aws_observability.py`의 `test_obs_02_application_dashboard`, 합성 검증의 `OBS-02`, `observability/aws/tests/queries.test.yml`의 `OBS-02 HTTP queries`, [검증용 백엔드 시나리오](../scripts/aws/observability/tests/backend.py) |
| OBS-03 | 규칙 검증에서 backend scrape 중단이 설정한 지속 시간을 채우면 발화하고 복구 시 해제된다. 5xx·DB pool·대기열 규칙은 정상·임계치 지속·회복을 대조한다. 대기열의 입장 series가 아직 없더라도 backlog 증가 조건을 검증하며, 수집 장애를 입장 0건으로 해석하지 않는다. | `observability/aws/tests/alerts.test.yml`의 `OBS-03 backend scrape down`, `OBS-03 application alerts` |
| OBS-04 | 지정 SSM 세션에서 Grafana 인증과 데이터소스 조회가 성공한다. 익명 대시보드 조회는 거절되고 Prometheus, Grafana, Actuator 메트릭은 공개 경로로 제공되지 않는다. 실제 적용 시 허용한 사설 요청만 성공하며 허용되지 않은 출발지와 다른 Actuator 경로는 거절된다. | `test_aws_observability.py`의 `test_obs_04_private_defaults`, 합성 검증의 `OBS-04`, SSM 및 실제 사설 경로 확인 |
| OBS-05 | 컨테이너 상한과 보존 기간·크기가 적용되고 검증 중 볼륨 여유를 확인한다. 도구 실패 시 관측 프로젝트만 중지할 수 있으며, 종료 후 검증 환경이 소유한 컨테이너·리소스 정리를 확인한다. 증거에는 합성 또는 허용된 집계값과 테스트별 상태만 기록한다. | `test_aws_observability.py`의 `test_obs_05_resource_limits`, 합성 검증의 `OBS-05`, 검증 VM 종료 확인 |

규칙과 합성 PromQL 케이스는 [promtool 규칙 테스트](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)로 실행한다. 현재 메트릭 계약의 누락이 확인되면 해당 SLI의 테스트부터 작성한다. 백엔드 애플리케이션 코드 변경이 필요할 경우 [테스트 정책](TEST_POLICY.md)과 [독립 커버리지 검증](BACKEND_TEST_COVERAGE.md#독립-검증-에이전트)을 적용한다.

## 4. 진행 순서와 완료 근거

1. 명세를 먼저 커밋하고, OBS-01~05의 구성·쿼리·규칙에 대한 실패 테스트를 작성한다. 검증 실행의 승인 범위와 소스·이미지 버전을 기록한다.
2. AWS 검증 환경에서 실패를 확인한 뒤 최소 Compose와 프로비저닝을 구현한다. 같은 환경에서 성공·장애·복구·정리를 재검증한다.
3. 실제 적용 전 승인된 읽기 점검에서 현재 앱의 네트워크·Actuator 노출·배포 소스와 대상 SG를 확인한다. 수집 경로, 예상 비용, 앱 영향과 되돌리는 절차를 확정한다. 사설 경로를 검증할 수 없으면 격리 검증 상태를 기록한다.
4. 실제 연결은 별도 승인 범위에서 진행한다. 적용 후 scrape 성공, 공개 차단, 기존 앱의 health와 읽기 경로를 확인한다. 문제가 생기면 수집을 중지하고 이번에 추가한 전용 경로만 되돌린 뒤 다시 확인한다.

증거에는 소스 SHA와 이미지 digest, 실행 환경·시각, 테스트 ID별 판정, scrape·패널·경보 확인 결과와 정리 결과를 기록한다. 실제 서비스의 메트릭 원문·자격 증명·응답 본문은 [보안 규칙](../SECURITY.md)에 따라 보관하지 않는다.

## 5. 구현과 검증 상태

- [격리 AWS Compose](../observability/aws/compose.json)는 `backend:8080`의 Actuator를 대상으로 한다. [합성 검증 실행](../observability/README.md#aws-ec2-격리-검증)에서만 사용하는 기본 수집 경로다.
- Application SLI와 5xx 경보는 같은 5분 recording rule을 사용한다. 정상 트래픽에 5xx series가 없으면 0을 반환하고, 요청 증가가 없는 구간에는 값을 내보내지 않는다. 대기열 backlog 규칙은 대기열 gauge와 건강한 대상의 scrape를 함께 확인한다.
- 정적 구성 검사 4개를 구현 전후로 실행했다. 구현 전에는 최소 Compose 누락 3건과 5xx 패널 기준 불일치 1건, 구현 후에는 4건 모두 통과했다. Compose 선언을 렌더링했다.
- AWS 재로그인 후 라이브 읽기 점검을 완료했다. 승인된 AWS 임시 VM에서 promtool, 합성 smoke, 검증용 백엔드 실측을 통과했다. 운영자 Windows에서의 SSM 포트 포워딩과 실제 서비스의 사설 수집·배포는 대기 중이다.

### 라이브 EC2 읽기 점검

배포와 운영자 검증 절차는 [AWS 배포 실행 순서](#aws-배포-실행-순서)를 따른다.

2026-11-27, 프로젝트 AWS 계정 및 서울 리전에서 앱 EC2를 조회했다. 이 리전에서 가동 중이거나 중지된 EC2는 기존 앱 서버 1대였고, 해당 인스턴스는 SSM Online이었다.

| 확인 항목 | 관측 결과 |
| --- | --- |
| 배포 백엔드 | 이미지 revision `44e81cdd5729897350dbf4ae636dc95f3a508e6e`, digest `sha256:df56dda883cbf6dc2b7af4f9daedf214928bd5d64362161a81449dcc29f3f248`. 실행 프로필은 검사 허용 목록으로 식별되지 않았다. |
| 앱 호스트 수집 경계 | 백엔드 8080 포트가 loopback 외 주소에 바인딩됐다. 앱의 SG 규칙에서 3000·5173·8080·9090에 대해 전체 인터넷을 허용하는 규칙은 없었다. 공개 HTTPS에서 공연 조회는 200, `/actuator/prometheus`는 404였다. |
| 호스트 내부 Actuator | `127.0.0.1:8080/actuator/prometheus`가 200을 반환했다. HTTP 요청 카운터, 대기 인원 gauge, HikariCP active/max를 확인했다. 해당 표본에는 HTTP histogram bucket, 예매 성공·충돌 카운터, 대기열 입장 카운터가 없었다. |

예매·입장 카운터는 첫 이벤트에 등록되는 [계측 코드](../backend/src/main/java/com/ticketing/backend/global/observability/TicketingMetrics.java)를 사용하므로 표본의 부재만으로 계측 실패를 판정하지 않는다. HTTP p95는 현재 표본으로 계산할 수 있어야 하는 수락 기준을 충족하지 않았다. 격리 환경에서 같은 이미지의 bucket 부재를 재현하고, 필요한 경우 검증 범위에서 HTTP histogram을 켠 뒤 series 수와 p95를 확인한다.

첫 SSM 프로브는 컨테이너의 `printenv` 실행 단계에서 실패했다. 두 번째 프로브는 컨테이너 설정의 허용 필드와 Actuator 메트릭 이름 존재 여부만 반환했다. 원본 메트릭·응답 본문을 보관하지 않았으며 앱·네트워크 설정과 데이터는 변경하지 않았다.

### AWS 격리 검증

- 사용자 승인 범위의 서울 리전 `c7i-flex.large` 1대와 암호화된 gp3 25GB를 사용했다. 기존 인스턴스 프로필과 기본 VPC를 재사용했다. Docker 29.1.3, Compose 2.40.3에서 실행했다.
- 기준 소스 `4dcea5061493ed2c77865fc1ed6f0e79ff63188e`의 필요한 파일만 Git archive로 전송하고 SHA-256을 대조했다. 후속 수정 런은 변경 파일 해시를 확인했다.
- Prometheus 2.55.1의 promtool은 처음에 `fuzzy_compare` 설정을 거부했다. 규칙의 기대 비율을 정확히 비교할 수 있는 합성 입력으로 수정했다. 기존 규칙의 red는 HTTP 오류율 recording rule과 대기열 경보 단언 2건에서 확인했고, 수정 규칙의 쿼리·경보 테스트가 통과했다.
- 최초 smoke는 서비스 기동 중 연결이 종료돼 실패했다. 연결 재시도 후 합성 메트릭 포맷 오류를 수정했다. 최종 실행에서 두 번 이상의 정상 scrape, timeout과 HTTP 500 각각의 DOWN→UP, 합성 SLI, Grafana loopback과 익명 조회 거부·인증된 데이터소스 사용, Compose 소유 리소스 정리를 통과했다. 실행한 smoke 스크립트의 SHA-256은 `587d5259b877ec00db419159c0c11a59489cdda4c90894d41577066c24d8234b`다.
- 검증 도구의 이미지 digest는 Prometheus `sha256:2659f4c2ebb718e7695cb9b25ffa7d6be64db013daba13e05c875451cf51b0d3`, Grafana `sha256:b5b59bfc7561634c2d7b136c4543d702ebcc94a3da477f21ff26f89ffd4214fa`였다.
- [검증용 백엔드 시나리오](../scripts/aws/observability/tests/backend.py)는 위 라이브 이미지와 같은 digest를 사용했다. 별도 PostgreSQL, Redis와 합성 공연·계정으로 예매 성공, 같은 좌석 예매 충돌 409, 대기열 입장과 HikariCP 메트릭을 확인했다.
- 기본 설정에서는 HTTP 요청 카운터만 관측됐으며 `management.metrics.distribution.percentiles-histogram.http.server.requests`를 활성화한 뒤 bucket이 발행됐다. Prometheus에서 격리된 공연 조회 요청의 p95 **51.127ms**를 계산했다. 이 값은 histogram과 쿼리 동작 검증에 사용했다. 백엔드 검증 스크립트의 실행 소스 SHA-256은 `6c8b8df88951fee10848234ec09a08f8cbba8fff81084d1a6d3fe75c7ddb3a1e`다.
- SSM Run Command로 원격 작업을 실행했다. Windows Session Manager 플러그인은 로컬에서 사용할 수 없었고 자동 정책이 패키지 압축 해제 명령을 차단했다. Grafana의 검증 VM loopback 접속까지 확인했으며 Windows에서 터널을 통한 로그인과 실제 사설 수집은 미실행이다. 기존 서비스의 공연 조회 200, 공개 Actuator 404를 다시 확인했다.
- 시작 후 14.5분 안에 임시 인스턴스의 `terminated` 상태를 확인했다. 소유 gp3 볼륨은 `InvalidVolume.NotFound`로 확인했다.

### AWS 배포 실행 순서

1. [develop 앱 배포](AWS_DEVELOP_CI_SPEC.md)에서 테스트, 이미지 게시, 정확한 두 digest 적용, DB/Redis 보존을 확인한다. OBS-02 HTTP p95를 위해 앱 배포가 `TICKETING_HTTP_HISTOGRAM_ENABLED=true`를 Spring 설정에 전달한다. 다른 실행 경로의 기본값은 false다. `test_obs_02_aws_enables_http_histogram`으로 두 설정의 연결을 검사한다. AWS 적용 후 공개 읽기 요청과 정상 scrape를 기다려 bucket과 유한한 p95 값을 확인한다.
2. 앱으로 라우팅할 수 있는 별도 SSM 관리 EC2를 준비한다. 앱 SG의 TCP 9443 인바운드는 관측 호스트 SG만 허용한다. 관측 호스트의 Grafana·Prometheus 인바운드는 닫고 이미지 pull, SSM 및 두 공개 HTTPS probe에 필요한 egress를 확인한다.
3. 앱 EC2의 한 디렉터리에 [Caddy 구성](../observability/aws/metrics.Caddyfile)과 [별도 Compose](../observability/aws/compose.metrics-edge.json)를 배치한다. `CADDY_METRICS_IMAGE`에는 검토한 공식 Caddy 이미지 digest, `METRICS_PRIVATE_IP`에는 앱 사설 IPv4, `METRICS_TLS_DIRECTORY`에는 해당 IPv4가 SAN인 인증서 `tls.crt`와 root만 읽는 `tls.key`의 디렉터리를 지정한다. 승인 후 `docker compose -f compose.metrics-edge.json run --rm --no-deps metrics-edge caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile`와 `docker compose -f compose.metrics-edge.json up -d`를 실행한다. 관측 호스트의 신뢰 CA로 GET 성공, POST와 다른 경로의 404, 허용되지 않은 출발지 차단, 공개 API 200과 공개 Actuator 404를 확인한다.
4. 관측 EC2의 root 관리 디렉터리 `/opt/virtual_room/observability`에 `backend-ip`(앱 사설 IPv4 한 줄), `backend-ca.pem`(인증서 발급 CA), `.env`(승인된 경로로 주입한 `GRAFANA_ADMIN_PASSWORD`, root 소유 및 0600)를 준비한다. 이 디렉터리는 root 소유로 두고 group/other 쓰기를 차단한다.
5. 기존 [develop OIDC 신뢰 정책](../infra/aws/iam/develop-deploy-trust.json)과 [관측성 권한 예제](../infra/aws/iam/observability-deploy-permissions.example.json)로 관측 EC2 한 대 전용 `ticketing-aws-observability-deploy` 역할을 승인 후 준비한다. GitHub의 `AWS_OBSERVABILITY_DEPLOY_ROLE_ARN`, `AWS_OBSERVABILITY_INSTANCE_ID`를 지정한 뒤 `AWS_OBSERVABILITY_DEPLOY_ENABLED=true`를 설정한다. 앱 배포 성공 후 관측 EC2의 SSM 명령에서 release source와 PASS를 확인한다.
6. `AWS-StartPortForwardingSession`으로 관측 EC2의 3000을 로컬에 연결한다. Grafana 인증, 데이터소스와 대시보드 4개, 사설 수집, probe 결과 및 경보를 확인한다. 실패 시 workflow는 직전 관측성 릴리스를 복귀한다. 앱 TLS edge를 복귀해야 하면 별도 Compose의 `down`을 사용한다.

배포 경로는 사설 수집, 대시보드와 Prometheus 경보 규칙을 포함한다. 외부 알림 전달, AWS 상시 관측 호스트 및 운영자 SSM 터널은 별도 확인 항목이다.

[격리 배포 검증기](../scripts/aws/observability/tests/verify-release.py)는 승인된 임시 EC2의 깨끗한 checkout에서 root로 실행한다. Docker Compose·Git·OpenSSL을 준비하고 `--disposable-ec2-private-ip`와 `--caddy-image`에 그 EC2의 사설 IPv4와 승인된 Caddy digest를 지정한다. 검증기는 합성 메트릭, 사설 TLS 경계, Prometheus 규칙, 같은 SSM 페이로드의 정상 배포와 신뢰되지 않은 CA로 인한 실패·복귀를 확인한다. 이 검증에서 실행한 관측 컨테이너와 임시 볼륨은 EC2 종료 및 루트 볼륨 삭제로 정리한다. 전용 운영 호스트와 앱 EC2 간 SG, 운영자 터널 및 실제 이벤트는 별도로 확인한다.

검증에 필요한 추적 파일만 `git archive`로 전송하는 경우 내보내기에 사용한 전체 커밋 SHA를 `--source-revision`에 지정한다. 기본 실행은 checkout의 HEAD와 작업 디렉터리를 검사한다.

### AWS 배포 경로 격리 검증

2026-11-28 서울 리전의 임시 EC2에서 소스 `88c332f7084586b6612638ddaab80f8ae171ab1d`를 검증했다. 첫 실행에서는 Caddy 기본 순서가 404 응답을 먼저 적용해 정상 메트릭 요청이 실패했다. 명시적인 `route` 순서를 적용한 뒤 같은 조건에서 다시 실행했다.

| 검증 항목 | 결과 |
| --- | --- |
| 앱 측 TLS 경계 | 신뢰하는 CA로 사설 `GET /actuator/prometheus` 200, POST와 `/actuator/health` 404 |
| 관측성 릴리스 | SSM 테스트 페이로드, Compose와 promtool 설정·규칙 검사, Grafana DB 상태, 합성 백엔드 scrape, 공개 probe 2개 수집 PASS |
| TLS 실패와 복귀 | 다른 CA를 주입한 후보 실패, 이전 설정 재적용과 준비 상태 재검증, `current` 표식과 이전 Prometheus 설정 마운트 확인 |
| 실제 서비스 읽기 점검 | 공개 공연 목록 200, 공개 Actuator 404 |
| 정리 | 임시 EC2 `terminated`, 암호화한 gp3 25GB 루트 볼륨 `InvalidVolume.NotFound` 확인 |

사설 TLS는 한 검증 호스트 안에서 합성 백엔드로 확인했다. 운영 연결에는 전용 관측 호스트와 앱 사이의 보안 그룹, 운영자 SSM 포트 포워딩, 실제 이벤트 계측 및 HTTP histogram 검증이 남아 있다.

### AWS 실제 서비스 연결

2026-11-29, 앱과 같은 VPC의 전용 관측 EC2(`t3.small`, 암호화한 gp3 25GB)를 연결했다. 관측 호스트 보안 그룹에 인바운드 규칙이 없으며, 앱의 TCP 9443 인바운드는 관측 호스트 보안 그룹으로 제한했다. 관측 호스트에서 서명 검증을 활성화한 채 GET 메트릭 200, POST 및 Actuator health 404를 확인했다. 공개 공연 목록 200, 공개 Actuator 404, 공개 TCP 9443 연결 불가도 확인했다.

실제 Grafana에서 인증 후 대시보드 4개, 백엔드 수집 상태, HTTP 요청 카운터, DB 연결 풀, 대기열 대기 인원, 공개 HTTPS 점검 2개 정상 결과를 확인했다. 익명 대시보드 조회는 거절됐다. 사용자 쓰기 트래픽을 인위적으로 만들지 않았다.

[develop 자동 배포](https://github.com/daven-park/virtual_room_test/actions/runs/46157987415)에서 리비전 `26d36f7`의 앱과 관측성 job 모두 성공했다. 배포 후 대시보드와 실제 수집을 재확인했고, 공연 목록 API의 HTTP 요청 histogram bucket 시계열 69개와 p95 83.79ms를 한 시점의 운영 표본으로 확인했다.

운영자는 [Session Manager 포트 포워딩](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-sessions-start.html#sessions-start-port-forwarding)으로 관측 인스턴스의 3000을 로컬 3300으로 연결한다. Windows CLI에는 [Session Manager 플러그인](https://docs.aws.amazon.com/systems-manager/latest/userguide/install-plugin-windows.html)이 필요하다.

```powershell
aws ssm start-session --profile buschanny --region ap-northeast-2 --target i-0af2351a19e71509c --document-name AWS-StartPortForwardingSession --parameters 'portNumber=3000,localPortNumber=3300'
```

터널 실행 뒤 `http://127.0.0.1:3300/d/virtual-room-application-sli`로 접속한다. 초기 `admin` 암호는 관측 호스트의 root 전용 `/opt/virtual_room/observability/.env`에 있다.
현재 작업 PC에는 플러그인이 없어 Windows 터널 자체는 실행하지 않았다. Grafana 인증과 수집 판정은 관측 EC2의 loopback에서 확인했다.

## 6. 현재 기능 관측성 개편안

### 알림·업무 이상·관측 호스트

| ID | 수락 기준 | 검증 |
| --- | --- | --- |
| OBS-20 | Prometheus 경보를 사설 Alertmanager로 전달한다. AWS SNS 등록 시 firing과 resolved를 모두 발행한다. 승인된 수신처만 등록한다. 합성 알림은 운영 주제와 분리한다. | `test_aws_reliability.py`의 전달 설정 검사, AWS 격리 발화·복구 수신 |
| OBS-21 | 실제 WAITING→READY 성공 시에만 기존 세션 생성 시각부터 대기시간을 기록한다. 누락·손상·미래 시각은 표본에서 제외해도 입장 결과와 SSE에는 영향이 없다. 허용 목록 외 라벨을 사용하지 않는다. 스케줄러 비활성 시 침묵하고 마지막 성공이 90초 이상 없으면 정상 scrape에서 알린다. 대기시간 p95는 15분 내 5개 이상 표본에서 300초 초과가 지속되면 알린다. | `TicketingMetricsTest`, `QueueLifecycleIntegrationTest`, `alerts.test.yml` |
| OBS-22 | 한 SQL 스냅샷에서 SOLD 좌석과 CONFIRMED 예약의 좌석별 불일치를 집계한다. 취소 이력은 제외하고 값과 마지막 성공 시각만 공개한다. 읽기 전용 제한 시간과 전용 스케줄러를 쓴다. 불일치가 두 실행 이상 지속되거나 검사가 멈추면 알린다. | `BookingApiIntegrationTest`, `TicketingMetricsTest`, `alerts.test.yml` |
| OBS-23 | CloudWatch가 관측 EC2 상태, 1분마다 별도 호스트 프로세스가 발행하는 Grafana·Prometheus 상태 및 루트 디스크 사용량을 감시한다. 프로그램이나 호스트 중단으로 상태가 누락돼도 알린다. 디스크 85% 초과와 데몬 중단을 격리 데이터로 검증하고 정상 복귀 시 SNS 복구 알림을 확인한다. | `test_aws_reliability.py`, AWS 임시 EC2의 CloudWatch 상태 전이 |

#### 운영 구성

- Alertmanager는 사설 Compose 네트워크에서 Prometheus 경보를 받는다. 승인한 SNS 주제와 이메일 구독은 AWS에서 관리한다. 해제 알림을 발송하며 반복 간격은 4시간이다. 인스턴스 역할에는 지정 주제의 `sns:Publish`와 `Ticketing/Observability`의 `cloudwatch:PutMetricData`를 추가하고 Parameter Store 읽기를 차단한다. 호스트의 [메타데이터 필터](../observability/aws/alertmanager-imds.sh)는 전용 Alertmanager bridge만 컨테이너의 IMDSv2에 접근하게 한다.
- 대기 시간은 Redis에서 성공한 입장 전이만 기록한다. 기존 생성 시각을 사용하며, 미래·손상·누락 또는 하루 초과 표본은 제외한다. 판매 좌석 검사는 60초 간격의 읽기 전용 SQL로 확정 예약과의 양방향 불일치를 센다. 대기열·예매 대시보드에 실제 p95, 스케줄러 마지막 성공 경과, 좌석 불일치를 표시한다.
- [호스트 타이머](../observability/aws/host-health.timer)와 [발행기](../scripts/aws/observability/cloudwatch-health.py)는 Prometheus에 의존하지 않는다. CloudWatch에는 EC2 상태 검사, `StackReady`, 루트 디스크 사용량의 세 알람을 둔다. 스택 준비는 Grafana DB health와 Prometheus·Alertmanager 준비 응답을 함께 검사한다. 신규 설치 시 정상 표본이 세 개 이상 수집된 뒤 알람을 생성한다. 스택 측정 누락도 경보로 처리하므로 첫 표본 전에 알람을 만들면 초기 발화가 발생할 수 있다.

#### AWS 격리 검증 근거

- 검증 전 `530658b`는 새 Java 테스트가 구현을 찾지 못해 컴파일에 실패했다. 최종 소스 `27d7d5e`에서 백엔드 테스트 456개가 모두 통과했고 건너뜀은 0개였다. 독립 검증에서 AWS·CI Java 소스, 운영 측정 클래스 162개와 JaCoCo의 측정 클래스 집합을 대조했다. 변경 줄 48/48과 분기 8/8을 확인했다. 전체 백엔드 줄 94.29%, 분기 87.78%이며 기준선 검사를 통과했다. [동일 PR 리비전 CI](https://github.com/daven-park/virtual_room_test/actions/runs/46207988632)
- AWS 격리 Prometheus와 Alertmanager에서 합성 경보 발화·복구, promtool 규칙, 갱신한 Compose 릴리스와 잘못된 CA 롤백을 확인했다. Alertmanager 중단과 시작에 독립 감시기가 반응했다.
- CloudWatch에서 격리 스택 장애와 디스크 초과의 `ALARM` 및 `OK`가 SNS를 거쳐 격리 SQS에서 수신됐다. watchdog 데이터가 없는 별도 시계열도 `ALARM`에 들어갔고 정상 표본을 넣은 뒤 `OK`로 돌아왔다. 검증용 알람·주제·큐와 임시 EC2·루트 볼륨을 정리했다.

#### AWS 실제 적용 결과

2026-11-29 [develop 앱·관측성 자동 배포](https://github.com/daven-park/virtual_room_test/actions/runs/46208400490)에서 `ea2d189`의 두 배포 job이 모두 성공했다. 공개 공연 목록은 200, 공개 Actuator는 404였다.

- 운영 Alertmanager가 테스트로 표시한 발화와 해제 알림을 SNS로 발행했다. 같은 운영 주제의 임시 SQS 구독에서 두 메시지를 확인하고 구독과 큐를 삭제했다. 승인된 이메일의 구독은 확인 상태였다. 받은편지함 조회는 검증 범위에 포함하지 않았다.
- Grafana에서 백엔드·Alertmanager가 UP이고 새 패널 세 개와 최근 정상 스케줄러·좌석 검사 표본을 확인했다. 좌석 불일치 0건, 실제 대기시간 histogram 108개 시계열과 입장 표본 0개였다. 운영 표본이 쌓이면 대기시간 p95가 표시된다.
- CloudWatch에서 운영 알람 3개가 모두 `OK`였다. 스택 준비 1, 루트 디스크 사용률 12.87%를 확인했다. 신규 스택 알람은 처음에 표본 부족으로 발화했고 정상 표본이 쌓인 뒤 `OK`로 복귀했다.

2026-11-27 기획 초안. 원격 `develop` 최신 커밋 `44e81cd`의 백엔드 컨트롤러, 프런트 라우트와 기능 플래그, AWS 빌드 선언을 현재 대시보드 및 규칙과 대조했다. 위 AWS 검증은 수집 도구와 기존 표본에 대한 결과다. 아래 기능별 계측·경보·대시보드·상시 수집은 개편안의 구현 범위다.

### 기능과 지표

| 영역 | 현재 구현과 관측 공백 | 개편 후 관측 |
| --- | --- | --- |
| 인증·계정 | 가입·로그인·갱신·로그아웃과 내 정보 조회·수정이 구현됐다. 로그인 동시 실행 제한이 있으며 기존 패널은 인증을 따로 표시하지 않는다. [인증](services/auth.md) · [사용자](services/user.md) | 각 API 요청량·p95·상태와 로그인 제한 횟수를 표시한다. 입력 오류·인증 거절·제한과 서버 오류를 구분한다. |
| 공연·관리자 | 목록·상세·좌석·가용 여부와 관리자 공연 등록·수정·삭제가 구현됐다. 관리자 대기열 대시보드 플래그는 AWS 빌드에서 꺼져 있다. [공연](services/concert.md) · [AWS 이미지 워크플로](../.github/workflows/aws-images.yml) | 읽기와 관리자 쓰기를 나누고, 좌석·가용 여부 조회와 등록·수정·삭제 결과를 표시한다. 빈 목록은 정상 응답, 권한 거절은 예상 분기로 분류한다. 관리자 쓰기는 격리 환경에서 검증한다. |
| 대기열·예매 | 생성·재사용·탭 교체·인계·SSE·snapshot·토큰 발급과 예매·취소가 구현됐다. 기존 패널은 대기 인원·입장·예매 성공과 충돌 중심이다. [대기열](services/queue.md) · [예매](services/booking.md) · [기존 계측](../backend/src/main/java/com/ticketing/backend/global/observability/TicketingMetrics.java) | 기존 진입 경합·토큰 판정·만료·교체·인계·예매 시도·오류·취소 카운터를 패널에 연결한다. 스케줄러 마지막 정상 tick과 SSE 첫 상태 수신·snapshot 복구를 관측한다. SSE 연결 지속 시간은 짧은 API p95에서 분리한다. |
| 티켓팅 연습 게임 | 브라우저에서 익명 연습·챌린지·로컬 기록이 동작한다. 인증 기록 제출·내 기록과 공개 랭킹 API가 구현됐다. 전용 패널은 없다. [연습 게임](services/practice.md) | 제출 성공·검증 실패·제출 제한 429·서버 오류와 내 기록·랭킹 API의 요청량·p95·오류를 분리한다. 익명 플레이·로컬 저장은 합성 브라우저로, 로그인 후 명시적 업로드·랭킹은 격리 브라우저와 실제 백엔드로 검증한다. |
| 외부 공연 | 출처별 스케줄러·DB 동기화·목록 GET·프런트 조회가 구현됐다. 수집 결과를 로그에 남긴다. 기본 수집 OFF, AWS 조회 UI OFF다. [수집 명세](CONCERT_AGGREGATOR_SPEC.md) · [수집 서비스](../backend/src/main/java/com/ticketing/backend/domain/aggregator/service/ConcertAggregationService.java) | 조회 API와 수집 작업을 분리한다. 출처별 활성 여부·실행 결과·소요시간·마지막 성공 시각·수집/삽입/갱신 수를 표시한다. 빈 응답·수집 오류·저장 오류·잠금 건너뜀·비활성을 구분한다. 검증에는 fixture 응답만 사용하고 실제 출처 활성화는 기존 수집 명세를 따른다. |
| 준비 화면·학습용 결제 | 문의는 프런트와 백엔드 엔티티 단계이며 운영 API가 없다. 관리자 대기열은 준비 화면 상태이고, 찜도 구현 전이다. 결제는 예매 UX의 학습용 단계다. [문의](services/inquiry.md) · [관리자](services/admin.md) · [찜](services/wishlist.md) · [프런트 라우트](../frontend/src/main.tsx) | 준비 화면과 비활성 플래그를 배포 후 점검한다. 결제 화면과 예매 확정은 브라우저 시나리오로 확인한다. API나 실제 결제 연동이 구현되면 지표를 추가한다. |

### 화면과 경보 설계

- **서비스 개요**에는 공개 목록과 앱 진입 상태, 백엔드 scrape, 기능별 API 요청량·5xx·p95, PostgreSQL 풀·Redis 오류, 배포 revision과 수집 시각을 배치한다. 기존 Application SLI UID를 유지하고 예매·게임·외부 공연 상세 화면으로 연결한다. 공용 HTTP 지표는 고정 라우트 템플릿으로 매핑하고, 격리에서 검증한 histogram은 짧은 API의 허용 목록에 적용한다.
- **예매·대기열**은 진입, 대기, 준비, 토큰 발급, 예매 확정·취소를 시간축에 표시한다. 비율은 동일 관측 창의 이벤트를 비교한다. 대기 인원은 기존 공연별 gauge를 재사용한다. target 전체 입장 카운터는 target 수준의 정체 판정에 사용하며 공연별 경보는 같은 범위의 입장 신호를 먼저 정의한다.
- **연습·외부 공연**은 API 상태와 브라우저 동작 또는 백그라운드 작업을 분리한다. 수집과 화면의 플래그 상태를 각각 표시한다. 유효하게 활성화된 출처에만 첫 실행·갱신 지연을 평가하고, 첫 실행 유예는 다음 예정 실행과 허용 지연으로 계산한다. 잠금 건너뜀은 별도 이벤트이며 마지막 성공 시각을 갱신하지 않는다.
- **합성 브라우저**는 배포 전 격리 검증에서 단계별 실패 구간과 결과만 기록한다. 실제 연결 후에는 공개 페이지 진입·목록 조회 같은 읽기 동작을 가볍게 주기 점검하는 방안을 검토한다. 계정 생성·예매·게임 기록 쓰기 시나리오는 격리 데이터에서 실행한다.
- **경보**는 수집 중단, 공개 읽기 경로 장애, 최소 표본을 넘는 핵심 API의 지속 5xx, 대기열 정체, 활성 수집 출처 갱신 지연을 후보로 둔다. 인증 거절·429·예매 충돌·일회성 수집 실패는 초기에는 추세를 본다. 무트래픽·수집 중단·기능 OFF·실패를 서로 다른 상태로 표시한다. 임계치와 수신 채널은 AWS 기준선을 확인한 뒤 정한다.
- **원인 추적**은 기능과 고정 실패 분류가 담긴 구조화 로그부터 시작한다. API와 내부 Redis·PostgreSQL 호출을 연결할 필요가 생기면 제한 표본 OpenTelemetry를 별도 검증한다. 외부 URL·응답·SQL·인증 헤더·쿼리 문자열은 수집하지 않는다. 기존 GCP 로컬 Loki·Promtail 및 Phase 7 진단 결과는 보존한다.

### 구현 순서와 수락 기준

| 순서 | ID | 확인할 결과와 예정 테스트 |
| --- | --- | --- |
| 1 | OBS-06 | 서로 다른 실제 ID를 같은 API에 요청해도 URI label 집합이 늘지 않는다. 요청이 있는 짧은 API의 p95는 유한하고 SSE·Actuator는 해당 패널에서 제외된다. `HttpObservabilityIntegrationTest#obs06BoundedRoutesAndHistogram`, `observability/aws/tests/queries.test.yml`의 `OBS-06`. |
| 1 | OBS-07 | 로그인 성공·거절·429·5xx와 공연 읽기·관리자 쓰기·비인가 쓰기를 구분한다. `AuthApiIntegrationTest#obs07LoginOutcomes`, `ConcertApiIntegrationTest#obs07ReadAndAdminWriteOutcomes`, `UserApiIntegrationTest#obs07AccountReadAndUpdate`. |
| 1 | OBS-08 | 정상 진입·인계·토큰·예매 성공과 취소, 좌석 충돌과 진입 경합을 식별한다. 수집 중단·정상 유휴·입장 정체·scheduler tick 실패를 구분한다. `QueueLifecycleIntegrationTest#obs08QueueOutcomes`, `BookingApiIntegrationTest#obs08CommittedBookingOutcomes`, `alerts.test.yml`의 `OBS-08`. |
| 2 | OBS-09 | 제출 201·검증 실패·429를 나누고 트랜잭션 완료 후에 성공을 집계한다. 내 기록·랭킹 오류를 별도 표시한다. `PracticeIntegrationTest#obs09RecordAndRankingSignals`. |
| 2 | OBS-10 | fixture로 정상·빈 응답·수집 오류·저장 실패를 대조한다. 성공일 때만 마지막 성공 시각이 갱신된다. 비활성 상태와 단발 잠금 건너뜀은 경보를 울리지 않으며, 활성 출처에서 허용 시간이 지난 경우는 감지한다. `ConcertAggregationServiceTest#obs10RunOutcomes`, `ConcertAggregationSchedulerTest#obs10DisabledAndLockedSources`, `alerts.test.yml`의 `OBS-10`. |
| 3 | OBS-11 | SSE 중단 후 snapshot 복구, 예매 단계·취소, 익명 연습·로컬 기록, 로그인 후 기록 제출·랭킹을 확인한다. 외부 공연의 OFF·정상·오류 화면은 fixture로 확인한다. `frontend/e2e/booking-room-queue.spec.ts`, `practice-game.spec.ts`, `practice-live.spec.ts`, `external-concerts.spec.ts`의 `OBS-11`. |
| 4 | OBS-12 | 실제 적용 전후 사설 TLS·SG, SSM을 통한 Grafana 접근, 공개 목록과 Actuator 차단, 알림 발화·해제 및 롤백을 검증한다. `test_aws_observability.py`의 `test_obs_12_private_rollout`, [AWS 적용 순서](#4-진행-순서와-완료-근거). |

신규 label은 고정 route·operation·outcome·source 등 코드가 허용한 값만 사용한다. 기존 공연 ID는 신규 라벨로 확산하지 않고 활성 공연 기준 series 수와 메모리를 격리 실행에서 측정한다. 사용자·좌석·세션 식별자, 검색어·원문 예외·기록 점수와 결제 입력값은 내보내지 않는다. 테스트는 쿼리 결과와 실제 발행 series, 트랜잭션 실패 시 성공 카운터가 늘지 않는지, 기존 동작과 카디널리티가 유지되는지를 확인한다. [보안 기준](../SECURITY.md) · [테스트 정책](TEST_POLICY.md)

초기 브라우저 관측의 기본안은 반복 가능한 합성 검증이다. 실제 사용자 환경의 JS 오류나 성능이 필요하면 수집 목적·허용 필드·표본·보존을 정한 뒤 RUM 도입을 별도 검토한다. 이번 기획에서는 코드, 플래그, AWS 리소스와 알림 채널을 적용하지 않았다.

### 대시보드 구현 범위

[AWS Compose](../observability/aws/compose.json)와 기존 파일 프로비저닝으로 Application SLI와 예매·대기열, 티켓팅 연습 게임, 외부 공연 대시보드를 가져온다. 서비스 개요에 인증·계정, 공연 읽기와 관리자 쓰기, 로그인 429, 백엔드 수집 상태를 추가했고 HTTP p95에서 대기열 SSE를 제외했다. 기존 Application SLI UID를 유지해 상세 대시보드로 이동할 수 있다.

로컬 Grafana 12.0.2에서 대시보드 4개와 패널 31개의 프로비저닝, 서비스 개요에서 연습 게임 화면으로 이동하는 동작, Prometheus 패널 쿼리 43개의 성공 응답을 확인했다. 로컬 확인용 Grafana는 loopback에만 바인딩한 읽기 전용 뷰어다. 애플리케이션 연결 전에는 기능별 요청·지연·업무 지표가 비어 있을 수 있다. 저장소의 AWS 구성은 Grafana 인증을 요구한다.

이번 변경은 이미 발행되는 HTTP·예매·대기열 메트릭을 사용한다. 배포된 백엔드에서 HTTP histogram을 활성화하는 작업, 스케줄러·수집 출처 업무 지표, 브라우저 관측·신규 경보, 실제 사설 수집 적용은 위 수락 기준에 따라 계속 진행한다.

### 서비스 개요 요약 패널

**OBS-13**. 기존 서비스 개요의 맨 위에 실제 Prometheus 지표로 다음 요약을 제공한다. 시계열은 아래에 유지해 추이를 확인할 수 있게 한다.

| 패널 | Grafana 유형 | 값 |
| --- | --- | --- |
| 백엔드 수집 상태 | Stat | 현재 scrape의 UP/DOWN |
| API 2xx 응답률 | Gauge | 선택 시간 범위의 2xx ÷ 전체 API 응답 × 100. 요청이 없으면 데이터 없음 |
| API p95 | Stat | 선택 시간 범위의 HTTP histogram. Actuator와 대기열 SSE 제외 |
| DB 연결 풀 사용률 | Gauge | 현재 HikariCP active ÷ max × 100 |
| 예매 처리 결과 | Donut | 현재 백엔드 시작 이후 관측된 확정·좌석 충돌·서비스 오류의 구성. 후속 취소는 합계에서 제외 |
| 현재 대기열 | Stat | 대기 인원과 READY 세션의 현재값 |

`test_aws_observability.py#test_obs_13_overview_summary_types_and_boundaries`에서 패널 유형·쿼리·표시 위치를 확인한다. 로컬 Grafana에서 실제 Prometheus 응답과 패널 표시를 대조한다.

로컬 프로비저닝과 6개 패널의 실제 쿼리 응답을 확인했다. 표본은 격리 백엔드의 공개 읽기 요청과 기존 테스트 예매 결과에서 수집했다. API 2xx 비율과 p95에는 선택 시간 범위를, 예매 Donut에는 현재 인스턴스 누적 건수를 사용한다.

### 운영 우선 지표

- **OBS-14 외부 가용성.** 선택 Compose 오버레이에서만 Blackbox Exporter를 기동한다. 공개 홈페이지와 공연 목록 API를 60초마다 HTTPS GET으로 확인한다. HTTP 200, 홈페이지 앱 루트 또는 API 성공 본문, TLS 검증을 통과해야 UP이다. 외부 응답 실패와 probe 수집 실패는 별도 경보다. Exporter에 공개 포트를 할당하지 않는다. `test_aws_observability.py#test_obs_14_public_probe_is_opt_in`, `alerts.test.yml`의 OBS-14.
- **OBS-15 예매와 요청 표본.** 선택 범위의 API 표본 수, 예매 제출·HTTP 2xx·HTTP 5xx 건수, 5xx 비율을 서비스 개요에 배치한다. 409 충돌은 시스템 실패에서 제외하고 예매 제출이 없는 구간의 비율은 값 없음으로 표시한다. 10분 5xx가 3건 이상이고 전체의 5%를 초과하는 상태가 5분 유지되면 예매 경보가 발화한다. 운영 기준선이 생기면 이 초기 임계치를 검토한다. `test_aws_observability.py#test_obs_15_16_overview_operating_signals`, `alerts.test.yml`의 OBS-15.
- **OBS-16 대기열·DB 병목.** 현재 대기 인원과 최근 5분 입장 건수, DB 풀 연결 대기를 표시한다. 입장 카운터와 대기열 경보는 target 수준으로 맞춰 대기열 합계가 늘면서 입장이 없는 경우에 발화한다. 무트래픽, 수집 실패, 공연 간 상쇄된 대기는 정체 조건에서 제외한다. 실제 대기시간 p95, scheduler heartbeat와 좌석 정합성은 각각 새 계측이 필요하다. `test_aws_observability.py#test_obs_15_16_overview_operating_signals`, `alerts.test.yml`의 OBS-03/16.

경보 검증은 Prometheus 내 상태 기준이다. 알림 발송 채널과 실제 앱의 사설 Actuator 연결은 배포 단계에서 각각 확인한다.

로컬 Grafana에서 운영 패널 7개와 Prometheus 구문 검사를 확인했다. Blackbox Exporter를 통해 홈페이지와 공연 목록 API가 모두 200·UP이었으며 외부 응답 실패, probe 수집 실패, 예매 5xx, 대기열 정체 규칙이 Prometheus에 등록됐다. 로컬 격리 데이터로 예매 한 건을 확정·취소하고 좌석이 복구되는 것을 확인했으며, 예매 확정과 대기열 입장 증가가 실제 Prometheus에서 조회됐다. 규칙의 발화·해제 fixture는 AWS 원격 실행 대기 상태다.
