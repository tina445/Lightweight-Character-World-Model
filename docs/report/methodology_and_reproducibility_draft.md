# 기말 보고서 초안 — 방법론(3절), 데이터 출처 및 재현 절차

- 담당: `docs-recorder` · 기준 시각: 2026-12-17 11:04 KST
- 제출 형식 기준: `docs/references/course_project_2026.md` (5단계 논문 구조: Introduction / Related Work / Methodology / Experiments & Results / Conclusion & Future Work), `PROJECT_SPEC.md` 0.10.
- 중복 방지 원칙: 상세 에셋 표는 [`docs/asset_sources.md`](../asset_sources.md), 관련 연구(2절)와 개발 상세 메모는 [`docs/methodology.md`](../methodology.md), 필드 단위 데이터 규격은 [`docs/state_contract.md`](../state_contract.md)를 원본으로 두고 본 초안은 **논문 보고서 3절(Methodology) 및 부록(출처·재현 절차) 서술 골격**에 집중한다.
- 연구 무결성: 측정·실행하지 않은 수치는 모두 `[미측정]` / `[미검증]` / `[미구현]`으로 남긴다.

---

## 3. Methodology (논문 본문 3절 초안)

### 3.1 시스템 전체 파이프라인 `[Phase 1 완료 — P1-V1 CMU 대체 기준 AC1~8 PASS / Phase 2 승인 대기 · 학습 미구현]`
본 연구는 행동 조건부 다음 상태 예측(action-conditioned next-state prediction)을 픽셀 비디오 공간이 아닌 **Unity Humanoid 구조화 상태 공간**에서 수행하고, 예측 결과를 VRM 1.0 아바타로 직접 렌더링하는 경량 캐릭터 World Model 파이프라인을 구성한다 (`PROJECT_SPEC.md` 0.3).

```
[Unity Teacher Environment — 데이터 생성 전용]
CMU MoCap FBX (30 Hz) → Humanoid .anim 변환 → VRM + Teacher Animator / TeacherController
                                                      ↓ (LateUpdate 32000, 고정 30 Hz)
                                           State(t), Action(t), State(t+1) JSON (계약 v0.1)
                                                      ↓
[Python / PyTorch World Model — 미구현]
전처리(NPZ, train-only 정규화) → MLP Encoder → Latent GRU Dynamics → MLP Decoder → Predicted JSON
                                                      ↓
[Unity Simulation Environment — Round-trip 검증 / 모델 추론 미구현]
VRMPoseRenderer / SequencePlayer (Animator Controller 없음) → Playback / Comparison / Imagination
```

- **핵심 분리 제약:** Teacher Animator Controller는 오직 학습 데이터 생성에만 사용한다. 추론·재현 경로(`VRMPoseRenderer`, `SequencePlayer`)는 Animator Controller와 이동 규칙을 비활성화하고 상태 JSON만으로 VRM 자세를 복원한다.
- **현황 구분 (`DEVELOPMENT_LOG.md` 08:53·10:45·10:57·11:02·`verifier msg_7f56367c5aef`):** `P1-T6b`(G1 PASS), `P1-T7`(`data/raw/p1t7_v3/` 12건·1,759 states, 단독 거부 시험 `isolated_controls.csv`), `P1-P2`(`data/metadata/p1p2_p1t7_v3/`, `heldout_plan.json`)에 이어 **`P1-V1`에서 CMU 대체 기준 AC1~8 PASS (`msg_7f56367c5aef`, `PROJECT_SPEC.md` 미수정)**를 통과했다. `data/raw/**/*.json` 전체 재귀 집계는 **27건(5,600 states)**이며 제외 15건(`wave2` 8 + `T6b` 7)과 신규 검증 배치 12건(`p1t7_v3`, 1,759 states)을 구분한다. 단, (1) `P1-T7` 경계 검사는 `root` 반폭 기반이며 전신 메시 접촉은 `[미검증]`, (2) 평가 시드 `7200~7299`는 예약만(`reserved_not_generated`, `[미생성]`), (3) `P1-P2` 12건은 소표본·거부 `sit`/`stand` 미포함, (4) 시각·접지 품질은 `[부분 검증]`, (5) **Phase 2는 사용자 승인 대기이며 모델 학습·추론은 `[미구현]`**이다.

