# Report Figures — IEEE Captions & Provenance (P6-F1, Confirmed Results Only)

- Generated: `2026-12-18T03:33:55+09:00`
- Script: `python/tools/make_report_figures.py`
- Matplotlib: `3.11.2` (CPU-only, `CUDA_VISIBLE_DEVICES=''`, `OMP_NUM_THREADS=1`)
- Scope: Confirmed Phase 3 (`val`), Phase 5-1 (`P5-T1` `val`), and Phase 5-2 (`P5-T2` `val` / `long_analysis` / `idle_probe`) results only.
- Excluded (pending): `P5-T3` (5ch vs. 21ch), final realtime re-verification, and `test` split figures.
- IEEE sizing: Single-column `3.50 in`, double-column `7.16 in` (saved width is slightly smaller after tight bbox; place at column width), all text `8-9 pt`, PNG 300 dpi + vector PDF, grayscale-distinguishable styles (line style, marker, hatch).

## Fig. 1. `fig01_learning_curves` (Double-column, nominal 7.16 x 2.45 in; saved 6.99 x 2.27 in after tight bbox)

- **Files:** `results/figures/report/fig01_learning_curves.png` (300 dpi), `results/figures/report/fig01_learning_curves.pdf`
- **IEEE Caption (KO):** *Fig. 1. 확정 모델군의 50 epoch 검증 손실(`val_own_total`, 로그 축) 학습 곡선. (a) Phase 3 기본 모델(`P3-B` vs. `P3-C`), (b) Phase 5-1 상대 루트 변화량 모델(`P5-A/B/C`), (c) Phase 5-2 `C` 확장·변형 5종과 기준 `H128 h=8`. 별표(`*`)는 각 실행의 최저 검증 손실 epoch를 표시한다. 모델 A/B/C와 착석 가중 변형(`H128 sit-w`)은 손실 항 구성이 다르므로 절대 손실값 비교가 아닌 수렴 추세 확인용이다(단일 시드 `seed=0`, `p2_cmu_v1` `val`).*
- **IEEE Caption (EN):** *Fig. 1. Validation loss (`val_own_total`, log scale) over 50 training epochs across confirmed runs: (a) Phase 3 B vs. C, (b) Phase 5-1 A/B/C, and (c) Phase 5-2 C capacity/horizon variants. Stars mark each run's best validation checkpoint (`seed=0`, `p2_cmu_v1` val).*
- **Run IDs:** `p3t1_B_full_s0, p3t1_C_full_s0, p5t1_A_full_s0, p5t1_B_full_s0, p5t1_C_full_s0, p5t1_C_full_s0, p5cap_C_H256_full_s0, p5cap_C_H384_full_s0, p5cap_C_H512_full_s0, p5cap_C_H128sitw_full_s0, p5cap_C_H128h16_full_s0`
- **Source Files:**
  - `results/p5/training_history_p5.csv` (`sha256:08554c76ade4`)
  - `results/p5cap/training_history_p5cap.csv` (`sha256:bd2f98682c97`)
  - `results/training_history.csv` (`sha256:4b72f5a30afa`)

## Fig. 2. `fig02_horizon_errors` (Double-column, nominal 7.16 x 2.65 in; saved 6.97 x 2.62 in after tight bbox)

- **Files:** `results/figures/report/fig02_horizon_errors.png` (300 dpi), `results/figures/report/fig02_horizon_errors.pdf`
- **IEEE Caption (KO):** *Fig. 2. `p2_cmu_v1` `val` 고정 평가 윈도우(`p3e1-v1`, `context=8`, 미래 GT 미입력; 윈도우 수는 `h=1` 324개에서 `h=120` 91개로 감소)에서 예측 길이 `h = 1, 15, 30, 60, 120`프레임(0.03~4.0 s)별 자기회귀 오차 비교(로그 축): (a) Root 위치 오차(m), (b) Root Yaw 오차(°), (c) 활성 근육 MAE. 상대 루트 변화량 도입으로 `h=1` Root 위치 오차가 `P3-B/C` `0.057/0.082 m`에서 `P5-A/C` `0.00033/0.00051 m`로 줄었고, `horizon=16` 학습(`P5-C H128h16`)이 `h=30~120` 장기 오차를 전 지표에서 가장 낮게 유지한다(`test` 분할 미사용).*
- **IEEE Caption (EN):** *Fig. 2. Autoregressive rollout errors across horizons h=1, 15, 30, 60, 120 frames (0.03-4.0 s) on p2_cmu_v1 val (p3e1-v1 fixed windows, 324 at h=1 down to 91 at h=120; log scale): (a) root position error, (b) root yaw error, and (c) active muscle MAE.*
- **Run IDs:** `baseline_hold, p3t1_B_full_s0, p3t1_C_full_s0, p5t1_A_full_s0, p5t1_B_full_s0, p5t1_C_full_s0, p5cap_C_H128h16_full_s0`
- **Source Files:**
  - `results/p5/metrics_p5.csv` (`sha256:18dfcbc18227`)
  - `results/p5cap/metrics_p5cap.csv` (`sha256:f770d855bf9a`)

