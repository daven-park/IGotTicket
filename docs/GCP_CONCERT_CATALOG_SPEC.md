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
