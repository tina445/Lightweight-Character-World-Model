# State / Action Data Contract

- **schema_version: `0.1`** (2026-12-17). Unity Play 실측을 반영했다. Python 검증기는 R7에서 `0.1-draft`와 `0.1`을 지원한다. `0.1`은 R8 출처를 항상 검사한다. 점유 지연은 현재 보고만 하고 강제하지 않는다.
- 소유: `unity-teacher`(생산자, Unity 기록기)와 `model-dev`(소비자, Python 로더). 판정: `verifier`.
- 변경 규칙: 필드, 순서, 단위, 의미가 바뀌면 `schema_version`을 올린다. 하단 변경 이력과 DEVELOPMENT_LOG에 `CONTRACT CHANGE`를 남긴다.
- 근거 명세: PROJECT_SPEC 0.6, Phase 1 Task 5. 실측 근거: DEVELOPMENT_LOG 2026-12-17 04:56 P1-CMU, 05:05 변환, 05:25 P1-T3.

`[미측정]`은 Unity에서 아직 재지 않은 값이다. 추측으로 채우지 않는다.

## 1. 공통 규약

| 항목 | 값 |
|---|---|
| 좌표계 | Unity world, 왼손 좌표계, **Y-up**, 단위 m. 에피소드 좌표계는 world와 같다 (시작 시 원점 이동 없음. 정규화는 Python 전처리가 맡는다) |
| 샘플링 | 고정 30 Hz. 1 렌더 프레임 = 1 스텝이고 `Time.captureDeltaTime = 1/30`로 고정한다. `time[t]`는 에피소드 시작 기준 상대 시각(s)이다. 기록기는 실제 `Time.deltaTime` 누적값을 쓴다. 인접 dt 허용 오차는 **1e-4 s**다. `wave2_indoor03` 실측 최대 편차는 1.739e-9 s 미만이다 |
| 회전 (JSON) | 정규화 쿼터니언 `[x, y, z, w]`. 기록기가 쓰기 전에 정규화한다. 6D, sin/cos 같은 학습용 표현은 Python 전처리가 만든다 |
| 표현 방식 | `"humanpose"` (HumanPoseHandler)만 쓴다. `"bone_local_rotation"`은 fallback으로만 남겨 둔다. **한 데이터셋 안에서 섞지 않는다** |
| 기록 시점 | 같은 프레임의 Action 적용 → Animator 평가 → `OnAnimatorMove`(root motion, turn yaw, 좌석 정렬) → UniVRM LateUpdate → `StateRecorder.LateUpdate`(실행 순서 32000, 맨 마지막). Play 인스턴스의 `Vrm10Instance.UpdateType=LateUpdate`와 기본 순서 0, 기록기의 순서 32000을 확인했다 |
| 정렬 | `states[t]` → `actions[t]` 적용 → 1 스텝 → `states[t+1]`. 에피소드당 **T개 action, T+1개 state**. `states[0]`은 리셋한 프레임 끝의 자세다 |
| 리셋 | 에피소드 경계에서만 한다. 에피소드 안에서 순간 이동은 없다 (좌석 정렬도 보간한다, 5절) |
| 비유한 값 | NaN과 Inf는 쓰기 전에 거부한다. 기록기가 에피소드를 버리고 오류를 남긴다 |
| 수치 형식 | float32 값은 `G9`, `time`은 double `R` 형식으로 쓴다 (왕복 시 값이 그대로 돌아온다) |
| 파일 | `data/raw/<episode_id>.json`, 에피소드 하나에 파일 하나. UTF-8 (BOM 없음) |

## 2. 에피소드 JSON 구조