### 3.2 데이터 출처, 이용 조건 및 제외 원칙 `[검증됨]`
모델 학습과 평가 데이터의 법적·학술적 재현성을 확보하기 위해 모든 외부 에셋의 출처와 이용 조건을 원문 대조했다 (상세 표: [`docs/asset_sources.md`](../asset_sources.md)).

1. **캐릭터 아바타 (VRM 1.0):** `TrainWorld/Assets/Character/character.vrm` (VRoid Studio 2.17.1, 작성자 `tina` = 저장소 소유자 본인, VRM Public License 1.0, `creditNotation: required`). 메시·머티리얼·본 구조는 수정하지 않고 `UniVRM10.VrmScriptedImporter`(`RenderPipeline: 2`, URP 고정)로 임포트했다. 실측 사양: Humanoid 매핑 54/55(`Jaw` 누락), `HumanTrait.MuscleCount = 95`, `Animator.humanScale = 0.861705`, MToon10 URP 머티리얼 20개 (`P1-T0`, `P1-T1`, `P1-T3`).
2. **모션 데이터 (채택 — CMU Graphics Lab MoCap):**
   - 원 출처: Carnegie Mellon University Graphics Lab Motion Capture Database (`https://mocap.cs.cmu.edu/`, `https://mocap.cs.cmu.edu/faqs.php`). 연구·상업 제품 포함 무료 사용 및 허가 없는 복사·수정·재배포가 허용되며, **변환본을 포함해 데이터 자체를 직접 재판매하는 행위는 금지**된다.
   - 변환·배포 경로: CMU 원본 → cgspeed(Bruce Hahn) BVH → RancidMilk Blender + Auto-Rig Pro(Quaternius CC0 리타게팅, `Anims_Only FBX`) → Hugging Face `gbionics/cmu-fbx` 고정 리비전 `d18e9d3d14c08318eaa6c0602a6ead7fac40e58c` (`V1_01`, `license_name: cmu-mocap`). 확보·평가한 13개 FBX 전체의 SHA-256이 HF LFS `X-Linked-ETag`와 일치함을 확인했다 (`results/roundtrip/cmu_analysis/sha256_vs_hf.txt`).
   - **필수 사사 문구 (보고서·영상·README 공통 삽입):**
     > *"The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217."*
3. **기존 Mixamo 모션 제외 근거:** Adobe General Terms of Use(`https://www.adobe.com/legal/terms.html`) 제17조(C)·18.1조(영문 해석 기준) 및 Adobe Community FAQ 589400은 명시적 예외 없이 파생 데이터의 직간접 ML 학습·테스트와 원본 무료 재배포를 제한한다. 별도 허가가 없으므로 Mixamo 원본 8개·`.meta` 8개를 루트 `.gitignore`에서 제외했으며, **향후 모델 학습과 평가는 출처가 검증된 CMU 기반 기록만 사용하고 Mixamo 및 혼합 기록은 일체 제외한다.**
4. **환경·소프트웨어:** 방·가구 에셋 2종(`Pack Gesta Furniture #1`, `3D Game Asset - Table & Chair Sets`)은 Unity Asset Store EULA에 따라 공개 저장소에서 제외(`.gitignore`)하며, UniVRM 0.131.5는 MIT License를 확인했다.

### 3.3 CMU 30 Hz Humanoid 변환 — 초기 실험과 최신 Teacher 주기 클립 구분
`gbionics/cmu-fbx` 원본 FBX는 파일 메타 프레임레이트가 `0.00`으로 기록되어 있어 Unity Humanoid 직접 임포트 시 1 fps로 리셋되며 동작이 소실된다 (`DEVELOPMENT_LOG.md` 04:45). 이를 해결하기 위해 원본 FBX를 수정하지 않고 `Generic` + `Resample Curves off`(정확한 30 Hz 키, `0.03333 s`)로 읽은 뒤 `CmuRetarget.cs`와 `CmuClipConverter.cs`로 95개 muscle + `RootT`/`RootQ` 커브를 갖는 30 Hz Humanoid `.anim` 클립을 생성했다. 모든 원본에서 0번 프레임은 T-pose이므로 제외하며, 변환 프레임 대응 규칙 `converted k = source first + k`를 `results/roundtrip/cmu_convert/frame_map.json`에 기록한다.

