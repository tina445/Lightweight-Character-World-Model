# P5-T3 최종 모델 선정 (val, 프로토콜 2절 적용)

- 작성: Claude 작업자 (train-eval 대행), 2026-12-18 08:16~08:40 KST. test 분할에는 접근하지 않았다.
- 규칙: `docs/agents/briefs/P5/lead_P5-test-protocol.md` 2절 (2026-12-18 02:55 고정, 파일 sha256 35c362b7…). 실행 브리프 `lead_P5-T3-eval.md` (sha256 7cfd9df4…).
- 기계 판독 기록: `results/p5focus/p5t3_selection.json` (조건 값, 원본 위치, 산출 파일 sha256). 사전 해시: `results/p5focus/eval_frozen.json` (08:15 기록, 평가 후 코드·설정·데이터 해시 불변 확인 `code_and_data_unchanged_since_freeze: true`).
- 실행 로그: `results/p5focus/eval_logs/` (`steps.tsv`에 단계별 명령·종료 코드·시각, `*.out.log`/`*.err.log`, 실행 스크립트 `run_t3_eval.ps1`, 집계 스크립트 `judge.py`·`select.py`·`freeze.py`).

## 0. 학습 종료 확인
| run | best/last/summary | summary | out.log 마지막 줄 | err.log |
|---|---|---|---|---|
| e5 `p5focus_C_H128h16e5_full_s0` | 모두 있음 | epochs_run 50, stopped max_epochs, best_epoch 45 | `done time=13479.6s peak_vram=140.5MiB` | 0 B |
| e21 `p5focus_C_H128h16e21_full_s0` | 모두 있음 | epochs_run 50, stopped max_epochs, best_epoch 46 | `done time=22141.6s peak_vram=145.5MiB` | 0 B |

- pid 10388·29180은 08:13 `tasklist`에 없다. history CSV 마지막 행은 두 run 모두 epoch 50이다.
- 학습은 분리 실행(`cmd /c` + WMI)이라 **프로세스 종료 코드는 기록되지 않았다.** 위 정상 종료 근거로 진행했다.

## 1. 실행 환경
- `lcwm` env: Python 3.13.18, torch 2.14.1+cu130, numpy 2.5.5, CUDA 사용 가능 (RTX 5060).
- 환경 변수 `OMP_NUM_THREADS=2`, `MKL_NUM_THREADS=2`이고 `torch.get_num_threads()==2`를 확인했다 (`eval_logs/00_env.out.log`).
- 정확도·반응성·장기·착석: `evaluate_p5.py run --device cpu`, CPU 2스레드.
- `p5_long_analysis.py --threads 2`.
- **idle_probe는 도구 내부에서 1스레드로 강제된다** (`torch_threads=1`이 JSON에 기록됨). 사용자 승인 e466 예외에 따른 것이며, 2스레드 준수로 기재하지 않는다.
- sit_drift(보고 전용)는 `--threads 2`로 실행했다 (도구 기본값은 1).
- 효율(지연): `evaluate_p5.py`의 efficiency 파트가 설정에 따라 CUDA와 CPU(2스레드)를 잰다.
  - CUDA는 학습 등 다른 Python GPU 작업이 없을 때 쟀다.
  - 다만 **Unity Editor가 열려 있어 GPU를 함께 쓰는 상태**였다.
  - 과거 CPU 6스레드 지연과 직접 비교하지 않는다.

## 2. 2.2 통과 조건 판정
| 조건 | 원본 | e5 | e21 |
|---|---|---|---|
| 1. `idle_spont_onsets` = 0 | `idle_probe/<tag>/<run>.json` `idle_900[*].spontaneous_onset_count` 합 (프로브 7개) | 0 (0,0,0,0,0,0,0) **통과** | 0 (0,0,0,0,0,0,0) **통과** |
| 2. 기립 해제 수 = `n_stand` (9/9) | 같은 JSON `sit_controls[*].controls.*.release_delay_after_stand` 중 null이 아닌 수 | 9/9 **통과** | 9/9 **통과** |
| 3. p2 val `drop_before_stand`=0, `mid_drop`≤1 | `long_analysis_p2val/summary.json` `runs.<id>.sit.events_drop_before_stand` / `events_with_mid_drop` (n=10) | 0 / 0 **통과** | 0 / 0 **통과** |
| 4. `walk_dir_agree_rel_1s`=1, `walk_speed_order_1s`=1 | `p5focus_val_summary.csv` | 1 / 1 **통과** | 1 / 1 **통과** |