```jsonc
{
  "schema_version": "0.1",
  "representation": "humanpose",
  "meta": {
    "episode_id": "ep_20261217_000001",
    "created_at": "2026-12-17T12:00:00+09:00",
    "scene": "TeacherScene",
    "unity_version": "6000.3.11f1",
    "univrm_version": "0.131.5",
    "avatar_asset": "Assets/Character/character.vrm",
    "sample_rate_hz": 30,
    "human_scale": 0.861705,          // Animator.humanScale 실측 (character.vrm)
    "muscle_count": 95,               // HumanTrait.MuscleCount 실측
    "muscle_names": ["Spine Front-Back", "Spine Left-Right", "...", "Right Little 3 Stretched"], // HumanTrait.MuscleName 순서 그대로, 매 파일에 기록
    "action_semantics": {             // 4절. 매 파일에 실제 설정값을 기록한다
      "sit": "impulse", "stand": "impulse",
      "actions_recorded": "accepted", "raw_action": "debug.raw_action",
      "move_forward_range": [0, 1], "turn_range": [-1, 1], "run": "binary",
      "turn_rate_deg_s": {"walk": 82.7, "run": 84.5},
      "speed_blend": {"walk": 1, "run": 2, "damp_s": 0.1},
      "sit_accept": {"max_distance_m": 0.7, "max_angle_deg": 60, "align_steps": 26},
      "chair_occupied": {"from_sitting_down_s": 0.8667, "until_standing_up_s": 0.3333},
      "cross_fade_s": {"sit": 0.2, "stand": 0.2}
    },
    "chair_enabled": true,
    "generator": { "type": "manual", "seed": null, "sequence": "authored action script" },
    "motion_source": {                // 필수. 이 에피소드에서 실제로 재생된(가중치 > 0) 클립만 나열한다
      "dataset": "cmu",
      "dataset_name": "CMU Graphics Lab Motion Capture Database",
      "provider": "huggingface:gbionics/cmu-fbx",
      "revision": "d18e9d3d14c08318eaa6c0602a6ead7fac40e58c",
      "clips": [
        { "clip": "Walk", "source_clip_id": "16_15", "source_file": "animations/16_15.fbx",
          "source_sha256": "e237e607ebae52418621cd6bfac82fe5d6d42c51b1ddf3a59c208669d744c01b",
          "source_frames": [16, 50], "source_frames_inclusive": true, "loop_pose": true }
      ],
      "unlisted_clips": []            // 재생됐지만 출처 표에 없는 클립. 비어 있지 않으면 학습·평가 제외
    }
  },
  "environment": {                    // 에피소드 동안 고정되는 조건 c (5차원 입력의 원천). 의자가 꺼져도 키는 유지한다
    "chair_prefab": "Assets/Tables and Chairs/Prefabs/Chair2.prefab",  // chair_enabled=false이면 null
    "sit_anchor_position": [0.0153, 0.4807, 2.3768],                   // 꺼지면 [0, 0, 0]
    "sit_anchor_rotation": [0.0, 1.0, 0.0, 0.0]                        // 꺼지면 [0, 0, 0, 1]
  },
  "states": [                         // 길이 T+1
    {
      "t": 0,
      "time": 0.0,
      "root_position": [0.0, 0.0, 0.0],      // 캐릭터 루트 Transform (world). y는 바닥 높이로 고정
      "root_rotation": [0.0, 0.0, 0.0, 1.0], // yaw만 있다
      "root_velocity": [0.0, 0.0, 0.0],      // (p[t]-p[t-1]) / (time[t]-time[t-1]), world. t=0은 0
      "body_position": [0.0, 1.0, 0.0],      // root 기준 body 위치 / human_scale (아래 정의)
      "body_rotation": [0.0, 0.0, 0.0, 1.0], // root 기준 body 회전
      "muscles": [],                         // 길이 muscle_count, muscle_names 순서
      "chair_occupied": 0,                   // 0 또는 1 (4절)
      "debug": {                             // 디버그·평가 라벨 전용. 모델 입력으로 쓰지 않는다
        "teacher_state": "Locomotion",       // Locomotion | SittingDown | SittingIdle | StandingUp (전환 중이면 진행률 0.5 이상인 쪽)
        "clip": "Idle",                      // 그 상태에서 가중치가 가장 큰 클립
        "clip_time": 0.0, "clip_frame": 0,   // 선택 클립 자체의 시각(s)과 가장 가까운 30 Hz 프레임
        "source_frame": 122,                 // 원본 CMU 프레임 = source_frames[0] + clip_frame
        "hips_world_position": [0.0, 0.0, 0.0]
      }
    }
  ],
  "actions": [                        // 길이 T. actions[t]는 states[t]에서 states[t+1]로 가는, 컨트롤러가 수락한 입력
    { "t": 0, "moveForward": 0.0, "turn": 0.0, "run": 0, "sit": 0, "stand": 0,
      "debug": { "raw_action": { "moveForward": 0.0, "turn": 0.0, "run": 0, "sit": 0, "stand": 0 } } }
  ]
}
```