보고서 서술 시 **초기 개별 클립 검증 실험**과 **최신 Teacher용 주기 루프 클립**을 명확히 구분한다:

| 구분 | 대상 클립 및 출처 | 검증 상태 및 근거 |
|---|---|---|
| **초기 개별 클립 실험 (보존, 05:05)** | 비루프 `Walk`(`16_15` `f1–117`), 비루프 `Run`(`16_55` `f1–45`), `Idle`(`113_21` `f122–267`), `SittingDown`/`SittingIdle`/`StandingUp`(`113_15` `f42–94`/`f94–136`/`f136–172`), 회전·정지 6종 | PlayableGraph 1/30 s 수동 평가 완료 (`results/roundtrip/cmu_convert/verify_summary.csv`): 비루프 10개 Hips·발 오차 `0.00000 m`·muscle maxabs `0.00290~0.02694`, 루프 2개(`Idle`/`SittingIdle`) 이음새 muscle L2 `0.078`/`0.080`·발 `0.5 mm`/`6.8 mm`. `140_06`은 선 Idle 불연속으로 제외, `127_03`은 가속 위주라 평가 후 Assets 삭제 |
| **최신 Teacher용 주기 루프 (`cmu_clips.json`, 05:25·08:49·10:45 `P1-T6b` 보정)** | **`Walk` (`16_15` `f16–50`, 1.133 s, Loop Pose)** · **`Run` (`09_01` `f2–24`, 0.733 s, Loop Pose)** + `Idle`(`113_21` `f122–267`)·착석 3종(`113_15`) *(출처·SHA-256·`source_frames` 불변)* | 08:49 1차 보정(`wave2_indoor03`) 후 10:45 `P1-T6b` 독립 전신·목·흔들림 보정(`p1t6b_indoor04`, `p1t6b_seat05`, `p1t6b_seat_wide01`) 적용. 평균·전반 지표(`Idle`/`Run`/`SittingIdle`/`StandingUp` 머리 기울기·골반 Y·Walk 팔 스윙 `0.145→0.553`·좌석 수평 `87.44→15.04 mm`)는 개선됐으나 **전환 순간 `|ΔHead|` 피크 증가·일부 지지발 수평 속도 악화·잔여 관통 한계 존재(`[부분 검증]`)**. G1 독립 판정 **PASS (`msg_9774c83a3e12`)** |

