# Methodology (작성 중)

담당: `docs-recorder`. 구현된 코드와 계약 버전을 기준으로 쓴다. 구현 전인 절과 미실측 항목은 `[미구현]` 또는 `[TBD]`로 표시한다.

## 1. 시스템 개요 `[Phase 1~4 완료·게이트 통과 / Phase 5 진행 중 (P5-T3 학습 중)]`
PROJECT_SPEC 0.3 기준 3단계 파이프라인에 Phase 5 개선(상대 루트 변화량·모델 A·확장 C·취약 동작 보강·21채널 거리 센서·실시간 Interactive)을 확장했다:
1. **Unity Teacher Environment (Phase 1~2 완료, Phase 5 `P5-U4` 보강 완료):** `TrainWorld/Assets/LCWM/Scenes/TeacherScene.unity`에서 CMU MoCap 기반 12클립을 VRM 아바타(`character.vrm`)에 리타게팅하고, Phase 2 기본 실내 300 에피소드(`data/raw/p2_cmu_v1/`, 48,749 상태, `P2-V1` PASS) 및 Phase 5 취약 동작 보강 210 에피소드(`data/raw/p5_focus_v1/`, 45,720 상태, 210/210 PASS, `P5-U4`)를 생성했다.
2. **Python/PyTorch World Model (Phase 2~3 완료, Phase 5 `P5-T1`·`T2`·`D4`·`M5` 완료 / `P5-T3` 진행 중):**
   - Phase 2~3: `p2_cmu_v1` NPZ(`s` 113 / `c` 5 / `a` 5) 및 기본 `LatentWorldModel`(120,113 params) B/C 학습·`test` 1회 평가(`P3-V1` PASS).
   - Phase 5: 상대 루트 변화량·상대 앵커 조건(`r_t`)을 도입한 `model_p5.py`(A 138,804 / B·C 130,676 params)의 `P5-T1`(`P5-V1` PASS) 및 확장 5종 비교(`P5-T2`)를 통해 **`C H128h16`** (`checkpoints/p5cap_C_H128h16_full_s0/best.pt`, `130,676 params`)을 선정했다. 이어 통합 보강 데이터셋 `p5_focus_v1`(480건·89,546 상태, `P5-D4`)과 21채널 거리 센서 모델 `FocusC`(`136,820 params`, `P5-M5`)를 구축했고, `P5-T3`(5채널 vs 21채널 재학습)가 현재 **진행 중**이다.
3. **Unity Simulation & Interactive Environment (Phase 4 MVP-1 완료 / Phase 5 MVP-2 1차 연결 완료·후속 모델 재검증 전):**
   - `SimulationScene.unity`에서 Animator Controller 없이 예측 JSON 재생·비교·분기 시각화와 Unity FK 기반 MPJPE 계산을 완료했다(`P4-U1`, `P4-V1` PASS).
   - `InteractiveScene.unity` + 로컬 CPU TCP 서버(`python/realtime_p5.py`) + 표시 전용 통과 방지 옵션(`InteractiveRoomBounds`, 기본 OFF)을 구축해 1차 자동 실연결을 확인했으나(`P5-M2`/`U2`/`U3`), 기존 `p5t1_C`의 조기 착석 이탈로 `P5-V2a` 의자 기능이 차단됐으며 선정 모델(`H128h16`)·`P5-T3` 모델의 실시간 재검증은 진행 전이다.

## 2. Teacher 환경과 데이터 수집 `[Phase 1 완료 (P1-V1 PASS) · Phase 2 300건 수집 완료 (P2-V1 PASS)]`

본 절의 기준은 `docs/agents/TASK_BOARD.md`(Phase 1)와 `docs/state_contract.md`(`schema_version: 0.1`, `P1-T6b` 파라미터 갱신)이다. 실제 Unity 구현과 실측이 완료된 항목은 근거 파일과 함께 채웠고, 미구현·미판정 항목은 그대로 표시한다. 논문 형식 보고서 3절·재현 절차 초안은 [`docs/report/methodology_and_reproducibility_draft.md`](report/methodology_and_reproducibility_draft.md), 이동 MVP 영상 순서표는 [`docs/report/video_shotlist.md`](report/video_shotlist.md)에 둔다.

### 2.1 에셋 구성과 Humanoid 리타게팅 (P1-T0, P1-T1, P1-T2a, P1-T2b) `[검증됨 — Wave 1 실측 반영]`
- **VRM 아바타 (`TrainWorld/Assets/Character/character.vrm`):** VRM 1.0, VRoid Studio 2.17.1, SpringBone joint 237 (`docs/asset_sources.md`). VRM을 FBX로 변환하지 않으며 메시·머티리얼·본 구조는 수정하지 않는다.
  - **임포터 확정 (P1-T0, `[검증됨]`):** `TrainWorld/Assets/LCWM/Editor/MixamoHumanoidSetup.cs`(`LCWM/Setup/Configure VRM Importer`)로 `UniVRM10.VrmScriptedImporter`(GUID `f66ead3390398f443aa127b741826ad9`)의 `RenderPipeline`을 `Auto` → `UniversalRenderPipeline`(`RenderPipeline: 2`)로 고정 후 `SaveAndReimport`했다. 하위 에셋 1,010개, Avatar `humanoid`(`isHuman=True`, `isValid=True`), 루트 컴포넌트 `Vrm10Instance`, 머티리얼 20개 모두 `VRM10/Universal Render Pipeline/MToon10`(`shader.isSupported=True`)을 확인했다.
  - **VRM Avatar 실측 (P1-T1, `[검증됨]`):** humanoid 매핑 **54 / 55**(`HumanTrait.BoneCount` 55, 누락: `Jaw`), `HumanTrait.MuscleCount` **95**, `Animator.humanScale` **0.8617**(Y Bot T-Pose 1.0352), rest Hips 높이 0.8154 m(Standing Idle 중 root 기준 0.805 m), rest Head 높이 1.3078 m, 렌더러 bounds 1.319 × 1.576 × 0.754 m.
- **채택 모션 출처 — CMU FBX (`gbionics/cmu-fbx`, rev `d18e9d3d14c08318eaa6c0602a6ead7fac40e58c`) `[검증됨 — Play·P1-T6b·G1 PASS / 시각·접지 부분 검증]`:**
  - 사용자가 CMU FBX를 채택했으며(`docs/asset_sources.md`), **향후 모델 학습과 평가는 출처가 확인된 CMU 기반 기록만 대상으로 하고 Mixamo 및 혼합 기록은 제외한다.**
  - 원 출처(`https://mocap.cs.cmu.edu/`, `https://mocap.cs.cmu.edu/faqs.php`): 연구·상업 제품 사용 및 허가 없는 복사·수정·재배포 무료, 변환본 포함 데이터 자체 직접 재판매 금지, `mocap.cs.cmu.edu` 및 `NSF EIA-0196217` 출처 표기 필수. 변환 경로: CMU → cgspeed BVH → RancidMilk Blender/Auto-Rig Pro (`Anims_Only FBX`) → `gbionics/cmu-fbx`.
  - **원본 12개 확보 구분 (`sha256_vs_hf.txt`, `cmu_clips.json`, `frame_map.json`, `09_01` 직접 대조):**
    - *최신 Teacher용 변환 원본 10개 → 12클립:* `113_21`(`Idle` `f122–267`), **`16_15`(`Walk` 주기 루프 `f16–50`, 35f, Loop Pose)**, **`09_01`(`Run` 주기 루프 `f2–24`, 23f, Loop Pose; 로컬·`cmu_clips.json`·HF `X-Linked-ETag` SHA-256 일치)**, 이동 6클립(`16_17`, `16_19`, `16_41`, `16_44`, `16_08`, `16_33`), `113_15` 분할 3클립(`SittingDown` `f42–94`, `SittingIdle` `f94–136`, `StandingUp` `f136–172`). `P1-T6b` 전신·목·흔들림 보정에서도 위 12클립 출처(`cmu_clips.json`, SHA-256, `source_frames`)는 불변이다.
    - *초기 개별 클립 실험 보존 (`16_55`, 05:05 `verify_summary.csv`):* 초기 비루프 `Walk`(`16_15` `f1–117`, 117f)와 `Run`(`16_55` `f1–45`, 45f)을 포함한 12클립은 05:05 PlayableGraph 1/30 s 수동 평가 완료(비루프 10개 Hips/발 오차 `0.00000 m`·muscle `0.00290~0.02694`, 루프 2개 `Idle`/`SittingIdle` 이음새 L2 `0.078`/`0.080`). `16_55` 기록은 초기 실험 근거로 보존한다.
    - *제외 원본 1개 (`140_06`):* 선 Idle(`f6–60`) 루프 이음새 불연속으로 미사용 제외. (`127_03`은 가속 위주라 05:25 평가 후 Assets 삭제, 해시 기록만 보존.)
  - **현재 검증·한계 구분:** 최신 주기 루프 `Walk`(`16_15` `f16–50`)·`Run`(`09_01` `f2–24`)을 포함한 Teacher Play 녹화, 계약 `0.1`(P1-T6b 파라미터 갱신), Controller 없는 Round-trip 재현(`G1 PASS`, `msg_9774c83a3e12`), `P1-T7`·`P1-P2` 및 **`P1-V1` CMU 대체 기준 AC1~8 PASS (`verifier msg_7f56367c5aef`, `PROJECT_SPEC.md` 미수정)**까지 완료했다 (`2.2~2.5절`). 단, `09_01`의 원본 분석 CSV는 `[미생성]`이고, 시각·접지 품질은 `[부분 검증]`(전환부 머리 변화량 피크 증가·일부 지지발 수평 속도 악화 등 한계 기록), **Phase 2는 사용자 승인 대기(학습 미착수)**다.