### 2.1 body_position / body_rotation 좌표계 (실측)

- `HumanPoseHandler.GetHumanPose`는 body를 **world 좌표 / human_scale**로 준다. root를 (3, 0, −2), yaw 90°로 옮기면 bodyPosition이 (3.4745, 1.0, −2.3233)이 되고 body yaw가 90°가 된다.
- `SetHumanPose`는 body를 **root 기준**으로 받는다. 같은 root에서 Get 결과를 그대로 Set하면 Hips가 3.54 m 어긋난다.
- 그래서 계약 값은 root 기준으로 둔다.
  - `body_position = inverse(root_rotation) · (bodyPosition_world − root_position / human_scale)`
  - `body_rotation = inverse(root_rotation) · bodyRotation_world`
- 재현할 때는 root Transform을 `root_position`과 `root_rotation`으로 놓고 `SetHumanPose(body_position, body_rotation, muscles)`를 호출한다. 두 root 배치에서 Hips와 손 위치 오차 0.000000 m, Hips 회전 오차 0.0000°를 확인했다.
- 미터 단위 world body 위치 = `root_position + root_rotation · body_position · human_scale`.

## 3. 학습용 벡터 (Phase 2 전처리 기준, 참고)

| 그룹 | 차원 | 원천 |
|---|---|---|
| Root position | 3 | `root_position` |
| Root velocity | 3 | `root_velocity` (로컬 프레임 변환 여부는 Phase 2에서 결정) |
| Root yaw | 2 | `root_rotation` → sin, cos |
| Body position | 3 | `body_position` (root 기준) |
| Body rotation | 6 | `body_rotation` → 6D |
| Muscles | 95 | `muscles` |
| Chair occupied | 1 | `chair_occupied` (이진, BCE) |
| **동적 상태 s 합계** | **113** | |
| 환경 c | 5 | `sit_anchor_position` 3 + anchor yaw sin, cos 2 |
| 행동 a | 5 | moveForward, turn, run, sit, stand |

## 4. 행동 의미 (TeacherController)

- 기록하는 행동은 **수락된 입력**이다. 원래 입력은 `debug.raw_action`에 둔다 (선택).
- 범위:
  - `moveForward`는 [0, 1]이다. 뒤 방향 이동은 없다 (CMU 확보분에 뒤로 걷기 클립이 없다).
  - `turn`은 [−1, 1]이다. root yaw 속도 = `turn × turn_rate`이고, 걷기 82.7°/s, 달리기 84.5°/s다. 이 값은 CMU 회전 클립의 회전 구간 평균이다.
  - `run`은 이진값이다.
  - 실제 yaw 응답은 `wave2_indoor03`에서 걷기 −82.700/+82.700°/s, 달리기 −84.500/+84.500°/s다. 해당 회전 중의 평균이다.
- 게이트 (수락 규칙):
  - `moveForward = 0`이면 `run = 0`, `turn = 0`이다 (제자리 회전 없음).
  - `sit`과 `stand`가 동시에 들어오면 둘 다 0이다.
  - 착석·유지·기립 중에는 이동, 회전, 달리기가 0이다.
  - `sit`은 Locomotion 중이고 착석 조건(아래)을 만족할 때만 1로 수락한다. 수락한 스텝의 이동 입력은 0이다.
  - `stand`는 SittingIdle 중일 때만 수락하고, 루프의 어느 위상에서든 바로 받는다. SittingDown 중에 들어온 stand는 버린다 (대기열에 넣지 않는다).
  - `chair_enabled = false`이면 `sit`, `stand`, `chair_occupied`는 항상 0이다.