### 3.4 Teacher 환경, `P1-T6b` 보정 전후·한계, 계약 `0.1` 및 G1 통과 실측 (`08:53`·`10:45`·`msg_9774c83a3e12`)
1. **시뮬레이션 시간 및 기록 순서 (`docs/state_contract.md` `v0.1`, `[검증됨]`):** `EpisodeRunner`에서 1 렌더 프레임 = 1 스텝, `Time.captureDeltaTime = 1/30`으로 고정 30 Hz를 유지한다. `wave2_indoor03` 및 현행 `p1t6b_*` 7건 실측 인접 `dt` 목표 최대 편차는 **`< 1.739e-9 s`**(`1.738e-9 s`, 허용 `1e-4 s`)이며, Play에서 `Vrm10Instance.UpdateType = LateUpdate`(순서 `0`) 이후 `StateRecorder.LateUpdate`(순서 `32000`) 실행을 확인했다. `HumanoidPoseAdapter`는 `GetHumanPose`(`world / humanScale`)와 `SetHumanPose`(`root` 기준)의 좌표 차이를 `body_local = inverse(root_rot) · (body_world − root_pos / humanScale)`로 보정해 `Write(Read())` 오차 `0.000000 m` / `0.0000°`를 확인했다 (`muscle_count = 95`, `human_scale = 0.861705`).
2. **좌석 `0.7 m / 60°` 확대, 순수 피부 재측정 및 `seat05`/`seat_wide01` 실측 (`results/roundtrip/p1t6b/`):**
   - `P1-T6b`에서 `MeasureSeat()`를 순수 피부(`Body_00_SKIN`, 치마·상의 자락 제외) 기준으로 정정해 `contactY = 0.3730 m`, `Chair2` 배율 **`0.6661`**(기존 1차 재빌드 `0.62613255`에서 갱신), `SitAnchor = (0.0153, 0.4807, 2.3768)`로 반영했다. 착석 수락 범위는 `0.5 m / 45°` → **`0.7 m / 60°`**로 확대하고 좌석 지지·전방 접근·경로 장애물 검사와 26스텝 C1 smoothstep + 접촉 후 최대 `4 mm/스텝` 미세 폐루프 정렬, 반스텝 점유 경계(`0.5/30 s`)를 적용했다.
   - **좌석 경계 검증 (`sit_boundary_tests.csv` + `results/roundtrip/p1t7/isolated_controls.csv`):** 기존 `results/roundtrip/p1t6b/sit_boundary_tests.csv` 10행(10/10 일치; `no_seat_support` 행은 `dist_m=2.0000`에서 `distance`로 거부, 장애물 행 없음)은 그대로 유지하고, 보완 단독 시험 `results/roundtrip/p1t7/isolated_controls.csv`에서 **동일 조건(거리 `0.5500001 m`, 각도 `0°`, 전방 `0.9317596 m`)** 아래 `ok`(`True`), `no_seat_support`(`False`, `reason=no_seat_support`), `obstacle:T7Block`(`False`, `reason=obstacle:T7Block`) 3건 단독 대조를 완료했다.
   - **점유 지연 6개 위상 검증:** `p1t6b_seat05`, `p1t6b_seat_wide01`, `p1t6b_phase_chk_0~3` (`SittingIdle` 기립 시점 `cf = 1, 4, 16, 17, 31, 35`) 전 6건에서 `sit +27 / stand +11` 확인 (다른 의자 배치·재착석은 `[미검증]`).
   - **`p1t6b_seat05` 및 `p1t6b_seat_wide01` 접촉 실측 (G1 재현 오차와 구분):** `wave2_seat04` 안정 유지(`t=94~195`) 수평 평균 `87.44 mm`·피부 수직 평균 `+2.46 mm`(최대 관통 `0.13 mm`[4f], 기립 최대 `3.91 mm`) 대비 **`p1t6b_seat05`**는 시작 `t=94` `13.97 mm`·안정 구간(`t=94~195`, 102f) 수평 평균 **`15.04 mm`**(`10.60~19.15 mm`), 순수 피부 최소 수직 간격 평균 **`+1.21 mm`**(`-0.81~+3.18 mm`, 시작 `-0.34 mm`[1정점, 앵커 대비 `+0.57 mm`], 관통 20f·최대 1정점, `SittingDown` 최대 관통 `6.41 mm`·`StandingUp` `4.75 mm`)를 기록했다. 확대 조건 **`p1t6b_seat_wide01`**(`0.62 m, 54°`)도 안정 구간(`t=73~150`, 78f) 수평 평균 **`14.94 mm`**(최대 스텝 이동 `46.4 mm`, 순간이동 없음), 순수 피부 수직 평균 **`+1.39 mm`**(`-0.81~+3.18 mm`, 관통 12f·최대 1정점)를 기록했다 *(과거 `0.5 mm`는 상의 자락 포함 정적 배치, `34 mm`는 다른 기록의 단일 시점 `t=73` 측정치)*.
