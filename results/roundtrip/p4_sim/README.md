# P4-U1 SimulationScene 검증·시각화·Unity FK MPJPE 근거

- 생성 일시: 2026-12-17 (Unity 6000.3.11f1, URP 17.3.0, UniVRM 0.131.5)
- 씬: `TrainWorld/Assets/LCWM/Scenes/SimulationScene.unity`
- 재현 메뉴: `LCWM/Simulation/Build SimulationScene`, `LCWM/Simulation/Audit SimulationScene (Animator Non-Use)`, `LCWM/Simulation/Run P4 Evidence & FK MPJPE`, `LCWM/Simulation/Verify Play Mode Runtime`

## 1. Animator Controller 비의존 검증

- 씬 감사 (`scene_audit.json`): `pass=true`, `animator_count=2`, `animators_with_controller=0`, `enabled_animators=0`, `forbidden_teacher_components=[]` (`PredictionVRM`, `GroundTruthVRM` 모두 `runtimeAnimatorController=null`, `enabled=false`, `applyRootMotion=false`, `VRMPoseRenderer` + `SequencePlayer` 사용).
- Play 모드 런타임 검증 (`playmode_check.json`, `playmode_runtime_check.png`): `isPlaying=true`, `mode=Comparison`, `current_frame=37`에서 `animators_with_controller=0`, `enabled_animators=0`, `pass=true`.
- Teacher 생성 경로 불변 확인: `TeacherScene.unity`, `HumanoidPoseAdapter.cs`, `TeacherController.cs`, `StateRecorder.cs` SHA-256이 `results/roundtrip/p2_cmu_v1/manifest.json`과 동일.

## 2. GT JSON Round-Trip 일치 검증 (`gt_roundtrip_summary.json`, `gt_roundtrip_frames.csv`)

`SimulationScene`의 `PredictionVRM`(`VRMPoseRenderer`, Animator 비활성)으로 `data/raw/p2_cmu_v1/` 테스트 에피소드 3종(총 455프레임, 54개 매핑 VRM 본)을 재생하고 원본 `results/roundtrip/p2_cmu_v1/*_teacher_ref.txt` 및 JSON 필드와 비교했다.

| 에피소드 | 프레임 | Root 최대 오차 (m) | Yaw 최대 오차 (°) | Hips vs Teacher Ref 최대 (mm) | 전체 54본 위치 평균 / 최대 (mm) | 전체 54본 회전 평균 / 최대 (°) |
|---|---:|---:|---:|---:|---:|---:|
| `p2_cmu_v1_7200` | 96 | 0.000000 | 0.0000 | 0.000133 | 0.0144 / 0.6767 | 0.0060 / 0.4926 |
| `p2_cmu_v1_7201` | 149 | 0.000000 | 0.0000 | 0.000133 | 0.0139 / 0.7222 | 0.0057 / 0.5439 |
| `p2_cmu_v1_7202` | 210 | 0.000000 | 0.0000 | 0.000478 | 0.0113 / 1.0243 | 0.0049 / 1.1750 |

## 3. Unity FK 기반 MPJPE 및 관절 회전 오차 (`fk_mpjpe_summary.{csv,json}`, `fk_mpjpe_frames.csv`, `fk_joints/*.csv`)

### 계산 방법
- FK 엔진: Unity `6000.3.11f1` `HumanPoseHandler.SetHumanPose` (`LCWM.VRMPoseRenderer`, `Animator.runtimeAnimatorController=null`, `Animator.enabled=false`)를 `Assets/Character/character.vrm`에 적용해 본 Transform의 월드 위치·월드 회전·로컬 회전을 직접 읽었다.
- 평가 대상: `results/prediction_sequences/p4/comparison/` 전체 6개 윈도우(`straight`, `run`, `stop`, `turn_left`, `turn_right`, `sit_stand`) × 2모델(`C`, `B`), 각 윈도우 `context_frames=8`(상태 0~7 GT), rollout `h=1..120`(상태 8~127 모델 예측, 모델당 총 720 rollout 프레임).
- 관절 집합:
  - **Core 20**: `Hips, Spine, Chest, UpperChest, Neck, Head, Left/Right Shoulder, UpperArm, LowerArm, Hand, UpperLeg, LowerLeg, Foot` (눈·발가락·손가락 제외 전신 20관절).
  - **All 54**: `character.vrm` Avatar에 매핑된 전체 54개 `HumanBodyBones`.
- 지표 정의:
  - `mpjpe_world_*_mm`: 월드 좌표 유클리드 거리 평균 `mean(||p_pred - p_gt||) * 1000` (전역 root drift 포함).
  - `mpjpe_pelvis_*_mm`: Hips(골반) 정렬 상대 위치 오차 `mean(||(p_pred - p_pred_hips) - (p_gt - p_gt_hips)||) * 1000` (전역 이동과 분리된 순수 자세 오차).
  - `rot_world_*_deg` / `rot_local_*_deg`: `Quaternion.Angle(q_gt, q_pred)` 지오데식 회전각 평균(°).
