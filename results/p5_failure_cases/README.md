# P5-T4 기존 모델 실패 사례와 한계 분석

- 작성 일시: 2026-12-18 (Phase 5 병렬 준비, Phase 전환 없음)
- 담당 역할: `train-eval` (`lcwm-train-eval`)
- 기준 계약: `docs/state_contract.md` v0.1 (`representation: humanpose`, 30 Hz 고정, `s=113`, `c=5`, `a=5`)
- 분석 범위: 완료된 Phase 3(`P3-T1`, `P3-V1`), Phase 4(`P4-X1`, `P4-U1`, `P4-V1`), Phase 5(`P5-T1`, `P5-V1`, `P5-M2`/`M3`/`M4`, `P5-U2`/`U3`, `P5-V2a`, `P5-T2`, `P5-V2b`), `P5-U5`(`C H128h16` 실시간 사전 점검), `P5-M7`(착석 중 위치 밀림 원인 분석)의 확정 근거 파일만 사용했다.
- **제외 범위 및 무연산 준수:**
  - 진행 중이거나 중간 스냅샷인 학습본은 모두 제외했다: `P5-T3` (`p5focus_C_H128h16e5`, `p5focus_C_H128h16e21`) 전체, `results/p5m7_sit_drift/`에 초기 신호로만 수록된 도중 스냅샷(`p5focus_C_H128h16e5` epoch 11, `p5focus_C_H128h16e21` epoch 6, `snapshot_mid_training=true`), `P5-M6`/`P5-U6`의 임시 스냅샷 스모크 수치 제외.
  - 신규 추론·평가·GPU 연산 및 `test` 데이터 신규 접근은 수행하지 않았다. Phase 3·4의 기완료 `test` 수치는 기존 확정 보고서에서만 인용했고, Phase 5 수치는 전부 `val` 분할 및 `train` 고정 프로브 기준(`test` 미사용)이다.

---

## 1. 비교 조건 및 근거 출처 매트릭스

실패 유형과 수치는 프로토콜·분할·실행 환경이 다른 실험에서 수집되었으므로, 아래 비교 조건을 혼용하지 않고 구분해 해석한다.

| 구간 / 작업 | 대상 모델 (완료본) | 데이터 분할·표본 조건 | 프로토콜 / 실행 환경 | 핵심 근거 파일·세션 |
|---|---|---|---|---|
| **P3-T1 / P3-V1** | `baseline_hold`, `P3-B` (`p3t1_B_full_s0`, 120,113), `P3-C` (`p3t1_C_full_s0`, 120,113), 재구성 오라클 진단 | `p2_cmu_v1` `val` 30ep(`h1` 324 ~ `h120` 91창, 7ep 길이 부족 제외), `test` 1회 30ep(`h1` 326 ~ `h120` 91창, 4ep 제외), `seed=0`, `context=8` | `p3e1-v1`, 자기회귀 rollout(미래 GT 비입력), 효율: batch 1, FP32, warm-up 50, 200회, RTX 5060 / CPU 6t | `results/p3t1_{val,test}_table.md`, `results/metrics.csv`, `results/efficiency.csv`, `docs/experiment_notes.md` |
| **P4-X1 / P4-U1 / P4-V1** | `P3-B`, `P3-C` (`best.pt`, ep47) | `test`(`7200~7229`) 56 JSON: Playback 4×3, Comparison 6×3(`h=120`), Imagination 2×[6×2+1](`h=60`) | `SimulationScene.unity`, `VRMPoseRenderer` (`Animator Controller: 0`, 보정 없음), Unity FK Core 20 / All 54 MPJPE | `results/prediction_sequences/p4/manifest.json`, `results/roundtrip/p4_sim/{README.md,fk_mpjpe_summary.csv}`, `DEVELOPMENT_LOG.md` (P4-X1/U1/V1) |
| **P5-T1 / P5-V1** | `baseline_hold`, `P3-B/C`, `P5-A`(138,804), `P5-B`(130,676), `P5-C`(130,676, H128 h=8) | `p2_cmu_v1` **`val` 전용**(`test` 미사용): `p3e1-v1` 창 + GT-free 분기(`idle` 60·`walk` 48, `moveForward=0.9`) + 장기 에피소드 + 착석 10건 | `p5e1-v1`, `seed=0`, 3프로세스 병렬 학습 후 모델별 단독 지연 측정(**GPU 공유 상태**, 단독 점유 아님) | `results/p5/{p5_val_table.md,p5_val_summary.csv}`, `results/p5/runs/*.json`, `DEVELOPMENT_LOG.md` (P5-T1/V1) |
| **P5-M3 / P5-M4** | `p5t1_C_full_s0` | `M3`: `val` 30ep 장기(`h1~30`, `h91~120`, `h121~180`, `h120` 위상) 및 착석 10건<br>`M4`: **`train.npz` 전용** 7프로브(900스텝 무입력) + 3시드×4기립 대조(총 9건 기립) | CPU 실행(`M4` `torch_threads=1`), 소켓·Unity 미사용 (`p5-m4-idle-probe-1`) | `results/p5/long_analysis/{p5t1_C_full_s0,summary}.json`, `results/p5/idle_probe/p5t1_C_full_s0.json`, `results/p5cap/idle_probe/p5t1_C_full_s0/p5t1_C_full_s0_summary.md` |
| **P5-U2 / P5-U3 / P5-V2a** | `p5t1_C_full_s0` (`seed 8288`, `context_t=7`) | `InteractiveScene.unity` 실시간 자동 세션(`input_source="auto"`, 수동 미검증): U2 실서버 6건+모의 1건+경계 7건, U3 표시 경계 4건+오프라인 3건 | `python/realtime_p5.py` (`p5-live-1`, `127.0.0.1:18765`, CPU `torch_threads=1`, `Animator Controller: 0`, T2 5프로세스 병행 부하); 기본 `enableRoomBounds=false` | `results/p5/interactive/unity/README.md`, `results/p5/interactive/bounds/{README.md,offline_replay_summary.json}` |
| **P5-T2 / P5-V2b** | 기준 `P5-C (H128 h=8)` + 단일 변경 5종: `H256`(308,852), `H384`(585,332), `H512`(960,116), **`H128h16`**(130,676), `H128sitw`(130,676) | `p2_cmu_v1` `val` 전용(`p5e1-v1`, `long_analysis` 10건) + `train` 고정 프로브(`idle_probe` 7종/기립 9건) | `seed=0`, `H384`/`H512`는 이 실험만 `param_limit=1.1M` 허용; 지연은 학습 종료 후 모델별 측정(**GPU 공유 상태**) | `results/p5cap/{p5cap_val_table.md,p5cap_val_summary.csv}`, `results/p5cap/idle_probe/idle_probe_summary.csv`, `results/p5cap/long_analysis/long_analysis_compare.csv`, `results/p5cap/idle_probe/*/*_summary.md` |
| **P5-U5** | 선정 **`p5cap_C_H128h16_full_s0`** (ep50, 130,676, `sha256[:16]=2dd49b676488a11d`) | `InteractiveScene.unity` 실시간 자동 5세션(총 3,045스텝, `seed 8288`, `input_source="auto"`, `enableRoomBounds=false`) | `realtime_p5.py --threads 1`, `Animator Controller: 0`, 동시 PC 부하(T3 GPU 2프로세스 실행 중) | `results/realtime/p5u5_H128h16/{README.md,analysis_summary.json,scene_audit.json}`, `sessions/u2_20261218_022437..022854_*` |
| **P5-M7 (완료본만)** | `p5cap_C_H128h16_full_s0` (ep50; 도중 스냅샷 `p5focus` 2건 제외) | `p2_cmu_v1` `val` 착석 10건·`train` 20건, `no-stand` 150스텝, `r_t` 고정 개입, `U5` 4세션 오프라인 재현 | `p5m7-sit-drift-1`, CPU `torch_threads=1`, `test` 미사용, 모델 코드 무수정 | `results/p5m7_sit_drift/{README.md,sit_drift_report.json}` (완료본 `p5cap_C_H128h16_full_s0` 및 GT 항목만) |