3. **`P1-T6b` 보정 전후 비교 — 평균 개선 vs 전환 순간 머리 변화량 증가·일부 지지발 속도 악화 (`[부분 검증]`, `results/roundtrip/p1t6b/p1t6b_summary.json`, `indoor03_vs_indoor04_strips.png`):**
   - *Mixamo 오프라인 육안 비교 분리:* 격리 PreviewScene에서 `mixamo_vs_cmu_{before,after}_{34,side}.png` 시각 비교만 수행했으며 Mixamo 수치·곡선·자세는 보정·Controller·기록에 일절 미사용.
   - **평균·전반 개선 (`wave2_indoor03 → p1t6b_indoor04`, `wave2_seat04 → p1t6b_seat05`):** `Idle` 머리 기울기 평균 `9.62→4.95°`(최대 `11.30→9.89°`, `|ΔHead|` 최대 `2.02→1.12°`)·흉곽 평균 `3.85→3.04°`·골반 Y `max|ΔY|` `3.13→2.18 mm`·발바닥 최저 `-17.32→-1.57 mm`; `Walk` 팔 스윙 `0.145→0.553`(3.8배)·흉곽 평균 `|ΔChest|` `0.44→0.34°`·발바닥 최저 `-19.62→-10.94 mm`(`WalkRight -10.21→+0.56 mm`); `Run` 머리 기울기 평균 `6.68→3.39°`(최대 `9.27→6.19°`)·골반 Y std `27.37→20.69 mm`·팔 스윙 `0.468→0.700`·발바닥 최저 `-8.02→+2.64 mm`(관통 0); `seat05` `SittingIdle` 머리 평균 `23.68→14.39°`·`StandingUp` `40.58→24.62°`·부츠 최저점 `SittingDown -24.55→-10.97 mm`·`StandingUp -15.45→-3.23 mm`.
   - **전환 순간 머리 변화량(`|ΔHead|`) 증가 및 착석 숙임 구간 평균 상승 (개선과 구분):** `indoor04`에서 `Walk` `|ΔHead|` 최대가 `0.78→3.39°`(머리 기울기 평균도 `3.55→3.92°` 소폭 상승), `Run` `|ΔHead|` 최대가 `1.24→2.05°`(평균 `0.49→0.76°`, `RunLeft/Right` `1.24→2.02/1.80°`)로 증가했다. `seat05`에서는 전환 순간 `|ΔHead|` 최대가 전 구간 증가(`Idle 6.93→8.72°`, `SittingDown 1.91→10.04°`, `SittingIdle 0.97→5.39°`, `StandingUp 5.89→6.87°`)했고, `SittingDown` 머리 기울기 평균은 상향 DC 편향 제거 후 상체 전방 숙임(`59.4°`)을 따르면서 `21.61→33.43°`로 상승했다.
   - **일부 지지발 수평 속도 악화 및 잔여 접지 한계:** `soleY <= 15 mm` 발 본 수평 속도 추정치는 `Walk`(`0.546→0.515 m/s`)·`WalkRight`(`0.619→0.601 m/s`)에서 소폭 감소했으나, **`Idle`(`0.149→0.224 m/s`), `WalkLeft`(`0.422→0.482 m/s`), `Run`(`0.497→0.552 m/s`), `RunRight`(`0.559→0.658 m/s`)**에서 **악화**되었다(위치 기반 Foot IK만으로는 회전 전용 클립 부재 및 root yaw 적용 중 발 미끄러짐을 완전히 제거하지 못함). 전환부 잔여 발 관통(`Walk -10.94 mm`, `WalkLeft -9.67 mm`, `SittingIdle -12.73 mm`), `Idle` 앞코 미세 들림, `SittingDown` 시작 구간(`113_15 f42`) 숙임도 잔존한다.
4. **계약 `0.1` 검증, 기존 15건 제외 및 G1 독립 판정 PASS (`msg_9774c83a3e12`, `[검증됨]`):**
   - `validate_recording.py --require-eligible data/raw` (회귀 `test_motion_source.py` **64/64 PASS**): 현행 `P1-T6b` 7건(`p1t6b_indoor04`, `p1t6b_seat05`, `p1t6b_seat_wide01`, `p1t6b_phase_chk_0~3`)은 **7/7 엄격 PASS**(`max |dt - target| = 1.738e-9 s`, `training_eligible = True`). 기존 `data/raw` 15건 전체는 **13 PASS / 2 FAIL**(`wave2_indoor01`/`02` R8 실패 원본 보존)이며, **`data/metadata/recording_exclusions.json`에 의해 기존 15건 전부가 `scope: [training, model_evaluation]`에서 제외**되었다(`diagnostic` 8건 [`wave2_move01` + `p1t6b_*` 7건], `superseded_pre_fix` 4건 [`wave2_indoor01/02`, `seat01/02`], `pre_t6b_calibration` 3건 [`wave2_indoor03`, `seat03`, `seat04`]; 학습 후보 0건). 제외는 검증·G1 재현 검사를 건너뛰지 않으며, `P1-P2`는 향후 새 `P1-T7` 배치만 집계한다.
   - **Round-trip 재현 및 G1 정식 통과 (`MotionAudit.Replay`, Animator 비활성·Controller 제거, `results/roundtrip/p1t6b/p1t6b_summary.json`, `results/roundtrip/p1t6b_*.csv`):**
     - `p1t6b_indoor04`: Root `0.0`, Yaw `0.0`, Hips `≤ 5.33e-7 m`, 평균 본 회전 `≤ 0.0332°`, 최대 본 회전 `≤ 0.6031°`.
     - `p1t6b_seat05`: Root `0.0`, Yaw `0.0`, Hips `≤ 4.81e-7 m`, 평균 본 회전 `≤ 0.0479°`, 최대 본 회전 `≤ 1.1797°`.
     - `p1t6b_seat_wide01`: Root `0.0`, Yaw `0.0`, Hips `≤ 4.77e-7 m`, 평균 본 회전 `≤ 0.0479°`, 최대 본 회전 `≤ 1.1797°`.
     - 사용자 확정 G1 기준(`#14 e131`: Root `< 1 mm`, Hips `< 1 cm`, 본 회전 평균 `< 1°` · 최대 `< 5°`)에 대해 현행 7건 엄격 통과·재현 3건 기준으로 **`lcwm-verifier` 독립 판정 PASS (`msg_9774c83a3e12`)**를 받았다.
