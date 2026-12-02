# GCP MSA 1단계 외부 콘서트 조회 후보

기준은 `origin/develop`의 `83d63a4`다. 목표 구조는 예매·대기열 코어, 콘서트 조회, 게임을 각각 독립 VM에 배치하고 이후 예매와 대기열을 분리하는 것이다. 이번 수락 범위는 외부 콘서트 조회 후보의 독립 빌드와 격리 검증이다.

| ID | 수락 기준 | 검증 |
| --- | --- | --- |
| CAT-01 | 인증 없이 `GET /api/external-concerts`가 기존 성공 envelope, 페이지 메타데이터, 외부 공연의 모든 필드를 반환한다. 기본 page 0, size 20, 시작일·ID 오름차순, 출처 생략 또는 공백은 전체, 대소문자와 주변 공백을 정규화한 외부 출처는 해당 출처만, 빈 페이지는 빈 배열이다. | 기존 `ExternalConcertApiIntegrationTest` 및 후보 `CatalogHttpTest.listsExternalConcerts`, `paginatesAndFilters` |
| CAT-02 | 존재하지 않는 출처, `INTERNAL`, 음수 page, size 범위(1~50) 위반, 숫자가 아니거나 int 범위를 넘는 page/size는 기존 HTTP 400과 정확한 `success=false, data=null, message`를 반환한다. | 기존 `ExternalConcertApiIntegrationTest` 및 후보 `CatalogHttpTest.rejectsInvalidParameters` |
| CAT-03 | 후보는 독립 PostgreSQL DB `external_concert_catalog`에 전용 Flyway 위치에서 외부 공연 테이블을 생성한다. 별도 합성 SQL fixture만 검증 때 삽입한다. 운영용 `DB_*`와 `spring.datasource.*`는 후보 JDBC 연결에 사용되지 않는다. 루트의 V7과 레거시 엔드포인트를 보존한다. | `CatalogHttpTest.startsWithOnlyCatalogSchemaAndHealth`, `verify_catalog_archive.py`, 레거시 `ExternalConcertApiIntegrationTest` |
| CAT-04 | 후보가 소유하는 애플리케이션 경로는 공개 외부 공연 GET과 DB를 포함한 Actuator health다. 코어 공연·예매·대기열·게임 API가 매핑되지 않고 수집기·스케줄러·Redis·코어 클래스와 리소스가 후보 런타임에 적재되지 않는다. 수집 활성화 환경변수로도 수집기를 로딩할 수 없다. | `CatalogHttpTest.startsWithOnlyCatalogSchemaAndHealth`, `verify_catalog_archive.py` |
| CAT-05 | 루트 bootJar와 Docker 빌드 진입점을 보존한다. 후보 전용 Gradle 프로젝트와 Dockerfile로 독립 JAR과 linux/amd64 이미지가 빌드된다. 후보의 모든 신규 Java 클래스에 JaCoCo 라인·분기 95% 게이트를 적용한다. | 전용 GitHub Actions ref의 루트 bootJar, 레거시 회귀, 후보 `check bootJar`, 두 JAR 검사, 후보 이미지 build-only, 문서 링크와 Gitleaks 검사 |

후보는 기존 읽기 컨트롤러, 조회 서비스, DTO, 응답·페이지 envelope, 저장소와 엔티티를 소스에서 명시적으로 공유한다. 빌드는 모놀리스 JAR 또는 넓은 패키지 스캔에 의존하지 않는다. 후보 전용 DB 이름은 JDBC 구성에서 고정하며 전용 접속 설정은 `CATALOG_DB_HOST`, `CATALOG_DB_PORT`, `CATALOG_DB_USERNAME`, `CATALOG_DB_PASSWORD`다.

수집은 비활성 상태를 유지한다. 외부 URL은 합성 `example.test` 응답 데이터로만 사용한다. 이번 검증은 전용 ref를 사용하는 GitHub-hosted amd64 runner에서 수행한다. 실제 외부 호출, 레지스트리 게시, 클라우드 자원 변경, 운영 연결, 부하 시험은 범위 밖이다. 자체 공연의 실시간 재고·좌석, 게임, 실제 게이트웨이 전환은 후보 리뷰 이후의 별도 단계다.

## 감사 회귀 계약

- CAT-03. 후보 DB 호스트는 단일 ASCII DNS 이름(각 레이블 1~63자, 전체 253자 이하, 영문자로 시작하는 최종 레이블, 레이블 양끝 하이픈 금지) 또는 선행 0 없는 네 옥텟의 십진 IPv4 리터럴이다. 단일 레이블 이름도 허용한다. 빈 값, 공백, 후행 점, IPv6, 내장 포트, 경로, 사용자 정보, 쿼리, 다중 호스트, 잘못된 주소는 데이터소스 생성 전에 고정 오류로 거부한다. 포트는 별도 설정이며 DB 이름은 항상 고정이다. 검증은 후보의 CatalogEndpointTest.acceptsSingleHost 및 rejectsInvalidHost에서 연결 없이 수행한다.
- CAT-01. 유효한 page·size의 곱이 JPA의 최대 int 오프셋과 같거나 이를 초과해도 범위 밖 페이지는 HTTP 200, 빈 content, 요청한 page·size, 출처 조건에 맞는 totalElements·totalPages를 반환한다. 후보의 CatalogHttpTest.returnsEmptyPageMetadata는 일반 범위, 경계와 초과 입력을 공유 조회 경로에서 검사한다.