---

## 2. 실패 유형 총괄표 (F1–F10)

| ID | 실패 유형 | 주 발생 모델 / 단계 | 진전 상태 (`H128h16` 기준) | 핵심 정량 수치 (요약) | 주요 근거 경로 |
|---|---|---|---|---|---|
| **F1** | 단일 스텝 학습(`B`)의 노출 편향 장기 발산 및 착석 붕괴 | `P3-B`, `P5-B` | **해소** (`C` multi-step) | `P3-B` test `h60` `2.006 m` / FK World MPJPE `2513.1 mm` / R5 위반 4/4; `P5-B` `h60 chair 0.473` / 좌회전 비대칭 `0.46` / 착석 시작 `−14.5 f` | `results/p3t1_test_table.md`, `fk_mpjpe_summary.csv`, `p5_val_summary.csv` |
| **F2** | 절대 World Root 잠재 복원 병목(`h=1` 루트 점프) | `P3-B`, `P3-C` | **해소** (P5 상대 변위 누적) | `P3-C` `h1` root val `0.0815 m`·test `0.0724 m` (오라클 비중 `78.2~81.5%`); P4 상태 8 점프 최대 `0.362 m`, R9 경고 31건; FK World `55.97` vs Pelvis `2.29 mm` → `P5-C` `h1` `0.00051 m` | `results/p3t1_{val,test}_table.md`, `results/roundtrip/p4_sim/README.md`, `p5_val_summary.csv` |
| **F3** | Phase 3/4 Model `C`의 분기 행동 반응성 저하 | `P3-C` | **해소** (P5 이동 헤드) | `P3-C` walk 분기 속도/Teacher: 직진 `0.396`, 달리기 `0.242`, 우회전 `0.396`; P4 +2s 직진 `0.38~1.18 m`, 좌회전 `0.31~0.33 m` → `H128h16` `0.999~1.016` | `results/p5/p5_val_summary.csv`, `DEVELOPMENT_LOG.md` (P4-V1) |
| **F4** | `P5-C (h=8)` 착석 조기 점유 이탈·장기 자세 붕괴 및 `E` 재착석 오작동 | `p5t1_C` (및 `H384`/`H512`/`sitw` 일부) | **해소** (`H128h16`, `H256`) | `p5t1_C` val 착석 7/10 `stand` 전 이탈, 10/10 조기 이탈(유지 중앙 `52.5 f`, IoU `0.753`); 실시간 `seq 135`(61f) 자발 해제 → `E`가 `sit=1` 전환 → `H128h16` 이탈 `0/10`, U5 150f 완전 유지 | `results/p5/long_analysis/p5t1_C_full_s0.json`, `results/p5/interactive/unity/README.md`, `long_analysis_compare.csv`, `results/realtime/p5u5_H128h16/README.md` |
| **F5** | 무입력 30초(900스텝) 자발 착석 한계주기 및 잔존 미세 표류 | `p5t1_C` → `H128h16` 등 5종 | **부분 개선** (자발 점유 0 / 표류 잔존) | `p5t1_C` 자발 점유 `13회(1,172스텝)`, 최대 `2.654 m`(실시간 270f 주기 3회) → `H128h16` 자발 점유 `0`, 단 오프라인 최대 `0.770 m`(평균 `0.385 m`), U5 실시간 30s `0.273 m`·yaw `+13.1°` 잔존 | `results/p5/idle_probe/p5t1_C_full_s0.json`, `idle_probe_summary.csv`, `results/realtime/p5u5_H128h16/analysis_summary.json` |
| **F6** | 분포 외 조기 기립(`+53~+60`) 지연 및 변형별 무응답 | `p5t1_C`, `H384`, `H128sitw` | **부분 개선** (`H128h16` 9/9 해소, 데이터 공백 잔존) | `train` `+53..+60` `0`건; `p5t1_C` `+53` 지연 `+25~+28 f`(실시간 `+26 f`); `H384` `+53` `3/3 None`, `H128sitw` `2/3 None` → `H128h16` 9/9 해제(`+10~+11 f`), U5 `+11 f` | `results/p5/interactive/unity/README.md` §11, `idle_probe_summary.csv`, `results/p5cap/idle_probe/*/*_summary.md` |
| **F7** | 착석 유지 중 후방 위치 밀림 (이동 헤드 잔여 속도 편향) | **`p5cap_C_H128h16`** | **미해소·잔존** | U5 `sit_hold150` `0.386 m`(최대 `0.437 m`)·기립 후 의자 뒤 겹침; M7 GT 정착 `0.145 m`(26f 정지) 대비 `no-stand` 150f `0.472 m`, 잔여 헤드 `−4.42 mm/f`(60~150f `2.37 mm/f`); `r_t` 고정 시 `0.718 m` 악화 | `results/realtime/p5u5_H128h16/analysis_summary.json`, `results/p5m7_sit_drift/{README.md,sit_drift_report.json}` |
| **F8** | 벽·가구 충돌 인지 부재 및 표시 전용 경계 보정의 좌표 괴리 | 5채널 전 모델 (`P3`~`H128h16`), `P5-U3` | **미해소·잔존** | `drift_walk` 1,890f 중 `1,503`스텝 관통(최종 `17.34 m`, 창밖), `full` 2s 달리기 벽 밖 `5.55 m`·자동 접근 타임아웃; U3 표시 보정 시 관통 0이나 누적 괴리 `1.07~11.96 m`·의자 불일치 `1.06~2.70 m` | `results/p5/interactive/unity/README.md`, `results/p5/interactive/bounds/README.md`, `results/realtime/p5u5_H128h16/README.md` |
| **F9** | 용량 확대(`H384`/`H512`)·착석 가중(`sitw`)·직접 예측(`P5-A`)의 비단조 악화 | `P5-A`, `H256/384/512`, `H128sitw` | **선정 배제** (`H128h16` 선택) | `root_growth`: 기준 `22.95` → `H512 71.32`·`sitw 50.59`·`P5-A 52.72`(vs `H128h16 12.66`); Walk `h121~180` muscle: `H384 0.0392`·`H512 0.0362`·`sitw 0.0366`(vs `H128h16 0.0066`); `P5-A` IoU `0.555` | `results/p5cap/p5cap_val_summary.csv`, `long_analysis_compare.csv`, `p5_val_summary.csv` |
| **F10** | Phase 5 추론 지연 2.1~2.7배 증가 및 잠재 압축 경량화 미입증 | `P5-A`/`B`/`C`, `P5-T2` 5종 | **미해소·잔존** | `CUDA roll60`: `P3-C 34.78 ms` → `P5-C 94.80 ms`·`H128h16 91.60 ms`(CPU `10.70 → 25.66 ms`); `P5-A`(138.8k, `90.27/22.64 ms`) vs `P5-C`(130.7k, `94.80/27.97 ms`) 크기 차 6%·지연 역전 | `results/p5/p5_val_summary.csv`, `results/p5cap/p5cap_val_summary.csv`, `results/realtime/p5u5_H128h16/analysis_summary.json` |

---

## 3. 실패 유형별 상세 분석 (수치·세션·관찰·원인 가설)

### F1. 단일 스텝 학습(`B`)의 노출 편향 장기 발산 및 착석 붕괴