5. **`P1-T7` 자동 시퀀스 생성 실측 (`10:57`, `data/raw/p1t7_v3/`, `results/roundtrip/p1t7/`):**
   - `ActionSequenceGenerator.Generate("p1t7_v3", 7101, 12)` (`revision: T6b-CMU/T7-v3`, 계약 `v0.1` 유지)로 시드 `7101~7112` 고유 배치 **12파일(1,759 states, 1,747 actions: `IdleWalkRunStop` 4, `WalkApproachSitStand` 4, `WalkRightWalkStop` 2, `WalkLeftWalkStop` 2)**를 생성했다(총 15시도 중 테이블 간섭으로 3회 재추첨; 진단·재생성 파일은 `results/roundtrip/p1t7/` 아래 분리해 수량 제외).
   - 자가 검증(`eligible.txt`, `check.txt`): `validate_recording.py --require-eligible data/raw/p1t7_v3` **12/12 PASS**(`max |dt - target| = 1.738e-9 s`, `dt outlier = 0`, `training_eligible = True`), 착석 4개(`7103`/`7106`/`7109`/`7112`) 모두 점유 지연 `+27/+11`, 별도 Play `p1t7_replay`(`7103`)에서 배치·행동·201상태 완전 동일(`identical states True`).
   - **`P1-P2` 독립 일괄 검증·분포 요약 (`data/metadata/p1p2_p1t7_v3/{aggregate.json,inputs.json,validation_report.json,validation_report.txt}`, `data/metadata/heldout_plan.json` 완료, 11:02 `lead` 정정 반영):** `aggregate_batch.py`로 `p1t7_v3` 12건만 독립 집계해 `--require-eligible` 12/12 PASS(R9 경고 0, 제외 0, `manifest.json` 1:1 대조 일치, 시작 위치 오차 최대 `4.94e-9 m`)와 분포 요약(총 `58.23 s`; 활성 비율 `moveForward 0.420` [**정정: `0/1` 이진 아님 — 0이 1,014개, 양수 733개는 `0.836921573~0.997795999`, 정확히 1은 0개**]·`turn 0.126`[좌 72/우 148]·`run 0.056`[이동 중 `98/733`]·`sit/stand 0.0023`; 수평 속도 중앙값 `0.275`·p75 `0.613`·p95 `1.80`·최대 `3.07 m/s`, `<0.05 m/s` `622/1,747`; 착석 원 입력/수락/점유 전환 각 4회 `+27/+11`; 회귀 64/64 PASS)을 확정했다. 평가 시드 **`7200~7299`**는 `heldout_plan.json`에 `meta.generator.seed` 기준 학습·정규화 제외/평가 전용으로 **예약만(`reserved_not_generated`, `generated_evaluation_episodes: []`)** 기록됐다. *(소표본 12건·거부 `sit`/`stand` 미포함 한계 기록.)*
   - **`P1-V1` 통과 및 한계 (`verifier msg_7f56367c5aef`, 11:02 `lead` 정정):** **CMU 대체 기준 AC1~8 PASS** (`PROJECT_SPEC.md` 원문 미수정; `data/raw/**/*.json` 전체 재귀 27건·5,600 states 중 제외 15건과 검증 배치 12건 구분, 34건은 G1 7건 중복 합산). 경계 검사는 벽·테이블 `root` 반폭 `0.22 m`·의자 로컬 반폭 `0.12 m`(착석·기립 및 전환 제외) 기준이며 **전신 메시 접촉은 `[미검증]`**이다. **Phase 2는 사용자 승인 대기(학습 미착수)**다.