조건 2의 해제 지연은 프레임 단위다. 기립 입력 seq 이후 해제되었고, 점유 구간은 프로브마다 1개다.

| 프로브 | 제어 | e5 | e21 |
|---|---|---|---|
| 8288_idle_sit_ref | early_stand_53, normal_stand_62, recorded_stand_110 | 11, 10, 10 | 10, 10, 10 |
| 8102_idle_sit_short | early_stand_53, normal_stand_62, recorded_stand_61 | 10, 10, 10 | 10, 10, 10 |
| 8105_idle_sit_long | early_stand_53, normal_stand_62, recorded_stand_111 | 10, 10, 10 | 10, 10, 10 |

- 브리프에는 세 프로브 모두 `recorded_stand_110`으로 적혀 있다. 도구는 프로브별 기록 오프셋으로 키를 만든다 (`recorded_stand_<recorded_sit_to_stand>`, `p5_idle_probe.py:289`). 그래서 8102는 `_61`, 8105는 `_111`이다.
  - 기립 제어 9개는 모두 존재하며 누락은 없다.
  - 프로토콜 2.1의 `n_stand`=9 정의(p5cap 요약 CSV와 같음)대로 판정했다.
- `fixed_probes.json`은 e5와 e21이 바이트 단위로 같다 (sha256 28732f7b8f632e8b…). 프로브 조건이 동일하다.
- 무입력 프로브의 no-stand 제어(보고만)에서는 두 모델 모두 3개 프로브에서 127스텝 끝까지 점유를 유지했고 해제는 0건이다.

## 3. 2.3 선택
- 두 변형 모두 네 조건을 통과했다.
- `h60_root_m` (val summary CSV 기록값): e5 **0.0141587**, e21 **0.0170582**.
- 동률식: |a−b|/min(a,b) = 0.0028995/0.0141587 = **0.2048**, 0.05 이상이므로 동률이 아니다. 분모가 0이 아니고 규칙과 모순도 없다.
- `params_total`: e5 130,676, e21 136,820.
- **선정: `p5focus_C_H128h16e5_full_s0` (e5)**. 둘 다 통과했고 `h60_root_m`이 더 작다.
- 남은 절차: 2.4 실시간 재검증(U5 자동 5종, 서버 1스레드), verifier 판정, 4절 test 준비. 이번 작업에서는 실행하지 않았다.

## 4. 보고만 (선택에 쓰지 않음)
### 4.1 p5_focus_v1 val (52 ep) — e5·e21끼리만 비교한다. results/p5·p5cap과 직접 비교하지 않는다.
| 지표 | e5 | e21 | 원본 |
|---|---|---|---|
| h120 root m (창 225개) | 0.0260 | 0.0329 | val summary CSV |
| h120 pelvis deg | 0.528 | 0.341 | long_analysis/summary.json accuracy_h120 |
| h60 muscle MAE | 0.002242 | 0.002072 | val summary CSV |
| root growth (h91–120 / h1–30) | 17.34 | 18.55 | val summary CSV |
| focus val 착석 n / IoU / mid_drop / drop_before_stand | 19 / 1.0 / 0 / 0 | 19 / 1.0 / 0 / 0 | long_analysis/summary.json |
| CPU 2스레드 step / roll60 ms | 0.363 / 23.14 | 0.714 / 47.73 | runs/<id>.json efficiency |
| CUDA step / roll60 ms (Unity Editor 동시 실행) | 1.539 / 97.69 | 3.424 / 225.71 | 같은 곳 |
| state_dict bytes | 534,150 | 558,726 | val summary CSV |

- focus val 착석 19건 중 마지막 2건은 두 모델 모두 `release_err`가 122·124다. 이 값은 원본 그대로 옮긴 것이며 원인은 분석하지 않았다 [미검증].
- 배치 1에서는 CUDA 지연이 CPU보다 크다.

### 4.2 p2_cmu_v1 val (착석 10건, p5cap과 같은 집합) — 보강 데이터 효과
`p5_long_analysis.py`를 세 모델에 같은 조건으로 실행했다 (`long_analysis_p2val/summary.json`).
- 이 실행의 p5cap 값은 기존 `results/p5cap/long_analysis/summary.json`과 같다 (h120 root 0.08274, IoU 0.99479).