- **대상 및 비교 조건:** `p3t1_B_full_s0` (`p3e1-v1` val/test, `P4` 56 JSON·Unity FK, `p5e1-v1` val) 및 `p5t1_B_full_s0` (`p5e1-v1` val). 동일 구조·동일 분할에서 `w_multi=0.0`만 다른 `B`와 `w_multi=1.0`인 `C`를 대조했다.
- **정량 근거 및 파일:**
  - `P3-B` (`results/p3t1_val_table.md`, `results/p3t1_test_table.md`): `h=15`부터 root·yaw가 정지 기준선보다 크게 악화한다(`val` `h15/60/120` root `0.9403 / 1.9706 / 1.9993 m` vs 정지 `0.2185 / 0.9550 / 1.0455 m`; `test` `h15/60/120` root `0.9517 / 2.0060 / 2.0344 m`, yaw `13.06° / 45.07° / 69.94°`, `chair_bal_acc` `0.983 / 0.564 / 0.493`).
  - Phase 4 내보내기·Unity FK (`results/prediction_sequences/p4/manifest.json`, `results/roundtrip/p4_sim/fk_mpjpe_summary.csv`): Core 20 전체 rollout 평균 World MPJPE `2513.07 mm`(Pelvis-Rel `93.34 mm`, Local Rot `9.85°`)로 `P3-C`(`841.53 mm` / `31.78 mm` / `2.78°`)의 약 3배다. `validate_recording.py` 56파일 검사에서 FAIL 4건(`comparison/sit_stand 7202 pred_B`, `imagination/7205 B/sit`, `playback/7200 pred_B`, `playback/7202 pred_B`) 전부가 `B`의 R5 착석 전이 위반이며, Imagination `sit` 분기 두 시작점 모두 착석에 실패하고 이탈했다(`imag_B_p2_cmu_v1_7202__s052.png`, `imag_B_p2_cmu_v1_7205__s054.png`).
  - `P3-B` 반응성 (`results/p5/p5_val_summary.csv`, `DEVELOPMENT_LOG.md` P5-T1): walk 48프로브에서 `speed_order_1s = 0.4792` (`2s = 0.3958`), `run/Teacher = -0.1028`, `stop` 분기 2s 전진 `−0.370 m`(후진 표류), `run` 분기 최대 속도 중앙값 `9.3 m/s`(train 최대의 1.5배 초과), 착석 성공률 `0.5`, IoU `0.092`.
  - `P5-B` (`results/p5/p5_val_summary.csv`, `results/p5/runs/p5t1_B_full_s0.json`): 상대 루트 이동 헤드를 붙여도 `val` `h60` root `0.5411 m`·`h120` `0.8789 m`, `h60` muscle `0.0641`, `h60 chair_acc` `0.473`(정지 기준선 `0.614` 미만), `h120 chair_acc` `0.418`, 착석 시작 오차 중앙값 `−14.5`프레임, IoU `0.466`으로 붕괴한다. 분기 속도도 Teacher의 `0.48~0.75`배로 작고 좌회전이 비대칭적으로 무너진다(`idle` 1~2s 좌회전 비율 `0.425` vs 우회전 `0.977`; `walk` 2s 좌 `−109.7°` vs 우 `+160.6°`).
- **관찰과 원인 가설:**
  - *관찰:* 절대 좌표 표현(`P3-B`)과 상대 변위 누적 표현(`P5-B`) 모두에서 단일 스텝 손실만으로는 15스텝 이후 자세·위치·점유가 급격히 발산한다.
  - *원인 가설:* 학습 시 매 스텝 GT 입력만 사용하는 teacher forcing(exposure bias) 때문에, 자기회귀 rollout 시 발생하는 미세한 잠재 상태 `z_hat`·상대 앵커 `r_t` 오차가 다음 스텝 입력으로 증폭되는 닫힌 루프 불안정성을 억제하지 못한다. multi-step rollout 손실(`C`) 추가만으로 동일 구조에서 즉시 해소된 점이 이를 강하게 뒷받침한다.

### F2. 절대 World Root 잠재 복원 병목(`h=1` 첫 예측 프레임 루트 점프)

- **대상 및 비교 조건:** `p3t1_B_full_s0`, `p3t1_C_full_s0` (`p3e1-v1` val/test 및 `recon_oracle` 진단, Phase 4 56 JSON·Unity FK).
- **정량 근거 및 파일:**
  - `h=1` 정지 기준선 열세 (`results/p3t1_{val,test}_table.md`): `val` `h=1` root 정지 `0.0136 m` vs `P3-B` `0.0572 m`·`P3-C` `0.0815 m`; `test` `h=1` root 정지 `0.0134 m` vs `P3-B` `0.0491 m`·`P3-C` `0.0724 m` (yaw도 정지 `0.41°` vs `0.73°`/`1.12°`).
  - 재구성 오라클(`Decoder(Encoder(GT))`) 비중 (`docs/experiment_notes.md` Phase 3): `val` `h=1` root에서 오라클 오차가 `B` `0.0429/0.0572 m`(**75.0%**), `C` `0.0638/0.0815 m`(**78.2%**); `test`에서 `B` `0.0389/0.0491 m`(**79.2%**), `C` `0.0590/0.0724 m`(**81.5%**); yaw는 `77.3~88.1%`를 차지한다.
  - Phase 4 시각화·Unity FK (`results/roundtrip/p4_sim/{README.md,fk_mpjpe_summary.csv}`, `docs/experiment_notes.md` §핵심 한계 4): 마지막 context 상태 7 대비 첫 예측 상태 8의 수평 점프가 22개 예측 파일 기준 `C` 중앙값 `0.112 m`·최대 `0.362 m`, `B` 중앙값 `0.037 m`·최대 `0.174 m`로 나타나며, `validate_recording.py` R9 수평 속도 `> 5 m/s` 경고가 31개 예측 파일에서 발생했다. Unity FK `h=1`에서 `C`의 World MPJPE는 `55.97 mm`인 반면 골반 정렬 Pelvis-Rel MPJPE는 `2.29 mm`(Local Rot `0.37°`)에 불과하다.
- **관찰과 원인 가설:**
  - *관찰:* 관절 자세와 근육(`active muscle MAE 0.0047~0.0051`, `Pelvis-Rel MPJPE 2.29 mm`)은 첫 스텝부터 매우 정확하나, 전역 root 위치·방향만 불연속적으로 튄다.
  - *원인 가설:* 113차원 전체 상태를 32차원 잠재 공간 `z`에 압축한 뒤 절대 world 좌표`(x, z)`와 절대 `yaw`를 직접 복원하는 구조적 병목 때문이다. `P5`에서 마지막 문맥 `s_7` 기준으로 로컬 변위`(dx, dz, dyaw)`를 누적하도록 바꾼 즉시 `h=1` root 오차가 `0.0815 m → 0.00051 m`로 해소됐다(`results/p5/p5_val_summary.csv`).

### F3. Phase 3/4 Model `C`의 반사실 분기 행동 반응성 저하

- **대상 및 비교 조건:** `p3t1_C_full_s0` (`P4-V1` Imagination `test` 2시작점 × 6분기, `p5e1-v1` `val` GT-free 분기 `idle` 60·`walk` 48프로브).
- **정량 근거 및 파일:**
  - Phase 4 Imagination (`DEVELOPMENT_LOG.md` P4-V1, `results/roundtrip/p4_sim/imagination/imag_C_p2_cmu_v1_{7202__s052,7205__s054}*.png`): `verifier` 실측 +2초(60스텝) 수평 이동량이 직진 `0.38~1.18 m`, 좌회전 `0.31~0.33 m`, 달리기 `2.3~2.8 m`로 분기 간 변별이 약하고 시각화에서 복제본이 겹쳐 경로선이 잘 구분되지 않았다.
  - Phase 5 `p5e1-v1` 고정 프로브 (`results/p5/p5_val_summary.csv`, `results/p5/runs/p3t1_C_full_s0.json`): `walk` 48프로브 1~2초 정상 속도 / train Teacher 기준(걷기 `0.622 m/s`, 달리기 `2.363 m/s`, 회전 `82.7°/s`) 비율이 **직진 `0.396`, 달리기 `0.242`, 우회전 `0.396`**에 머물렀다(2s 평균: `straight 0.722 m`, `run 2.083 m`, `turn_left −97.7°`, `turn_right +107.1°`; 직진 반응 지연 `6`프레임).
