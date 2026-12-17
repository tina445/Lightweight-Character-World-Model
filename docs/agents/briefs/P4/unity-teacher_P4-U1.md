# P4-U1 SimulationScene·VRM 재생·비교·분기 시각화
docs/agents/briefs/P4/README.md 필독. TrainWorld/Assets/LCWM/** 와 results/roundtrip/p4_sim/** 에서 작업한다. Unity MCP 사용 가능.

- SimulationScene(새 씬): TeacherScene과 분리, 같은 VRM과 P2 실내 방 환경. Teacher Animator Controller·TeacherController·이동 규칙에 의존하지 않고, 상태 JSON을 HumanPose로 적용하는 VRM Pose Renderer로 재생한다(기존 HumanoidPoseAdapter·SequencePlayer 재사용 가능). 씬에서 Animator Controller 미사용을 확인할 수 있게 한다.
- P4-X1 출력(results/prediction_sequences/p4/) 전에는 data/raw/p2_cmu_v1의 GT JSON으로 재생 경로를 먼저 완성하고, X1 완료 통지 후 예측 JSON을 적용한다.
- Playback: 예측 JSON 재생. Comparison: 같은 윈도우의 GT와 예측을 나란히 또는 반투명 겹침으로 동시 재생. Imagination: 같은 초기 상태의 분기별 0.5·1·2초 자세 복제본과 LineRenderer 이동 경로. 화면에 모델(B/C)과 "모델 예측"/"Teacher GT" 표시.
- 근거: 각 모드 스크린샷과 짧은 프레임 시퀀스(또는 영상)를 results/roundtrip/p4_sim/에 저장. GT JSON 재생이 원본 Teacher 기록과 일치하는지 수치 확인.
- 지표 보완: P3에서 미계산인 MPJPE와 관절 회전 오차를 Unity FK로 계산할 수 있으면 Comparison 윈도우에 대해 GT 대 예측 관절 위치를 CSV로 내보낸다(계산 방법 기록).
- 금지: TeacherScene·생성 경로 변경, data/raw 수정, 상태 계약 변경(필요하면 lead에 먼저 보고).
- 보고: collaboration.md 6절. 다음 담당 verifier P4-V1.