## Fig. 3. `fig03_branch_reactivity` (Double-column, nominal 7.16 x 2.65 in; saved 6.98 x 2.48 in after tight bbox)

- **Files:** `results/figures/report/fig03_branch_reactivity.png` (300 dpi), `results/figures/report/fig03_branch_reactivity.pdf`
- **IEEE Caption (KO):** *Fig. 3. GT 미사용 행동 분기 반응성 비교(`p5e1-v1`, `p2_cmu_v1` `val` 걷기 문맥 48시작점). (a) `stop`/`straight`/`run` 1초(30스텝) 전진 변위(m), (b) `train` Teacher 정상 속도·각속도 기준 대비 모델 응답 비율(점선 1.0이 Teacher 기준). `P3-C`는 `0.24~0.40`배에 머물렀으나 상대 루트 변화량 모델(`P5-A`, `P5-C`, `H128h16`)은 `0.998~1.039`배로 반응성을 회복했다.*
- **IEEE Caption (EN):** *Fig. 3. GT-free branch reactivity on p2_cmu_v1 val walk-context probes (48 starts, p5e1-v1): (a) 1 s forward displacement under stop/straight/run actions and (b) speed/yaw-rate ratio relative to the train Teacher reference (1.0).*
- **Run IDs:** `p3t1_B_full_s0, p3t1_C_full_s0, p5t1_A_full_s0, p5t1_B_full_s0, p5t1_C_full_s0, p5cap_C_H128h16_full_s0`
- **Source Files:**
  - `results/p5/p5_val_summary.csv` (`sha256:cb7a10546c80`)
  - `results/p5cap/p5cap_val_summary.csv` (`sha256:d8ba2aed6a3f`)

## Fig. 4. `fig04_capacity_scaling` (Double-column, nominal 7.16 x 2.65 in; saved 7.01 x 2.47 in after tight bbox)

- **Files:** `results/figures/report/fig04_capacity_scaling.png` (300 dpi), `results/figures/report/fig04_capacity_scaling.pdf`
- **IEEE Caption (KO):** *Fig. 4. 파라미터 수 대비 정확도 및 장기 오차 성장 비교(`p2_cmu_v1` `val`, 세로 점선 500k 명세 상한). (a) `h=60` Root 위치 오차(m), (b) `h=60` 전체 95근육 MAE, (c) 에피소드 장기 Root 오차 성장비(`h91-120 / h1-30`). 은닉 폭 확장(`H128→H512`, 파란 점선)은 장기 오차 성장비를 `23.0`에서 `71.3`으로 키웠고 `H384`·`H512`는 500k 예산을 초과한 반면, 파라미터를 `130.7k`로 유지하고 학습 horizon만 `16`으로 늘린 `H128 h=16`(검정 마름모)이 세 지표 모두 최선이다.*
- **IEEE Caption (EN):** *Fig. 4. Accuracy and long-term error growth versus parameter count on p2_cmu_v1 val (dotted line: 500k budget): (a) h=60 root position error, (b) h=60 muscle MAE, and (c) long-term root growth ratio. Extending training horizon (H128 h=16, 130.7k params) outperforms hidden-width scaling up to 960k params.*
- **Run IDs:** `p5t1_A_full_s0, p5t1_C_full_s0, p5cap_C_H256_full_s0, p5cap_C_H384_full_s0, p5cap_C_H512_full_s0, p5cap_C_H128sitw_full_s0, p5cap_C_H128h16_full_s0`
- **Source Files:**
  - `results/p5/p5_val_summary.csv` (`sha256:cb7a10546c80`)
  - `results/p5cap/p5cap_val_summary.csv` (`sha256:d8ba2aed6a3f`)

## Fig. 5. `fig05_long_sit_stability` (Double-column, nominal 7.16 x 2.55 in; saved 6.83 x 2.38 in after tight bbox)

- **Files:** `results/figures/report/fig05_long_sit_stability.png` (300 dpi), `results/figures/report/fig05_long_sit_stability.pdf`
- **IEEE Caption (KO):** *Fig. 5. Phase 5-2 모델군의 장기 착석 유지 안정성 비교(IoU·이탈 건수는 `p2_cmu_v1` `val` 착석 10건, 기립 해제는 `train` 고정 프로브 9건). (a) 착석 점유 IoU와 기립 해제 성공률(9건 중 성공 수 표기), (b) 기립 입력 전 조기 이탈 건수와 중간 끊김이 있는 에피소드 수. 기존 `H128 h=8`은 10건 중 7건이 조기 이탈했으나, `H128h16`(선정)과 `H256`은 조기 이탈·중간 끊김 모두 `0/10` 및 기립 해제 `9/9`를 달성했다.*
- **IEEE Caption (EN):** *Fig. 5. Long-duration seated stability across Phase 5-2 models (IoU and drop counts: p2_cmu_v1 val, 10 sit episodes; stand release: 9 fixed train probes): (a) seated occupancy IoU and stand-release success rate, (b) early drops before stand and episodes with a mid-sit drop.*
- **Run IDs:** `p5t1_C_full_s0, p5cap_C_H256_full_s0, p5cap_C_H384_full_s0, p5cap_C_H512_full_s0, p5cap_C_H128h16_full_s0, p5cap_C_H128sitw_full_s0`
- **Source Files:**
  - `results/p5cap/idle_probe/idle_probe_summary.csv` (`sha256:6711fda2256c`)
  - `results/p5cap/long_analysis/long_analysis_compare.csv` (`sha256:0c4d0a18d7b2`)