- **관찰과 원인 가설:**
  - *관찰:* 실제 기록 행동(`val`/`test` `h=15~120`)에서는 `P3-C`가 양호한 편이었으나, 문맥과 다른 행동을 투입하는 반사실 분기에서는 이동·회전 크기가 Teacher의 24~40%로 위축됐다.
  - *원인 가설:* `P3-C`는 행동 `a_t`가 GRU 입력에만 들어가고 32차원 잠재 공간과 절대 좌표 디코더를 거쳐야 하므로, 시퀀스 내 문맥 관성이 행동 입력보다 지배적으로 작용했을 가능성이 높다. `P5`에서 행동 `a_t`와 상대 앵커 `r_t`가 이동 헤드 `MLP([h_(t+1), a_t, r_t] → (dx, dz, dyaw))`로 직접 연결되자 `P5-A`/`P5-C`/`H128h16` 모두 Teacher 대비 `0.99~1.04`배로 회복됐다.

### F4. `P5-C (H128, h=8)`의 착석 조기 점유 이탈·장기 자세 붕괴 및 `E` 재착석 오작동

- **대상 및 비교 조건:** 주 결함 `p5t1_C_full_s0` (`P5-M3` `val` 30ep·착석 10건, `P5-M4` `train` 프로브, `P5-U2`/`P5-V2a` 실시간 자동 세션), 비교군 `P5-T2` 5종(`H256`/`H384`/`H512`/`H128h16`/`H128sitw`) 및 `P5-U5`(`H128h16`).
- **정량 근거 및 파일·세션:**
  - `P5-M3` `val` 착석 10건 (`results/p5/long_analysis/{p5t1_C_full_s0,summary}.json`):
    - 평균 IoU `0.7529` (vs `P3-C` `0.973`), 점유 정확도 `0.8842`. 시작(`0→1`)은 8/10 정확, 2/10(`8402`, `8426`) `+1`프레임 지연.
    - 종료(`1→0`): **10/10건 모두 조기 이탈**(`release_err` `−2 ~ −52`프레임, 예측 점유 길이 `47~63`프레임, 중앙값 `52.5`프레임). 이 중 **7/10건은 `stand` 입력이 오기 전에 점유가 먼저 끊겼다**(`8417 +42`, `8402 +22`, `8405 +12`, `8429 +12`, `8420 +10`, `8411 +3`, `8426 +2`프레임 선행).
    - `SittingIdle` 구간(`k=52`→이탈)에서 GT root 이동 `0.0000 m`(기립 시작 `8423` 제외)인데 예측 root는 `0.078~0.116 m`(중앙 `0.089 m`) 표류했고, 루트 기준 골반 회전 오차가 `k=26` `1.1~2.9°` → `k=52` `10.6~15.2°` → 이탈 직전 `41.7~48.8°` → 이탈 5프레임 후 `53.8~60.1°`로 급증했다.
    - `p3e1-v1` `h=120` (91창, 전체 muscle `0.0380`, world pelvis `14.90°`, chair_acc `0.8901`): 착석·기립 46창(`SittingIdle` 21 + `StandingUp` 25)이 근육 오차의 **80.1%**(`StandingUp` 단독 `57.1%`), world 골반 오차의 **90.3%**, 점유 오분류의 **100%**를 차지했다(`Locomotion` 45창은 muscle `0.0153`, pelvis `2.93°`, `chair_acc 1.000`). `h121~180`에서는 착석·기립이 근육 `86.4%`, 골반 `93.9%`를 점유했다.
  - `P5-M4` `train` 프로브 (`results/p5/idle_probe/p5t1_C_full_s0.json`): `no_stand` 3시드(`8288`, `8102`, `8105`)에서 각각 **61, 57, 60스텝**(~1.90~2.03초) 만에 자발 해제.
  - `P5-U2` 실시간 Unity Play (`results/p5/interactive/unity/README.md` §4):
    - `u2_20261217_172215_auto-ref_path_real`, `u2_20261217_172241_auto-keys_sit_real`, `u2_20261217_172322_auto-sit_hold150_real` 3세션 모두 `seq 48` `sit=1` → `seq 74` 첫 점유(+27) 후 정확히 **61스텝 만인 `seq 135`에서 무입력 자발 해제**(루트 표류 `0.188 m`) 및 자발 기립(`body_y 0.69→0.98`).
    - 클라이언트가 예측 점유를 강제 보정하지 않으므로 `InteractiveGate`가 `Free`로 복귀해, 이후 기립 의도 `E` 입력(`seq 158`/`184`/`225`)이 **`stand=0, sit=1`(재착석)**으로 전송됐다(`stands_sent=[]`; `sit_hold150`은 실제로 재착석 성공, `ref_path`/`keys_sit`는 60스텝 내 재점유 실패). 이로 인해 `P5-V2a`에서 의자 기능이 차단 판정을 받았다.
  - `P5-T2` 변형 비교 (`results/p5cap/long_analysis/long_analysis_compare.csv`): `stand` 전 해제는 5종 모두 `0/10`으로 해소됐으나, 정답 해제 직전 중간 끊김(`mid_drop`)은 `H384` `8/10`, `H512` `6/10`, `H128sitw` `10/10`에 잔존했다. **`H128h16`**(IoU `0.995`, 기립 전 해제 `0`, 중간 끊김 `0/10`, `h120 pelvis 1.60°`)과 `H256`(IoU `0.999`, `0/10`, `2.26°`)에서만 완전 해소됐다.
  - `P5-U5` 실시간 (`results/realtime/p5u5_H128h16/analysis_summary.json`): `H128h16`은 `u2_20261218_022542_auto-sit_hold150_real`에서 150스텝(5초) 무입력 동안 점유 `161`스텝(`5.37 s`) 완전 유지, `keys_sit`(`022819`) `120`스텝(`4.00 s`), `ref_nostand`(`022854`) `127`스텝(`4.23 s`) 종료까지 자발 해제 **0회**를 기록했다.
- **관찰과 원인 가설:**
  - *관찰:* 동일 `train.npz`로 학습한 `P3-C`(IoU `0.973`)와 `H128h16`(IoU `0.995`, U5 150스텝 유지)에서는 조기 이탈이 없었으나 `p5t1_C (H128, h=8)`에서만 47~63스텝 만에 일관되게 자발 기립으로 이탈했다.
  - *원인 가설:* 데이터 부족만으로는 설명되지 않으며(동일 데이터 `P3-C`·`H128h16` 반증), `P5`의 누적 루트 + 상대 앵커 `r_t` 폐루프 되먹임 조건에서 짧은 다단계 학습 창(`horizon=8`, 0.27초)이 `SittingIdle` 고정점을 안정화하지 못해 누적 표류가 임계를 넘으면 `StandingUp` 궤도로 빠져나가는 동역학 불안정이 주원인으로 해석된다. `horizon`을 `16`으로 늘리자 파라미터 증가 없이 해소된 결과가 이 가설과 일치한다.

### F5. 무입력 30초(900스텝) 자발 착석 한계주기 및 잔존 미세 표류