### 3.5 모델 구조·학습·평가 절 자리표시 `[미구현 / 미측정]`
- 전처리(에피소드 80/10/10 분할, train-only 정규화, 6D 회전 변환): `[미구현]` (Phase 2).
- 비교 모델 A(Direct GRU) / B(Latent GRU, Single-step) / C(Latent GRU, Multi-step horizon 8): `[미구현]` (Phase 3). *(참고: 모델 A 미구현 시 경량화 입증 주장 금지.)*
- 정량 평가(1/15/30/60/120f Root Position·Yaw·Muscle MAE·MPJPE, 파라미터 수·학습 시간·Peak VRAM·지연 시간): `[미측정]` (Phase 4–5).

---

## 부록. 재현 절차 (Reproducibility Procedure)

### A.1 저장소 복제 및 제외 에셋 복구
1. 저장소를 복제한다. `TrainWorld/Assets/Character/character.vrm`은 저장소에 포함되어 있다.
2. Unity Asset Store EULA로 제외된 환경 패키지 2종을 `TrainWorld/`에 임포트한다(패키지 원본 GUID로 씬 참조 복구):
   - `Pack Gesta Furniture #1` (`https://assetstore.unity.com/packages/3d/props/furniture/pack-gesta-furniture-1-28237`) → `TrainWorld/Assets/Furniture_ges1/`
   - `3D Game Asset - Table & Chair Sets` (`https://assetstore.unity.com/packages/3d/props/3d-game-asset-table-chair-sets-199726`) → `TrainWorld/Assets/Tables and Chairs/`
3. Hugging Face `gbionics/cmu-fbx` 고정 리비전 `d18e9d3d14c08318eaa6c0602a6ead7fac40e58c`의 `animations/`에서 최신 Teacher용 원본 10개(`113_21`, `16_15`, `09_01`, `16_17`, `16_19`, `16_41`, `16_44`, `16_08`, `16_33`, `113_15`)를 `TrainWorld/Assets/LCWM/Sandbox/CMU/`에 배치하고 `results/roundtrip/cmu_analysis/sha256_vs_hf.txt`로 SHA-256을 대조한다. *(Mixamo FBX는 사용하지 않으며 `.gitignore`로 제외되어 있다.)*

### A.2 Unity 환경 재현 (Unity 6000.3.11f1, URP 17.3.0, UniVRM 0.131.5)
Unity Editor에서 `TrainWorld/` 프로젝트를 연 뒤 아래 에디터 메뉴를 순서대로 실행한다:
1. `LCWM/Setup/Configure VRM Importer` — `character.vrm` 임포터를 `UniVRM10.VrmScriptedImporter`·URP(`RenderPipeline: 2`)로 고정.
2. `LCWM/CMU/Convert Clips` — `CmuClipConverter.cs`로 30 Hz Humanoid `.anim` 12개(`P1-T6b` 독립 전신·목·흔들림 보정 포함, 출처·`source_frames` 불변), `cmu_clips.json`, `frame_map.json` 생성.
3. `LCWM/Setup/Build Teacher Animator` — `TeacherController.controller` 생성(Run Blend Tree 위상 `0.5` 오프셋, Base Layer `iKPass = true`).
4. `LCWM/Setup/Build Teacher Scene` — `TeacherScene.unity` 생성 (`MeasureSeat()` 순수 피부 `contactY 0.3730 m` 기준 `Chair2` 배율 `0.6661`, `SitAnchor=(0.0153, 0.4807, 2.3768)`, `sitMaxDistance=0.7 m`/`sitMaxAngle=60°`, `ChairURP` 적용 확인).
5. Play 모드 녹화 및 `MotionAudit.Replay` Round-trip 재현 실행(`results/roundtrip/p1t6b/p1t6b_summary.json`, `results/roundtrip/p1t6b_*.csv`).