| 지표 | e5 | e21 | p5cap_C_H128h16 |
|---|---|---|---|
| h120 root m (n=91) | 0.0236 | 0.0361 | 0.0827 |
| h120 pelvis deg | 0.575 | 0.350 | 1.600 |
| h120 muscle MAE | 0.00253 | 0.00200 | 0.00795 |
| h91–120 root m / h1–30 root m (growth) | 0.0241 / 0.00144 (16.70) | 0.0291 / 0.00159 (18.28) | 0.0482 / 0.00381 (12.66) |
| h121–180 root m | 0.0286 | 0.0441 | 0.1017 |
| 착석 IoU / mid_drop / drop_before_stand | 1.0 / 0 / 0 | 1.0 / 0 / 0 | 0.9948 / 0 / 0 |

- growth 비율은 분모(h1–30)가 작을수록 커진다. p5cap의 비율이 가장 낮지만 절대 오차는 가장 크다.
- 학습 데이터와 정규화가 다르므로(p2_cmu_v1 대 p5_focus_v1) 차이를 보강 데이터만의 효과로 단정하지 않는다. 단일 시드다.

### 4.3 착석 밀림 (no-stand 150스텝, `sit_drift/sit_drift_report.json`, 보고 전용)
| 집합 | e5 disp_150 평균 / 최대 m | e21 | p5cap |
|---|---|---|---|
| p2 val (n=10) | 0.177 / 0.199 | 0.149 / 0.185 | 0.464 / 0.507 |
| p2 train 표본 (n=20) | 0.177 / 0.201 | 0.152 / 0.182 | 0.469 / 0.525 |
| focus val (n=19) | 0.181 / 0.199 | 0.154 / 0.185 | 0.496 / 0.565 |

- 세 모델 모두 150스텝 동안 occ_frac은 1.0이다.
- 60~150스텝 헤드 이동(mm/step, p2 val)은 e5 0.248, e21 0.197, p5cap 2.354다.
- 참고로 GT 착석 유지 구간 변위(gt_hold_disp)의 평균은 0.1447 m다.
- U5 실시간 세션 오프라인 재생 결과다. 착석 유지 구간 변위는 sit_hold150 기준이다.

| 모델 | sit_hold150 m | ref_nostand m | drift_idle 900스텝 변위 m |
|---|---|---|---|
| p5cap (로그와 일치) | 0.386 | 0.391 | 0.273 |
| e5 | 0.147 | 0.189 | 0.114 |
| e21 | 0.072 | 0.114 | 0.087 |

`auto-full` 세션은 재접속이 있어 도구가 건너뛰었다.
- 리포트의 `checkpoints.*.snapshot_mid_training: true`는 도구에 하드코딩된 값이다 (`p5_sit_drift_analysis.py:389`). **이번에 읽은 파일은 학습 종료 후의 best.pt다.**
  - 근거 1: epoch 45/46이 summary.json의 best_epoch와 같다.
  - 근거 2: sha256 051896d2… / f3d2b055…가 eval_frozen.json과 같다.
  - 근거 3: 0절의 종료 증거.

## 5. 이상·도구 문제 (코드 수정 없음, 보고만)
1. `tools/p5_idle_probe.py`에 상대 경로 `--out`을 주면 결과 JSON·MD를 쓴 뒤 마지막 stdout 요약의 `json_path.relative_to(ROOT)`에서 ValueError가 나고 종료 코드 1이 된다 (`eval_logs/08_idle_e5.err.log`).
   - 같은 명령을 절대 경로 `--out`으로 `results/p5focus/idle_probe_absout/`에 다시 실행했고, 종료 코드는 0이었다.
   - 두 결과는 지연(latency) 필드를 빼면 동일하다 (`p5t3_selection.json` `idle_probe_absout_rerun_identical_excl_timing`).
   - 판정에는 브리프 경로(`idle_probe/e5`, `idle_probe/e21`)의 파일을 썼다.
2. 위 2절의 `recorded_stand_110` 키 이름 불일치는 브리프 문구 문제이며, 판정에는 영향이 없다.
3. 학습 프로세스 종료 코드가 기록되지 않았다 (0절).
4. 계획 대비 추가 사항: `long_analysis_p2val` 실행에 `p5cap_C_H128h16_full_s0`를 비교용으로 함께 넣었다. run별로 독립 계산되므로 e5·e21 값에는 영향이 없다.