- **대상 및 비교 조건:** `p5t1_C_full_s0` vs `P5-T2` 5종 (`p5-m4-idle-probe-1`, **`train.npz` 7프로브 900스텝**, CPU 1스레드), `P5-U2` vs `P5-U5` 실시간 `drift_idle` (`seed 8288`, 900스텝).
- **정량 근거 및 파일·세션:**
  - `p5t1_C_full_s0` 오프라인 7프로브 (`results/p5/idle_probe/p5t1_C_full_s0.json`, `results/p5cap/idle_probe/p5t1_C_full_s0/p5t1_C_full_s0_summary.md`):
    - 총 **자발 점유 13회 / 1,172스텝**, 최대 수평 표류 **`2.6538 m`**(7프로브 평균 `1.373 m`).
    - 의자 정면 `8288_idle_sit_ref`(표류 `1.840 m`, 자발 점유 3회 `[[174,235],[445,503],[715,772]]`), `8102_idle_sit_short`(`1.780 m`, 3회), `8288_approach_walk`(`1.262 m`, 3회)뿐 아니라, 의자에서 **4.558 m 떨어져 등을 돌린 `8110_idle_far_away`(방위 `+168.8°`)에서도 3회 자발 착석·기립**(`[[182,233],[453,506],[724,777]]`, 최대 표류 `2.654 m`, 최소 앵커 거리 `1.908 m`)이 발생했고, `8103_idle_near_away`(`-114.7°`)는 `seq 405~901` 496스텝 연속 자발 점유(`yaw 154.2°`)에 빠졌다.
  - `P5-U2` 실시간 (`u2_20261217_172513_auto-drift_idle_real`, `results/p5/interactive/unity/README.md` §5): `seq 100`(0.046 m) 이후 의자 쪽으로 `1.3~1.8 m` 표류하며 **~270스텝(~9초) 주기 자발 착석·기립 3회**(`[[174,235],[445,503],[715,772]]`)가 오프라인 프로브와 구간까지 완전 일치하게 재현됐다(`01_idle_10s_seq301.png`, `03_idle_30s_seq900.png` 의자 겹침).
  - `P5-T2` 5종 오프라인 7프로브 (`results/p5cap/idle_probe/idle_probe_summary.csv`, 각 `*_summary.md`):
    - **5종 전부 자발 점유 `0회 / 0스텝`**으로 해소.
    - 그러나 900스텝 최대 / 평균 수평 표류(m)는 잔존한다: **`H128h16` `0.770 / 0.385`** (최선; `8100_idle_far` `0.770 m`·yaw `14.7°`, `8288_idle_sit_ref` `0.277 m`·yaw `13.4°`), `H512` `0.944 / 0.671`(yaw 최대 `79.3°`), `H256` `0.959 / 0.613`(yaw 최대 `134.0°`), `H128sitw` `1.127 / 0.787`(yaw 최대 `110.7°`), `H384` `1.524 / 0.658`(yaw 최대 `73.7°`).
  - `P5-U5` 실시간 `H128h16` (`u2_20261218_022437_auto-drift_idle_real`, `results/realtime/p5u5_H128h16/analysis_summary.json`): 자발 점유 **0회**, `body_y ∈ [0.976, 0.988]` 선 자세 유지. 그러나 **10s `0.0929 m` → 20s `0.1725 m` → 30s `0.2733 m`(최대 `0.2766 m`), yaw `+13.13°`**의 느린 표류가 남는다(`03_idle_30s_seq900.png`, `P5-M7` 오프라인 재현과 ≤`6e-6 m` 일치).
- **관찰과 원인 가설:**
  - *관찰:* (1) `p5t1_C`의 자발 착석 주기는 의자 근접 조건과 무관하게 4.56 m 후방에서도 발생했다. (2) `H128h16`은 자발 착석을 제거했으나 30초 무입력에서 시간 비례의 완만한 위치·yaw 표류가 남는다.
  - *원인 가설:* (1) 자발 착석 한계주기는 `h=8` + `r_t` 되먹임에서 형성된 자율 동역학 끌개 불안정성이며 `h=16` 또는 용량 확대로 억제됐다. (2) 잔존 미세 표류는 `p2_cmu_v1` `train`의 시작 무입력 최대 `31`스텝, 비점유 순수 정지(`<0.01 m/s`) 최대 `38`스텝(90스텝 이상 `0`건, 에피소드 최대 `264`스텝)이라는 데이터 공백과, 이동 헤드가 `a=0`에서 완전히 0이 아닌 미세 편향을 매 스텝 누적하는 구조 특성이 결합된 결과로 추정된다.

### F6. 분포 외 조기 기립(`+53~+60` 스텝) 지연 및 변형별 무응답

- **대상 및 비교 조건:** 계약 0.1 기준 `sit` 수락 후 `+53`스텝(`SittingIdle` 진입)부터 `stand=1` 수락 가능하며 Teacher 해제는 `+11`스텝(`states[t+11]`, 수락 후 `+10`스텝 차). 비교 근거: `P5-U2` §11.2 Unity Play 7세션(`p5t1_C`), `P5-M4`/`P5-T2` `idle_probe` 3시드×4조건(`train` 프로브, 총 9건 기립 대조), `P5-U5`(`H128h16`).
- **정량 근거 및 파일·세션:**
  - 데이터 분포 공백 (`results/p5/idle_probe/p5t1_C_full_s0.json` `train_distributions`): `p2_cmu_v1` `train` 80건의 `sit→stand` 간격은 `61~115`스텝(중앙 `90.0`), **`+53..+60` 구간은 0건(OOD)**. (`val` 10건도 `66~115`스텝.)
  - `p5t1_C_full_s0` 실시간 경계 검증 (`results/p5/interactive/unity/README.md` §11.2, `seed 8288`, `sit=seq 48`):
    - `+52`(`seq 100`, `u2_20261217_232202_auto-ref_stand100_real`, `232352_auto-keys_stand100_real`): 게이트 거부·미예약 정상(무입력 대조 `232134`와 동일 `seq 135` 자발 해제).
    - `+53`(`seq 101`, `232236_auto-ref_stand101_real`, `232420_auto-keys_stand101_real`): 수락됐으나 실제 해제가 `seq 127`(**+26스텝 지연**, Teacher 대비 +16스텝 지연). `+57`(`seq 105`, `232302`) `+13`스텝 지연, `+62`(`seq 110`, `232326`) `+8`스텝 지연.
    - 오프라인 9건 기립 대조: `7/9` 해제(지연 `8~28`스텝; `8288/8105` 기록 시점 `+110/+111` 2건은 이미 자발 해제되어 `None`).
  - `P5-T2` 5종 9건 기립 대조 (`results/p5cap/idle_probe/idle_probe_summary.csv`, 각 `*_summary.md`):
    - **`H384`:** `6/9` 해제 — 3시드(`8288`, `8102`, `8105`)의 **`early_stand_53` 3건 전부 미해제(`None`)** (창 끝까지 `occ=1` 고착).
    - **`H128sitw`:** `7/9` 해제 — `8288`·`8102`의 **`early_stand_53` 2건 미해제(`None`)**, 착석 진입 자체도 `8288` `seq 76`(+29)·`8102` `seq 88`(+28)로 1~2스텝 지연.
    - **`H128h16` / `H256` / `H512`:** **9/9 전원 해제** (`H128h16` `+10~+11`스텝, `H256` `+9~+11`, `H512` `+9~+11`). `P5-U5` 실시간 `H128h16`에서도 `sit_hold150`(`seq 225→235`)과 `keys_sit`(`seq 184→194`) 모두 정확히 `+11`스텝(수락 포함)에 해제됐다.
- **관찰과 원인 가설:**
  - *관찰:* `+53` 구간이 `train`에 0건인 조건에서 `H128h16`·`H256`·`H512`는 기립 응답을 일반화했으나, `H384`와 `H128sitw`는 `+53` 기립 신호를 완전히 무시했다.
  - *원인 가설:* 1차 원인은 `p2_cmu_v1`의 `+53~+60` 분포 공백(OOD)이다. `H128sitw`는 착석 구간 가중치(`w=4.49`)가 초기 착석 유지 편향을 과도하게 강화했고, `H384`는 과대 hidden이 학습 분포 내 기립 시점(`+61` 이후)에 과적합해 OOD 단발 `stand=1` 임펄스에 대한 민감도를 잃었을 가능성이 높다.

### F7. 선정 모델(`C H128h16`)의 착석 유지 중 후방 위치 밀림 — *핵심 잔존 결함*

