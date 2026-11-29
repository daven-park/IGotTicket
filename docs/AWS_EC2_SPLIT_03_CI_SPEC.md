# EC2-SPLIT-03 GitHub-hosted 검증 계약

이 브랜치는 첫 릴리스의 변경 범위를 검증하는 용도다. 실행 결과는 릴리스 후보 문서에 반영하며 이 브랜치에서 릴리스 PR을 만들거나 병합하지 않는다.

| ID | 수락 기준 | 검증 |
| --- | --- | --- |
| EC2-SPLIT-03-CI-01 | `validation/ec2-split-03-main-ci` push만 검증 entry를 실행한다. `contents: read`만 요청하고 AWS 인증·ECR 게시·SSM·운영 DB 작업을 호출하지 않는다. 고정한 `473f09dce9d9f609d0a4d96328ca154b6d227083`을 `pr-ci.yml`의 `workflow_call` `base_revision`으로 전달한다. 전체 저장소 검사를 재사용한다. 두 호출은 검증 브랜치의 backend/frontend Git tree가 각각 `bff068b39c328a6b88a5fced2d9f2721d038d270`, `a8e94f64a6edf8d781d357898d413cbd689d234d`일 때만 실행한다. | 고정 tree와 기준 commit 검증 job, GitHub 실행의 workflow·job 목록, coverage gate 원래 결론 |
| EC2-SPLIT-03-CI-02 | 별도 job은 원래 coverage 판정을 바꾸지 않고 로컬 runner Docker에 두 이미지를 빌드한다. backend Dockerfile에서 `bootJar`, frontend Dockerfile에서 운영용 compile flags 세 개 OFF를 적용한다. `https://release-ci.invalid`를 frontend에 주입하고 해당 주소가 빌드한 이미지의 JS에 들어 있는지 확인한다. `docker compose config --format json`에서 합성 데이터 서비스와 두 로컬 이미지, production 프로필, Hibernate validate, SQL init never, Flyway on/baseline off, 외부 수집 off, CORS와 사설 데이터 포트를 대조한다. 오설정을 거부하며 Compose 서비스는 기동하지 않는다. | `test_ec2_split_03_compose.py`의 정상·거부 테스트, GitHub runner의 실제 렌더링 및 이미지 빌드 |

Compose override는 검증 fixture다. 운영 대상의 설정과 운영 DB 상태·seed 차단을 입증하는 데 사용하지 않는다. 외부 수집 OFF는 개발 seed 실행을 막지 않는다. `main` 기준 coverage gate 실패와 원본 job 결과를 유지한다.
