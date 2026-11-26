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