- `sit`·`stand`는 impulse다 (누른 스텝에만 1).
- 착석 수락 조건: 목표 시작 root(SittingDown이 끝날 때 Hips가 SitAnchor에 오도록 역산한 자세)와 현재 root의 차이가 거리 **0.7 m** 이하, yaw **60°** 이하일 것 (P1-T6b에서 0.5 m / 45°에서 완화). 추가로 좌석 지지 콜라이더 확인(SitAnchor 직하 의자 지지면), 전방 접근 판정(등받이 뒤쪽 거부), 경로 장애물 검사(높이 0.55 m 구형 캐스트)를 모두 통과해야 한다.
  - 역산에 쓰는 SittingDown 끝 Hips 오프셋은 시작 root 기준 (−0.0061, −0.3826) m이다.
  - SittingDown 끝 body yaw는 시작 root 기준 +4.80°다.
- 좌석 정렬: 수락한 순간부터 **26 스텝**(Hips가 좌석에 닿는 113_15 f68) 동안 시작 자세에서 접촉 목표 root까지 C1 smoothstep으로 보간한다(순간이동 없음). 접촉 이후(27~52 스텝)는 클립 root motion에 최대 4 mm/스텝 이하의 미세 폐루프 보정만 더해 착석 후 옆 미끄러짐 없이 `SittingIdle` 진입 시 수평 오차를 약 14~15 mm로 유지한다.
- 클립 구간 (113_15 원본 프레임, 양끝 포함):
  - SittingDown f42–94
  - SittingIdle f94–136 (Loop Pose)
  - StandingUp f136–172
  - f94와 f136은 앞뒤 클립이 같은 원본 프레임을 공유한다. 전환 순간 debug 소속은 전환 진행률 0.5 이상인 다음 클립 기준으로 정한다. `wave2_seat03`의 우세 클립 라벨은 Down f93 → Idle f94, Idle f111 → Up f138, Up f172 → Locomotion Idle f125였다. 각 라벨은 블렌드에 기여한 다른 클립들의 샘플 시각까지 나타내지는 않는다.
- `chair_occupied`:
  - SittingDown 시각 ≥ 0.8667 s (클립 프레임 26 = f68)부터 1이다.
  - StandingUp 시각 ≥ 0.3333 s (클립 프레임 10 = f146)부터 0이다.
  - 그 사이(SittingIdle 포함)는 1이다.
  - `actions[t]`가 수락되면, Play 기록(`wave2_seat01~04`, `p1t6b_seat05`, `p1t6b_seat_wide01`, 4개 위상 검사 `p1t6b_phase_chk_0~3`) 모두 점유 시작은 `states[t+27]`, 해제는 `states[t+11]`이었다 (반스텝 허용치 `0.5/30 s`로 float32 1-ulp 경계 취약점을 제거해 `SittingIdle` 6개 위상 `cf=1,4,16,17,31,35`에서 동일 확인). 수락 입력 직후 상태 `states[t+1]`과는 각각 26, 10스텝 차이다. `action_semantics.observed_chair_delays_steps`는 에피소드에서 관찰한 지연을 `sit`, `stand` 배열로 남긴다. 이전 녹화에는 이 필드가 없을 수 있다.

## 5. 검증 규칙 (`python/tools/validate_recording.py` 구현 대상)

1. `len(states) == len(actions) + 1`. `t`는 0부터 연속이다.
2. `time`은 단조 증가한다. 인접 dt가 1/30 ± 1e-4 s 안에 있다 (제안값). 벗어난 프레임 수를 보고한다.
3. 모든 쿼터니언의 노름이 1 ± 1e-3이다. NaN과 Inf가 없다.
4. `len(muscles) == meta.muscle_count == 95`, `len(muscle_names) == muscle_count`.
5. `chair_occupied`, `run`, `sit`, `stand`는 {0, 1}이다. `moveForward`는 [0, 1], `turn`은 [−1, 1]이다. 4절 게이트 위반(전진 0인데 run/turn ≠ 0, sit과 stand 동시 1)은 실패다.
6. `root_velocity[t]`가 `(root_position[t]-root_position[t-1])/(time[t]-time[t-1])`과 **abs 1e-3 m/s + rel 1e-2** 안에서 일치한다. `t=0`은 0이다.
7. `schema_version`이 지원 목록(`0.1-draft`, `0.1`)에 있고, `representation`이 `humanpose`다.
8. `meta.motion_source`의 필수값(dataset, provider, revision, clips[].source_clip_id, source_sha256, source_frames)이 있다. 없으면 실패다. 해시가 확인 목록(`data/metadata/motion_source_allowlist.json`, model-dev 관리)과 다르거나, 출처가 미확인·혼합·합성·Mixamo이거나, `unlisted_clips`가 비어 있지 않으면 학습·평가에서 제외한다 (`--require-eligible`이면 실패).
9. 경고 (실패는 아님):
   - |muscle| > 1.5. 단 `Head Nod Down-Up`, `Head Tilt Left-Right`는 > 2.5일 때만 경고한다 (CMU 113_xx 변환 클립에서 이미 각각 2.313, 2.136이 나온다).
   - 수평 root 속도 > 5 m/s.
   - root yaw 속도 > 360°/s.

