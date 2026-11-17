# Claude Code 진입점

이 파일은 규칙을 새로 정의하지 않는다. 프로젝트 규칙의 기준은 [AGENTS.md](AGENTS.md) 하나다.

## 읽는 순서 (고정)

1. 아래 `@AGENTS.md`로 불러온 AGENTS.md를 읽고 그 [시작 순서](AGENTS.md#시작-순서)를 따른다.
2. 이 파일에 명시되지 않은 상황은 모두 AGENTS.md를 따른다. AGENTS.md에도 답이 없으면 추측하지 않고,
   AGENTS.md가 연결하는 기준 문서를 확인한 다음 사용자에게 묻는다.
3. 코드를 변경할 때는 반드시 [테스트 정책](docs/TEST_POLICY.md)을 읽는다
   (스펙 선작성 → 테스트 선작성 → 구현, 커버리지 기준).

이 파일과 AGENTS.md가 다르게 읽히면 AGENTS.md가 우선한다. 규칙을 바꿀 때는 AGENTS.md를 고친다.

@AGENTS.md