## 빌드와 실행 계약

[전용 검증 워크플로](../.github/workflows/gcp-concert-catalog-candidate.yml)는 `backend/`에서 아래 후보 명령을 실행한다.

```sh
./gradlew -p external-concert-catalog check bootJar
docker build --platform linux/amd64 --file external-concert-catalog/Dockerfile --tag external-concert-catalog:candidate .
```

실행 가능한 JAR은 `external-concert-catalog/build/libs/external-concert-catalog.jar`에 생성된다. 기동에는 후보 전용 PostgreSQL DB 및 전용 사용자·비밀번호가 필요하며, `CATALOG_DB_PORT` 기본값은 5432다. 앱의 기본 포트는 8080이며 `GET /actuator/health`로 DB를 포함한 상태를 확인한다. [합성 fixture](../backend/external-concert-catalog/src/test/resources/catalog-fixture.sql)는 Testcontainers PostgreSQL에만 삽입하며 실행 JAR에는 포함하지 않는다.

[후보 V1](../backend/external-concert-catalog/src/main/resources/db/catalog-migration/V1__create_external_concerts.sql)은 레거시 V7의 `external_concerts` DDL을 전용 DB에 적용한다. 엔티티 재사용에 필요한 값 타입은 후보 JAR에 포함되며, 사이트 수집기와 스케줄러는 JAR에 포함되지 않는다.

## 1차 수락 증거

- 명세 `a409853` 후 회귀를 추가했다. 최초 실행은 레거시 API와 저장소 검사에 성공하고 후보 main class 확인에서 중단됐다. [최초 실행](https://github.com/daven-park/virtual_room_test/actions/runs/46804460890)
- 후보 아카이브 조립을 테스트 뒤로 옮긴 `750e5d3`에서 `CatalogHttpTest`가 아직 없는 `CatalogApplication`을 참조해 `compileTestJava`에서 실패하는 red를 확인했다. 이 실행에서 HTTP assertion은 실행 전이었다. [회귀 red](https://github.com/daven-park/virtual_room_test/actions/runs/46804811128)
- `e1966a9`의 GitHub-hosted amd64 green에서 레거시 통합 9건, 후보의 실제 HTTP 및 전용 PostgreSQL 기동 회귀, 독립 bootJar, 두 JAR의 경계와 V7 원본 대조, 후보 이미지 build-only, 문서 링크·공백·Gitleaks 검사를 통과했다. 루트 Dockerfile은 기준 커밋과 동일하며 CI 이미지 빌드는 후보 Dockerfile에 적용했다. [구현 green](https://github.com/daven-park/virtual_room_test/actions/runs/46805106183)
- 구현 `e1966a9`의 JaCoCo 보고서에서 신규 두 클래스의 실행 가능 라인 13/13과 분기 분모 0을 확인했다. 공유 조회 서비스는 라인 22/22, 분기 14/14였다. 기존 모델 쓰기 헬퍼와 파서 등 공유 소스를 포함한 전체 후보 아카이브의 보고서 분모는 라인 64/122, 분기 14/54다. 클래스별 신규 코드 95% gate와 전체 아카이브 측정은 범위가 다르다. [구현 검증 및 JaCoCo XML](https://github.com/daven-park/virtual_room_test/actions/runs/46805106183)

후보 수락은 합성 PostgreSQL 기반 CI 범위다. 백엔드 커버리지의 작성자 외 독립 검증과 다음 단계 진입은 코디네이터 검토 후 결정한다. 실제 VM 기동, 데이터 이관, 배포 설정, 레지스트리 게시, 외부 수집, 운영 연결 및 트래픽 전환은 이 단계에서 검증하지 않았다.

## 감사 수정 검증

- 명세 `28db74b`를 먼저 커밋했다. 테스트 `cae89b9`의 [수정 전 실행](https://github.com/daven-park/virtual_room_test/actions/runs/46818287993)에서 잘못된 호스트 25건이 예외 단언에 실패했고 JPA 경계를 초과한 HTTP 2건이 상태 코드 단언에 실패했다. 경계와 같은 오프셋은 통과했다.
- 구현 `7cdef46`의 [GitHub-hosted amd64 실행](https://github.com/daven-park/virtual_room_test/actions/runs/46818696650)에서 JUnit XML 기준 후보 호스트 30건, 후보 HTTP 16건, 레거시 통합 9건이 통과했다. 세 suite 모두 실패·오류·skip 0건이다. 후보 전용 DB·V1·테이블, 두 JAR 경계, 기존 V7 일치, 후보 이미지 build-only, 링크·공백·Gitleaks 검사를 통과했다.
- 같은 실행의 JaCoCo XML에서 CatalogApplication은 라인 12/12·분기 4/4, ExternalConcertQueryService는 라인 26/26·분기 16/16이었다. ExternalConcertRepository 인터페이스에는 실행 가능한 라인·분기 카운터가 없다. 정규화한 출처와 전체 조회의 큰 오프셋 SQL은 합성 PostgreSQL HTTP 회귀에서 실행했다. 다음 단계는 작성자 외 독립 감사와 코디네이터 판정이다.

The legacy image and catalog image paging checks and browser origin contract follow the [integrated rehearsal contract](services/integrated-rollout.md).
