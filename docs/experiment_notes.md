# Experiment Notes

담당: `train-eval`(기록 추가), `docs-recorder`(정리). 모든 수치는 `results/`, `data/`, `checkpoints/` 근거 파일과 `DEVELOPMENT_LOG.md`를 출처로 단다. 실패·이상·사전 기록도 함께 남긴다.

> **데이터 출처 정책:** 모든 모델 학습 및 평가는 출처·이용 조건이 확인된 **CMU Graphics Lab MoCap (`gbionics/cmu-fbx`, rev `d18e9d3d14c08318eaa6c0602a6ead7fac40e58c`)** 기반 기록(`data/raw/p2_cmu_v1/`)만 대상으로 한다. [Adobe General Terms of Use](https://www.adobe.com/legal/terms.html) 제17조(C)·18.1조(영문 기준) 및 Adobe Community FAQ에 따라 Mixamo 원본·파생 기록 및 Mixamo 혼합 기록은 학습·모델 평가에서 제외한다 (`docs/asset_sources.md`).

## 실험 기록 템플릿

```markdown
### <run_id> · <날짜> · <모델 A|B|C> · <목적>
- 설정: checkpoints/<run_id>/config.json (요약: context, horizon, lr, epoch, seed, split ID)
- 데이터: 계약 버전, 표현 방식, 에피소드 수와 프레임 수
- 결과: results/metrics.csv의 run_id 행 (horizon 1/15/30/60/120), results/training_history.csv
- 효율: 파라미터 수, 가중치 크기, 학습 시간, Peak VRAM, step과 60프레임 rollout 지연 (측정 조건 포함)
- 해석과 한계:
```

---

## Phase 2 데이터셋 요약 (`p2_cmu_v1`, `P2-T1` · `P2-P1` · `P2-V1`)

근거: `DEVELOPMENT_LOG.md` (11:27 `P2-T1`, 13:06 `P2-P1`, 13:20 `P2-V1`), `results/roundtrip/p2_cmu_v1/{README.md,manifest.json,runtime.tsv,room.sha256,eligible.txt,check.txt}`, `data/metadata/p2_cmu_v1_preprocess.json`, `data/normalization/p2_cmu_v1.json`, `data/metadata/heldout_plan.json`.

### 생성 환경과 수집 절차 (`P2-T1`)
- **계약 및 표현:** `schema_version: 0.1`, `representation: humanpose`, `sample_rate_hz: 30`, `human_scale: 0.861704588`.
- **실내 환경 (`CmuRoom`):** Unity `6000.3.11f1` `TeacherScene` Play에서 `ActionSequenceGenerator.Phase2` 실행. `Furniture_ges1/scene.unity`에서 바닥(`Plane001`), 벽(`Box066`), 창(`Box065`), 벽지(`Plane002`), 천장(`Cube (1)`), 배경과 장식 가구(`sek1~4`, `bed1~2`, `tumba_fur`)를 런타임 배치하고 `URP/Lit` 복사본과 실시간 방향광·점광원을 사용했다(원본 구형 `LightingData`는 누락·호환 경고로 미사용). 시드별 `Chair2`·`Table1`·캐릭터 배치는 `System.Random(seed)`로 추첨했다.
- **수집 결과:** `data/raw/p2_cmu_v1/*.json` **300 에피소드, 총 48,749 상태 / 48,449 전이(행동)** (에피소드 길이 88~265 상태). 총 1,423회 시도 중 300건 수락. 생성 소요 `262.19 s` (`185.93 states/s`, `Phase2(6)` 후 해시 검증 재개 `Phase2()`). 예비본(`p2_empty_pilot`, `p2_replay_room1`, `p2_replay_room2`)은 `results/roundtrip/` 아래 분리 보존해 학습·평가 대상에서 제외했다.
- **재현성·출처 검증:** `8100~8105` 6건 재실행에서 990 상태·행동·환경 완전 동일(의자 AABB 최대 `2.38e-7 m` 차이). `validate_recording.py --require-eligible data/raw/p2_cmu_v1` **300/300 PASS, 제외 0** (`results/roundtrip/p2_cmu_v1/eligible.txt`, `check.txt`).

### 분할·분포 및 전처리 (`P2-P1`)
실행 명령: `python/preprocess.py --config data/metadata/p2_cmu_v1_split.json` (`preprocess_version: p2-preprocess-1`).

| 분할 | 시드 범위 | 에피소드 | 상태 수 | 전이 수 | 길이 (s) | 8+8 윈도우 | 시퀀스 구성 (Run/Sit/Left/Right) | `moveForward` / `turn` / `run` / `sit` 활성 비율 | `chair_occupied` 비율 | 수평 속도 m/s (median / p95 / max) | NPZ SHA-256 (앞 12자) |
|---|---|---:|---:|---:|---:|---:|---|---|---|---|---|
| `train` | `8100~8339` | 240 | 38,898 | 38,658 | 1,288.60 | 35,058 | 80 / 80 / 40 / 40 | `0.4341` / `0.1123` / `0.0703` / `0.00207` | `0.1523` | `0.264` / `1.932` / `3.198` | `ecfe4bce612b` |
| `val` | `8400~8429` | 30 | 4,928 | 4,898 | 163.27 | 4,448 | 10 / 10 / 5 / 5 | `0.4359` / `0.1096` / `0.0737` / `0.00204` | `0.1477` | `0.254` / `1.899` / `3.159` | `bfe9a17ea5c3` |
| `test` | `7200~7229` | 30 | 4,923 | 4,893 | 163.10 | 4,443 | 10 / 10 / 5 / 5 | `0.4337` / `0.1104` / `0.0719` / `0.00204` | `0.1381` | `0.264` / `2.149` / `2.968` | `ce7cbfdde445` |
| **합계** | — | **300** | **48,749** | **48,449** | **1,614.97** | **43,949** | **100 / 100 / 50 / 50** | — | — | — | — |

- **시퀀스 명칭:** `IdleWalkRunStop` / `WalkApproachSitStand` / `WalkLeftWalkStop` / `WalkRightWalkStop`. 전 분할에서 `forward`, `run`, `turn_left`, `turn_right`, `sit` 모두 포함(`coverage = True`). 좌·우 회전 스텝: `train` 2,131/2,209, `val` 258/279, `test` 262/278 (전체 좌 2,651 / 우 2,766). 착석·기립 횟수: `train` 80, `val` 10, `test` 10.
- **벡터 구성 (`s` 113 / `c` 5 / `a` 5):**
  - `s` (113): `root_position` 3(world m), `root_velocity` 3(world m/s 유지), `root_yaw` sin/cos 2, `body_position` 3(root-local / `human_scale`), `body_rotation_6d` 6(회전 행렬 앞 2열, Gram-Schmidt 역변환), `muscles` 95, `chair_occupied` 1(이진).
  - `c` (5): `sit_anchor_position` 3(world m), `sit_anchor_yaw` sin/cos 2. 추가 가구 배치는 `manifest_layout_per_episode` 메타데이터로만 추적하며 `env c`에 넣지 않는다.
  - `a` (5): 수락된 `moveForward`, `turn`, `run`, `sit`, `stand`. `debug` 필드는 읽지 않는다.
- **train 전용 정규화 (`data/normalization/p2_cmu_v1.json`, SHA-256 `f085a5e3415c…`):** `train` 240건(38,898 상태)에서만 산출. `chair_occupied`는 `mean=0, std=1` 유지, 행동 `a`는 비정규화, `std < 1e-6` 상수 채널은 `std=1.0` 고정(`state` 54개: `root_position.y`, `root_velocity.y`, 눈 4, 턱 2, 발가락 2, 어깨 4, 손가락 40; `env` 1개: `sit_anchor_position.y`). float32 역변환 최대 오차는 `root_rotation`·`body_rotation` 각 `2.957559e-06°`, 기타 채널 `0.0`.
- **독립 검증 (`P2-V1`, `DEVELOPMENT_LOG.md` 13:20):** 회귀 테스트 85/85 OK (`test_preprocess.py` 21 + `test_motion_source.py` 64). `verifier` 읽기 전용 독립 판정 **V1~V10 전 항목 PASS** (임시 경로 `preprocess.py` 재실행 시 NPZ 3종·정규화 JSON SHA-256 비트 일치, `train.npz` 재계산 최대 차이 `0.0`, 누설·중복·P1/예비본 혼입 0). Phase 2→3 게이트 통과.
- **평가 시드 예약 (`data/metadata/heldout_plan.json`):** `7200~7299` 평가 전용 예약 중 **`7200~7229` 30건만 생성**(`status: partially_generated`), **`7230~7299` 70건은 미생성 예약** 상태다.

---

## Phase 3 실험 기록 (모델 B/C 학습·평가·효율)

### 환경 변경 기록 · 2026-12-17 · `lcwm` env BLAS 교체 (사용자 승인 `e190`, `P3-T1`)
- 원인: `P3-E1`에서 확인된 `lcwm` env의 MKL `Library\bin` PATH 누락(0xC06D007F) 및 `torch`+`numpy` 동시 행렬곱 시 `OMP: Error #15` 충돌.
- 조치: `libblas`/`libcblas`/`liblapack` 3.11.0을 `mkl` → `openblas` (`libopenblas 0.3.34`)로 교체(`python/environment.yml` 반영, 전후 패키지 목록 `results/env/lcwm_*_{before,after}_openblas.txt`). `numpy 2.5.5`, `torch 2.14.1+cu130` 변경 없음.
- 검증: 최소 PATH 직접 실행·교차 행렬곱 exit 0, 회귀 테스트 113/113 OK, `baseline_hold` val 지표 최대 절대 차이 `0.0` (`DEVELOPMENT_LOG.md` 13:24).

### baseline_hold / baseline_gt · 2026-12-17 · 기준선 · P3-E1 지표 검증 및 test 기준선
- 설정: `python/configs/eval_p2_cmu_v1.json` (protocol `p3e1-v1`, `context=8`, `horizons=[1,15,30,60,120]`, 윈도우 시작 `0`·간격 `15`, `chair_threshold=0.5`). 고정 윈도우 `results/eval_windows/p2_cmu_v1_val.json` (324개, SHA-256 `41F92E08…`), `results/eval_windows/p2_cmu_v1_test.json` (326개, SHA-256 `863A68D1…`). 학습 없음.
- 데이터: 계약 0.1, `humanpose`, `p2_cmu_v1` `val` 30 에피소드(4,928 상태; `h=120`은 길이 부족 7건 제외, 23건·91 윈도우) 및 `test` 30 에피소드(4,923 상태; `h=120`은 4건 제외, 26건·91 윈도우).
- 결과: `results/metrics.csv`의 `baseline_hold`·`baseline_gt` 행 (`val`·`test`), 상세 `results/eval/baseline_{hold,gt}_{val,test}.json`.
  - `baseline_gt` sanity: `val`·`test` 전 지표 `0` (골반 회전만 float64 `arccos` 잔차 최대 평균 `3.97e-07°`), `chair_acc = chair_bal_acc = 1.000`.
  - `baseline_hold` `val`: root `h1 0.0136 m` → `h60 0.9550 m` → `h120 1.0455 m`, yaw `h120 61.13°`, active muscle MAE `h1 0.0092` → `h120 0.1858`, `chair_bal_acc` `h1 1.000` → `h120 0.400`.
  - `baseline_hold` `test`: root `h1 0.0134 m` → `h60 0.9576 m` → `h120 1.0281 m`, yaw `h120 64.77°`, active muscle MAE `h1 0.0100` → `h120 0.1739`, `chair_bal_acc` `h1 1.000` → `h120 0.433`.
- 효율: 해당 없음 (`python/evaluate_efficiency.py` 도구만 준비, 단위 테스트 `python/evaluate_tests.py` 11/11 OK).
- 해석과 한계: GT 기준선 `0`으로 지표 경로를 확인했다. 정지 기준선은 B/C가 넘어야 할 하한선이며 비교표에 함께 제시한다. 관절별 회전·MPJPE는 Unity FK가 필요해 Phase 3에서는 계산하지 않았고(`mpjpe_m` 공란) 골반 world 회전·위치 오차로 대체했다.

### p3t1_{B,C}_overfit_s0 · 2026-12-17 · 모델 B/C · 1단계 단일 배치 overfit 검증
- 설정: `python/configs/train_p3_base.json` (`stage=overfit`, train 고정 배치 64 윈도우, `batch_seed=42`, `seed=0`, `Adam 1e-3`, FP32, `500 steps`, CUDA RTX 5060).
- 결과 (`results/train_runs/p3t1_{B,C}_overfit_s0.json`, `DEVELOPMENT_LOG.md` 13:28):
  - `B`: total loss `1.9149 → 0.0309` (초기 대비 1.6%), 학습 시간 `16.2 s`, Peak VRAM `94.8 MiB`.
  - `C`: total loss `2.8751 → 0.0517` (초기 대비 1.8%), 학습 시간 `32.9 s`, Peak VRAM `101.6 MiB`.
- 해석: `P3-M1` 단위 테스트(`test_model.py` 17/17 OK)의 1스텝 손실과 일치하며 모델·역전파 파이프라인의 수렴 능력을 확인했다.

### p3t1_{B,C}_small_s0 · 2026-12-17 · 모델 B/C · 2단계 소규모 학습 및 `h=1` 이상 진단
- 설정: `stage=small` (train 에피소드 20% = 48건·7,011 윈도우, `subset_seed=1`, `5 epoch`, `batch 64`, `Adam 1e-3`, `seed=0`, val 전체 4,448 윈도우).
- 결과 (`results/metrics.csv`, `results/eval/p3t1_{B,C}_small_s0_val.json`, `results/eval/p3t1_C_small_s0_recon_oracle_val.json`, 그림 `results/figures/p3t1_small_{curves,val_horizon}.png`):
  - val 자기 목적 손실: `B` `2.014 → 0.173` (단 `val_multi`는 ep4 `0.392` → ep5 `0.424`로 재상승), `C` `3.030 → 0.375` (`val_multi` `0.464 → 0.150`).
  - val rollout (`root m / yaw ° / active muscle MAE`):
    - `h1`: `B` `0.447 / 6.09 / 0.0301`, `C` `0.614 / 8.44 / 0.0338` (정지 기준선 `0.0136 / 0.41 / 0.0092`).
    - `h15`: `B` `2.693 / 65.49 / 0.0893`, `C` `0.872 / 15.20 / 0.0541`.
    - `h60`: `B` `3.404 / 83.90 / 0.1353`, `C` `1.532 / 39.90 / 0.0901`.
    - `h120`: `B` `3.794 / 86.76 / 0.1533`, `C` `1.638 / 58.94 / 0.1495`.
  - 진단 (`p3t1_C_small_s0_recon_oracle`): `h1` 재구성 오라클 자체가 root `0.498 m` · yaw `8.00°`로, `h1` 오차 대부분이 32차원 잠재 공간을 통한 절대 world root 위치 복원 한계에서 기인함을 조기 포착했다.
- 결정: `lead` 판단에 따라 현 명세(`PROJECT_SPEC.md` 0.7) 기준 본 학습을 완료한 뒤, root 변화량 표현은 별도 변형 모델로 분리 비교하기로 했다.

### p3t1_B_full_s0 / p3t1_C_full_s0 · 2026-12-17 · 모델 B/C · 3단계 본 학습, val·test(1회) 비교, 재구성 오라클 분해 및 효율 측정
- **설정 (`checkpoints/p3t1_{B,C}_full_s0/config.json`, `python/configs/train_p3_base.json`):**
  - 구조: `LatentWorldModel` 공용 (`python/model.py`, `python/rollout.py`), 파라미터 **120,113개** (`encoder` 24,928, `gru` 66,048, `proj` 4,128, `decoder_trunk` 10,432, `head_cont` 14,448, `head_bin` 129; 50만 상한 충족).
  - 손실: `B`는 `w_recon=1.0, w_single=1.0, w_multi=0.0`, `C`는 `w_recon=1.0, w_single=1.0, w_multi=1.0` (`horizon=8`, `w_latent=0.0`, `rot_loss=mse`, `w_binary=1.0`, 그룹 가중치 각 `1.0`, 상수 채널 54개는 출력 0 고정·손실 제외).
  - 학습: `p2_cmu_v1` `train` 전체 240 에피소드(35,058 윈도우), `val` 30 에피소드(4,448 윈도우, `test_used=false`), `context=8`, `horizon=8`, `batch_size=64`, `Adam lr=1e-3`, FP32, `seed=0`, `max_epochs=50`, early stopping `monitor=val_own_total` (`patience=8, min_delta=0.0`).
  - 장치: RTX 5060 (capability 12.0, `torch 2.14.1+cu130`, CUDA 13.0, 시작 시 GPU 여유 `6,968.0 / 8,150.6 MiB`), CPU 6 threads.
- **학습 수렴 (`results/train_runs/p3t1_{B,C}_full_s0.json`, `results/training_history.csv`):**
  - `B` (`p3t1_B_full_s0`): `epochs_run=50` (`stopped=max_epochs`, 조기 종료 미발동), `best_epoch=47` (`val_own_total=0.002570`: `val_recon=0.001021`, `val_single=0.001550`, `val_multi=0.051929`, `train_total=0.003012`). ep 50 기준 `train_total=0.002572`, `val_own_total=0.002994`, `val_multi=0.046408`.
  - `C` (`p3t1_C_full_s0`): `epochs_run=50` (`stopped=max_epochs`, 조기 종료 미발동), `best_epoch=47` (`val_own_total=0.005846`: `val_recon=0.001487`, `val_single=0.002036`, `val_multi=0.002324`, `train_total=0.007355`). ep 50 기준 `train_total=0.005788`, `val_own_total=0.005943`, `val_multi=0.002321`.

#### 1) Validation 비교 결과 (`results/p3t1_val_table.md`, `results/metrics.csv`, `split=val`)
고정 윈도우 `results/eval_windows/p2_cmu_v1_val.json` (`h1` 324, `h15` 297, `h30` 267, `h60` 207, `h120` 91[23 에피소드, 7건 길이 부족 제외]). `*_recon_oracle`은 `Decoder(Encoder(GT 미래))` 표현 한계 진단이며 **예측 결과가 아니다.**

| run | h | n | root m | yaw ° | active muscle MAE | pelvis rot ° | pelvis pos m | chair acc | chair bal acc |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `baseline_hold` | 1 | 324 | 0.0136 | 0.41 | 0.0092 | 1.03 | 0.0146 | 1.000 | 1.000 |
| `baseline_hold` | 15 | 297 | 0.2185 | 6.44 | 0.0975 | 14.61 | 0.2298 | 0.933 | 0.880 |
| `baseline_hold` | 30 | 267 | 0.4727 | 14.00 | 0.1330 | 26.94 | 0.4897 | 0.850 | 0.754 |
| `baseline_hold` | 60 | 207 | 0.9550 | 32.89 | 0.1506 | 45.84 | 0.9818 | 0.614 | 0.473 |
| `baseline_hold` | 120 | 91 | 1.0455 | 61.13 | 0.1858 | 69.12 | 1.0914 | 0.571 | 0.400 |
| `p3t1_B_full_s0` | 1 | 324 | 0.0572 | 0.79 | 0.0047 | 0.85 | 0.0574 | 1.000 | 1.000 |
| `p3t1_B_full_s0` | 15 | 297 | 0.9403 | 13.55 | 0.0505 | 15.94 | 0.9415 | 0.987 | 0.992 |
| `p3t1_B_full_s0` | 30 | 267 | 1.3895 | 24.40 | 0.0743 | 29.24 | 1.3933 | 0.861 | 0.668 |
| `p3t1_B_full_s0` | 60 | 207 | 1.9706 | 42.58 | 0.1116 | 49.12 | 1.9800 | 0.778 | 0.567 |
| `p3t1_B_full_s0` | 120 | 91 | 1.9993 | 61.24 | 0.1535 | 71.55 | 2.0157 | 0.681 | 0.477 |
| `p3t1_C_full_s0` | 1 | 324 | 0.0815 | 1.19 | 0.0049 | 1.24 | 0.0815 | 1.000 | 1.000 |
| `p3t1_C_full_s0` | 15 | 297 | 0.1223 | 2.24 | 0.0085 | 2.38 | 0.1224 | 1.000 | 1.000 |
| `p3t1_C_full_s0` | 30 | 267 | 0.2580 | 5.71 | 0.0177 | 6.24 | 0.2582 | 0.993 | 0.988 |
| `p3t1_C_full_s0` | 60 | 207 | 0.5838 | 13.73 | 0.0276 | 14.70 | 0.5862 | 0.986 | 0.984 |
| `p3t1_C_full_s0` | 120 | 91 | 0.7660 | 15.69 | 0.0317 | 17.63 | 0.7690 | 0.967 | 0.965 |
| `p3t1_B_full_s0_recon_oracle` (진단) | 1 / 15 / 30 / 60 / 120 | 324~91 | 0.0429~0.0494 | 0.66~0.84 | 0.0043~0.0050 | 0.73~0.89 | 0.0430~0.0494 | 1.000 | 1.000 |
| `p3t1_C_full_s0_recon_oracle` (진단) | 1 / 15 / 30 / 60 / 120 | 324~91 | 0.0638~0.0776 | 0.92~1.05 | 0.0050~0.0056 | 0.99~1.17 | 0.0637~0.0774 | 1.000 | 1.000 |

#### 2) Test 1회 최종 비교 결과 (`results/p3t1_test_table.md`, `results/metrics.csv`, `split=test`)
사용자 승인(`e198`) 및 사전 기록(`DEVELOPMENT_LOG.md` 14:18)에 따라 `checkpoints/p3t1_{B,C}_full_s0/best.pt` (`epoch 47`, `val` 선택)로 `test`(시드 `7200~7229`, 고정 윈도우 `results/eval_windows/p2_cmu_v1_test.json`)를 **1회 평가**했다. 이 결과로 설정 변경·재학습하지 않았다. `h=120`에서는 길이 부족 4개 에피소드가 제외된다(`26` 에피소드, `91` 윈도우).

| h (프레임) | n 윈도우 | 지표 | 정지 기준선 | B (single-step) | C (multi-step) | B 재구성 오라클 (진단) | C 재구성 오라클 (진단) |
|---:|---:|---|---:|---:|---:|---:|---:|
| 1 | 326 | root 위치 오차 m | **0.0134** | 0.0491 | 0.0724 | 0.0389 | 0.0590 |
|  |  | yaw 오차 ° | **0.41** | 0.73 | 1.12 | 0.64 | 0.89 |
|  |  | active muscle MAE | 0.0100 | **0.0047** | 0.0051 | 0.0045 | 0.0051 |
|  |  | 골반 회전 오차 ° | 1.09 | **0.80** | 1.19 | 0.70 | 0.96 |
|  |  | chair 정확도 / 균형 정확도 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| 15 | 297 | root 위치 오차 m | 0.2212 | 0.9517 | **0.1164** | 0.0410 | 0.0611 |
|  |  | yaw 오차 ° | 6.55 | 13.06 | **2.45** | 0.61 | 0.92 |
|  |  | active muscle MAE | 0.0967 | 0.0505 | **0.0083** | 0.0047 | 0.0054 |
|  |  | 골반 회전 오차 ° | 14.64 | 14.85 | **2.61** | 0.69 | 1.00 |
|  |  | chair 정확도 / 균형 정확도 | 0.933 / 0.869 | 0.987 / 0.983 | **1.000 / 1.000** | 1.000 / 1.000 | 1.000 / 1.000 |
| 30 | 267 | root 위치 오차 m | 0.4782 | 1.4515 | **0.2662** | 0.0419 | 0.0627 |
|  |  | yaw 오차 ° | 14.27 | 25.69 | **6.16** | 0.61 | 0.94 |
|  |  | active muscle MAE | 0.1336 | 0.0768 | **0.0171** | 0.0049 | 0.0056 |
|  |  | 골반 회전 오차 ° | 26.84 | 29.18 | **6.76** | 0.69 | 1.02 |
|  |  | chair 정확도 / 균형 정확도 | 0.850 / 0.733 | 0.895 / 0.742 | **0.993 / 0.995** | 1.000 / 1.000 | 1.000 / 1.000 |
| 60 | 207 | root 위치 오차 m | 0.9576 | 2.0060 | **0.5784** | 0.0462 | 0.0694 |
|  |  | yaw 오차 ° | 34.35 | 45.07 | **14.06** | 0.66 | 1.00 |
|  |  | active muscle MAE | 0.1486 | 0.1100 | **0.0251** | 0.0051 | 0.0059 |
|  |  | 골반 회전 오차 ° | 46.17 | 50.38 | **15.02** | 0.75 | 1.10 |
|  |  | chair 정확도 / 균형 정확도 | 0.633 / 0.460 | 0.783 / 0.564 | **0.986 / 0.991** | 1.000 / 1.000 | 1.000 / 1.000 |
| 120 | 91 | root 위치 오차 m | 1.0281 | 2.0344 | **0.7710** | 0.0428 | 0.0729 |
|  |  | yaw 오차 ° | 64.77 | 69.94 | **15.68** | 0.68 | 1.02 |
|  |  | active muscle MAE | 0.1739 | 0.1441 | **0.0352** | 0.0043 | 0.0053 |
|  |  | 골반 회전 오차 ° | 72.16 | 76.81 | **18.29** | 0.76 | 1.12 |
|  |  | chair 정확도 / 균형 정확도 | 0.637 / 0.433 | 0.725 / 0.493 | **0.978 / 0.972** | 1.000 / 1.000 | 1.000 / 1.000 |

- test `chair` GT 점유 비율: `h1 0.138`, `h15 0.152`, `h30 0.169`, `h60 0.217`, `h120 0.264`.
- **`h=1` 정지 기준선 우세 및 재구성 오라클 비중 (`results/metrics.csv` 직접 계산):**
  - `h=1`에서는 정지 기준선이 `root`(val `0.0136 m` / test `0.0134 m`)와 `yaw`(val·test 각 `0.41°`)에서 최선이다(단 `active muscle MAE`는 B·C가 기준선보다 작다).
  - B·C의 `h=1` root·yaw 오차 상당 부분은 rollout 누적 오차가 아니라 32차원 잠재 병목을 통한 **절대 world root 복원(재구성) 한계**다:
    - `val` `h=1` root: B 재구성 오라클 `0.0429 / 0.0572 m` (**75.0%**), C `0.0638 / 0.0815 m` (**78.2%**); yaw: B `0.68° / 0.79°` (**85.6%**), C `0.92° / 1.19°` (**77.3%**).
    - `test` `h=1` root: B 재구성 오라클 `0.0389 / 0.0491 m` (**79.2%**), C `0.0590 / 0.0724 m` (**81.5%**); yaw: B `0.64° / 0.73°` (**88.1%**), C `0.89° / 1.12°` (**78.8%**).
- **장기 rollout (`h=15~120`) 비교:** `val`·`test` 모두 같은 양상이다. `C`(multi-step rollout 학습)는 `h=15~120` 전 지표에서 정지 기준선과 `B`보다 오차가 작다(예: `test h=60` root `0.5784` vs 기준선 `0.9576`·B `2.0060 m`, yaw `14.06°` vs `34.35°`·`45.07°`, active muscle MAE `0.0251` vs `0.1486`·`0.1100`, chair 균형 정확도 `0.991` vs `0.460`·`0.564`). 반면 `B`(single-step 학습)는 노출 편향으로 `h=15~120` root·yaw·골반 회전이 정지 기준선보다 크게 발산한다(active muscle MAE만 기준선보다 작음).

#### 3) 효율 측정 (`results/efficiency.csv`, `results/efficiency/p3t1_{B,C}_full_s0.json`)
측정 규칙: `batch=1`, FP32, `model.eval()` + `torch.inference_mode()`, `warmup=50`, `iters=200`(평균±표준편차), CUDA 매 호출 `torch.cuda.synchronize()`, CPU 6 threads, RTX 5060. `60f` = context 8 warm-up + 60 예측 프레임. 단일 step = GRU step + projection + decode. Unity 렌더링 FPS 미포함.

| run | 파라미터 | `state_dict` / `param` B | ckpt 파일 B (optimizer 포함) | 학습 시간 s (50 ep) | Peak VRAM alloc / reserved MiB | CUDA step ms (mean±std / med / p95) | CUDA 60f ms (mean±std / med / p95) | CPU step ms (mean±std / med / p95) | CPU 60f ms (mean±std / med / p95) |
|---|---:|---:|---:|---:|---:|---|---|---|---|
| `p3t1_B_full_s0` | 120,113 | 487,713 / 480,452 | 1,472,037 | 900.7 | 105.2 / 120.0 | `0.576±0.073` / `0.556` / `0.715` | `35.23±1.30` / `34.85` / `37.44` | `0.177±0.037` / `0.162` / `0.249` | `10.37±0.59` / `10.15` / `11.58` |
| `p3t1_C_full_s0` | 120,113 | 487,713 / 480,452 | 1,472,037 | 1,830.5 | 105.2 / 124.0 | `0.588±0.089` / `0.562` / `0.762` | `35.26±0.96` / `35.07` / `36.85` | `0.181±0.025` / `0.167` / `0.210` | `10.31±0.30` / `10.19` / `10.99` |

- `batch=1` 소형 모델에서는 CUDA 커널 실행 오버헤드 때문에 CPU(6 threads) 추론이 CUDA보다 빠르다.
- 학습 시간(`900.7 s`, `1,830.5 s`)에는 epoch별 val 평가 시간이 포함되어 있다 (`P3-V1` 관찰). 학습 중 Unity Editor 실행 여부는 기록되지 않았으며 시작 시 GPU 여유는 `6,968 / 8,151 MiB`였다.

#### 4) 생성 그림 목록 (`results/figures/p3t1_*`)
- `results/figures/p3t1_small_curves.png` (`.json`): 2단계 소규모 학습 B/C 손실 곡선 (`results/training_history.csv`).
- `results/figures/p3t1_small_val_horizon.png` (`.json`): 2단계 소규모 B/C vs 정지 기준선 val horizon 비교 (`results/metrics.csv`).
- `results/figures/p3t1_full_curves.png` (`.json`): 3단계 본 학습 B/C 50 epoch 손실 곡선 (`results/training_history.csv`).
- `results/figures/p3t1_full_val_horizon.png` (`.json`): 3단계 본 학습 B/C, 정지 기준선, B/C 재구성 오라클 val horizon 비교 (`results/metrics.csv`).
- `results/figures/p3t1_full_test_horizon.png` (`.json`): 3단계 본 학습 B/C, 정지 기준선, B/C 재구성 오라클 test(1회) horizon 비교 (`results/metrics.csv`).

#### 5) Phase 3 독립 검증 결과 (`P3-V1`, `DEVELOPMENT_LOG.md` 14:40)
`verifier` 읽기 전용 독립 판정 **6개 항목 PASS, Phase 3→4 게이트 통과**:
1. context 이후 미래 GT를 NaN·난수로 치환해도 val 40개 윈도우 120프레임 예측 비트 동일, Encoder 호출은 context 8회뿐, 분기 복제 독립.
2. 학습·정규화는 train/val만 사용, test 산출물은 14:18에 1회만 생성.
3. val·test B/C·정지 기준선·재구성 오라클 재계산이 `results/eval/*.json`과 상대 차이 `0.0`, `results/metrics.csv`와 `4.5e-6` 이하.
4. 파라미터 `120,113`, `PROJECT_SPEC.md` 0.7 설정 일치.
5. 효율 측정 방법 타당 (단 재측정 지연은 보고치 대비 약 10~20% 큼 — 아래 한계 참조).
6. 경량화 효과 주장 없음, 시드 1개 한계 기록.

---

## Phase 4 (MVP-1) 예측 JSON·VRM 재생·비교·분기 시각화 및 Unity FK MPJPE (`P4-X1` · `P4-U1` · `P4-V1`)

근거: `results/prediction_sequences/p4/manifest.json`, `python/README.md` ("Phase 4 export"), `results/roundtrip/p4_sim/{README.md,scene_audit.json,playmode_check.json,gt_roundtrip_summary.json,fk_mpjpe_summary.{csv,json}}`, `DEVELOPMENT_LOG.md` (14:45 `P4-X1`, 14:40 `P4-U1`, 15:10 `P4-V1`).

### 1) 예측 상태 JSON 내보내기 (`P4-X1`, `results/prediction_sequences/p4/`)
- **모델 및 출처:** `checkpoints/p3t1_C_full_s0/best.pt` (SHA-256 `c0f6051d…`, epoch 47, 주 결과)과 `checkpoints/p3t1_B_full_s0/best.pt` (`f997ad55…`, epoch 47, 비교용)를 재학습 없이 `python/export.py` + `python/rollout.py`로 실행해 `test` split(`p2_cmu_v1`, `7200~7229`)에서 **56개 계약 0.1 HumanPose JSON + `manifest.json`**을 생성했다. 예측 파일은 모두 `generated_by_model=true`, `generator.type="model"`(전처리 학습 혼입 차단), `future_gt_input=false`, 체크포인트·데이터·코드 SHA-256, 윈도우·행동 시퀀스·생성 명령을 `meta.prediction`에 기록한다.
- **3개 모드 구성 (예측 오차를 읽지 않는 결정론적 이벤트 선택 규칙, `manifest.json` 전문):**
  - **Playback (4 에피소드 × 3 = 12파일):** 시퀀스 4종 각 첫 test 시드(`p2_cmu_v1_7200` `IdleWalkRunStop` 예측 88f, `7201` `WalkRightWalkStop` 141f, `7202` `WalkApproachSitStand` 202f, `7204` `WalkLeftWalkStop` 137f) × `gt`/`pred_C`/`pred_B`. `context 8` 이후 에피소드 끝까지 자기회귀 예측.
  - **Comparison (6 범주 × 3 = 18파일):** 각 128 상태(`context 8` + `horizon 120`) × `gt`/`pred_C`/`pred_B` — `straight`(`7209 s3`), `run`(`7212 s6`), `stop`(`7218 s11`), `turn_left`(`7204 s17`), `turn_right`(`7201 s21`), `sit_stand`(`7202 s52`).
  - **Imagination (2 시작점 × [6분기 × 2모델 + `gt_sit`] = 26파일):** `WalkApproachSitStand` 첫 2시드(`p2_cmu_v1_7202__s052`, `p2_cmu_v1_7205__s054`), 각 69 상태(`context 8` + 공유 예측 상태 8 + 분기 60스텝). 6분기(`stop`, `straight`, `run`, `turn_left`, `turn_right`, `sit`)를 `rollout.clone_latent`로 `(z, h)` 독립 복제해 실행했고, `sit` 분기는 기록된 착석 시점과 행동이 같아 `gt_sit.json`과 짝을 이룬다.
- **내보내기 검증 (`python/tools/test_export.py` 6/6 OK):** 역정규화 왕복 오차(test 30건) 위치 `4.8e-7 m`·muscle `1.2e-7`·회전 `4.8e-6°`; 별도 프로세스 재실행 시 57개 파일 SHA-256 완전 일치; context 이후 상태 잡음 치환 시 전 예측 상태 불변. `validate_recording.py` 56파일 검사 결과 **52 PASS / 4 FAIL**(GT 12건 전부 PASS; FAIL 4건은 모두 `B` 예측의 R5 `check_chair_transitions` 모델 오류: `comparison/sit_stand 7202 pred_B`, `imagination/7205 B/sit`, `playback/7200 pred_B`, `playback/7202 pred_B`). R9 경고(수평 속도 `> 5 m/s`)는 예측 파일 31개에서 발생했다.

### 2) `SimulationScene` Animator 비의존 및 GT JSON 재생 일치 (`P4-U1`)
- **씬 분리 및 Animator 비의존 (`results/roundtrip/p4_sim/scene_audit.json`, `playmode_check.json`):**
  - `TrainWorld/Assets/LCWM/Scenes/SimulationScene.unity`는 `TeacherScene`과 완전 분리되었으며 동일 VRM(`character.vrm`), P2 실내 방(`SimRoom` URP/Lit), `Chair2`(스케일 `0.6660716`), `Table1`(스케일 `0.78`)을 사용한다. `VRMPoseRenderer` + `SequencePlayer`로만 구동하며 `TeacherController`·Animator Controller·이동 규칙에 의존하지 않는다.
  - 씬 감사(`scene_audit.json`): `pass=true`, `animator_count=2`(`PredictionVRM`, `GroundTruthVRM`), `animators_with_controller=0`, `enabled_animators=0`, `applyRootMotion=false`, `forbidden_teacher_components=[]`.
  - Play 모드 런타임 검증(`playmode_check.json`, `results/roundtrip/p4_sim/playmode_runtime_check.png`): `isPlaying=true`, `mode=Comparison`, `current_frame=37`에서 `animators_with_controller=0`, `enabled_animators=0`, `pass=true`.
  - Teacher 경로 불변: `TeacherScene.unity`, `HumanoidPoseAdapter.cs`, `TeacherController.cs`, `StateRecorder.cs` SHA-256이 `results/roundtrip/p2_cmu_v1/manifest.json`과 일치.
- **GT JSON Round-Trip 일치 (`results/roundtrip/p4_sim/gt_roundtrip_summary.json`, `gt_roundtrip_frames.csv`):** `data/raw/p2_cmu_v1/p2_cmu_v1_{7200,7201,7202}.json` (총 455프레임, 54매핑 본)을 Animator 비활성 `PredictionVRM`으로 재생해 `*_teacher_ref.txt` 및 JSON과 대조했다.

| 에피소드 | 프레임 | Root max (m) | Yaw max (°) | Hips vs Teacher Ref max (mm) | 54본 위치 평균 / 최대 (mm) | 54본 회전 평균 / 최대 (°) |
|---|---:|---:|---:|---:|---:|---:|
| `p2_cmu_v1_7200` | 96 | 0.000000 | 0.0000 | 0.000133 | 0.0144 / 0.6767 | 0.0060 / 0.4926 |
| `p2_cmu_v1_7201` | 149 | 0.000000 | 0.0000 | 0.000133 | 0.0139 / 0.7222 | 0.0057 / 0.5439 |
| `p2_cmu_v1_7202` | 210 | 0.000000 | 0.0000 | 0.000478 | 0.0113 / 1.0243 | 0.0049 / 1.1750 |

### 3) Unity FK 기반 MPJPE 및 관절 회전 오차 (`results/roundtrip/p4_sim/fk_mpjpe_summary.{csv,json}`)
- **방법:** Unity `6000.3.11f1` `HumanPoseHandler.SetHumanPose` (`VRMPoseRenderer`, Animator Controller 없음·비활성)로 `character.vrm`에 적용해 본 Transform을 직접 읽었다. 대상은 Comparison 6개 윈도우 × 2모델(각 `h=1..120`, 모델당 720 rollout 프레임). 자가 점검 GT vs GT(`results/roundtrip/p4_sim/gt_selftest/fk_mpjpe_summary.json`)는 전 지표 `0.0000 mm / 0.0000°`.
- **Core 20 관절 기준 요약** (`Hips, Spine, Chest, UpperChest, Neck, Head, L/R Shoulder·UpperArm·LowerArm·Hand·UpperLeg·LowerLeg·Foot`; All-54 수치는 `fk_mpjpe_summary.csv` 참조):

| 모델 | Horizon | n | Root (m) | Yaw (°) | World MPJPE (mm) | Pelvis-Rel MPJPE (mm) | World Rot (°) | Local Rot (°) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **C** | h=1 | 6 | 0.0560 | 0.74 | 55.97 | 2.29 | 0.97 | 0.37 |
| **C** | h=15 (0.5 s) | 6 | 0.0915 | 1.23 | 90.91 | 5.40 | 1.73 | 0.66 |
| **C** | h=30 (1.0 s) | 6 | 0.1868 | 4.42 | 188.39 | 16.15 | 6.38 | 1.94 |
| **C** | h=60 (2.0 s) | 6 | 0.5687 | 16.82 | 567.39 | 44.11 | 19.47 | 3.90 |
| **C** | h=120 (4.0 s) | 6 | 2.0211 | 30.12 | 2006.93 | 45.79 | 31.06 | 3.18 |
| **C** | **mean (h1..120)** | **720** | **0.8442** | **15.09** | **841.53** | **31.78** | **16.84** | **2.78** |
| **B** | h=1 | 6 | 0.0471 | 0.58 | 47.38 | 2.17 | 0.90 | 0.36 |
| **B** | h=15 (0.5 s) | 6 | 0.7286 | 11.87 | 748.93 | 59.93 | 19.80 | 7.34 |
| **B** | h=30 (1.0 s) | 6 | 1.2535 | 35.35 | 1273.09 | 82.63 | 40.95 | 11.07 |
| **B** | h=60 (2.0 s) | 6 | 2.6548 | 51.45 | 2670.77 | 118.04 | 60.54 | 11.40 |
| **B** | h=120 (4.0 s) | 6 | 3.3698 | 78.45 | 3400.19 | 92.84 | 78.30 | 6.33 |
| **B** | **mean (h1..120)** | **720** | **2.4942** | **48.25** | **2513.07** | **93.34** | **54.91** | **9.85** |

- **해석:** `h=1`에서 World MPJPE(`C 55.97 mm`, `B 47.38 mm`)에 비해 Pelvis-Rel MPJPE(`C 2.29 mm`, `B 2.17 mm`)가 극히 작아, 첫 예측 프레임 오차 대부분이 상·하체 자세가 아니라 전역 root 복원 한계임이 FK에서도 확인된다. `h=15..120`에서는 `C`가 World·Pelvis-Rel MPJPE와 관절 회전 오차 모두에서 `B` 대비 크게 낮다(전체 평균 World `841.53` vs `2513.07 mm`, Pelvis-Rel `31.78` vs `93.34 mm`, Local Rot `2.78°` vs `9.85°`).

### 4) 대표 스크린샷 및 프레임 시퀀스 (`results/roundtrip/p4_sim/`, 총 156파일)
- **Play 모드 런타임 검증:** `results/roundtrip/p4_sim/playmode_runtime_check.png`.
- **Playback (`results/roundtrip/p4_sim/playback/`):**
  - Model C: `playback_C_7200_walk_run.png`, `playback_C_7200_walk_run_overview.png`, `playback_C_7202_sit_stand.png`, `playback_C_7202_sit_stand_overview.png` (+ `seq_playback_C_{7200_walk_run,7202_sit_stand}/` 각 13프레임 PNG 시퀀스).
  - Model B: `playback_B_7200_walk_run.png`, `playback_B_7200_walk_run_overview.png` (+ `seq_playback_B_7200_walk_run/` 5프레임).
- **Comparison (`results/roundtrip/p4_sim/comparison/`):**
  - Model C Overlay (6개 윈도우): `comp_C_{straight,run,stop,turn_left,turn_right,sit_stand}_overlay.png` (+ `seq_comp_C_*_overlay/`).
  - Model C SideBySide: `comp_C_{run,sit_stand}_side.png` (+ `seq_comp_C_*_side/`).
  - Model B Overlay: `comp_B_{run,sit_stand}_overlay.png` (+ `seq_comp_B_*_overlay/`).
- **Imagination (`results/roundtrip/p4_sim/imagination/`):**
  - Model C (2시작점 × 3각도, 6분기 +0.5/+1.0/+2.0 s 복제본 + `LineRenderer`): `imag_C_p2_cmu_v1_7202__s052{,_top,_alt_angle}.png`, `imag_C_p2_cmu_v1_7205__s054{,_top,_alt_angle}.png`.
  - Model B (2시작점 × 3각도): `imag_B_p2_cmu_v1_7202__s052{,_top,_alt_angle}.png`, `imag_B_p2_cmu_v1_7205__s054{,_top,_alt_angle}.png`.
- Spring Bone은 UniVRM 렌더링 효과이며 모델 예측 성과로 간주하지 않는다.

### 5) Phase 4 독립 검증 결과 (`P4-V1`, `DEVELOPMENT_LOG.md` 15:10)
`lcwm-verifier` 읽기 전용 독립 판정 **V1~V7 전 항목 PASS, MVP-1 게이트 통과** (Phase 5 전환은 사용자 확인 대기):
- V1 예측 출처(체크포인트·코드 SHA 일치, 재생성 상태·행동 값 동일, 미래 GT 비입력), V2 윈도우 규칙 오차 비참조, V3 Unity 재생 보정 없음·FK root 오차와 JSON 직접 계산 일치, V4 Animator Controller 0·Teacher 경로 SHA 불변, V5 FK MPJPE 방법 타당·Core 20 재계산 최대 `0.001 mm` 차이, V6 화면 근거, V7 한계 표기 모두 PASS.
- 비차단 관찰: `C` 분기 행동 반응성 약함(아래 한계 참조), `C` `sit` 분기 두 시작점 모두 착석 성공·`B` 실패, `C` imagination 화면에서 복제본이 겹쳐 경로선이 잘 안 보임, All-54·회전 지표는 관절별 원자료 부재로 미재계산, MP4는 `ffmpeg` 미설치로 미생성.

---

## 핵심 한계 및 해석 제약 (Phase 2·3·4 종합)

보고서·발표·시연에서 아래 한계를 반드시 함께 명시하며 과장하지 않는다.

1. **모델 A 없음 → 경량화 효과 주장 불가:** 현재까지 잠재 공간 모델 `B`(single-step)와 `C`(multi-step)만 학습·비교했고, 직접 상태 예측 기준 모델 `A`는 미구현(Phase 5 범위)이다. 따라서 현 결과는 **동일 구조(120,113 파라미터)에서 multi-step rollout 학습(`C`)이 single-step(`B`) 대비 장기 드리프트를 줄인 효과**만 뒷받침하며, 잠재 압축을 통한 경량화 효과나 AnimeGamer 대비 정량 우위는 주장할 수 없다.
2. **학습 시드 1개 (`seed=0`):** `B`·`C` 모두 단일 시드로만 학습해 시드 간 분산과 통계적 유의성은 측정하지 않았다.
3. **조기 종료 미발동 (`50 epoch` 상한):** `B`·`C` 모두 `patience=8` 조기 종료가 발동하지 않고 50 epoch 상한에서 종료됐다(`best_epoch=47`). 추가 epoch에서의 수렴 여부는 `[미검증]`이다.
4. **`h=1` 정지 기준선 최선, 첫 예측 프레임 루트 튐 및 복원 한계 비중:** `h=1`의 `root` 위치·`yaw` 오차는 정지 기준선(test `0.0134 m` / `0.41°`)이 `B`(`0.0491 m` / `0.73°`)와 `C`(`0.0724 m` / `1.12°`)보다 작다. 재구성 오라클(`Decoder(Encoder(GT))`) 진단상 `h=1` 오차의 **75.0~81.5%(root)**, **77.3~88.1%(yaw)**가 32차원 잠재 병목에서 절대 world root를 복원할 때 생기는 표현 한계다. Phase 4 내보내기·재생에서도 **첫 예측 프레임(상태 8)에서 마지막 context 상태 대비 수평 root 튐**이 그대로 나타나며(각 22개 예측 파일 기준 C 중앙값 `0.112 m`·최대 `0.362 m`, B 중앙값 `0.037 m`·최대 `0.174 m`; R9 수평 속도 `> 5 m/s` 경고 31개 예측 파일; Unity FK `h=1` C World MPJPE `55.97 mm` vs Pelvis-Rel `2.29 mm`), 재생 시 시작 직후 순간 이동처럼 보일 수 있으나 보정 없이 원본 그대로 시각화했다.
5. **Model B 장기 발산 및 착석 전이 오류:** `B`는 단일 스텝 학습의 노출 편향으로 `h=15` 이후 빠르게 발산(Unity FK Core 20 평균 World MPJPE `2513.07 mm` vs `C` `841.53 mm`)하며, `validate_recording.py` R5 `check_chair_transitions` 위반 4건 모두 `B` 예측 파일(`comparison/sit_stand 7202 pred_B`, `imagination/7205 B/sit`, `playback/7200 pred_B`, `playback/7202 pred_B`)에서 발생했다. Imagination `sit` 분기에서 `C`는 두 시작점 모두 착석에 성공했으나 `B`는 의자 착석에 실패하고 이탈한다.
6. **Model C 분기 행동 반응성 약함 및 Imagination 시각화 한계 (`P4-V1` 관찰):** `verifier`가 측정한 `C` 분기의 **+2초(60스텝) 시점 수평 이동량**은 **직진 `0.38~1.18 m`, 좌회전 `0.31~0.33 m`, 달리기 `2.3~2.8 m`**로 분기 간 행동 반응성이 약하다. 또한 `C` Imagination 화면에서는 복제본들이 서로 겹쳐 경로선이 잘 보이지 않는 시각적 한계가 관찰됐으며, 반사실 분기(정지·직진·달리기·회전)의 Teacher 수락 여부는 Python에서 검증할 수 없고, 시각화 시 비-조건부 장식 테이블(`Table1`)을 숨기고 상호작용 의자(`Chair2`)만 유지했다.
7. **전 에피소드 의자 활성 및 좌석 높이 고정:** `p2_cmu_v1` 300개 전부가 `chair_enabled=true`, `sit_anchor_position.y = 0.4807 m` 고정이다. 의자 비활성 환경이나 다른 좌석 높이에 대한 일반화는 `[미검증]`이다. 추가 가구 배치(`sek1~4`, `bed1~2`, `tumba_fur`, `Table1`)는 메타데이터로만 추적하고 모델 입력 `env c`(5채널)에는 넣지 않았으며, 데이터 수집 시 충돌 검사는 root 반폭(`0.22 m`)·의자 로컬 반폭(`0.12 m`)·AABB 기준이라 전신 메시·옷·연속 충돌을 보장하지 않는다.
8. **평가 예약 시드 `7230~7299` 미생성:** `data/metadata/heldout_plan.json`에 예약된 `7200~7299` 100건 중 `7200~7229` 30건만 생성되었고 `7230~7299` 70건은 미생성(`partially_generated`) 상태다.
9. **루트 변화량(상대/증분) 표현 변형 시 `test` 재개봉 사전 기록:** `DEVELOPMENT_LOG.md` 14:18 사전 기록에 따라, 추후 root 위치를 변화량으로 다루는 별도 변형 모델은 `val`로 설정을 확정한 뒤 `test`를 1회 별도 개봉해 비교할 예정이며 이번 `B/C` `test` 수치는 그 설계 결정에 쓰지 않는다. (`P3-V1` 비차단 관찰: 14:18 사전 기록 작성과 `test` 실행의 초 단위 선후는 타임스탬프 분 단위 기록상 확인 불가.)
10. **효율·지연 측정 편차, FK 재계산 범위 및 MP4 미생성:** `P3-V1` 독립 재측정에서 추론 지연이 보고치보다 **약 10~20% 크게** 관측됐다(시스템 부하 차이 추정). 학습 시간(`900.7 s`, `1,830.5 s`)에는 epoch별 `val` 평가가 포함되며 학습 중 Unity Editor 실행 여부는 미기록, 추론 지연에는 Unity VRM 렌더링 FPS가 미포함이다. Phase 4 Unity FK MPJPE에서는 `verifier`가 Core 20을 관절 원자료에서 최대 `0.001 mm` 오차로 재계산 검증했으나 All-54와 회전 지표는 관절별 원자료가 없어 미재계산이다. Phase 4 시연 프레임은 환경에 **`ffmpeg`가 미설치**되어 **MP4 영상을 생성하지 못했고 PNG 프레임 시퀀스(`results/roundtrip/p4_sim/{playback,comparison}/seq_*/`)로 대체**했다.

---

## Phase 5 실험 기록 (P5-M1·E1·T1·V1 ~ P5-T2·U4·D4·M5·T3)

### 1) P5-E1·P5-T1·P5-V1 — 모델 A 도입 및 상대 루트 변화량 개선 B/C 비교 (val 전용)
근거: `python/configs/train_p5_base.json`, `python/configs/eval_p5_val.json` (`p5e1-v1`), `results/p5/{p5_val_table.md,p5_val_summary.csv,metrics_p5.csv,training_history_p5.csv}`, `checkpoints/p5t1_{A,B,C}_full_s0/`, `DEVELOPMENT_LOG.md` (15:04 `P5-E1`, 16:40 `P5-T1`, 16:45 `P5-V1`).

- **설정 및 구조 (`python/model_p5.py`, `python/rollout_p5.py`, `test_p5_model.py` 16/16 OK):**
  - 공통 이동 헤드 `MLP([h_(t+1), a_t, r_t] → 64 → 3)`가 현재 root 기준 상대 변위 `(dx, dz, dyaw)`를 예측해 마지막 문맥 `s_7`에서 누적하고, 상대 앵커 조건 `r_t`(4차원)를 GRU 입력에 추가했다.
  - **P5-A (Direct GRU, 압축 없음):** `138,804` params (single+delta), **P5-B (Latent 32):** `130,676` params (recon+single+delta), **P5-C (Latent 32, multi-step h=8):** `130,676` params (recon+single+multi+delta).
  - 동일 `p2_cmu_v1` `train`/`val` 분할, `seed=0`, `context=8`, `horizon=8`, `batch=64`, `Adam 1e-3`, FP32, `max_epochs=50`, `patience=8`, `w_delta=1.0`, 동일 GPU 3프로세스 병렬 학습(`best_epoch`: A 42, B 47, C 50; `test` 미사용).
- **val 비교 요약 (`results/p5/p5_val_table.md`, `DEVELOPMENT_LOG.md` 16:40; `P5-V1` PASS `msg_2ff7c1c4da84`):**

| 모델 | params | CUDA roll60 ms | h15 root m | h60 root m | h120 root m | h60 yaw ° | h60 muscle | h60 chair | h120 muscle | h120 chair | walk 1s 직진 / 달리기 m | run / yaw (/Teacher) | 착석 IoU (10건) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| 정지 기준선 | 0 | 0.16 | 0.2185 | 0.9550 | 1.0455 | 32.89 | 0.0682 | 0.614 | 0.0841 | 0.571 | 0 / 0 | 0 / 0 | 0.000 |
| P3-B | 120,113 | 34.99 | 0.9403 | 1.9706 | 1.9993 | 42.58 | 0.0505 | 0.778 | 0.0695 | 0.681 | 0.142 / 1.046 | -0.10 / 0.44 | 0.092 |
| P3-C | 120,113 | 34.78 | 0.1223 | 0.5838 | 0.7660 | 13.73 | 0.0125 | 0.986 | 0.0143 | 0.967 | 0.480 / 1.464 | 0.24 / 0.40 | 0.973 |
| P5-A | 138,804 | 90.27 | 0.0073 | 0.0535 | 0.1232 | 1.16 | 0.0233 | 0.918 | 0.0497 | 0.714 | 0.619 / 2.201 | 1.02 / 1.00 | 0.555 |
| P5-B | 130,676 | 93.82 | 0.0932 | 0.5411 | 0.8789 | 11.65 | 0.0641 | 0.473 | 0.0631 | 0.418 | 0.456 / 1.114 | 0.48 / 0.97 | 0.466 |
| P5-C | 130,676 | 94.80 | 0.0077 | 0.0517 | 0.1269 | 1.11 | 0.0111 | 0.947 | 0.0380 | 0.890 | 0.623 / 2.292 | 1.04 / 1.01 | 0.753 |

- **핵심 해석 및 악화 항목:**
  - P5-C·P5-A는 GT 미사용 분기 반응(walk 48개·idle 60개)의 속도·회전 크기가 train Teacher 기준의 `0.99~1.04`배, 방향 일치·속도 순서 `1.00`, 회전 지연 `2`프레임으로 P3-C(`0.24~0.40`배) 대비 반응성이 크게 개선됐다. 실제 val `h=60` root 오차도 P3-C `0.584 m` → P5-C `0.052 m`로 감소했다(`h=1` root `0.0005~0.001 m`).
  - **악화·한계:** P5-C는 P3-C 대비 `h=120` muscle(`0.0143 → 0.0380`), `h=120` chair(`0.967 → 0.890`), 착석 IoU(`0.973 → 0.753`, 10건)가 나빠졌고 CUDA 60f 지연이 약 2.6~2.7배(`34.8 → 94.8 ms`, GPU 공유 상태 측정)로 증가했다. **P5-A(`138,804`, 압축 없음)와 P5-C(`130,676`)는 크기 차이가 6%뿐이고 지연도 A가 약간 작아 잠재 압축을 통한 경량화 효과는 입증하지 않았다.**
- **장기 착석·무입력 표류 진단 및 실시간 1차 점검 (`P5-M2`/`M3`/`M4`/`U2`/`U3`/`V2a`):**
  - `P5-M3` (`results/p5/long_analysis/p5t1_C_full_s0.json`, `DEVELOPMENT_LOG.md` 17:19): `p5t1_C_full_s0`는 val 착석 10건 중 **7건에서 `stand` 입력 전 조기 점유 이탈**(`47~63`프레임 유지, 중앙값 `52.5`프레임)을 보였고, `p3e1-v1` `h=120` 오차의 대부분(근육 `80.1%`, 골반 회전 `90.3%`, 점유 오분류 `100%`)이 착석·기립 구간에서 발생했다.
  - `P5-M4` (`results/p5/idle_probe/p5t1_C_full_s0.json`, `DEVELOPMENT_LOG.md` 23:43): train 고정 프로브 7종 900스텝 무입력에서 자발 착석/기립 13회(1,172스텝, 최대 표류 `2.654 m`)와 `no_stand` 57~61스텝 조기 해제를 확인했고, `train.npz`에 `+53..+60` 기립 사례 0건·순수 정지 최대 38스텝·점유 최대 99스텝의 분포 공백을 확인했다.
  - `P5-M2`/`U2`/`U3`/`V2a` (`results/p5/interactive/{server,unity,bounds}/`, `DEVELOPMENT_LOG.md` 17:34~23:44): 로컬 CPU TCP 서버(`python/realtime_p5.py`)와 `InteractiveScene.unity`(Animator Controller 0, `scene_audit.json` PASS, `sit` 이후 `+53` 기립 게이트, 표시 전용 통과 방지 `InteractiveRoomBounds` 기본 OFF)를 실연결 자동 세션으로 검증했다. 다만 `p5t1_C_full_s0` 자체의 자발 점유·조기 해제로 `P5-V2a`에서 의자 기능이 차단 판정을 받았으며, 후속 선정 모델(`H128h16` 등)의 실시간 재검증과 사람 수동 키보드 조작은 `[미검증]`이다. *(참고: `P5-U2` 23:12~23:13 일회성 확인 스크립트의 디렉터리 glob으로 `test` 원본 30건이 비의도적으로 열람된 이력이 `DEVELOPMENT_LOG.md` 23:29에 정정 보고됐으며, `test` 수치는 게이트·모델·학습에 미사용이다.)*

### 2) P5-T2 — C 확장·변형 5종 비교 및 `C H128h16` 선정 (val 전용)
근거: `DEVELOPMENT_LOG.md` (16:53·22:58·23:04·**2026-12-18 01:56**), `python/configs/train_p5cap.json`, `results/p5cap/{p5cap_val_table.md,p5cap_val_summary.csv,training_history_p5cap.csv}`, `results/p5cap/idle_probe/idle_probe_summary.csv`, `results/p5cap/long_analysis/long_analysis_compare.csv`.

- **실험 조건:** 기준 `p5t1_C_full_s0` (`H128`, `horizon=8`, `130,676 params`)에서 항목 하나씩만 바꾼 5종을 동일 `p2_cmu_v1` `train`/`val`, `seed=0`, `batch 64`, `Adam 1e-3`, FP32, `max_epochs=50`, `patience=8`로 학습했다 (`H384` `585,332`·`H512` `960,116`은 이 확장 실험에서만 `param_limit=1,100,000`으로 허용; 17:37 Windows 재부팅·22:58 `^C` 중단본은 보존하고 23:00 숨김 재시작으로 5종 모두 정상 완료).
- **학습·정확도·효율 비교 (`results/p5cap/p5cap_val_summary.csv`, `results/p5cap/p5cap_val_table.md`, `DEVELOPMENT_LOG.md` 01:56):**

| run | 변경 항목 | params | best ep / 종료 | 학습 시간 s | CUDA roll60 ms | CPU roll60 ms | h60 root m | h120 root m | h60 yaw ° | h60 muscle | h60 chair | h120 muscle | root growth |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `p5t1_C_full_s0` | 기준 (`H128, h=8`) | 130,676 | 50 / max_ep | 5,199.8 | 92.93 | 26.26 | 0.0517 | 0.1269 | 1.11 | 0.0111 | 0.947 | 0.0380 | 22.95 |
| `p5cap_C_H256_full_s0` | `hidden=256` | 308,852 | 47 / max_ep | 7,306 | 93.17 | 26.44 | 0.0393 | **0.0720** | 0.75 | 0.0079 | **1.000** | 0.0100 | 39.65 |
| `p5cap_C_H384_full_s0` | `hidden=384` (>500k) | 585,332 | 43 / max_ep | 7,280 | 93.63 | 27.65 | 0.0399 | 0.0798 | 0.61 | 0.0128 | **1.000** | 0.0152 | 42.33 |
| `p5cap_C_H512_full_s0` | `hidden=512` (>500k) | 960,116 | 42 / patience 8 | 7,217 | 94.31 | 29.05 | 0.0458 | 0.1044 | 0.97 | 0.0125 | **1.000** | 0.0188 | 71.32 |
| **`p5cap_C_H128h16_full_s0`** | **`horizon=16` (선정)** | **130,676** | 50 / max_ep | 9,126 | **91.60** | 25.66 | **0.0296** | 0.0827 | **0.41** | **0.0041** | **1.000** | **0.0080** | **12.66** |
| `p5cap_C_H128sitw_full_s0` | 착석 가중 (`w=4.49`) | 130,676 | 49 / max_ep | 7,582 | 92.54 | 25.50 | 0.0628 | 0.1295 | 1.27 | 0.0154 | 0.976 | 0.0176 | 50.59 |

  - Peak VRAM: `108~159 MiB`. 분기 반응성은 6종 모두 방향 일치 `1.0`, 속도 순서(1 s) `1.0`, `run/Teacher` `0.99~1.04`, `yaw/Teacher` `0.99~1.01`, 회전 지연 `2`프레임으로 동등했다. 지연은 5종 학습 종료 후(01:50~01:54) 모델별로 따로 측정했으나 **GPU 공유 상태(Unity Editor 등 공존, 단독 점유 아님)**였다.
- **무입력 표류·착석 유지 및 장기 분석 비교 (`results/p5cap/idle_probe/idle_probe_summary.csv`, `results/p5cap/long_analysis/long_analysis_compare.csv`):**

| run | 무입력 최대 / 평균 표류 (m) | 무입력 자발 점유 (회 / 스텝) | `no_stand` 유지 스텝 (3건) | 기립 입력 해제 (9건 / 지연 f) | val 착석 IoU (10건) | 기립 전 해제 / 중간 끊김 | `h120` pelvis ° | `h121~180` root m / pelvis ° | Walk `h121~180` muscle / pelvis ° |
|---|---:|---:|---|---|---:|---:|---:|---|---|
| `p5t1_C_full_s0` (기준) | 2.654 / 1.373 | 13 / 1,172 | 61, 57, 60 (3 해제) | 7/9 (8~28, None 2) | 0.753 | 7 / 10 | 14.47 | 0.150 / 18.64 | 0.0179 / 1.32 |
| `p5cap_C_H256_full_s0` | 0.959 / 0.613 | **0 / 0** | 127, 127, 127 (0 해제) | **9/9** (9~11) | **0.999** | **0 / 0** | 2.26 | **0.091** / 2.76 | 0.0235 / 1.48 |
| `p5cap_C_H384_full_s0` | 1.524 / 0.658 | **0 / 0** | 127, 126, 126 (0 해제) | 6/9 (7~10, None 3) | 0.984 | 0 / 8 | 2.88 | 0.126 / 3.59 | 0.0392 / 2.98 |
| `p5cap_C_H512_full_s0` | 0.944 / 0.671 | **0 / 0** | 127, 127, 127 (0 해제) | **9/9** (9~11) | 0.991 | 0 / 6 | 3.21 | 0.115 / 4.16 | 0.0362 / 2.90 |
| **`p5cap_C_H128h16_full_s0`** | **0.770 / 0.385** | **0 / 0** | **127, 127, 127 (0 해제)** | **9/9** (10~11) | 0.995 | **0 / 0** | **1.60** | 0.094 / **2.17** | **0.0066 / 0.58** |
| `p5cap_C_H128sitw_full_s0` | 1.127 / 0.787 | **0 / 0** | 125, 126, 127 (0 해제) | 7/9 (8~10, None 2) | 0.961 | 0 / 10 | 5.36 | 0.136 / 6.07 | 0.0366 / 2.79 |

- **선정 결론 (`checkpoints/p5cap_C_H128h16_full_s0/best.pt`, `C H128h16`, `130,676 params`):**
  - 파라미터 증가 없이(`130,676`, 50만 상한 대비 약 26%) multi-step 학습 horizon만 `8 → 16`으로 늘린 `C H128h16`이 착석 중간 끊김 `0/10`, 기립 전 해제 `0`, 무입력 자발 점유 `0`, 무입력 표류 최소(`0.770 m`/평균 `0.385 m`), 기립 응답 `9/9`, `h=60` root·yaw·muscle 최소, `h=120` pelvis(`1.60°`)·Walk 장기 위상(`muscle 0.0066`, `pelvis 0.58°`) 최소, `root growth` 최소(`12.66`)를 동시에 달성했다.
  - 반면 hidden만 키운 `H256`/`H384`/`H512`는 `root growth`가 커지고(`39.7~71.3`) Walk `h121~180` 보행 위상 오차가 기준 대비 악화됐으며, `H128sitw`는 `h=60` root·muscle이 기준보다 악화되고 중간 끊김 10건·기립 미해제 2건이 남았다. 차점은 `H256`(h120 root 최소 `0.072 m`, 끊김 0, 파라미터 2.4배)이다. 단, `H128h16`은 학습 시간이 약 1.25배(`9,126 s`)이고 50 epoch 상한에서 종료됐다.

### 3) P5-U4 취약 동작 데이터 보강 및 P5-D4 전처리 (`p5_focus_v1`)
근거: `results/roundtrip/p5_focus_v1/{verification_report.json,production_eligible.json,u4_load.csv,u4_prep_spec.json}`, `data/metadata/{p5_focus_v1_preprocess.json,p5_focus_v1_layouts.json,p5_focus_v1_m5_config.json}`, `DEVELOPMENT_LOG.md` (00:01·00:45 `P5-V3a`·01:18 `P5-U4`·01:20 `P5-D4`).

- **`P5-U4` 취약 동작 210건 생성 (`data/raw/p5_focus_v1/`):**
  - `P5FocusGenerator.cs`·`P5FocusRunner.cs`로 기존 `p2_cmu_v1`의 분포 공백을 보강하는 7개 시나리오 **210 에피소드, 총 45,720 상태** (`train` 188건·41,062 상태 / `val` 22건·4,658 상태, 141개 단일 분할 레이아웃/그룹, 시드 `91000~95021`, `test` 예약 `7200~7299` 0건)를 생성했다.
  - 시나리오별 `train`/`val` 건수 (`verification_report.json`): `long_idle` 34/4, `chair_front_no_sit` 27/3, `sit_early_stand` 36/4, `sit_varied_long` 27/3, `sit_repeat` 18/2, `loco_repeat` 23/3, `obstacle_stop` 23/3.
  - 품질·검증: `VerifyBatch(false)` `pass=true` (`error_count=0`), `validate_recording.py --require-eligible` **210/210 PASS** (`production_eligible.json`, 비에피소드 `layouts.json` 제외), `sit`/`stand` 수락 `110/110`, `sit→stand` Δ`53~60` 60건·Δ`61~180` 50건, 최대 정지 연속 `300`스텝, 최소 장애물 여유 `0.320 m`, `rejected_action_episodes=0`, `raw≠accepted` 0건, 내벽 `bounds` (`[-5.752563, -5.782439, 5.711513, 5.782439]`) 이탈 0건. T2 병행 생산 중 GPU 최대 `4,141 MiB` (`u4_load.csv`).
- **`P5-D4` 전처리 (`data/processed/p5_focus_v1/`, `python/preprocess_p5_focus.py`):**
  - 기존 허용 270건(`p2_cmu_v1` `train` 240 + `val` 30, 43,826 상태; `test` 미접근) + 신규 focus 210건(45,720 상태)을 통합해 **480 에피소드, 89,546 상태 / 89,066 전이**를 전처리했다.
  - 분할: **`train` 428건 / 79,960 상태 / 79,532 전이** (366 그룹, SHA16 `91de8fd7c41238ee`), **`val` 52건 / 9,586 상태 / 9,534 전이** (45 그룹, `2c3f20ef59796f19` = `val_existing` 30건·4,928 상태 + `val_focus` 22건·4,658 상태). `train` 전용 정규화(`data/normalization/p5_focus_v1.json`, `3d3c0a9dd8c4ecd3`).
  - 검증: 무결성 검사 8종 모두 `true`(`no_test_split`, `no_reserved_seed_overlap`, `seed_disjoint_train_val`, `group_disjoint_train_val`, `train_only_normalization`, `no_debug_fields_read`, `all_offsets_verified`, `validator_exit_code=0`), 480건 전원 정적 가구 OBB·내벽 레이아웃 보유(`p5_focus_v1_layouts.json`, `5dfdc79731a57108`), float32 회전 왕복 최대 오차 `2.96e-6°`, 21채널 실자료 센서 검사 전 상태 유한·방 밖/가구 내부 행 `0`·최소 거리 `0.252~0.579 m`.

### 4) P5-M5 21채널 환경 모델 구조 (`FocusC`) 및 P5-T3 재학습 (`[진행 중]`)
근거: `python/model_p5_focus.py`, `python/tools/test_p5_focus_model.py`, `python/configs/train_p5focus.json`, `DEVELOPMENT_LOG.md` (00:58 `P5-M5`, 02:03 `P5-T3` 시작).

- **`P5-M5` 21채널 환경 확장 (`FocusC`):**
  - `model_p5.LatentDeltaModel`을 확장해 GRU 환경 입력을 기존 **5채널 정규화 의자 앵커** + 현재 예측 `(pos, yaw)`에서 매 스텝 재계산하는 **16방향 장애물 거리 센서**(Unity `+Z` 기준 시계방향 `22.5°` 간격, 방 내벽 및 목표 의자 제외 정적 가구 OBB까지 거리, `[0, 5] m` 클램프 후 `/5` 정규화, 방 밖·장애물 내부 `0`) = **총 21채널**로 확장했다. 에피소드 정적 레이아웃은 `[N, 9+6*M]` packed 텐서로 전달하며 문맥 이후에도 미래 GT를 읽지 않고 carry의 예측 자세로만 센서를 계산한다.
  - 파라미터 수: **136,820** (5채널 `130,676` 대비 GRU 입력 확장분 `16×3×128 = 6,144` 증가, 50만 상한 충족). CPU 회귀 `python/tools/test_p5_focus_model.py` **14/14 PASS** (1 mm 레이 마칭 대조 최대 오차 `0.00099 m`, 미래 GT NaN 불변, 분기 독립 확인).
- **`P5-T3` 우수 C 재학습 (`[진행 중]` — 결과 미기재):**
  - 선정 모델 `C H128h16` 조건(`seed=0`, `batch=64`, `Adam 1e-3`, FP32, `max_epochs=50`, `patience=8`, `horizon=16`)으로 `data/processed/p5_focus_v1` (train `69,688` / val `8,338` 윈도우)에서 5채널(`p5focus_C_H128h16e5`, `130,676 params`)과 21채널(`p5focus_C_H128h16e21`, `136,820 params`) 병렬 학습을 2026-12-18 01:55에 시작해 **진행 중**이다. 학습 완료·평가 전이므로 결과 수치는 기재하지 않는다.

### 5) Phase 5 핵심 한계 (필수 명시)
1. **단일 시드 (`seed=0`):** `P5-T1`, `P5-T2`, 진행 중인 `P5-T3` 모두 단일 시드이며 시드 간 분산은 미측정이다.
2. **착석 평가 소표본 (`val` 10건) 및 일부 상한 미수렴:** `p2_cmu_v1` `val`의 착석 사건은 10건뿐이며, 선정 모델 `C H128h16`과 기준 `p5t1_C`는 50 epoch 상한에서 종료됐다(`best_epoch=50`, 추가 수렴 `[미검증]`).
3. **GPU 공유 상태 지연 측정:** `P5-T1`·`P5-T2`의 추론 지연(`CUDA roll60 ~91.6~94.8 ms`)과 `P5-U2` 실서버 지연은 Unity Editor·백그라운드 프로세스와 GPU/CPU를 공유한 상태에서 측정됐으며 단독 점유 조건이 아니다.
4. **`test` 분할 미사용:** Phase 5의 모든 모델 비교(`P5-T1`, `P5-T2`, 진행 중 `P5-T3`)는 `train`/`val`만 사용했고 `test`(7200~7229) 평가는 아직 수행하지 않았다(최종 모델 동결 및 승인 후 1회 평가 예정).
5. **실시간 재검증 전 및 수동 조작 미검증:** 실시간 `InteractiveScene` 검증(`P5-U2`/`P5-V2a`)은 기존 `p5t1_C_full_s0`에서만 수행됐으며 선정 모델 `C H128h16`과 `P5-T3` 모델의 실시간 재검증 및 사람 수동 키보드 조작은 `[미검증]`이다.
6. **잠재 압축 경량화 미입증 및 물리 충돌 한계:** `P5-A`(`138,804`)와 `P5-C`(`130,676`)의 파라미터 차이는 6%뿐이고 지연은 A가 약간 작아 잠재 압축의 경량화 효과는 주장할 수 없다. 또한 `P5-U4` `obstacle_stop`은 관통 없는 근접 감속·선회 궤적이며 물리 충돌 반응 동역학은 포함하지 않고, `wall_decel_turn`의 낮은 수락률로 개방 공간 편향 가능성이 남아 있다.