### A.3 Python 환경 및 데이터 검증 재현
- 검증 완료 환경(`DEVELOPMENT_LOG.md` 04:15 `P2-E1`): Miniforge `lcwm` env (`Python 3.13.18`, `numpy 2.5.5`, `matplotlib 3.11.2`, `torch 2.14.1+cu130`, CUDA 13.0, RTX 5060 cap `(12, 0)`).
- 환경 파일: `python/environment.yml` *(주의: `conda env create -f python/environment.yml` 재생성 테스트는 `[미검증]`)*.
- 계약 `0.1` 엄격 검증 및 회귀 테스트(표준 라이브러리 전용):
  ```powershell
  C:\Users\user\miniforge3\python.exe python/tools/validate_recording.py data/raw/p1t7_v3 --require-eligible
  C:\Users\user\miniforge3\python.exe -m unittest python/tools/test_motion_source.py
  ```
  *(실측 검증: 회귀 **64/64 PASS**, `data/raw/**/*.json` 전체 27건[5,600 states] 중 제외 15건과 검증 배치 `p1t7_v3` **12건[1,759 states, 12/12 엄격 PASS, R9 경고 0, `0 excluded`]** 구분, `heldout_plan.json` 시드 `7200~7299` 예약만. **`P1-V1` CMU 대체 기준 AC1~8 PASS**, Phase 2 사용자 승인 대기.)*
- 모델 학습·평가·롤아웃 실행 명령: `[미구현]` (Phase 2–4 완료 후 기재).

---

## 보고서 제출 전 미측정·미검증 체크리스트

| 항목 | 현재 상태 | 충족 근거 파일(예정) |
|---|---|---|
| `P1-T6b` 좌석 `0.7 m/60°`·순수 피부(`Chair2` `0.6661`)·`seat05`/`seat_wide01` 접촉 실측, 6위상 `+27/+11` 및 좌석 단독 거부 시험 | `[검증됨]` | `DEVELOPMENT_LOG.md` 10:45·10:57, `results/roundtrip/p1t6b/{*_contact_frames.csv,sit_boundary_tests.csv}`, `results/roundtrip/p1t7/isolated_controls.csv` |
| 계약 `0.1`(T6b 파라미터 갱신) 현행 7건 엄격 PASS · 기존 15건 제외 분리 · 회귀 64/64 PASS | `[검증됨]` | `docs/state_contract.md`, `data/metadata/recording_exclusions.json`, `DEVELOPMENT_LOG.md` model-dev |
| `P1-T6b` 전후 비교(평균 개선 vs 전환 `|ΔHead|` 증가·일부 지지발 속도 악화) 및 Round-trip 재현 3건 **G1 독립 판정 PASS** | **`[G1 PASS]`** / 시각·접지 `[부분 검증]` | `results/roundtrip/p1t6b/p1t6b_summary.json`, `results/roundtrip/p1t6b_*.csv`, `msg_9774c83a3e12` |
| `P1-T7` 자동 수집(`data/raw/p1t7_v3/`, 시드 `7101~7112` 12건, 1,759 states) 및 결정론 재현·엄격 PASS | `[생산 실측 완료]` (전신 메시 접촉 `[미검증]`, 시드 `7200~7299` 예약만·`[미생성]`) | `data/raw/p1t7_v3/`, `results/roundtrip/p1t7/{manifest.json,eligible.txt,check.txt}` |
| `P1-P2` 일괄 검증·분포 요약(`data/metadata/p1p2_p1t7_v3/`) 및 `heldout_plan.json` 예약 | `[완료]` (소표본 12건·거부 `sit`/`stand` 미포함, 평가 시드 `7200~7299` 예약만·`[미생성]`) | `data/metadata/p1p2_p1t7_v3/{aggregate.json,inputs.json,validation_report.json}`, `data/metadata/heldout_plan.json` |
| `P1-V1` Phase 1 Acceptance 8항목 최종 독립 판정 | **`[PASS — CMU 대체 기준 AC1~8]`** (`PROJECT_SPEC.md` 미수정, Phase 2 승인 대기) | `verifier msg_7f56367c5aef`, `DEVELOPMENT_LOG.md` 11:02 `lead` 정정 |
| 본 학습 데이터셋(30k~60k) 분포 요약 및 모델 A/B/C 학습·평가(1/15/30/60/120f)·효율 측정 | `[미구현 / 미측정]` | `data/metadata/`, `results/metrics.csv`, `results/training_history.csv` |