- 자가 점검(`gt_selftest/fk_mpjpe_summary.json`): GT vs GT 비교 시 전 지표 `0.0000 mm / 0.0000°`.

### 6개 Comparison 윈도우 평균 요약 (Core 20 기준)

| 모델 | Horizon | n | Root (m) | Yaw (°) | World MPJPE (mm) | Pelvis-Rel MPJPE (mm) | World Rot (°) | Local Rot (°) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **C** | h=1 | 6 | 0.0560 | 0.74 | 55.97 | 2.29 | 0.97 | 0.37 |
| **C** | h=15 (0.5s) | 6 | 0.0915 | 1.23 | 90.91 | 5.40 | 1.73 | 0.66 |
| **C** | h=30 (1.0s) | 6 | 0.1868 | 4.42 | 188.39 | 16.15 | 6.38 | 1.94 |
| **C** | h=60 (2.0s) | 6 | 0.5687 | 16.82 | 567.39 | 44.11 | 19.47 | 3.90 |
| **C** | h=120 (4.0s) | 6 | 2.0211 | 30.12 | 2006.93 | 45.79 | 31.06 | 3.18 |
| **C** | mean (h1..120) | 720 | 0.8442 | 15.09 | 841.53 | 31.78 | 16.84 | 2.78 |
| **B** | h=1 | 6 | 0.0471 | 0.58 | 47.38 | 2.17 | 0.90 | 0.36 |
| **B** | h=15 (0.5s) | 6 | 0.7286 | 11.87 | 748.93 | 59.93 | 19.80 | 7.34 |
| **B** | h=30 (1.0s) | 6 | 1.2535 | 35.35 | 1273.09 | 82.63 | 40.95 | 11.07 |
| **B** | h=60 (2.0s) | 6 | 2.6548 | 51.45 | 2670.77 | 118.04 | 60.54 | 11.40 |
| **B** | h=120 (4.0s) | 6 | 3.3698 | 78.45 | 3400.19 | 92.84 | 78.30 | 6.33 |
| **B** | mean (h1..120) | 720 | 2.4942 | 48.25 | 2513.07 | 93.34 | 54.91 | 9.85 |

## 4. 모드별 스크린샷·프레임 시퀀스 목록

- **Playback (`playback/`)**:
  - Model C `p2_cmu_v1_7200` (이동·달리기): `playback_C_7200_walk_run.png`, `_overview.png`, `seq_playback_C_7200_walk_run/` (13프레임)
  - Model C `p2_cmu_v1_7202` (접근·착석·기립): `playback_C_7202_sit_stand.png`, `_overview.png`, `seq_playback_C_7202_sit_stand/` (13프레임)
  - Model B `p2_cmu_v1_7200`: `playback_B_7200_walk_run.png`, `_overview.png`, `seq_playback_B_7200_walk_run/` (5프레임)
- **Comparison (`comparison/`)**:
  - Model C vs Teacher GT 반투명 겹침(Overlay) 6개 윈도우 전체: `comp_C_{straight,run,stop,turn_left,turn_right,sit_stand}_overlay.png` 및 `seq_comp_C_*_overlay/` (각 4~11프레임)
  - Model C vs Teacher GT 나란히 비교(SideBySide): `comp_C_{sit_stand,run}_side.png` 및 `seq_comp_C_*_side/`
  - Model B vs Teacher GT 비교: `comp_B_{run,sit_stand}_overlay.png` 및 `seq_comp_B_*_overlay/`
- **Imagination (`imagination/`)**:
  - 2개 시작점(`p2_cmu_v1_7202__s052`, `p2_cmu_v1_7205__s054`) × Model C/B, 6개 분기(`정지/직진/달리기/좌회전/우회전/착석`), 분기점 상태 8 → +0.5s(상태 23)/+1.0s(상태 38)/+2.0s(상태 68) 자세 복제본 + `LineRenderer` 이동 경로, 각 3개 시점(`*.png`, `*_top.png`, `*_alt_angle.png`).
- **관찰된 모델 한계(보정 없이 원본 예측 그대로 시각화)**:
  - 첫 예측 프레임(상태 8)에서 전역 root 점프가 그대로 반영된다(C h=1 World MPJPE 55.97 mm vs Pelvis-Rel 2.29 mm).
  - Model B는 단일 스텝 학습의 노출 편향으로 h=15 이후 빠르게 발산하며, Imagination `sit` 분기에서 의자에 착석하지 못하고 이탈한다.
  - Spring Bone은 UniVRM 렌더링 효과이며 모델 예측 성과로 간주하지 않는다.
