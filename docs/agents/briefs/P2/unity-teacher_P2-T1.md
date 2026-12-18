# P2-T1 Unity 원본 생성
저장소 C:/Users/user/Projects/Lightweight Character World Model에서 unity-teacher 역할로 .claude/agents/unity-teacher.md 및 docs/agents/briefs/P2/README.md 공통 기준을 읽고 즉시 구현·실행한다. #16 e151로 Phase 2 C# 구현 및 생성 승인. Unity MCP 단독 사용. SampleScene 저장 금지.
- P1-T7 ActionSequenceGenerator의 CMU 보정본과 G1 재현 경로 유지. 먼저 출력 경로 고정 문제를 해결해 기존 results/roundtrip/p1t7 및 data/raw 파일 일절 덮어쓰지 않는다. 작업 중단 후 검증한 배치를 이어갈 수 있게 한다.
- 분할별 템플릿을 고르게 배치하고 좌우 회전 스텝 편향 완화, 속도·달리기 시간·전환·착석 유지 시간 다양화. 가구와 캐릭터 무작위 배치와 경계·장애물·좌석 지지 검사 유지. 새 시드와 배치 중복 검사. 전신 충돌 한계 명시.
- 소규모 예비 실행으로 예상 프레임 수, 생성 속도, 출처 검사와 저장 경로 확인 후 별도 승인 없이 전체 실행한다. 시간 오래 걸리면 진행 보고. manifest에 시드, 배치·재시도·수락 결과, 클립·코드 및 원본 해시와 처리판 명시. 검증기 --require-eligible와 분할별 수량, 결정성 표본 확인. 최종 수량·위치·문제를 lead에 보고한다.