- **대상 및 비교 조건:** 완료본 `p5cap_C_H128h16_full_s0` (epoch 50)만 분석. `P5-U5` 실시간 5세션(`seed 8288`, `enableRoomBounds=false`)과 `P5-M7` 오프라인 분해(`p2 val` 10건·`train` 20건·`no-stand` 150스텝·`r_t` 고정 개입·U5 4세션 재현). *(M7의 `p5focus` 도중 스냅샷 2건은 제외.)*
- **정량 근거 및 파일·세션:**
  - `P5-U5` 실시간 (`results/realtime/p5u5_H128h16/{README.md,analysis_summary.json}`):
    - `u2_20261218_022542_auto-sit_hold150_real`: 150스텝(5초) 착석 유지 중 `occ=1`·`body_y ∈ [0.6559, 0.6885]`는 유지되나, root 위치가 첫 점유(`seq 74`) 대비 종료 시 **`0.3864 m`**(최대 **`0.4366 m`**) 이동해 의자 등받이 쪽으로 치우치고(`04_hold_150_seq224.png`), 기립 직후 의자 뒤쪽 경계(`0.40 m`)와 겹쳐 선다(`05_hold_after_e_seq270.png`).
    - `u2_20261218_022854_auto-ref_nostand_real`(127스텝): **`0.3906 m`**; `u2_20261218_022819_auto-keys_sit_real`(120스텝): **`0.3274 m`**(최대 `0.3782 m`).
  - `P5-M7` 정밀 분해 (`results/p5m7_sit_drift/{README.md,sit_drift_report.json}`):
    - **Teacher GT 정상 정착 몫:** `p2` train 80·val 10(및 focus train 81·val 9) 전 착석에서 점유 시작 뒤 root가 의자 뒤쪽으로 정확히 **`0.1447 m`**(의자 축 뒤쪽 `−0.1443 m`, 옆 `−0.0111 m`, yaw `−3.75°`) 이동한다. 대부분 처음 20스텝 안에 완료되고(`k=10` `0.102 m`, `k=20` `0.147 m`) **26스텝째 이후 완전 정지**(<`0.1 mm/step`). 즉, 실시간 `0.386 m` 중 약 `0.145 m`는 GT에도 있는 정상 마무리 이동이고 나머지 `~0.24 m`(오프라인 150스텝 기준 `~0.33 m`)가 순수 과잉 밀림이다.
    - **기록 행동 및 `no-stand` (`p2 val` 10건 중앙값):** 기록 행동 이동 `0.2694 m`(의자 뒤쪽 `−0.2646 m`, GT `0.1447 m` 대비 오차 증가 `+0.1159 m`; `train` 20건도 `0.282 m`, 오차 증가 `+0.110 m`). `no-stand`는 30스텝 `0.1845 m` → **60스텝 `0.2754 m`**(이미 GT보다 `+0.13 m` 과잉) → 115스텝 `0.4036 m` → **150스텝 `0.4719 m`**(최대 `0.5068 m`, 의자 뒤쪽 `−0.4677 m`).
    - **이동 헤드 출력 (`p2 val` 10건 중앙값):** 기록 행동 `|dz|` 예측 **`4.42 mm/step`**(부호 일관 음수 `−4.42 mm/step`, GT 정착 포함 평균 `2.56 mm/step`), `|dx|` `0.90` vs `0.29 mm/step`. `no-stand` 0~60스텝 **`4.73 mm/step`**, 60~150스텝 **`2.37 mm/step`**으로 26스텝 정착 이후에도 0으로 수렴하지 않는다.
    - **통신·게이트 배제 (오프라인 재현):** `U5` 4세션(`sit_hold150`, `keys_sit`, `ref_nostand`, `drift_idle`; 재연결 포함된 `full` 제외) 송신 행동을 오프라인 `Engine`에 투입 시 위치 차이 ≤`6e-6 m`, yaw 차이 ≤`5e-4°`, 점유 열 동일.
    - **`r_t` 피드백 원인 배제 (고정 개입):** 착석 끝 앵커 거리 예측 `0.140 m` vs GT `0.029 m`(국소 `z` `+0.125` vs `−0.024 m`). `r_t`를 점유 시점 값으로 고정하면 오히려 악화된다: `no-stand` 150스텝 **`0.4719 → 0.7183 m`**, yaw `−2.35° → −32.37°`, 60~150스텝 헤드 `2.37 → 4.50 mm/step`, 실시간 `sit_hold150` 재생 `0.386 → 0.633 m`.
- **관찰과 원인 가설 (M7 검증 순위):**
  1. **주원인 (실측 입증) — 착석 정지 상태에서 이동 헤드의 잔여 후진 속도 편향:** GT는 26스텝 뒤 0인데 모델은 `−2.4 ~ −4.7 mm/step`을 계속 출력한다. `train` 표본(`0.282 m`)과 학습 길이 내부(`60스텝`, `0.275 m`)에서도 같은 크기로 발생하므로 단순 외삽·일반화 실패가 아닌 학습된 편향이다.
  2. **정상 동작 몫:** Teacher 정착 이동 `0.145 m`.
  3. **보조 요인:** `p2_cmu_v1` `train`의 점유~기립 길이가 최대 `88`스텝(중앙 `63`)으로 U5 `150`스텝보다 짧아 늦은 구간 누적이 커진다.
  4. **배제된 가설:** `r_t` 피드백 악화 가설(고정 시 악화되므로 실제로는 약한 복원 방향으로 작동) 및 통신·게이트 오류 가설(오프라인 ≤`6e-6 m` 일치로 배제).

### F8. 벽·가구 충돌 인지 부재 및 표시 전용 경계 보정의 좌표 괴리

- **대상 및 비교 조건:** 5채널 환경 입력(`sit_anchor_position` 3 + `sit_anchor_yaw` 2)을 쓰는 완료 모델 전체(`P3`~`P5-T2`), `P5-U2`·`P5-U3`·`P5-U5` 실시간 자동 세션(`seed 8288`).
- **정량 근거 및 파일·세션:**
  - 원본 무보정(`enableRoomBounds=false`) 벽·가구 관통:
    - `P5-U2` `u2_20261217_172614_auto-drift_walk_real` (1,890스텝 63초, `p5t1_C`, `results/p5/interactive/unity/README.md` §5, `results/p5/interactive/bounds/offline_replay_summary.json`): 실내 범위 밖 `1,486/1,890`스텝(오프라인 bounds 기준 `1,503/1,890`스텝 관통), 최종 `pos=(15.44, 3.79)`(의자에서 `17.34 m`, 창밖; `04_walk_end_seq1890.png`). 단 1,890스텝 동안 NaN/Inf 0, `body_y ∈ [0.944, 1.000]`로 수치 발산이나 자세 붕괴는 없었다.
    - `P5-U2` `u2_20261217_172400_auto-full_real` (`p5t1_C`) 및 `P5-U5` `u2_20261218_022650_auto-full_real` (`H128h16`, `results/realtime/p5u5_H128h16/README.md` §3): 2초 달리기(`4.420 m` / `4.535 m`) 후 의자에서 `5.47 m` / `5.55 m`(벽 밖, `05_run_seq375.png`)까지 이탈(`full` 원본 관통 `464/1,426`스텝). 이후 단순 자동 접근 스크립트(`Approach(900)`)가 거리 `0.62 m` / `0.088 m`까지 접근했으나 방향 각도(`163°` / `112.9° > 60°`) 미정렬로 900스텝 타임아웃됐다.
  - 표시 전용 보정(`P5-U3` `InteractiveRoomBounds`, 기본 OFF, `results/p5/interactive/bounds/README.md`)의 트레이드오프:
    - 오프라인 재현: `drift_walk` 관통 `1,503 → 0`스텝(528스텝 차단: `wall_+X 393`, `Table 76`, `sek4 59`), `full` `464 → 0`스텝(135스텝 차단: `wall_+Z 100`, `Table 35`).
    - **누적 좌표 괴리 및 의자 거리 불일치:** 표시 좌표만 스윕 차단하고 모델 내부 상태(`raw`)는 그대로 진행하므로, `drift_walk` 최대 괴리 **`11.9632 m`**, 실서버 Unity Play `u2_20261217_234111_auto-bounds_wall_return_real` 최대 괴리 **`2.757 m`**(의자 거리 불일치 **`2.699 m`**), `u2_20261217_234142_auto-bounds_table_hit_real` 최대 괴리 **`1.071 m`**(의자 불일치 **`1.057 m`**)가 발생한다. `R` 리셋 또는 `B` 해제 전까지 해소되지 않아 충돌 후 의자에 접근하면 시각 위치와 `InteractiveGate`/모델 기준 착석 판정 위치가 어긋난다(충돌 없는 `keys_stand110` ON `234207`은 괴리 `0.000 m`).
