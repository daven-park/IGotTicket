# 환경별 배포 브랜치

## 기준

| 브랜치 | 환경 | 배포 경로 |
| --- | --- | --- |
| develop | dev | 이미지 build/push → dev Helm values의 고정 태그 갱신 → Argo CD → GKE |
| main | production | 기존 main 이미지 빌드와 production VM workflow 유지. production GKE는 미구성 |
| 기능 브랜치 | 검증/개발 | PR CI. 정식 환경 추적 브랜치로 사용하지 않음 |

dev frontend는 동일 origin의 /api를 사용한다. develop 빌드 후 기존 VM을 자동 재배포하지 않는다.
수동 VM workflow는 과거 baseline 실험용으로 남긴다. VM 리소스 자체를 종료·삭제하지 않는다.

## 이미지와 GitOps의 경계

Argo CD는 소스 코드를 빌드하지 않는다. 새 이미지가 build/push돼도 dev values에 고정 태그를
반영하는 PR이 병합되기 전까지 기존 이미지를 유지한다. 이미지 태그 PR 자동 생성은 아직 미구현이다.
latest 태그는 GitOps 배포에 사용하지 않는다. production 승격은 별도 main PR과 환경 검증을 따른다.

## 추적 전환 순서

1. dev 선언이 포함된 PR을 develop에 병합하고 파일과 이미지 태그를 확인한다.
2. 실제 Application의 targetRevision을 develop으로 반영한다. root Application이 없으므로 자동 변경되지 않는다.
3. Synced/Healthy, revision 및 앱 smoke를 확인한다. 실험용 redis-fault Application은 새로 생성하지 않는다.
4. 결과를 PROGRESS에 기록한다. 변경 선언과 실제 클러스터 반영 완료를 구분한다.

이 문서는 현재 배포 매핑의 기준이다. 기존 VM/Phase 6 초기 브랜치 설명은 당시 기록으로 해석한다.
