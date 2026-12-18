# Brief → lcwm-unity-teacher · P1-T3 ~ P1-T6 · Teacher 환경, 기록기, 재현기, round-trip

- 보낸 이: lcwm-lead · **전제: P1-T0~T2b 완료 보고를 lead가 확인함**
- 먼저 읽을 것: `.claude/agents/unity-teacher.md` "구현 시 검증할 가설" 1~8, `docs/state_contract.md`, PROJECT_SPEC Task 3~6
- 우선순위: 마감(2026-12-19 전후) 때문에 **이동 중심(Idle, Walk, Run, 회전)을 먼저 끝까지 통과**시키고, 착석과 기립을 그다음에 붙인다. 착석 자세 검증이 실패하면 `chair_enabled=false`로 이동 중심 MVP를 우선한다 (명세 0.9).
- 하지 말 것: 대규모 데이터 생성 (P1-T7 전), 학습, UI, 네트워크, 서드파티 에셋 수정, 커밋

## P1-T3 · TeacherScene과 Teacher Animator Controller
- `Assets/LCWM/Scenes/TeacherScene.unity`: 방(Furniture_ges1의 interior를 배치하거나 `scene.unity`를 참고해 새로 구성. 원본 씬은 수정하지 않음), 바닥 콜라이더, VRM 1체, P1-T1에서 고른 의자 1개, 의자 자식 `SitAnchor`(착석 시 Hips 목표 위치와 정면 방향).
- `Assets/LCWM/Animation/TeacherController.controller`: Locomotion Blend Tree(speed 파라미터: Idle, Walk, Run. 회전 클립 사용 여부는 근거와 함께 결정), SittingDown(`Stand To Sit`), SittingIdle, StandingUp(`Stand To Sit` speed −1 또는 역방향 클립). StandingUp → Locomotion 전환을 확인한다.
- 반복할 구성은 Editor 스크립트로 만든다 (`LCWM/Setup/...`).

## P1-T4 · ActionData와 TeacherController
- `ActionData` 구조체는 명세 그대로 쓴다 (moveForward, turn, run, sit, stand).
- 외부 API: `Apply(ActionData a)`(다음 step에 적용), `ResetEpisode(Pose initial, ChairPlacement chair)`.
- 동작: 이동과 정지, 좌우 회전, 속도에 따른 Blend 전환, 착석 가능 판정(SitAnchor까지의 거리와 각도 임계값을 상수로 두고 기록), sit/stand, 착석 중 이동 제한.
- sit/stand 의미(impulse 또는 hold)를 P1-C1에서 정한 대로 구현한다.

## P1-C1 · 계약 v0.1 확정 (model-dev와 함께)
- 실측: `HumanTrait.MuscleCount`, `HumanTrait.MuscleName` 순서, VRM `humanScale`, `GetHumanPose`의 bodyPosition과 bodyRotation 좌표계(root 기준 여부), 30Hz 스텝 방식(`Time.captureFramerate=30` 또는 수동 `Animator.Update`), 기록 시점의 실행 순서(Animator → OnAnimatorMove → Vrm10Instance LateUpdate → 기록).
- model-dev의 계약 질문 목록(P1-P1 보고)에 답한다.
- `docs/state_contract.md`를 `0.1`로 올리고 `[TBD]`를 채운 뒤 변경 이력을 쓰고 로그에 `CONTRACT CHANGE 0.1-draft → 0.1`을 남긴다. lead와 model-dev에게 알린다.

## P1-T5 · CharacterState, HumanoidPoseAdapter, StateRecorder
- HumanPoseHandler 방식을 먼저 검증한다. 실패하면 HumanBodyBones Local Rotation으로 바꾸고 그 사실을 계약에 기록한다. 하나의 실험에는 하나의 방식만 쓴다.
- 정렬: `states[0]` 기록 → for t: `Apply(actions[t])` → 1 step → `states[t+1]` 기록. 에피소드당 T action, T+1 state.
- 저장 위치: `data/raw/<episode_id>.json`. 수동 녹화 1개(약 10초, 이동 위주)를 만들어 model-dev 검증기로 PASS를 확인한다.

## P1-T5b · VRMPoseRenderer, SequencePlayer
- 별도 VRM 인스턴스에서 **Animator Controller 없이** (`runtimeAnimatorController = null` 또는 Animator 비활성) root Transform 설정 후 `SetHumanPose`로 재현한다.
- SequencePlayer는 JSON을 읽어 30Hz로 재생, 일시정지, 프레임 이동을 한다 (UI는 최소한으로).

## P1-T6 · Round-trip 검증
- 대상 동작: Idle, Walk, Run, 좌우 회전, SittingDown, SittingIdle, StandingUp. 확보되지 않은 동작은 제외하고 기록한다.
- 프레임별 지표: root 위치 오차(m), root yaw 오차(°), Hips world 위치 오차(m), HumanBodyBones 매핑 본별 world 회전 각도 오차(°)의 평균과 최대, 착석 구간의 Hips 높이 차.
- 출력: `results/roundtrip/<episode_id>.csv`(프레임별)와 `results/roundtrip/summary.json`(동작별 평균, 최대).
- **통과 기준 (제안값, 첫 측정 후 lead가 사용자와 확정):** root 위치 < 1 mm, Hips 위치 < 1 cm, 본 회전 평균 < 1°, 최대 < 5°. 손가락처럼 muscle 범위 제한으로 오차가 큰 본은 따로 표시한다.
- 비교 화면(Teacher와 재현 캐릭터를 나란히) 확인은 MCP 캡처나 `[USER ACTION]`으로 남긴다.
- 완료되면 lead에게 보고한다. lead는 verifier에게 round-trip 게이트 판정을 요청한다.

## 보고
작업마다 DEVELOPMENT_LOG.md 항목 추가 → TASK_BOARD 행 갱신 → `orca orchestration send --to bot:lcwm-lead --type status --subject "<TASK-ID> 결과" --body "<6절 형식>"`