- **관찰과 원인 가설:**
  - *관찰:* 5채널 모델은 어떤 장애물에서도 감속·차단되지 않고 방 밖까지 통과하며, 렌더링 단 후처리 보정은 모델 상태와 표시 상태의 영구적 좌표 분리를 초래한다.
  - *원인 가설:* (1) 완료 모델 입력 `env c`가 의자 앵커 5채널로 한정되어 벽·테이블·장식 가구 정보가 구조적으로 차단되어 있다. (2) `TeacherController` 역시 물리적 벽/가구 충돌 동역학을 갖지 않아 충돌 없는 궤적만 생성했다.

### F9. 용량 확대(`H384`/`H512`)·착석 가중(`H128sitw`)·직접 예측(`P5-A`)의 비단조 악화

- **대상 및 비교 조건:** `P5-T1` `p5t1_A_full_s0` vs `p5t1_C_full_s0`, `P5-T2` 5종(`H256`/`H384`/`H512`/`H128h16`/`H128sitw`) vs 기준 `p5t1_C_full_s0` (`p2_cmu_v1` `val` `p5e1-v1`, `long_analysis`, `train` `idle_probe`).
- **정량 근거 및 파일:**
  - Hidden 확대 (`results/p5cap/{p5cap_val_summary.csv,long_analysis/long_analysis_compare.csv,idle_probe/idle_probe_summary.csv}`):
    - `root_growth` (`h91~120 / h1~30`): 기준 `22.95` → `H256 39.65` → `H384 42.33` → **`H512 71.32`** (반면 `H128h16` **`12.66`**).
    - Walk 장기 보행 위상(`h121~180` muscle / pelvis °): 기준 `0.0179 / 1.32°` → `H256 0.0235 / 1.48°`, **`H384 0.0392 / 2.98°`**, **`H512 0.0362 / 2.90°`**로 3종 모두 악화 (반면 `H128h16` **`0.0066 / 0.58°`**로 개선).
    - `H384`(585,332, >500k)와 `H512`(960,116, >500k)는 50만 파라미터 상한을 초과하면서도 착석 중간 끊김(`8/10`, `6/10`), `H384`의 `early_stand_53` 3/3 `None`, 무입력 최대 표류(`H384 1.524 m`)가 남았다.
  - 착석 가중 손실(`H128sitw`, `w=4.49`, `sit_steps=52`, `stand_steps=36`): `h60` root `0.0628 m`(기준 `0.0517` 악화), `h60` muscle `0.0154`(vs `0.0111`), `root_growth 50.59`, Walk `h121~180` `0.0366 / 2.79°`, 착석 중간 끊김 `10/10`, `early_stand_53` 2/3 `None`, 무입력 평균 표류 `0.787 m`(5종 중 최악).
  - 직접 상태 예측(`P5-A`, 138,804 params, single+delta, `results/p5/p5_val_summary.csv`): `h120` root `0.1232 m`(vs `P5-C h=8` `0.1269 m`)만 근소 우위일 뿐, `h60`/`h120` muscle(`0.0233`/`0.0497` vs `P5-C 0.0111`/`0.0380`·`H128h16 0.0041`/`0.0080`), `h120 chair_acc`(`0.714` vs `0.890`·`1.000`), 착석 IoU(`0.555` vs `0.753`·`0.995`), `h120` pelvis(`20.7°` vs `P3-C 17.6°`·`H128h16 1.60°`), `root_growth`(`52.72` vs `12.66`)가 모두 열세다.
- **관찰과 원인 가설:**
  - *관찰:* 모델 크기 증가(`H384`/`H512`)와 착석 가중치(`H128sitw`)는 단일 지표(예: `H256` `h120 root 0.072 m`)를 일부 낮추더라도 보행 위상·장기 성장비·기립 일반화를 악화시켰다.
  - *원인 가설:* 38,898상태 규모의 제한된 `p2_cmu_v1` train 데이터에서 파라미터 수만 늘리면 `horizon=8` 단기 패턴에 과적합해 장기 자기회귀 안정성이 저하되고, 착석 과가중은 보행·이동 손실 비중을 상대적으로 줄여 전체 동역학 균형을 깨뜨린 것으로 추정된다.

### F10. Phase 5 추론 지연 2.1~2.7배 증가 및 잠재 압축 경량화 미입증

- **대상 및 비교 조건:** `P3-B`/`P3-C` vs `P5-A`/`P5-B`/`P5-C`/`P5-T2` 5종(오프라인 `batch=1`, FP32, warm-up 50, 200회, GPU 공유 상태) 및 `P5-U5` 실시간 CPU 1스레드(T3 GPU 학습 2개 병행 중).
- **정량 근거 및 파일:**
  - 오프라인 효율 (`results/p5/p5_val_summary.csv`, `results/p5cap/p5cap_val_summary.csv`):
    - `P3-C`(120,113): CUDA step `0.573 ms` / roll60 **`34.78 ms`**, CPU step `0.209 ms` / roll60 **`10.70 ms`**.
    - `P5-C (h=8)`(130,676, +8.8%): CUDA step `1.634 ms` / roll60 **`94.80 ms`** (T2 재측정 `92.93 ms`), CPU step `0.438 ms` / roll60 **`27.97 ms`** (T2 `26.26 ms`).
    - `H128h16`(130,676): CUDA step `1.395 ms` / roll60 **`91.60 ms`**, CPU step `0.385 ms` / roll60 **`25.66 ms`**. 학습 시간은 `9,126 s`로 `H256~H512`/`sitw`(`7,217~7,582 s`) 대비 약 1.25배, 기준 `P5-C`(`5,200 s`) 대비 약 1.75배다.
    - **`P5-A` vs `P5-C` 경량화 비교:** 압축 없는 `P5-A`(138,804)는 `P5-C`(130,676)보다 파라미터가 **6.2%만 크고**, 지연은 오히려 `P5-A`(CUDA `90.27 ms` / CPU `22.64 ms`)가 `P5-C`(`94.80 ms` / `27.97 ms`)·`H128h16`(`91.60 ms` / `25.66 ms`)보다 약간 더 빠르다.
  - 실시간 지연 꼬리 (`results/realtime/p5u5_H128h16/analysis_summary.json`, CPU 1스레드): 5세션 RTT 중앙값은 `1.99~2.22 ms`(평균 `95.7~120.5 FPS`)로 30 Hz(`33.3 ms`) 예산 안에 안정적으로 들어가나, 동시 PC 부하 하에서 `ref_nostand` p95 `15.85 ms`·최대 `42.60 ms` 등 스파이크가 발생해 세션당 `3~9`건의 지연 스텝(`late_steps`)과 최대 `164.0 ms`의 입력→화면 지연이 관측됐다.
- **관찰과 원인 가설:**
  - *관찰:* 파라미터 수는 8.8%만 늘었는데 60프레임 rollout 지연이 2.1~2.7배로 증가했고, `batch=1`에서 CPU(6t `25.7 ms`)가 CUDA(`91.6 ms`)보다 3.6배 빠르다.
  - *원인 가설:* (1) `rollout_p5.step`이 매 스텝 상대 앵커 `r_t` 재계산, 삼각함수·좌표 회전, 누적 합성 등 다수의 소형 텐서 연산을 호출해 `batch=1`에서 파이썬/CUDA 커널 런치 오버헤드가 지배적이 된 것으로 추정된다(연산별 프로파일링은 `[미검증]`). (2) `P5-A`와 `P5-C` 모두 `hidden=128` GRU 비중이 커 32차원 잠재 압축에 의한 파라미터·연산 절감이 나타나지 않았다.