## Fig. 6. `fig06_idle_drift` (Single-column, nominal 3.50 x 2.65 in; saved 3.32 x 2.48 in after tight bbox)

- **Files:** `results/figures/report/fig06_idle_drift.png` (300 dpi), `results/figures/report/fig06_idle_drift.pdf`
- **IEEE Caption (KO):** *Fig. 6. `train` 고정 문맥의 무입력 900스텝(30 s) 프로브(`p5_idle_probe.py`, CPU 1스레드)에서 프로브별 최대 루트 표류 거리의 최댓값·평균(m) 및 자발 착석 점유 발생 수. 기존 `H128 h=8`은 최대 `2.654 m` 표류와 자발 점유 `13`회(1,172스텝)가 발생했으나, `P5-T2` 5종은 모두 자발 점유 `0`회를 기록했고 `H128h16`(선정)이 최소 표류(`max 0.770 m`, `mean 0.385 m`)를 보였다.*
- **IEEE Caption (EN):** *Fig. 6. 30 s (900-step) zero-action idle probe on fixed train contexts (CPU 1 thread): maximum and mean of per-probe max root drift, and spontaneous occupancy onsets. All P5-T2 variants eliminate spontaneous chair onsets (0 vs. 13), and H128h16 achieves the lowest drift (0.770 m max / 0.385 m mean).*
- **Run IDs:** `p5t1_C_full_s0, p5cap_C_H256_full_s0, p5cap_C_H384_full_s0, p5cap_C_H512_full_s0, p5cap_C_H128h16_full_s0, p5cap_C_H128sitw_full_s0`
- **Source Files:**
  - `results/p5cap/idle_probe/idle_probe_summary.csv` (`sha256:6711fda2256c`)

## Fig. 7. `fig07_efficiency_latency` (Double-column, nominal 7.16 x 2.75 in; saved 6.98 x 2.56 in after tight bbox)

- **Files:** `results/figures/report/fig07_efficiency_latency.png` (300 dpi), `results/figures/report/fig07_efficiency_latency.pdf`
- **IEEE Caption (KO):** *Fig. 7. 확정 모델군의 배치 1 FP32 추론 지연 비교(50 warm-up 후 200회 평균±표준편차, CUDA 동기화 적용, CPU 6스레드). (a) 단일 스텝 지연(ms; 30 Hz 프레임 예산 33.3 ms 대비 평균 최대 `1.49 ms`), (b) 60프레임(2 s) 자기회귀 rollout 지연(ms). 소형 모델·배치 1에서 CPU(`10.6~29.1 ms`)가 공유 GPU CUDA(`34.8~94.3 ms`)보다 빨랐으며, `H128h16`(선정)은 `H128 h=8`과 같은 구조(`130,676` 파라미터)로 지연도 같은 수준이다(CPU rollout `25.7` vs. `26.3 ms`; Unity 렌더링 FPS 미포함, GPU 공유 상태 측정).*
- **IEEE Caption (EN):** *Fig. 7. Batch-1 FP32 inference latency (mean +/- std over 200 timed iterations after 50 warm-up iterations, shared GPU CUDA vs. 6-thread CPU): (a) single-step latency and (b) 60-frame (2 s) autoregressive rollout latency. Unity rendering FPS is excluded.*
- **Run IDs:** `p3t1_B_full_s0, p3t1_C_full_s0, p5t1_A_full_s0, p5t1_B_full_s0, p5t1_C_full_s0, p5cap_C_H256_full_s0, p5cap_C_H384_full_s0, p5cap_C_H512_full_s0, p5cap_C_H128h16_full_s0, p5cap_C_H128sitw_full_s0`
- **Source Files:**
  - `results/p5/runs/p3t1_B_full_s0.json` (`sha256:09194f7bedab`)
  - `results/p5/runs/p3t1_C_full_s0.json` (`sha256:905f0e263612`)
  - `results/p5/runs/p5t1_A_full_s0.json` (`sha256:33e70fafecc0`)
  - `results/p5/runs/p5t1_B_full_s0.json` (`sha256:04328e4a648c`)
  - `results/p5cap/runs/p5cap_C_H128h16_full_s0.json` (`sha256:5d7d19a43ff9`)
  - `results/p5cap/runs/p5cap_C_H128sitw_full_s0.json` (`sha256:90596e23e257`)
  - `results/p5cap/runs/p5cap_C_H256_full_s0.json` (`sha256:e5214e699738`)
  - `results/p5cap/runs/p5cap_C_H384_full_s0.json` (`sha256:42a81d7956fb`)
  - `results/p5cap/runs/p5cap_C_H512_full_s0.json` (`sha256:3f6e0d1245b6`)
  - `results/p5cap/runs/p5t1_C_full_s0.json` (`sha256:bc1bb8cca0cc`)
