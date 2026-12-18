# Phase 4 (MVP-1) 예측 JSON·VRM 재생·비교·분기 시각화 공통 기준
사용자 Orca 항목 "Phase 4 VRM 재생·비교 시각화 착수 승인" 2026-12-17 e208 승인, P3-V1 게이트 통과 후 시작한다. PROJECT_SPEC 0.3, 0.5, 0.8, 0.9, docs/state_contract.md 0.1, docs/agents/collaboration.md 준수.

- 모델: checkpoints/p3t1_{B,C}_full_s0/best.pt (P3-V1 검증본). 재학습·모델 변경 금지. 주 결과는 C, 비교용 B.
- **실제 학습 모델의 출력만 생성 결과로 표시한다.** 사전 제작 모션이나 Teacher 모션을 예측으로 표시하지 않는다. 모든 예측 JSON에 모델·체크포인트 SHA-256·윈도우·행동 시퀀스·생성 명령을 기록한다.
- SimulationScene은 TeacherScene과 분리하고 같은 VRM과 상태 스키마를 쓰며, Teacher Animator Controller와 이동 규칙에 의존하지 않는다. Spring Bone은 렌더링 효과이며 모델 성과로 보지 않는다.
- 금지: git 커밋·푸시, 원본·전처리·체크포인트 수정, 다른 역할 소유 경로 수정(아래 명시 예외 제외), UI 디자인·네트워크·ONNX·실시간 Interactive 모드(Phase 5).
- 보고: collaboration.md 6절 형식으로 lead에게. TASK_BOARD 담당 행과 DEVELOPMENT_LOG 끝 항목도 갱신한다.

| ID | 담당 | 의존 | 내용 |
|---|---|---|---|
| P4-X1 | model-dev | — | 예측 상태 JSON 내보내기 (Playback·Comparison·Imagination) |
| P4-U1 | unity-teacher | P4-X1과 병렬 (GT JSON으로 먼저) | SimulationScene, VRM Pose Renderer, 비교·분기 시각화, 화면 근거, Unity FK 기반 MPJPE |
| P4-D1 | docs-recorder | — | Phase 2·3 결과 문서화 |
| P4-V1 | verifier | P4-X1, P4-U1 | 예측 출처·재생 일치·Animator 비의존 판정 |