---

## 4. 종합 적용 한계 및 해석 제약

본 프로젝트의 완료된 모델(`P3`~`P5-T2`, 최고 후보 `p5cap_C_H128h16_full_s0`)을 보고서·시연·후속 응용에 적용할 때 반드시 준수해야 하는 한계는 다음과 같다.

### 4.1 실험 설계 및 검증 범위 한계
1. **단일 시드(`seed=0`):** `P3-T1`, `P5-T1`, `P5-T2` 전 모델이 단일 시드로만 학습되어 시드 간 분산과 통계적 유의성이 `[미측정]`이다.
2. **50 epoch 상한 종료(수렴 미검증):** `H512`(patience 8)를 제외한 `P3-B/C`(best 47), `P5-C`(best 50), `H128h16`(best 50), `H256`(47), `H384`(43), `H128sitw`(49)가 조기 종료 없이 50 epoch 상한에서 종료됐다. 추가 epoch 학습 시 개선·과적합 여부는 `[미검증]`이다.
3. **Phase 5 `test` 분할 미평가 및 예약 시드 미생성:** Phase 5 모델(`P5-A/B/C`, `P5-T2` 5종)은 `val`과 `train` 프로브에서만 비교했고 `test`(`7200~7229`) 평가는 아직 수행하지 않았다. `data/metadata/heldout_plan.json`의 예약 시드 `7230~7299` 70건도 미생성 상태다.
4. **착석 소표본 및 프로브 분할 주의:** `p2_cmu_v1` `val` 착석 사건은 10건뿐이며, `P5-M4`/`P5-T2` 무입력 900스텝·기립 9건 대조는 `train.npz` 기반 진단 프로브이므로 일반화 성능 지표와 구분해야 한다.
5. **사람 수동 키보드 조작 `[미검증]`:** `P5-U2`, `P5-U3`, `P5-U5` 실시간 검증은 모두 `input_source="auto"` 스크립트 기준이며 사람의 실제 키보드 조작 세션은 측정하지 않았다.
6. **자원 공유 지연 측정 및 FK 범위 제한:** `P5-T1`/`P5-T2` 지연과 `P5-U2`/`P5-U5` 실시간 RTT/FPS는 Unity Editor 및 병렬 학습 프로세스와 GPU/CPU를 공유한 상태에서 측정됐다(`P3-V1` 독립 재측정에서도 10~20% 편차 관측). Unity FK MPJPE는 Phase 4(`P3-B`/`P3-C`, 6창)만 실측했고 Phase 5 모델의 FK MPJPE는 `[미측정]`이다.
7. **비의도 `test` 열람 이력(영향 없음 확인):** `P5-U2` 23:12~23:13 일회성 집계 스크립트의 glob 오류로 `test` 원본 30건의 착석/기립 라벨 요약이 열람된 이력이 있으나(`DEVELOPMENT_LOG.md` 23:29 정정), 개별 수치는 저장되지 않았고 모델·학습·게이트 임계값에 사용되지 않았다.

### 4.2 데이터·표현·물리 환경 한계
1. **행동 공간 제약:** 계약 0.1 및 CMU 확보 클립 범위상 뒤로 걷기(`moveForward ∈ [0, 1]`), 제자리 회전(`moveForward=0 ⇒ turn=0`), 앉은 상태 이동/회전, 점프 등은 표현할 수 없다.
2. **단일 아바타·단일 의자·고정 높이:** `p2_cmu_v1` 300건 전부가 `character.vrm`(`humanScale=0.861705`), `chair_enabled=true`, `Chair2` 좌석 높이 `sit_anchor_position.y = 0.4807 m` 고정이다. 의자 비활성 환경, 다른 의자 높이, 다중 상호작용 가구, 다른 체형 VRM에 대한 일반화는 `[미검증]`이다.
3. **분포 공백:** `p2_cmu_v1` `train`은 에피소드 최대 `264`스텝, 순수 정지 최대 `38`스텝, 점유 유지 최대 `99`스텝, `sit→stand` `+53~+60` 구간 `0`건으로 장시간 정지·착석 및 즉시 기립에 대한 분포 외삽 위험이 크다.
4. **충돌·접촉 물리 부재:** 5채널 모델은 벽·테이블·장식 가구를 입력받지 않아 관통이 발생하며, 표시 전용 경계 보정(`P5-U3`)은 모델 상태와 화면 좌표의 괴리를 유발한다(`display_only_not_model_metric=true`). 발 미끄러짐·지면 접촉 물리 제약도 별도 모델링하지 않는다.

### 4.3 연구 주장 금지 사항
- **잠재 압축 경량화 효과 미입증:** `P5-A`(138,804)와 `P5-C`/`H128h16`(130,676)은 파라미터 차이가 6%에 불과하고 추론 지연은 `P5-A`가 약간 빠르므로 잠재 압축을 통한 경량화를 주장하지 않는다.
- **AnimeGamer 정량 우위 주장 불가:** 과제 및 연구 무결성 규칙상 외부 모델과의 정량 비교·우위를 주장하지 않는다.
- **렌더링·후처리 효과 분리:** UniVRM `Spring Bone` 흔들림과 `P5-U3` `InteractiveRoomBounds` 경계 차단은 모델 예측 성과로 포함하지 않는다.

### 4.4 완료 최고 모델(`p5cap_C_H128h16_full_s0`)의 실용 가능 범위 요약

| 적용 영역 | 현재 수준 (`H128h16` 기준) | 근거 및 주의사항 |
|---|---|---|
| **단·중기 이동/회전/달리기 제어 (1~4초, 개방 공간)** | **적용 가능 (양호)** | val `h60` root `0.0296 m`, yaw `0.41°`, muscle `0.0041`; 분기 속도·회전 Teacher 대비 `0.999~1.016`배, 회전 지연 `2`프레임; U5 실시간 걷기 `0.609 m/s`·달리기 `2.306 m/s`·회전 `±162°` |
| **착석 진입·5초 이내 점유 유지·기립 전환** | **조건부 적용 가능** | val 착석 IoU `0.995`·이탈 `0/10`, U5 150스텝(`5.37 s`) 자발 해제 `0`·기립 `+11`스텝; **단, 5초 착석 시 후방 `0.39 m`(오프라인 `0.47 m`) 밀림으로 기립 시 의자 뒤쪽 경계 겹침 발생 (F7)** |
| **실시간 로컬 CPU 30 Hz 추론** | **적용 가능 (부하 주의)** | CPU 1스레드 중앙 RTT `1.99~2.22 ms`, 평균 `95.7~120.5 FPS`; 동시 고부하 시 최대 RTT `42.6 ms`·늦은 스텝 3~9건 발생 가능, 수동 키보드 미검증 |
| **장시간(≥30초) 무입력 대기** | **주의 필요 (미세 표류)** | 자발 착석은 `0`회로 해소됐으나 30초간 `0.273 m`(오프라인 최대 `0.770 m`), yaw `+13.1°` 표류 잔존 (F5) |
| **벽·가구 밀집 실내 자유 주행 / 장거리 달리기** | **적용 불가 (5채널 모델)** | 벽·가구 정보 미입력으로 즉시 관통(`drift_walk` 1,503스텝, `full` 2초 달리기 벽 밖 `5.55 m`); U3 표시 보정은 최대 `1.07~11.96 m` 좌표 괴리 유발 (F8) |
| **타 의자·비활성 의자·타 아바타·후진/제자리 회전** | **적용 불가 / `[미검증]`** | 학습 데이터 및 계약 0.1 범위 밖 |