- **제외된 기존 모션 출처 — Mixamo FBX 리타게팅 (8종, Wave 1 참고 이력 `[검증됨 — 학습·평가 제외]`):**
  - 재현 스크립트: `TrainWorld/Assets/LCWM/Editor/MixamoHumanoidSetup.cs`(`LCWM/Setup/Configure Mixamo Humanoid`). `Y Bot@T-Pose.fbx`를 `Human` + `CreateFromThisModel`(`Y Bot@T-PoseAvatar`, `isHuman=True`, `isValid=True`, 52본 매핑)로 생성하고, 나머지 7개는 `Human` + `CopyFromOther`로 동일 Avatar를 공유한다 (계층 차이는 T-Pose의 `Alpha_Joints`·`Alpha_Surface` 2개뿐, Console Avatar 오류·경고 없음).
  - 다운로드 확인 사항 (`docs/asset_sources.md`): `FBX for Unity`, 동적 애니메이션 클립 `Without Skin`, `30 FPS`. 다운로드 UI의 클립별 `In Place` 체크 여부와 `Y Bot@T-Pose.fbx`의 `Skin` 선택 옵션 자체는 `[미확인]`(추정 금지). 단, Unity 실측상 `Walking`/`Running`은 root 이동이 있다(In-place 아님).
  - **약관·학습 제한 근거 (`docs/asset_sources.md`):** [Adobe General Terms of Use](https://www.adobe.com/legal/terms.html) 제17조(C)·18.1조(영문 해석 기준)는 명시적 예외 없이 파생 데이터의 직간접 ML 학습 및 테스트를 제한한다(일반 이용 안내 [Adobe HelpX FAQ](https://helpx.adobe.com/creative-cloud/faq/mixamo-faq.html)와 구분되는 [Adobe Community FAQ](https://community.adobe.com/questions-696/mixamo-faq-licensing-royalties-ownership-eula-and-tos-589400?lang=en)의 원본 무료 재배포·ML 학습 제한 포함). 원본 FBX 8개·`.meta` 8개는 루트 `.gitignore`에서 제외 완료했다(`character.vrm`은 미제외). Mixamo 기반 Unity 자세 기록은 파생 데이터로 판단되며 별도 허가가 미확보 상태이므로 **학습 및 모델 평가에서 제외할 것을 권고**하고(독립적인 모션과 구분), 모델 학습을 보류한다.
  - **클립별 실측 및 Import 설정 표 (`DEVELOPMENT_LOG.md` 04:30 `P1-T1`, `P1-T2b`):** (`averageSpeed`는 Y Bot 단위, 모든 클립 30 fps·`hasRootCurves=True`·`humanMotion=True`)

| 클립 (`Assets/Character/`) | 용도 | 길이 (s) / 프레임 | Root Motion / `averageSpeed` / root 이동 | Loop Time | Root Transform Bake (Rot / Pos Y / Pos XZ) | 비고 |
|---|---|---|---|---|---|---|
| `Y Bot@T-Pose.fbx` | Source Avatar | 0.033 / 2 | 0 / 없음 (정지) | off | on(Orig) / on(Orig) / on(Orig) | `CreateFromThisModel` |
| `Y Bot@Standing Idle.fbx` | Idle | 6.000 / 181 | 0 / 없음 (제자리) | on | on(Orig) / on(Orig) / on(CoM) | `CopyFromOther` |
| `Y Bot@Walking.fbx` | Walk | 0.967 / 30 | `(0.0017, 0, 1.5475)` / `z +1.501 m` (In-place 아님) | on | on(Orig) / on(Orig) / **off** | root 이동 있음 |
| `Y Bot@Running.fbx` | Run | 0.700 / 22 | `(0.0386, 0, 3.3282)` / `z +2.445 m` (In-place 아님) | on | on(Orig) / on(Orig) / **off** | root 이동 있음 |
| `Y Bot@Left Turn.fbx` | 좌회전 | 1.167 / 36 | 각속도 `-1.345 rad/s` / `yaw -89.9°`, XZ `0.026 m` | on | **off** / on(Orig) / **off** | 제자리 root 회전 |
| `Y Bot@Right Turn.fbx` | 우회전 | 1.167 / 36 | 각속도 `+1.346 rad/s` / `yaw +90.0°`, XZ `0.026 m` | on | **off** / on(Orig) / **off** | 제자리 root 회전 |
| `Y Bot@Stand To Sit.fbx` | SittingDown / StandingUp(역재생) | 2.233 / 68 | `(0.003, -0.132, -0.155)` / `z -0.332 m`, body `Y -0.312 m` | **off** | on(Orig) / on(Orig) / **off** | 역재생 `offset 0` 실측 통과 |
| `Y Bot@Sitting Idle.fbx` | SittingIdle | 6.400 / 193 | 0 / 없음 (제자리) | on | on(Orig) / on(Orig) / on(CoM) | `CopyFromOther` |

  - **Root Motion 정책 및 Sandbox Play 검증 (P1-T2b `[검증됨]`, 정책은 P1-T4 재확인 필요):**
    - **정책 (A):** 클립 root motion + `Animator.applyRootMotion = true` 채택(Walking/Running이 In-place가 아니므로 발 미끄러짐 방지, Y는 Original bake로 전 구간 `rootY = 0.000`, Idle·Sitting Idle은 CoM XZ bake로 전환 시 점프 방지).
    - **Sandbox Play 모드 실측 (`TrainWorld/Assets/LCWM/Sandbox/RetargetTest.unity`, 캡처 `results/roundtrip/p1t2b_sandbox/*.png`):** Walk 1.315 m/s(`z +2.635` / 2.00 s), Run 3.004 m/s(`z +6.015` / 2.00 s), LeftTurn `-82.4°` / RightTurn `+74.3°`(1.17 s), StandToSit root `z -0.286 m`(VRM 스케일, Hips `0.808 → 0.440 m`), SittingIdle Hips `0.453~0.490 m`.
    - **역재생(StandUp, `speed = -1`) 실측 (`[검증됨]`):** Unity 6000.3.11f1에서 `speed = -1` 상태의 `normalizedTime`은 진입 시 0에서 시작해 증가하며 `nt = 0`이 클립 끝(앉은 자세)이다. **`offset 0`(기본값)으로 진입 시** Hips `0.452 → 0.806 m` 연속 상승·root `z +0.285 m`·`nt ≈ 1.0`(2.2 s)에서 정상 기립을 실측했다(`offset 1`은 첫 프레임부터 서 있는 자세로 튀어 오동작). 따라서 P1-T3에서는 SittingIdle → StandUp 전이를 `offset 0`, 완료 판정을 `normalizedTime >= 1`로 두며 별도 역방향 클립은 불필요하다.

### 2.2 Teacher 씬, Animator 및 제어기 (P1-T3, P1-T4, P1-T6b) `[검증됨 — 재빌드·T6b 보정 Play 실측 / 시각·접지 품질 부분 검증]`
- **TeacherScene (`TrainWorld/Assets/LCWM/Scenes/TeacherScene.unity`, `TeacherSceneBuilder.cs`):**
  - **1차 재빌드 및 `wave2_seat04` 접촉 실측 (보정 전 기준선, `08:53`, `results/roundtrip/teacher_scene/seat04_contact_frames.csv`, `seat04_contact_side_check.png`):** `Chair2` 윗면 `0.5600 m`, VRM 치마 제외 피부 접촉 기준 `0.3506 m`, 배율 `0.62613255`, Play `ChairURP` 적용 확인. `wave2_seat04` 안정 유지(`t=94~195`, 102f) `SitAnchor` 수평 거리 평균 `87.44 mm`(`84.80~89.59 mm`), 피부 최소 수직 간격 평균 `+2.46 mm`(`-0.13~+3.77 mm`), 최대 관통 `0.13 mm`(4f), 전환부 착석 진입 최대 `3.63 mm`(10f)·기립 최대 `3.91 mm`(3f). *(기존 약 `0.5 mm`는 상의 자락 포함 정적 배치 기준, 약 `34 mm`는 다른 기록의 단일 시점 `t=73` 수평 차이, `seat_check_side_front.png`는 0.48 m 밑면 오측정 구배치다. 위 접촉 수치는 G1 Round-trip 재현 오차와 구분한다.)*
  - **`P1-T6b` 착석 허용 범위 완화(`0.7 m / 60°`), 순수 피부 좌석 재측정 및 `p1t6b_seat05`/`seat_wide01` 실측 (`10:45`, `results/roundtrip/p1t6b/`):**
    - `MeasureSeat()`를 순수 피부(`Body_00_SKIN`, 치마·상의 자락 제외) 기준으로 정정해 `contactY = 0.3730 m`, `Chair2` 배율 **`0.6661`**, `SitAnchor = (0.0153, 0.4807, 2.3768)`로 갱신하고 Base Layer `iKPass = true`를 활성화했다.
    - 착석 수락 조건을 `0.5 m / 45°` → **`0.7 m / 60°`**로 완화하고 좌석 지지 콜라이더(`no_seat_support`), 전방 접근(`behind_chair`), 높이 `0.55 m` 경로 구형 캐스트 장애물(`obstacle`) 검사를 추가했다. 정렬은 접촉 전 26스텝 C1 smoothstep 보간 + 접촉 후(27~52스텝) 최대 `4 mm/스텝` 미세 폐루프 보정으로 변경했다.
    - **착석 경계 테스트 (`results/roundtrip/p1t6b/sit_boundary_tests.csv`, `results/roundtrip/p1t7/isolated_controls.csv`):**
      - 기존 `sit_boundary_tests.csv` 10행은 그대로 유지된다(10/10 일치; 단, 이 파일의 `no_seat_support` 행은 `dist_m=2.0000`에서 `distance`로 거부되었고 장애물 행은 없음).
      - 보완 단독 시험 `results/roundtrip/p1t7/isolated_controls.csv`에서 **동일 조건(거리 `0.5500001 m`, 각도 `0°`, 전방 `0.9317596 m`)** 아래 `ok`(`accepted=True`, `reason=ok`), `no_seat_support`(`accepted=False`, `reason=no_seat_support`), `obstacle:T7Block`(`accepted=False`, `reason=obstacle:T7Block`) 3건을 단독 대조 확인했다.
    - **`p1t6b_seat05` 접촉 실측 (`p1t6b_seat05_contact_frames.csv`, `p1t6b_seat05_contact_side_check.png`, G1 재현 오차와 별개):** `Hips XZ − SitAnchor XZ` 수평 오차가 `wave2_seat04` 시작 `85.40 mm`(안정 평균 `87.44 mm`) → **`p1t6b_seat05` 시작 `t=94` `13.97 mm`, 안정 구간(`t=94~195`, 102f) 평균 `15.04 mm`**(`10.60~19.15 mm`)로 크게 줄었다. 순수 피부(`Body_00_SKIN`) 최소 수직 간격은 시작 `t=94` `-0.34 mm`(1정점, `skin_box15_vs_anchor +0.57 mm`), 안정 구간 `t=94~195` 평균 **`+1.21 mm`**(`-0.81~+3.18 mm`, 관통 20프레임·최대 1정점), 전환부 `SittingDown`(`t=68~93`) 최대 관통 `6.41 mm`(21f)·`StandingUp`(`t=198~206`) 최대 관통 `4.75 mm`(3f)다.
    - **확대 범위 `p1t6b_seat_wide01` (`0.62 m, 54°`, `p1t6b_seat_wide01_contact_frames.csv`, `p1t6b_seat_wide01_contact_side_check.png`):** 시작 `t=73` `13.97 mm`, 안정 구간(`t=73~150`, 78f) 수평 평균 **`14.94 mm`**(`10.60~19.15 mm`, 최대 스텝 이동 `46.4 mm`, 순간이동 없음), 순수 피부 수직 간격 평균 **`+1.39 mm`**(`-0.81~+3.18 mm`, 관통 12프레임·최대 1정점).
- **Teacher Animator Controller (`Assets/LCWM/Animation/TeacherController.controller`, 데이터 수집 전용):** Locomotion 1D(Idle=`113_21` `f122–267` / Walk=`16_15` `f16–50` / Run=`09_01` `f2–24`), SittingDown(`113_15` `f42–94`), SittingIdle(`f94–136`), StandingUp(`f136–172`).
- **08:49 1차 보정 기준선 (`wave2_indoor02` → `wave2_indoor03`, `results/roundtrip/wave2_motion_summary.json`, `wave2_motion_frames.svg`):**
  - Generic `113_21` Idle의 기준 자세 대비 머리 편차 최대 `61.44°`(Play `wave2_indoor02` `62.50°`)와 발바닥 들림을 해소하기 위해 목·머리 강도(Idle `0.18`·Run `0.55`), 몸 높이(Idle `+15`·Walk `-24`·Run `-20 mm`), Run Blend Tree 위상 `0.5` 오프셋(실내 Run 발 위상 RMSE `2.54 cm` vs 반대 위상 `79.57 cm`), 우세 클립 위상 환산을 적용했다. 동일 입력 `wave2_indoor02 → wave2_indoor03`(351 actions / 352 states, `11.7 s`, 실내 X `-3.74~3.05 m`, Z `-4.45~4.44 m`)에서 머리 편차 최대 Idle `62.50→11.30°`·Run `22.66→9.27°`·Walk `29.64→6.41°`, 단독 주기 발 이음새 `< 0.3 µm`, Play 직진 속도 Walk `0.951`/Run `3.036 m/s`, 횡이동 Walk `-3.77 cm/69f`·Run `+1.74 cm/27f`, yaw 응답 Walk `±82.70`·Run `±84.50°/s`를 확인했다.
- **`P1-T6b` CMU 독립 전신·목·흔들림 보정 (`10:45`, `results/roundtrip/p1t6b/p1t6b_summary.json`, `indoor03_vs_indoor04_strips.png`):**
  - *Mixamo 오프라인 육안 비교 분리 (`mixamo_vs_cmu_{before,after}_{34,side}.png`):* 동일 VRM·정사영 카메라로 격리 PreviewScene에서 시각 비교만 수행했고, Mixamo 수치·곡선·자세는 보정값·Controller·기록에 일절 사용하지 않았다.
  - *보정 기법 (`CmuClipConverter.cs`, `TeacherController.OnAnimatorIK`; CMU 12클립 출처·SHA-256·`source_frames` 불변):* 목·머리 고정 감쇠(`0.18`)를 제거하고 클립별 정적 마커 DC 오프셋만 제거한 뒤 동적 움직임을 보존하며 5-tap 무위상 평활 적용(전 6클립); `Spine/Chest Left-Right` 좌우 흔들림 감쇠(`0.50~0.65×`) + 3-tap 평활; `Idle/Walk/Run` 골반 Y 튐(`yGain 0.55~0.85` + 3-tap)·회전 지터(`Slerp 0.35`) 완화; `Idle` 굽은 무릎·뒤젖힘 완화; `Walk` 자체 다리 위상 기반 반대 위상 팔 스윙·흉곽 역회전; `Run` 팔꿈치 개방·대칭 스윙; 클립별 발바닥 높이 보정(`Idle +40`, `Walk -16`, `Run -19`, `113_15 +20 mm`); `OnAnimatorIK`(`footIKToSoleOffset = 0.0088 m`) 발 바닥 관통 방지·지지발 고정 IK 및 회전 시 시선 선행(`SetLookAtPosition`) 추가.
  - **평균·전반 개선 (`wave2_indoor03 → p1t6b_indoor04`, `wave2_seat04 → p1t6b_seat05`, `p1t6b_summary.json`):**
    - `Idle`: 머리 기울기 평균 `9.62° → 4.95°`(최대 `11.30 → 9.89°`, std `1.99 → 1.54°`, `|ΔHead|` 최대 `2.02 → 1.12°`), 흉곽 평균 `3.85 → 3.04°`(`|ΔChest|` 최대 `2.42 → 0.81°`), 골반 Y `max|ΔY|` `3.13 → 2.18 mm`, 발바닥 최저 `-17.32 → -1.57 mm`.
    - `Walk` / `WalkLeft` / `WalkRight`: 팔 스윙 진폭 `0.145 → 0.553`(약 3.8배), 흉곽 평균 `|ΔChest|` `0.44→0.34°` / `0.39→0.30°` / `0.38→0.27°`, 발바닥 최저 `Walk -19.62 → -10.94 mm`, `WalkLeft -11.59 → -9.67 mm`, `WalkRight -10.21 → +0.56 mm`.
    - `Run` / `RunLeft` / `RunRight`: 머리 기울기 평균 `6.68→3.39°` / `6.42→3.50°` / `6.49→3.22°`(최대 `9.27 → 6.06~6.50°`), 골반 Y std `27.37 → 20.69 mm`(`max|ΔY|` `24.30 → 18.21 mm`), 흉곽 최대 `|ΔChest|` `2.40 → 1.75~1.79°`, 팔 스윙 `0.468 → 0.700`, 발바닥 최저 `-8.02/-8.09 → +2.48~+2.64 mm`(관통 0).
    - `seat04 → seat05` 착석·기립: `SittingIdle` 머리 기울기 평균 `23.68 → 14.39°`(최대 `26.72 → 18.10°`), `StandingUp` 평균 `40.58 → 24.62°`(최대 `51.26 → 32.13°`), 부츠 최저점 `SittingDown -24.55 → -10.97 mm`, `StandingUp -15.45 → -3.23 mm`.
- **보정 후 한계·악화 항목 구분 (`[부분 검증]`, `p1t6b_summary.json` — 위 평균 개선과 반드시 분리):**
  - **전환 순간 머리 변화량(`|ΔHead|`) 증가 및 착석 숙임 구간 평균 상승:**
    - `indoor04`: `Walk`는 `|ΔHead|` 평균이 `0.34 → 0.29°`로 줄었으나 전환 순간 **`|ΔHead|` 최대가 `0.78° → 3.39°`**로 증가했고(머리 기울기 평균 자체도 `3.55 → 3.92°` 소폭 상승), `Run`은 `|ΔHead|` 평균 `0.49 → 0.76°`·**최대 `1.24° → 2.05°`**(`RunLeft` `1.24→2.02°`, `RunRight` `1.24→1.80°`)로 증가했다.
    - `seat05`: 전환 순간 `|ΔHead|` 최대가 `Idle` `6.93 → 8.72°`, `SittingDown` `1.91 → 10.04°`(평균 `0.78→1.55°`), `SittingIdle` `0.97 → 5.39°`(평균 `0.32→0.59°`), `StandingUp` `5.89 → 6.87°`(평균 `1.14→1.31°`)로 증가했다. 또한 `SittingDown` 머리 기울기 평균은 기존 상향 DC 편향 제거 후 상체 전방 숙임(`59.4°`)을 따르면서 `21.61 → 33.43°`(최대 `31.68 → 57.04°`)로 측정됐다.
  - **일부 지지발 수평 속도(`soleY <= 15 mm` 발 본 추정치) 악화:** `Walk`(`0.546 → 0.515 m/s`), `WalkRight`(`0.619 → 0.601 m/s`), `RunLeft`(`0.618 → 0.613 m/s`)는 소폭 개선·유지됐으나, **`Idle` `0.149 → 0.224 m/s`, `WalkLeft` `0.422 → 0.482 m/s`, `Run` `0.497 → 0.552 m/s`, `RunRight` `0.559 → 0.658 m/s`**(`seat05` `Idle 0.110→0.167`, `SittingDown 0.082→0.122`, `SittingIdle 0.031→0.041 m/s`)에서는 **악화**되었다. 위 수치는 발 본과 발바닥 높이로 간접 추정한 값이며, 위치 기반 Foot IK만으로는 회전 전용 클립 부재 및 root yaw 적용 중 발 미끄러짐을 완전히 제거하지 못한다.
  - **잔여 발 관통 및 원본 경계 한계:** 전환부 잔여 발 관통(`Walk -10.94 mm`, `WalkLeft -9.67 mm`, `SittingIdle -12.73 mm`), `Idle` 3/4 시점 앞코 미세 들림, `SittingDown` 시작 구간(`113_15 f42`)의 기립 말단 숙임은 원본 구간 경계와 리타게팅 한계로 남아 있다.
- **런타임 스크립트 (`TrainWorld/Assets/LCWM/Scripts/`):** `ActionData`, `TeacherController`, `HumanoidPoseAdapter`, `StateRecorder`, `EpisodeRunner`, `VRMPoseRenderer`, `SequencePlayer` Play 모드 실행 검증 완료(`DEVELOPMENT_LOG.md` 08:53·10:45). 추론 경로(`SimulationScene`)에서는 Animator Controller·클립 재생·규칙 기반 이동을 사용하지 않는다.

### 2.3 상태·행동 데이터 계약과 기록 파이프라인 (P1-C1, P1-T5, P1-T6b) `[검증됨 — 계약 0.1 확정·T6b 파라미터 갱신]`
- **기준 계약:** [`docs/state_contract.md`](state_contract.md) **`schema_version: 0.1`** (`CONTRACT CHANGE 0.1-draft → 0.1`, `10:45 P1-T6b` 파라미터 갱신 — 스키마 구조·CMU 출처 불변).
- **시뮬레이션 시간 및 실행 순서 실측 (`[검증됨]`):**
  - 고정 30 Hz: `EpisodeRunner`에서 1 렌더 프레임 = 1 스텝, `Time.captureDeltaTime = 1/30`. `time[t]`는 에피소드 상대 시각(s, `double R`), `float32`는 `G9`로 직렬화한다. 인접 `dt` 허용 오차 `1e-4 s`, `wave2_indoor03` 및 `P1-T6b` 7개 신기록 실측 최대 편차 **`< 1.739e-9 s`**(`1.738e-9 s`).
  - 기록 시점 순서: Play에서 `Vrm10Instance.UpdateType = LateUpdate`(기본 순서 `0`) 이후 `StateRecorder.LateUpdate`(실행 순서 **`32000`**) 실행을 확인했다.
  - 정렬: `states[t]` → 수락된 `actions[t]` 적용 → 1 스텝 → `states[t+1]` (**T개 action, T+1개 state**). 리셋은 에피소드 경계에서만 수행하고, 좌석 정렬은 접촉 전 26스텝 C1 smoothstep + 접촉 후 최대 `4 mm/스텝` 미세 폐루프 보정으로 순간 이동이 없다.
- **상태·행동·출처 규약 (`v0.1` + `P1-T6b` 파라미터 갱신 요약):**
  - `"humanpose"` 단독, `muscle_count = 95`, `human_scale = 0.861705`, `body_position`/`body_rotation`은 `HumanoidPoseAdapter`로 root 기준 변환(`Write(Read())` Hips·손 위치 오차 `0.000000 m`, 회전 `0.0000°`).
  - 행동: `moveForward [0, 1]`, `turn [-1, 1]`(걷기 `82.7°/s`·달리기 `84.5°/s`), `run`/`sit`/`stand` 이진(impulse), `moveForward=0`이면 `run=turn=0`, `sit`/`stand` 동시 1 금지, `chair_enabled=false`이면 `sit`/`stand`/`chair_occupied` 0. 착석 수락 조건은 `P1-T6b`에서 **`0.7 m / 60°`**(및 좌석 지지·전방 접근·경로 장애물 검사)로 갱신됐다.
  - 점유 지연 관측: 반스텝 허용치(`0.5/30 s`)로 float32 1-ulp 취약점을 제거한 뒤 `wave2_seat01~04`, `p1t6b_seat05`, `p1t6b_seat_wide01`, `p1t6b_phase_chk_0~3`(`SittingIdle` 6개 위상 `cf = 1, 4, 16, 17, 31, 35`) 전 건에서 수락 `actions[t]` 기준 점유 시작 `states[t+27]`, 해제 `states[t+11]`을 확인했다(다른 의자 배치·재착석은 `[미검증]`).
  - 출처(`R8` 상시 검사): `meta.motion_source` 필수, `data/metadata/motion_source_allowlist.json` 대조, 미확인·Mixamo·혼합·`unlisted_clips` 비공백 시 학습·평가 제외(`--require-eligible` 실패). `R9` 경고(`|muscle|>1.5`, 단 `Head Nod/Tilt > 2.5`).

### 2.4 State Round-trip 재현 및 오차 검증 (P1-T5b, P1-T6, P1-T6b) `[검증됨 — G1 독립 판정 PASS (msg_9774c83a3e12)]`
- **재현 파이프라인 (`MotionAudit.Replay`):** 새 VRM 인스턴스에서 Animator를 끄고 Controller를 제거한 상태에서 기록 JSON만으로 `SequencePlayer.Seek`을 실행해 Teacher 기록 원본과 비교했다 (`DEVELOPMENT_LOG.md` 08:53·10:45).
- **G1 합격 기준 및 독립 판정 결과:** 사용자 확정 G1 기준(`TASK_BOARD.md` P1-T6, `#14 e131`)은 **Root 위치 최대 `< 1 mm`, Hips 위치 최대 `< 1 cm`, 본 회전 평균 `< 1°` · 최대 `< 5°`**다. `P1-T6b` 현행 7건 엄격 통과 및 재현 3건(`p1t6b_indoor04`, `p1t6b_seat05`, `p1t6b_seat_wide01`)을 대상으로 **`lcwm-verifier` 독립 판정 PASS (`msg_9774c83a3e12`)**를 확정했으며, 이에 따라 `P1-T7`에 착수했다.
- **오차 실측 요약 (`results/roundtrip/summary.json` [Wave 2], `results/roundtrip/p1t6b/p1t6b_summary.json` 및 `results/roundtrip/p1t6b_*.csv` [T6b]):**
  - **Wave 2 (`wave2_indoor03`, `wave2_seat03`, `wave2_seat04`):** Root 위치·yaw 최대 **`0.0`**, Hips 위치 최대 **`< 5.34e-7 m`**, 프레임별 본 회전 평균 최대 **`< 0.048°`**, 개별 본 최대 **`< 1.180°`**.
  - **`P1-T6b` 보정본 (`p1t6b_indoor04`, `p1t6b_seat05`, `p1t6b_seat_wide01`):**
    - `p1t6b_indoor04`: Root `0.0`, Yaw `0.0`, Hips `≤ 5.33e-7 m`, 평균 본 회전 `≤ 0.0332°`, 최대 본 회전 `≤ 0.6031°`.
    - `p1t6b_seat05`: Root `0.0`, Yaw `0.0`, Hips `≤ 4.81e-7 m`, 평균 본 회전 `≤ 0.0479°`, 최대 본 회전 `≤ 1.1797°`.
    - `p1t6b_seat_wide01`: Root `0.0`, Yaw `0.0`, Hips `≤ 4.77e-7 m`, 평균 본 회전 `≤ 0.0479°`, 최대 본 회전 `≤ 1.1797°`.

| 동작 / 에피소드 | Root 위치 max (m) | Root yaw max (deg) | Hips 위치 max (m) | Hips 높이 max (m) | 본 회전 평균 max (deg) | 개별 본 max (deg) | 근거 파일 |
|---|---|---|---|---|---|---|---|
| Idle (`wave2_indoor03`) | `0.0` | `0.0` | `4.77e-7` | `5.96e-8` | `0.0122` | `0.0967` | `results/roundtrip/summary.json` |
| Walk (`wave2_indoor03`) | `0.0` | `0.0` | `5.33e-7` | `5.96e-8` | `0.0248` | `0.4438` | `results/roundtrip/summary.json` |
| Run (`wave2_indoor03`) | `0.0` | `0.0` | `5.33e-7` | `5.96e-8` | `0.0316` | `0.2217` | `results/roundtrip/summary.json` |
| WalkLeft / WalkRight (`wave2_indoor03`) | `0.0` | `0.0` | `2.46e-7` / `2.67e-7` | `5.96e-8` | `0.0248` / `0.0248` | `0.4438` / `0.4437` | `results/roundtrip/summary.json` |
| RunLeft / RunRight (`wave2_indoor03`) | `0.0` | `0.0` | `4.92e-7` / `2.38e-7` | `5.96e-8` | `0.0316` / `0.0315` | `0.2224` / `0.2217` | `results/roundtrip/summary.json` |
| SittingDown (`seat03` / `seat04`) | `0.0` | `0.0` | `2.46e-7` / `2.46e-7` | `5.96e-8` | `0.0160` / `0.0153` | `0.2578` / `0.2578` | `results/roundtrip/summary.json` |
| SittingIdle (`seat03` / `seat04`) | `0.0` | `0.0` | `2.40e-7` / `2.40e-7` | `5.96e-8` | `0.0071` / `0.0071` | `0.0681` / `0.0681` | `results/roundtrip/summary.json` |
| StandingUp (`seat03` / `seat04`) | `0.0` | `0.0` | `2.46e-7` / `2.40e-7` | `5.96e-8` | `0.0479` / `0.0479` | `1.1797` / `1.1797` | `results/roundtrip/summary.json` |
| **전체 구간 (`p1t6b_indoor04`)** | **`0.0`** | **`0.0`** | **`5.33e-7`** | — | **`0.0332`** | **`0.6031`** | `results/roundtrip/p1t6b/p1t6b_summary.json` |
| **전체 구간 (`p1t6b_seat05`)** | **`0.0`** | **`0.0`** | **`4.81e-7`** | — | **`0.0479`** | **`1.1797`** | `results/roundtrip/p1t6b/p1t6b_summary.json` |
| **전체 구간 (`p1t6b_seat_wide01`)** | **`0.0`** | **`0.0`** | **`4.77e-7`** | — | **`0.0479`** | **`1.1797`** | `results/roundtrip/p1t6b/p1t6b_summary.json` |

### 2.5 자동 행동 시퀀스 생성과 계약 검증 (P1-T7, P1-P1, P1-P2, P1-V1) `[P1-V1 CMU 대체 기준 AC1~8 PASS / Phase 2 승인 대기]`
- **자동 행동 시퀀스 생성기 및 `p1t7_v3` 실측 (`ActionSequenceGenerator.cs`, `data/raw/p1t7_v3/`, `results/roundtrip/p1t7/` `[검증됨]`):**
  - `TeacherScene` Play에서 `LCWM.ActionSequenceGenerator.Generate("p1t7_v3", 7101, 12)` (`revision: T6b-CMU/T7-v3`, 계약 `v0.1` 유지)를 실행해 `System.Random(seed)` 시드별로 `Chair2`·`Table1`·캐릭터 위치·yaw·속도·구간 길이를 무작위 배치했다(의자 측면 보행 후 전방 `60°` 회전·Gate 확인).
  - **실제 생성량 (`data/raw/p1t7_v3/`, 시드 `7101~7112` 12개 고유 배치):** **12파일, 총 1,759 states / 1,747 actions** (`IdleWalkRunStop` 4, `WalkApproachSitStand` 4, `WalkRightWalkStop` 2, `WalkLeftWalkStop` 2). 총 15시도 중 테이블 간섭으로 3회 재추첨(`7111 attempt 1: table`, `7108 attempt 1: table@58` · `attempt 2: table@51`)이 발생했고, 진단·재생성 파일(`diagnostic_v1`, `partial`)은 `results/roundtrip/p1t7/` 아래 분리해 수량에서 제외했다.
  - **생산 측 자가 검증 (`results/roundtrip/p1t7/{manifest.json,eligible.txt,check.py,check.txt}`):**
    - `validate_recording.py --require-eligible data/raw/p1t7_v3`: **12/12 PASS, 0 FAIL, 0 excluded** (`12 PASS + source-eligible + not excluded`), 전 파일 `max |dt - target| = 1.738e-9 s`, `dt outlier frames = 0`, `training_eligible = True`.
    - 착석·기립 4개(`p1t7_v3_7103`, `7106`, `7109`, `7112`) 모두 점유 지연 `sit +27 / stand +11` 확인.
    - 결정론 재현: 별도 Play `Generate("p1t7_replay", 7103, 1)`에서 `7103` 배치·행동·201상태 완전 동일(`identical states True`).
    - 제어 코드·12개 `.anim`·씬·`Table1`/`Chair2` 프리팹·에피소드 SHA-256 및 배치/거부 사유는 `results/roundtrip/p1t7/manifest.json`에 기록.
  - **시드 예약과 실제 생성 구분:** 실제 생성된 배치는 시드 **`7101~7112`**(`data/raw/p1t7_v3/` 12건)이며, 시드 **`7200~7299`**는 향후 학습 제외(held-out)용 새 배치로 **예약만 되어 있고 미생성(`[미생성]`)**이다. 본 학습 목표 규모(30,000~60,000프레임) 수집도 `[미구현]`이다.
  - **`root` 경계 검사 범위 한계:** 방 내부 `±5.95 m`, 가구 세계 AABB, 의자 앞 `1 m` 접근 및 프레임별 검사는 **벽·테이블 `root` 반폭 `0.22 m`**, **의자 로컬 반폭 `0.12 m`(착석·기립 및 전환 제외)** 기준의 `root` 위치 검사다. **전신 메시 접촉(사지·메시와 벽·가구 충돌)은 `[미검증]`**이다.
- **계약 자동 검증 및 기존 15건 제외 관리 (`python/tools/validate_recording.py`, `data/metadata/recording_exclusions.json`, `model-dev` 2026-12-17 `[검증됨]`):**
  - 계약 `0.1` 프로필(`R0~R9`, 출처 R8 상시 검사, 점유 전환 지연 보고·일치 검사, `recording_exclusions.json` 정확한 `episode_id` 매칭) 및 회귀 테스트 `test_motion_source.py` **64/64 PASS**.
  - **기존 `data/raw` 루트 15건 (`wave2_*` 8건 + `p1t6b_*` 7건):** `validate_recording.py --require-eligible` 기준 **13 PASS, 2 FAIL**(`wave2_indoor01`/`02` R8 실패 원본 보존), **15건 전부 `scope: [training, model_evaluation]` 제외**(`diagnostic` 8, `superseded_pre_fix` 4, `pre_t6b_calibration` 3; 학습 후보 0건). 제외는 검증·G1 재현 검사를 건너뛰지 않으며, `P1-P2`는 새 `P1-T7` 배치(`data/raw/p1t7_v3/`)만 집계한다.
- **`P1-P2` 독립 일괄 검증·분포 요약 및 `heldout_plan.json` (`model-dev` 완료, `data/metadata/p1p2_p1t7_v3/{aggregate.json,inputs.json,validation_report.json,validation_report.txt}`, `data/metadata/heldout_plan.json` `[검증됨]`):**
  - `python/tools/aggregate_batch.py`로 `data/raw/p1t7_v3/` 12건(시드 `7101~7112`)만 독립 집계(기존 15건 미포함, 단위 회귀 `test_motion_source.py` **64/64 PASS**): `--require-eligible` **12/12 PASS, 0 FAIL, 출처 적격 12, 제외 0, R9 경고 0**, 전 건 `T+1`(1,747 actions / 1,759 states, `58.23 s`), `manifest.json` 1:1 대조 일치(SHA-256·시드·시퀀스·상태 수 일치, 시작 위치 오차 최대 `4.94e-9 m`).
  - 분포 요약(`aggregate.json` 및 `DEVELOPMENT_LOG.md` 11:02 `lead` 재집계 정정): 행동 활성 비율 `moveForward 0.420`(**정정: `0/1` 이진 문구는 오류이며, 1,747스텝 중 `0`은 1,014개, 양수 733개는 연속값 `0.836921573~0.997795999`, 정확히 `1`은 0개**)·`turn 0.126`(좌 72 / 0 1,527 / 우 148)·`run 0.056`(이동 중 `98/733`)·`sit 0.0023`·`stand 0.0023`; 수평 속도(m/s) 중앙값 `0.275`, p75 `0.613`, p95 `1.80`, 최대 `3.07`(`< 0.05 m/s` `622/1,747`); 착석 원 입력/수락/점유 전환 각 4회(`+27/+11`, 관찰값 보고). *(한계: 12건은 분포 판단에는 소표본이며, 이 배치에는 거부된 `sit`/`stand` 사례가 없어 거부 경로는 집계되지 않았다.)*
  - 평가 시드 예약(`data/metadata/heldout_plan.json`): 시드 **`7200~7299`**를 `meta.generator.seed` 기준으로 학습·정규화 통계에서 제외하고 모델 평가 전용으로 예약했다(`status: reserved_not_generated`, `generated_evaluation_episodes: []` — **예약만, 미생성**).
- **`P1-V1` 최종 판정 (`verifier msg_7f56367c5aef`, `DEVELOPMENT_LOG.md` 11:02 `lead` 정정):** **CMU 대체 기준 AC1~8 PASS** (`PROJECT_SPEC.md` 원문 미수정). `data/raw/**/*.json` 전체 재귀 집계는 **27건(5,600 states)**이며(검증 보고의 34건은 G1 7건 중복 합산), **제외 15건**(`wave2_*` 8건 + `p1t6b_*` 7건)과 **신규 검증 배치 12건**(`data/raw/p1t7_v3/`, 1,759 states)을 구분한다. **Phase 2는 사용자 승인 대기 중이며 모델 학습은 미착수**다.

## 3. 데이터 수집 확장 및 전처리 (Phase 2 — `P2-T1`, `P2-P1`, `P2-V1`) `[검증됨 — V1~V10 PASS]`

근거: `DEVELOPMENT_LOG.md` (11:27 `P2-T1`, 13:06 `P2-P1`, 13:20 `P2-V1`), `results/roundtrip/p2_cmu_v1/{README.md,manifest.json,eligible.txt,check.txt}`, `data/metadata/p2_cmu_v1_preprocess.json`, `data/normalization/p2_cmu_v1.json`, `data/metadata/heldout_plan.json`, `python/preprocess.py`, `python/dataset.py`.

### 3.1 Phase 2 실내 데이터셋 생성 (`P2-T1`)
- **생성 환경 (`CmuRoom`, `ActionSequenceGenerator.Phase2`):** Unity `6000.3.11f1` `TeacherScene` Play에서 `Furniture_ges1/scene.unity`의 바닥(`Plane001`), 벽(`Box066`), 창(`Box065`), 벽지(`Plane002`), 천장(`Cube (1)`), 배경과 장식 가구(`sek1~4`, `bed1~2`, `tumba_fur`)를 런타임 배치하고 `URP/Lit` 복사본과 실시간 방향광·점광원을 적용했다(원본 구형 `LightingData`는 누락·호환 경고로 미사용). 시드마다 `System.Random(seed)`로 `Chair2`·`Table1`·캐릭터 배치 및 4종 시퀀스(`IdleWalkRunStop`, `WalkApproachSitStand`, `WalkLeftWalkStop`, `WalkRightWalkStop`)를 추첨했다.
- **규모 및 검증:** 총 1,423회 시도 중 **300 에피소드 수락**, 총 **48,749 상태 / 48,449 전이(행동)** (에피소드 길이 88~265 상태, 생성 `262.19 s`, `185.93 states/s`). 예비본(`p2_empty_pilot`, `p2_replay_room1`, `p2_replay_room2`)은 `results/roundtrip/` 아래 분리 보존해 제외했다. `validate_recording.py --require-eligible data/raw/p2_cmu_v1` **300/300 PASS, 제외 0**. 시드 `8100~8105` 6건 재실행 시 990 상태·행동·환경 일치(의자 AABB 최대 `2.38e-7 m` 차이).
- **수집 한계:** 전 300 에피소드가 `chair_enabled=true`·`sit_anchor_position.y = 0.4807 m` 고정이며, 충돌 검사는 root 반폭 `0.22 m`·의자 로컬 반폭 `0.12 m`·AABB 기준이므로 전신 메시·옷·연속 충돌을 보장하지 않는다.

### 3.2 벡터 인코딩, 에피소드 분할 및 train 전용 정규화 (`P2-P1`, `P2-V1`)
- **고정 벡터 규약 (`preprocess_version: p2-preprocess-1`, `schema_version: 0.1`, `human_scale = 0.861704588`):**
  - 상태 `s` (113차원): `root_position` 3(world m), `root_velocity` 3(world m/s 유지), `root_yaw` sin/cos 2(`atan2(R[0,2], R[2,2])`), `body_position` 3(root-local / `human_scale`), `body_rotation_6d` 6(회전 행렬 앞 두 열, Gram-Schmidt 역변환), `muscles` 95(`meta.muscle_names` 순), `chair_occupied` 1(이진).
  - 환경 조건 `c` (5차원): `sit_anchor_position` 3(world m), `sit_anchor_yaw` sin/cos 2. 추가 가구 배치는 `manifest_layout_per_episode` 메타데이터로만 추적하고 모델 입력 `c`에 넣지 않는다.
  - 행동 `a` (5차원): 수락된 `moveForward [0,1]`, `turn [-1,1]`, `run/sit/stand {0,1}`. `debug` 필드는 읽지 않는다.
  - float32 역변환 최대 오차: `root_rotation`·`body_rotation` 각 `2.957559e-06°`, 기타 채널 `0.0`.
- **에피소드 단위 시드 분할 (`data/processed/p2_cmu_v1/{train,val,test}.npz`):**
  - `train`: 시드 `8100~8339`, **240 에피소드** (38,898 상태 / 38,658 전이, 1,288.60 s, 8+8 윈도우 35,058개, SHA-256 `ecfe4bce612b…`).
  - `val`: 시드 `8400~8429`, **30 에피소드** (4,928 상태 / 4,898 전이, 163.27 s, 8+8 윈도우 4,448개, SHA-256 `bfe9a17ea5c3…`).
  - `test`: 시드 `7200~7229`, **30 에피소드** (4,923 상태 / 4,893 전이, 163.10 s, 8+8 윈도우 4,443개, SHA-256 `ce7cbfdde445…`). 평가 예약 `7200~7299`(`data/metadata/heldout_plan.json`) 중 **`7230~7299` 70건은 미생성 예약**(`partially_generated`) 상태다.
- **train 전용 정규화 (`data/normalization/p2_cmu_v1.json`, SHA-256 `f085a5e3415c…`):** `train` 240건에서만 평균·표준편차를 계산한다. `chair_occupied`는 `mean=0, std=1` 유지, 행동 `a`는 비정규화, `std < 1e-6` 상수 채널은 `std=1.0` 고정(`state` 54개: `root_position.y`, `root_velocity.y`, 눈 4, 턱 2, 발가락 2, 어깨 4, 손가락 40; `env` 1개: `sit_anchor_position.y`).
- **독립 검증 (`P2-V1`):** 회귀 테스트 `test_preprocess.py` 21 + `test_motion_source.py` 64 = **85/85 OK**, `verifier` V1~V10 전 항목 PASS(임시 경로 재실행 시 NPZ 3종·정규화 JSON SHA-256 비트 일치, `train.npz` 재계산 최대 차이 `0.0`).

## 4. 모델 구조 및 학습 (Phase 3 — `P3-M1`, `P3-T1`) `[검증됨 — B/C 완료, 모델 A 미구현]`

근거: `python/model.py`, `python/rollout.py`, `python/train.py`, `python/configs/train_p3_base.json`, `checkpoints/p3t1_{B,C}_full_s0/config.json`, `results/train_runs/p3t1_{B,C}_full_s0.json`, `DEVELOPMENT_LOG.md` (13:20 `P3-M1`, 13:24~14:19 `P3-T1`).

### 4.1 아키텍처 (`LatentWorldModel`, 모델 B/C 공용)
- **Encoder:** MLP `113 → 128 → 64 → 32` (ReLU), 파라미터 `24,928`.
- **Latent Dynamics:** 1-layer `GRUCell`, 입력 `concat(z_t [32], a_t [5], c [5]) = 42` → 은닉 `h_t` `128`, 파라미터 `66,048`.
- **Projection:** Linear `128 → 32` (`z_{t+1}`), 파라미터 `4,128`.
- **Decoder:** MLP trunk `32 → 64 → 128` (`10,432`) + 연속 헤드 `128 → 112` (`14,448`) + 이진 헤드 `128 → 1` (`chair_occupied` logit, `129`), 합계 `25,009`.
- **총 파라미터 수:** **120,113** (50만 이하 조건 충족; `state_dict` `487,713 B`, `param_bytes` `480,452 B`, optimizer 포함 ckpt `1,472,037 B`). train 상수 채널 54개는 정규화 출력 `0`(=train 평균)으로 고정하고 손실에서 제외한다.
- **비교 범위:** 모델 **A**(직접 상태 GRU)는 Phase 5 범위로 **미구현**이다. 따라서 Phase 3에서는 동일 구조의 **모델 B(single-step 학습)**와 **모델 C(multi-step rollout 학습)**만 비교하며 경량화 효과는 주장하지 않는다.

### 4.2 손실 함수, Rollout 규약 및 학습 설정
- **GT 비누설 Rollout (`python/rollout.py`):** `warmup()`만 context `C=8` 프레임(`s_0..s_7`, `a_0..a_6`)의 GT를 Encoder에 입력한다. 이후 `rollout_from()`은 예측 잠재 `ẑ`·은닉 `h`와 행동 `a_t`·환경 `c`만 사용해 `ŝ_8..ŝ_(8+H-1)`을 자기회귀 예측한다. 분기 예측은 `clone_latent()`로 `(z, h)`를 독립 복제한다. (`test_model.py` 17/17 OK 및 `P3-V1`에서 미래 GT NaN/난수 치환 시 120프레임 출력 비트 동일·Encoder 호출 8회 확인.)
- **목적 함수:**
  - 모델 **B**: `L_recon + L_single` (`w_recon=1.0, w_single=1.0, w_multi=0.0`).
  - 모델 **C**: `L_recon + L_single + L_multi` (`w_recon=1.0, w_single=1.0, w_multi=1.0`, multi-step `horizon=8`).
  - 연속 6그룹(`root_position`, `root_velocity`, `root_yaw`, `body_position`, `body_rotation_6d`, `muscles`)은 정규화 공간 MSE(각 가중치 `1.0`), `chair_occupied`는 `BCEWithLogitsLoss`(`w_binary=1.0`), `w_latent=0.0`.
- **학습 절차 (`python/train.py`):** 1단계 단일 배치 overfit(64 윈도우, 500 step) → 2단계 소규모(train 20% 48건·5 epoch) → 3단계 본 학습(train 전체 240건·35,058 윈도우, `batch_size=64`, `Adam lr=1e-3`, FP32, `seed=0`, `max_epochs=50`, `val_own_total` 기준 `patience=8`). B·C 모두 `50 epoch` 상한 도달(조기 종료 미발동), `best_epoch=47` 선택(`checkpoints/p3t1_{B,C}_full_s0/best.pt`). 학습 전 `lcwm` env의 numpy BLAS를 MKL → OpenBLAS로 교체해 `OMP: Error #15`를 해소했다(사용자 승인 `e190`, 회귀 113/113 OK).

## 5. 평가 프로토콜 및 Phase 3·4 결과 요약 (`P3-E1`~`P4-V1`) `[검증됨 — Phase 3·4 게이트 통과]`

근거: `python/configs/eval_p2_cmu_v1.json`, `python/evaluate.py`, `python/evaluate_model.py`, `python/evaluate_efficiency.py`, `python/export.py`, `python/README.md`, `results/p3t1_{val,test}_table.md`, `results/metrics.csv`, `results/efficiency.csv`, `results/figures/p3t1_*`, `results/prediction_sequences/p4/manifest.json`, `results/roundtrip/p4_sim/{README.md,scene_audit.json,playmode_check.json,gt_roundtrip_summary.json,fk_mpjpe_summary.{csv,json}}`, `docs/experiment_notes.md`, `DEVELOPMENT_LOG.md` (14:16~15:10).

### 5.1 Phase 3 정량 평가 및 효율 (`P3-E1`, `P3-T1`, `P3-V1`)
- **평가 프로토콜 (`p3e1-v1`):** 고정 윈도우 manifest(`results/eval_windows/p2_cmu_v1_{val,test}.json`, `context=8`, 시작 `0`·간격 `15`, `val` 324 / `test` 326 윈도우) 위에서 `h = 1, 15, 30, 60, 120` 프레임(0.033~4.0 s)을 역정규화 공간에서 평가한다(`h=120`은 길이 부족으로 `val` 7건·`test` 4건 제외, 각 91 윈도우).
- **지표:** `root_pos_err_m`, `yaw_err_deg`, `muscle_mae`(95) 및 `muscle_mae_active`(train 비상수 근육), `pelvis_rot_err_deg`(world 골반 측지 각), `pelvis_pos_err_m`(world 골반 위치), `chair_acc`·`chair_bal_acc`(임계 0.5). 관절별 회전 오차와 MPJPE는 Unity FK를 통해 Phase 4(`5.2절`)에서 산출했다.
- **비교 대상 및 test 1회 원칙:** 정지 기준선(`baseline_hold`), GT 오라클 sanity(`baseline_gt`, 전 지표 0 확인), 모델 `B`, 모델 `C`, 그리고 표현 한계 분리 진단 `*_recon_oracle`(`Decoder(Encoder(GT 미래))`, 예측 결과 아님). `test`(시드 `7200~7229`)는 사용자 승인(`e198`)과 사전 기록(`DEVELOPMENT_LOG.md` 14:18) 후 `best.pt`로 **1회만 평가**했다. 추후 root 변화량 표현 변형 모델은 `val`로 확정한 뒤 `test`를 별도 1회 개봉 예정으로 사전 기록돼 있다.
- **핵심 결과 (상세 표·그림·효율은 [`docs/experiment_notes.md`](experiment_notes.md)):**
  - `test` 기준 **`C`는 `h=15~120` 전 지표에서 정지 기준선과 `B`를 일관되게 능가**한다(`h=60`: root `0.5784 m` vs 기준선 `0.9576`·`B` `2.0060`, yaw `14.06°` vs `34.35°`·`45.07°`, active muscle MAE `0.0251` vs `0.1486`·`0.1100`, chair 균형 정확도 `0.991` vs `0.460`·`0.564`). `B`는 노출 편향으로 `h=15~120` root·yaw가 정지 기준선보다 크게 발산한다.
  - **`h=1` 한계 분해:** `h=1`에서는 정지 기준선(`test` root `0.0134 m` / yaw `0.41°`)이 `B`(`0.0491 m` / `0.73°`)와 `C`(`0.0724 m` / `1.12°`)보다 작다. 재구성 오라클 진단상 `h=1` 오차의 75.0~81.5%(root)·77.3~88.1%(yaw)가 절대 world root를 32차원 잠재로 복원할 때 발생하는 표현 한계다.
  - **효율 및 독립 검증 (`P3-V1` PASS):** 파라미터 `120,113`, `state_dict` `487,713 B`, Peak VRAM `105.2 MiB`(alloc), `batch=1` FP32 60프레임 rollout 지연 CUDA `35.23~35.26 ms` / CPU(6 threads) `10.31~10.37 ms`(단 `P3-V1` 재측정에서 10~20% 편차 관측, Unity 렌더링 FPS 미포함). `P3-V1` 6개 항목 PASS로 Phase 3→4 게이트를 통과했다.

### 5.2 Phase 4 예측 JSON 내보내기, VRM 재생·시각화 및 Unity FK MPJPE (`P4-X1`, `P4-U1`, `P4-V1`)
- **예측 상태 JSON 내보내기 (`P4-X1`, `python/export.py`, `results/prediction_sequences/p4/`):**
  - `checkpoints/p3t1_{C,B}_full_s0/best.pt` (`C` SHA-256 `c0f6051d…`, `B` `f997ad55…`, epoch 47)로 `test` split에서 **56개 계약 0.1 HumanPose JSON + `manifest.json`**을 생성했다(`test_export.py` 6/6 OK, 재실행 57파일 SHA-256 일치, 미래 GT 잡음 치환 불변, 역정규화 왕복 오차 위치 `4.8e-7 m`·muscle `1.2e-7`·회전 `4.8e-6°`).
  - 예측 오차를 참조하지 않는 결정론적 이벤트 규칙으로 **Playback**(4 시퀀스 첫 시드 `7200`/`7201`/`7202`/`7204`, 12파일), **Comparison**(6 범주 `straight`/`run`/`stop`/`turn_left`/`turn_right`/`sit_stand`, 각 128상태 `context 8 + h120`, 18파일), **Imagination**(2 시작점 `7202__s052`·`7205__s054` × 6분기 `stop`/`straight`/`run`/`turn_left`/`turn_right`/`sit` × `C`/`B` + `gt_sit`, 각 69상태, `rollout.clone_latent` 독립 복제, 26파일)을 구성했다.
  - 모든 예측 JSON에 `generated_by_model=true`, `generator.type="model"`(학습 혼입 차단), 체크포인트·데이터·코드 SHA-256, `future_gt_input=false`를 기록한다.
- **`SimulationScene` Animator 비의존 및 GT 재생 일치 (`P4-U1`):**
  - `TrainWorld/Assets/LCWM/Scenes/SimulationScene.unity`는 `TeacherScene`과 분리되며 `VRMPoseRenderer` + `SequencePlayer`로만 구동한다. `scene_audit.json` 및 Play 모드 런타임 검증(`playmode_check.json`, 프레임 37, `playmode_runtime_check.png`) 모두 `animators_with_controller=0`, `enabled_animators=0`, `forbidden_teacher_components=[]`, `pass=true`이며 Teacher 생성 경로 4개 핵심 파일 SHA-256도 불변이다.
  - GT Round-Trip(`gt_roundtrip_summary.json`, `p2_cmu_v1_{7200,7201,7202}` 총 455프레임·54본): `root_pos_max_m=0`, `root_yaw_max_deg=0`, `hips_vs_teacher_ref_max_mm ≤ 0.000478 mm`, 54본 위치 평균 `0.0113~0.0144 mm`·최대 `≤ 1.0243 mm`, 회전 평균 `0.0049~0.0060°`·최대 `≤ 1.1750°`.
- **Unity FK 기반 MPJPE (`results/roundtrip/p4_sim/fk_mpjpe_summary.{csv,json}`):**
  - Unity `HumanPoseHandler.SetHumanPose`(`Animator` 비활성·Controller 없음)로 Comparison 6개 윈도우 × C/B(모델당 720 rollout 프레임)의 본 Transform을 직접 읽어 **Core 20 관절** 기준 월드 MPJPE와 골반(Hips) 정렬 상대 MPJPE, 월드·로컬 회전 오차를 계산했다(GT vs GT 자가 점검 `0.0000`).
  - **C (Core 20):** `h=1` World `55.97 mm` / Pelvis-Rel `2.29 mm` → `h=15` `90.91` / `5.40 mm` → `h=60` `567.39` / `44.11 mm` → `h=120` `2006.93` / `45.79 mm` (전체 평균 `841.53 mm` / `31.78 mm`, World Rot `16.84°`, Local Rot `2.78°`).
  - **B (Core 20):** `h=1` `47.38` / `2.17 mm` → `h=15` `748.93` / `59.93 mm` → `h=60` `2670.77` / `118.04 mm` → `h=120` `3400.19` / `92.84 mm` (전체 평균 `2513.07 mm` / `93.34 mm`, World Rot `54.91°`, Local Rot `9.85°`).
- **시각 근거, 독립 검증 (`P4-V1` PASS) 및 Phase 4 한계:**
  - Playback·Comparison(Overlay/SideBySide)·Imagination(3각도) 대표 스크린샷과 PNG 프레임 시퀀스는 `results/roundtrip/p4_sim/{playback,comparison,imagination}/`(총 156파일)에 저장했다. `lcwm-verifier` **V1~V7 PASS**로 MVP-1 게이트를 통과했다(Core 20 FK MPJPE 재계산 최대 `0.001 mm` 차이; All-54·회전은 관절별 원자료 부재로 미재계산).
  - **Phase 4 핵심 한계 (상세는 [`docs/experiment_notes.md`](experiment_notes.md)):** (1) 첫 예측 프레임(상태 8) 수평 root 튐(C 중앙값 `0.112 m`·최대 `0.362 m`, B 중앙값 `0.037 m`·최대 `0.174 m`, 보정 없이 시각화), (2) B의 장기 발산 및 착석 전이 오류(R5 위반 4건 전부 B, Imagination `sit` 분기 착석 실패), (3) C 분기 행동 반응성 약함(`P4-V1` +2초 이동량: 직진 `0.38~1.18 m`, 좌회전 `0.31~0.33 m`, 달리기 `2.3~2.8 m`; 복제본 겹침으로 경로선 가시성 저하), (4) `ffmpeg` 미설치로 **MP4 미생성**(PNG 프레임 시퀀스로 대체). Spring Bone은 렌더링 효과이며 모델 성과가 아니다.

### 5.3 Phase 5 반응성 개선, C 확장 비교, 취약 동작 보강 및 21채널 환경 확장 (`P5-M1`~`P5-T3`) `[진행 중 — P5-T3 학습 중]`

근거: `python/model_p5.py`, `python/rollout_p5.py`, `python/model_p5_focus.py`, `python/preprocess_p5_focus.py`, `python/realtime_p5.py`, `results/p5/p5_val_table.md`, `results/p5cap/{p5cap_val_table.md,p5cap_val_summary.csv,idle_probe/idle_probe_summary.csv,long_analysis/long_analysis_compare.csv}`, `results/roundtrip/p5_focus_v1/{verification_report.json,production_eligible.json}`, `data/metadata/p5_focus_v1_preprocess.json`, `docs/experiment_notes.md`, `DEVELOPMENT_LOG.md` (15:04~02:03).

- **상대 루트 변화량 모델 A/B/C (`P5-M1`·`P5-E1`·`P5-T1`·`P5-V1` PASS):**
  - P3/P4에서 관찰된 `h=1` 절대 root 복원 튐과 분기 행동 반응성 저하를 해소하기 위해, 공통 이동 헤드 `MLP([h_(t+1), a_t, r_t] → 64 → 3)`가 현재 root 기준 상대 변위 `(dx, dz, dyaw)`를 예측해 누적하고 상대 앵커 조건 `r_t`(4차원)를 GRU 입력에 추가했다. 직접 상태 GRU **P5-A(`138,804`)**, 잠재 32 **P5-B/C(`130,676`)**를 고정 `p5e1-v1` val 프로토콜에서 비교(`test` 미사용)한 결과, P5-C·P5-A는 분기 속도가 train Teacher 기준의 `0.99~1.04`배로 개선되고 `h=60` root 오차가 `0.584 → 0.052 m`로 줄었으나, P5-C는 `h=120` 착석 유지·조기 이탈(10건 중 7건 기립 전 해제)과 무입력 자발 점유(13회) 한계를 보였다. P5-A와 P5-C의 파라미터 차이는 6%뿐이고 지연은 A가 약간 작아 잠재 압축의 경량화 효과는 입증하지 않았다.
- **C 확장 5종 비교 및 `C H128h16` 선정 (`P5-T2`, `DEVELOPMENT_LOG.md` 01:56):**
  - 기준 `p5t1_C`(`H128, h=8`) 대비 `H256`(`308,852`), `H384`(`585,332`, >500k), `H512`(`960,116`, >500k), `H128h16`(`130,676`, `horizon=16`), `H128sitw`(`130,676`, 착석 가중) 5종을 단일 변경 대조했다.
  - **`C H128h16` (`checkpoints/p5cap_C_H128h16_full_s0/best.pt`, `130,676 params`) 선정:** 착석 중간 끊김 `0/10`, 기립 전 해제 `0`, 무입력 자발 점유 `0`, 무입력 최대 표류 최소(`0.770 m`/평균 `0.385 m`), 기립 응답 `9/9`, `h=60` root(`0.0296 m`)·yaw(`0.41°`)·muscle(`0.0041`) 최소, `h=120` pelvis(`1.60°`)·Walk 장기 위상(`muscle 0.0066`, `pelvis 0.58°`) 최소, `root growth` 최소(`12.66`)를 파라미터·지연 증가 없이(`CUDA roll60 91.60 ms`, `CPU 25.66 ms`, GPU 공유 측정) 달성했다.
- **취약 동작 210건 생성 (`P5-U4`) 및 480건 통합 전처리 (`P5-D4`, `p5_focus_v1`):**
  - `P5FocusGenerator`로 7개 취약 시나리오(`long_idle`, `chair_front_no_sit`, `sit_early_stand` Δ53~60, `sit_varied_long` Δ61~180, `sit_repeat`, `loco_repeat`, `obstacle_stop`) **210건, 45,720 상태**(`train` 188건·41,062 / `val` 22건·4,658, 141 그룹, `210/210 PASS`, `verification_report.json pass=true`)를 생성했다.
  - `python/preprocess_p5_focus.py`로 기존 허용 270건(43,826 상태, `test` 미접근)과 통합해 **480건, 89,546 상태 / 89,066 전이** (`train` 428건·**79,960 상태** / `val` 52건·**9,586 상태** = `val_existing` 30건·4,928 + `val_focus` 22건·4,658)를 생성하고 무결성 검사 8종 `true`·480건 전원 레이아웃 복원(`bounds [-5.752563, -5.782439, 5.711513, 5.782439]` + 정적 가구 OBB)·센서 유한성을 검증했다.
- **21채널 환경 확장 (`P5-M5`, `FocusC`) 및 `P5-T3` 재학습 (`[진행 중]`):**
  - `python/model_p5_focus.py` `FocusC`는 기존 정규화 의자 앵커 5채널에, 매 스텝 현재 예측 `(pos, yaw)`에서 방 내벽·정적 가구 OBB(목표 의자 제외)까지 거리를 계산하는 **16방향 레이 센서**(Unity `+Z` 기준 시계방향 `22.5°` 간격, `[0, 5] m` 정규화)를 결합해 **21채널 환경 입력**을 GRU에 공급한다(**136,820 params**, `test_p5_focus_model.py` 14/14 PASS, 레이 마칭 최대 오차 `0.00099 m`, 미래 GT NaN 불변).
  - 현재 `P5-T3`에서 `H128h16` 기준 5채널(`p5focus_C_H128h16e5`, `130,676 params`) vs 21채널(`p5focus_C_H128h16e21`, `136,820 params`) 병렬 학습이 `p5_focus_v1` 위에서 **진행 중**이다(결과 미기재).
- **실시간 Interactive (`P5-M2`/`U2`/`U3`) 및 Phase 5 한계:**
  - 로컬 CPU TCP 서버(`python/realtime_p5.py`)와 `InteractiveScene.unity`(Animator Controller 0, `+53` 기립 게이트, 표시 전용 `InteractiveRoomBounds` 통과 방지 기본 OFF)는 1차 자동 실연결을 확인했으나, 선정 모델 `H128h16`·`P5-T3` 모델 기준 실시간 재검증과 사람 수동 키보드 조작은 진행 전이다. 단일 시드(`seed=0`), 착석 `val` 10건, GPU 공유 상태 지연 측정, `test` 미사용 한계가 적용된다([`docs/experiment_notes.md`](experiment_notes.md) 상세).

## 6. 관련 연구 (Related Work 초안, P2-R1)

근거: `docs/references/README.md`, 원문 PDF 대조 완료본 `docs/references/animegamer.md`, `docs/references/mvae_2103.14274.md`, 수업 안내 `docs/references/course_project_2026.md`.

### 6.1 영상 생성형 캐릭터 World Model: AnimeGamer
AnimeGamer(Cheng et al., 2025, arXiv:2504.01014)는 자연어 지시에 따라 애니메이션 캐릭터의 다음 게임 상태—동적 애니메이션 샷(비디오 클립)과 캐릭터 상태(stamina, social, entertainment)—를 예측하는 멀티모달 World Model을 제안했다 (Section 1, 3.1, p. 1–3). 첫 프레임의 CLIP 특징과 동작 설명의 T5 특징을 결합한 행동 인지 멀티모달 표현(`E_a`)을 만들고, `Mistral-7B` 기반 MLLM이 과거 이력과 현재 지시로부터 `N = 226`개의 연속 샷 표현 및 이산 상태·motion scope(Memflow optical flow 5단계, Appendix A p. 10) 토큰을 예측한 뒤, `CogVideoX-2B` 기반 확산 비디오 디코더(`D_a`)가 픽셀 영상으로 복원한다 (Section 3.2 p. 4–5, Appendix C.1 p. 11).

애니메이션 영화 10편에서 추출한 약 20,000개 클립(16프레임, 480×720)과 2,000라운드 벤치마크에서 AnimeGamer는 `CLIP-I` 0.8132(최고 기준선 GC 0.7960), `DreamSim` 0.7403(GC 0.6416), `GPT-4V` 종합 8.36(GC 6.42), 추론 시간 24 s/turn(기준선 25~63 s/turn)을 보고했다 (Table 1–2, p. 6). 그러나 공개 저장소 README 기준 저 VRAM 데모에도 GPU 2장(각 24 GB 이상), 단일 GPU 실행에는 60 GB 이상의 VRAM이 필요하며, 저자들도 맞춤 캐릭터·닫힌 도메인 평가 설정의 한계와 미학습 캐릭터 일반화를 향후 과제로 명시했다 (Section 5, p. 9). 또한 출력이 픽셀 영상으로 디코딩되므로 3D 엔진에서 관절 단위 조작·시점 변경·모션 재사용을 직접 수행하기 어렵다.

**본 연구와의 관계:** 본 연구는 AnimeGamer의 가중치를 경량화하지 않고, "행동 조건부 다음 상태 예측"이라는 설계 사상을 **구조화된 3D 캐릭터 상태 공간**으로 재해석한다. 공개된 요구 사양(GPU당 24 GB 이상) 대비 8 GB 소비자용 GPU(RTX 5060)에서 학습·추론 가능한 소형 모델을 목표로 하되, 동일 조건에서 AnimeGamer를 실행·비교하지 않으므로 **정량적 품질 우위를 주장하지 않고 구조·요구 자원 관점의 대비로만 활용한다.**

### 6.2 자기회귀 잠재 포즈 모델: Motion VAEs (MVAE)
Ling et al.(SIGGRAPH 2020, arXiv:2103.14274)의 Motion VAEs(MVAE)는 30 Hz 모션캡처 데이터(17분, 약 30,000프레임; Fig. 3 p. 5 기준 총 30,129프레임)로부터 현재 포즈를 조건으로 다음 포즈 분포를 예측하는 **1차 자기회귀 조건부 VAE**를 제안했다 (Section 3, p. 3–4). 포즈는 지면 투영 root 선·각속도와 캐릭터 로컬 공간의 관절 위치·속도 및 6D 방향(forward/up 벡터)으로 표현하며 차원별 z-score 정규화를 적용한다 (Section 3–3.4, p. 3–5). 3층 FFN 인코더(256 유닛, ELU, 잠재 차원 32)와 MANN 방식 6-expert Mixture-of-Experts 디코더(posterior collapse 방지를 위해 잠재 `z`를 모든 expert 층에 입력)를 `β = 0.2`로 학습하고, 실행 시에는 인코더를 버리고 디코더를 자기회귀로 돌리며 PPO 강화학습 정책이 잠재 `z`를 행동 공간으로 제어한다 (Section 3.1–3.4, 5, p. 4–7).

MVAE에서 본 연구와 직접 맞닿는 핵심 기법은 **Scheduled Sampling**이다. 표준 지도 학습만으로 학습한 자기회귀 모델은 추론 시 오차가 누적되어 관절이 흩어지지만(Fig. 4, p. 5), rollout 길이 `L = 8`(1/4초) 구간에서 GT 입력 확률 `p`를 `p = 1`(20 epoch) → 선형 감소(20 epoch) → `p = 0`(140 epoch)으로 낮추어 학습하면 공변량 이동을 억제하고 장기 안정성을 확보한다 (Section 3.4, p. 5). 저자들은 Table 1–2(p. 10)에서 모션캡처 대비 foot skating(기본 `β=0.2, K=6` 기준 Random 0.067~Path 0.30 cm/frame)과 joystick 응답 시간(전체 1.62초)을 보고하는 한편, 단일(non-mixture) 디코더의 평균 포즈 붕괴(Section 7.2, p. 10), 좌우 균형 데이터에서도 RL 탐색으로 생기는 우회전 편향(Section 7.5, p. 11), 데이터 분포·연결성 의존으로 인한 걷기 속도 정책 및 좁은 공간 탐색의 어려움(Section 7.6, p. 11)을 한계로 분석했다.

**본 연구와의 관계:** MVAE의 30 Hz 포즈 표현(root 상대 속도, 6D 방향, z-score 정규화)과 약 3만 프레임 데이터 규모는 본 연구의 데이터 파이프라인 설계 참고점이며, scheduled sampling(`L = 8`)은 모델 C의 multi-step rollout 학습(horizon 8)의 직접적인 선행 근거다. 반면 MVAE는 메모리 없는 1차 확률 모델 + RL 제어 구조를 택한 데 비해, 본 연구는 명시적 사용자 행동 벡터(`a_t`)와 환경 조건(`c_t`)을 입력받는 **결정론적 Latent GRU**를 사용해 단일 모델에서 직접 행동 조건부 미래 분기를 예측한다. 따라서 KL 항 부재에 따른 행동 반응성(분기 rollout)과 GRU 은닉 상태를 통한 장기 drift를 별도로 검증해야 한다.

### 6.3 본 연구의 위치와 한계 범위
본 연구는 메타버스컴퓨팅 World Models 범주에서, (1) 픽셀 비디오 대신 Unity Humanoid 구조화 상태를 예측해 VRM 아바타로 즉시 렌더링·자유 시점 관찰·모션 재사용이 가능하게 하고, (2) 소형 MLP Autoencoder + GRU와 multi-step rollout 학습의 효과를 A/B/C 비교 실험으로 검증하려는 시도다. 단, Unity Teacher가 생성한 데이터로 학습하므로 범용 영상 생성, 새로운 인간 동작 창조, 실제 물리 동역학 일반화를 입증하는 연구가 아님을 명시한다. 또한 [Adobe General Terms of Use](https://www.adobe.com/legal/terms.html) 제17조(C)·18.1조(영문 기준) 및 Adobe Community FAQ에 따라 Mixamo 원본·파생 기록과 혼합 기록은 학습·모델 평가에서 제외하며, 향후 모델 학습과 평가는 원 이용 조건·변환 경로를 대조 확인한 **CMU Graphics Lab MoCap (`gbionics/cmu-fbx`, rev `d18e9d3d…`)** 기반 기록만 사용한다 (`docs/asset_sources.md`).