## 6. 출처 (P1-C1 17~18)

- 이용 조건은 `docs/asset_sources.md`에 기록돼 있다 (CMU: 연구·상업 사용 가능, 데이터 자체의 재판매 금지, 사사 문구 필수).
- 학습·평가에는 확인된 CMU 출처만 쓴다. Mixamo, 혼합, 미확인 출처 기록은 제외한다. 출처 확인만으로 Phase 게이트를 통과하지는 않는다.
- 현재 Teacher가 쓰는 클립과 원본 (`TrainWorld/Assets/LCWM/Animations/CMU/cmu_clips.json`, 전체 SHA-256은 HF LFS 해시와 일치, `results/roundtrip/cmu_analysis/sha256_vs_hf.txt`):

| 클립 | 원본 | 프레임 (양끝 포함) | Loop Pose |
|---|---|---|---|
| Idle | 113_21 | 122–267 | 예 |
| Walk | 16_15 | 16–50 | 예 |
| Run | 09_01 | 2–24 | 예 |
| SittingDown | 113_15 | 42–94 | 아니오 |
| SittingIdle | 113_15 | 94–136 | 예 |
| StandingUp | 113_15 | 136–172 | 아니오 |

Locomotion Blend Tree의 디버그 프레임은 동기화된 상태 위상에 선택 클립의 cycle offset(Run 0.5)을 더하고, 루프 위상을 선택 클립 길이에 곱해 계산한다. 단일 비루프 상태는 종료 키까지 계산한다. Unity가 여러 클립을 섞을 때 라벨은 우세 클립의 최근접 원본 키를 가리킨다. CMU 원본과 구간은 동일하며 Teacher용 Idle과 Run 목·머리 강도 및 Idle·Walk·Run 높이 보정은 DEVELOPMENT_LOG에 기록한다.

## 변경 이력

| 버전 | 날짜 | 변경 | 작성 |
|---|---|---|---|
| 0.1-draft | 2026-12-17 | PROJECT_SPEC 0.6 기반 초안 | 환경 구축 세션 |
| 0.1-draft (개정) | 2026-12-17 05:30 | P1-C1 질문 1~18 결정 반영. 실측값 반영: muscle 95와 이름 순서, human_scale 0.861705, body 좌표계(root 기준으로 변환). meta.motion_source 필수화, 행동 게이트와 의미, chair_occupied 경계, 검증 규칙 6·8·9 추가. 실제 dt, 전환 지연, 기록 순서는 Play 모드 실측 뒤 `0.1`로 확정 | unity-teacher |
| 0.1 | 2026-12-17 | Play dt·실행 순서·점유 지연 실측 및 우세 클립 위상 계산 확인 | unity-teacher |
| 0.1 (P1-T6b 파라미터 갱신) | 2026-12-17 10:45 | 스키마 구조 유지. `sit_accept` 0.5 m/45° → 0.7 m/60° 완화 및 좌석 지지·전방 접근·장애물 검사 추가, C1 smoothstep+폐루프 좌석 정렬, 반스텝 점유 경계(6개 위상 +27/+11 확인), CMU 독립 전신·목·흔들림 보정(출처·구간 불변) | unity-teacher |
