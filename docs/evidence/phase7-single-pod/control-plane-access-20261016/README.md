# 자주 사용하는 접속 지점의 관리 API 접근 복구 (2026-10-16 KST)

사용자가 현재 IP 허용과 후속 진행을 수락하고 이 접속 지점을 자주 사용한다고 지정했다.
[직전 접근 실패](../trace-preservation-access-20261015/README.md)를 보존하며, 이번에 추가한 항목은 실험 종료 후에도 유지한다.
이는 현재 공인 IPv4 `/32` 한 항목의 유지이며 동적 IP 자동 추적·넓은 대역 허용을 뜻하지 않는다.

## 실제 변경·검증

- 대상: `virtual-room-504602` / `asia-northeast3-a` / `virtual-room-dev` 관리 API 허용 목록.
- [최초 변경](access-update-initial-summary.json): 실행 직전 현재 IPv4와 최신 ACL을 두 번 대조하고 etag를 전달했다.
  기존4개 CIDR/displayName·기타 설정을 유지하고 `/32` 한 항목만 추가했다. 항목 이름은 `phase7-frequent-location-20261016`이다.
- [최종 조회](access-final-summary.json): operation DONE, 전체 desired config 정확 일치, 기존 항목·기타 ACL 필드 보존, 항목 수4→5를 확인했다.
- [실제 접속/metadata](fresh-metadata-summary.json): TCP443은0.012초에 연결됐고 Pod 및 Argo 조회가 성공했다.
  이전과 같은 Pod UID `3e39790e-aea6-40df-892c-357670a7de33`·기존 backend/Collector 이미지, 양쪽 Ready/restart0/OOM0을 확인했다.
  두 앱은 develop `7408b9c` Synced/Healthy다. trace는 같은 inode `2049:664151`·2,096,082bytes이며 이 사전 점검에서는 내용은 읽지 않았다.

변경 직전 미허용/timeout과 제한된 ACL 변경 뒤 같은 endpoint의 접속 성공이 연결됐다.
관리 API 접근 문제의 복구를 확인했으며 앱 부하 한계·JFR 관측 회복·trace 보존 gate 성공을 뜻하지 않는다.
원래 metadata timeout과 기존 C4/C4R1 FAIL·capacity UNKNOWN은 유지한다.

## 유지·IaC·복구 경계

추가한 `/32`는 사용자 지시에 따라 유지한다. 현재 장소라도 공인 IP가 바뀌면 이 규칙만으로 새 IP를 허용하지 못하므로
실행 전 현재 출구 IP 포함 여부를 다시 확인한다. 자동 확대·자동 ACL 변경은 구성하지 않았다.
이번은 직접 API로 한 항목만 변경한 것으로 Terraform apply나 실제 tfvars 수정은 하지 않았다.
다음 IaC 작업에서는 승인된 관리자 `/32` 목록과 실제 ACL을 대조해 `admin_cidrs`의 drift를 검토해야 한다.
이 기록만으로 apply를 실행하지 않는다. rollback이 별도로 필요하면 최신 ACL을 재조회해 이번에 추가한 정확한 항목만 제거하고 다른 항목을 보존한다.
이전 설정/추가 CIDR은 Git 밖 사용자 소유0700/0600 복구 자료에만 남겼고 인증 토큰은 RAM에서만 사용했다.

원시 응답·stderr·IP/CIDR·kubeconfig·credentials는 Git에 저장하지 않았다.
[허용 필드/SHA 검토](evidence-review-summary.json)를 적용한 상태·수치·운영 identity만 기록했다.
Pod/runner·replica/HPA·DB/Redis·이미지/values·계정/부하는 변경하지 않았다. 다음은 수락한 읽기 전용 trace 회수/독립 receipt 검증이다.

문서 링크1,279개/실패0·staged/history Gitleaks(이력334commits)·diff 공백 검사를 통과했다.
이번 접근 변경의 검증은 실제 config/API 점검이며 테스트·빌드·mock/부하는 실행하지 않았다.
