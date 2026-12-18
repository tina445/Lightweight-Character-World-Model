# P5 최종 test 결과 (P5-T5, 단일 실행)

- 실행: 2026-12-18 12:32~12:40 (KST), lcwm-train-eval 담당 Claude, 사용자 승인 e567. 절차: `docs/agents/briefs/P5/lead_P5-test-protocol.md` 5~8절 (v2).
- 데이터: `data/processed/p2_cmu_v1/test.npz` (30 에피소드, seed 7200~7229, sha256 ce7cbfdd…). 동결 입력: `results/test_final/frozen.json` (sha256 3bc49d34…5563371c1). 실행 전·후 106개 입력 해시를 다시 계산했고 모두 일치했다 (`logs/P5_T5_once/01_frozen_verify_pre.json`, `05_frozen_verify_post.json`).
- 환경: `C:/Users/user/miniforge3/envs/lcwm/python.exe` (Python 3.13.18, torch 2.14.1+cu130, numpy 2.5.5), `OMP_NUM_THREADS=2 MKL_NUM_THREADS=2`. 정확도·장기·착석·반응성은 `CUDA_VISIBLE_DEVICES=-1 --device cpu`, 효율만 CUDA. git HEAD 782b4be (작업 트리에 미커밋 변경 있음, 평가 코드 해시는 frozen.json과 일치).
- 모델 명령마다 직전에 `p5_focus_runtime.peek(best.pt)`의 norm_sha256, 설정 정규화 SHA, accuracy 설정 정규화 SHA, best.pt 동결 해시를 대조했고 전부 일치했다 (`logs/P5_T5_once/c4_*.json`, 장기분석 전 `c4la_*.json`, 효율 전 `c4eff_*.json`). hold는 p2norm 설정과 대조했다.
- 결과 검증 (C6, 58항목 모두 통과, `logs/P5_T5_once/04_c6_checks.json`): 각 run split=test·test_used=true, 체크포인트 sha가 동결값과 같음, 정확도 windows_manifest가 그룹별 경로(focusnorm `results/eval_windows/p2_cmu_v1_focusnorm_test.json`, p2norm `results/eval_windows/p2_cmu_v1_test.json`)와 같음, long_analysis layouts sha 9d40a394…31b943c.
- 효율은 정확도 단계 뒤 별도로 측정해 run JSON에 병합했다. 병합 전 원본을 `logs/P5_T5_once/pre_efficiency/`에 보존했고, 병합 뒤 reactivity·accuracy·longterm·sit 값이 바뀌지 않았음을 확인했다 (`03_efficiency_merge_check.json`, 바뀐 키는 efficiency·evaluated_at·parts_done뿐). metrics_test.csv도 바이트 단위로 같다.
- 재실행·실패 없음: 모든 단계 rc=0 (`logs/P5_T5_once/steps.tsv`). windows·baselines·probes 재생성과 export는 하지 않았다.

## 출처 파일
| 내용 | 파일 |
|---|---|
| 통합 표 (이 문서의 수치) | `results/test_final/test_final_results.csv` |
| run별 전체 결과 | `results/test_final/{focusnorm,p2norm}/runs/<run_id>.json` |
| 정확도 상세 | `results/test_final/{focusnorm,p2norm}/eval/<run_id>_test.json`, `metrics_test.csv` |
| 그룹 표 (evaluate_p5 table) | `results/test_final/focusnorm/focusnorm_test_table.md`, `results/test_final/p2norm/p2norm_test_table.md` |
| 장기·착석 진단 | `results/test_final/long_analysis/summary.json`, `<run_id>.json` |
| 출력 sha256 | `results/test_final/test_final_provenance.json` |
| 명령·환경·stdout·stderr·rc | `results/test_final/logs/P5_T5_once/logs/<step>.{cmd,env,stdout,stderr}.txt` |

## 읽는 법과 한계
- **단일 시드**(seed 0)이고 test 착석 이벤트는 **n=10**이다. 착석 값의 차이로 통계적 결론을 내리지 않는다.
- **test 사용 이력**: 이 test 분할은 P3-T1에서 B/C 정량 평가에 1회 쓰였고, P4-X1/U1에서 예측 JSON·비교 재생·FK MPJPE·시각화에 쓰였다. 그 관찰이 이후 설계에 영향을 주었을 수 있다. 따라서 완전히 처음 보는 데이터의 평가가 아니다.
- **정규화 두 그룹**: e5·e21은 p5_focus_v1 정규화(focusnorm), 나머지는 p2_cmu_v1 정규화(p2norm)다. 창·프로브 목록은 두 그룹이 같고(frozen.json equivalence), Teacher 기준은 둘 다 p2_cmu_v1 train이다. 오차는 모두 비정규화 공간에서 잰다.
- **muscle**: 그룹 간 비교는 공통 95채널 `muscle_mae`만 쓴다. 활성 채널 수가 그룹마다 43/44개로 달라 `muscle_mae_active`와 OOR 비율은 그룹 간 직접 비교하지 않는다 (이 문서에 넣지 않았다).
- **h120 pelvis**는 accuracy details의 `per_horizon` h=120 `pelvis_rot_err_deg_mean`이다 (91창).
- **착석 끊김(post_onset_drops)** 은 GT 착석 구간 안에서 예측 점유가 0.5 아래로 내려간 구간이 있는 이벤트 수다. GT보다 이른 해제도 여기에 포함된다. hold는 evaluate_p5 sit만 돌렸고 장기 착석 분석(p5_long_analysis)에서는 제외했다.
- long_analysis는 raw `data/raw/p2_cmu_v1/p2_cmu_v1_72xx.json` 30개에서 `teacher_state`·`clip`·`clip_frame` 디버그 라벨을 읽는다 (e558 승인, 진단 라벨 전용). 모델 입력에는 쓰지 않는다.
- **효율**: GPU에 다른 학습·추론 작업은 없었다. 다만 Unity Editor 3개가 열려 있었다 (측정 직전 GPU 사용률 3%, 2510/8151 MiB, `logs/P5_T5_once/02_gpu_state_before_efficiency.txt`). batch 1 소형 GRU라 CUDA 지연이 CPU(2스레드)보다 크게 나왔다. 측정값 그대로 적는다. e21(FocusC, 21채널 env)은 매 step 범위 재계산 때문에 느리다.
- **무입력 프로브**(idle_probe)는 train 프로브라 이 표에 넣지 않았다. MPJPE(FK)는 포함하지 않는다 (Unity 필요, P4 값은 출처와 함께 따로 적는다).
- AnimeGamer와의 정량 비교는 하지 않는다.

## 결과
### 정확도 — root 위치 오차 (m)

| 모델 | 정규화 | h1 | h15 | h30 | h60 | h120 |
|---|---|---|---|---|---|---|
| e5 (선정) | focusnorm | 0.0002839 | 0.003078 | 0.006288 | 0.01315 | 0.02872 |
| e21 | focusnorm | 0.0003514 | 0.004252 | 0.008407 | 0.01801 | 0.04069 |
| p5cap C | p2norm | 0.0005677 | 0.006238 | 0.01156 | 0.02961 | 0.08782 |
| P5-T1 C | p2norm | 0.0004862 | 0.007948 | 0.02049 | 0.05543 | 0.1351 |
| P5-T1 A | p2norm | 0.0003435 | 0.007495 | 0.02058 | 0.05454 | 0.1148 |
| P5-T1 B | p2norm | 0.0004066 | 0.09631 | 0.2458 | 0.5417 | 0.8016 |
| hold | p2norm | 0.0134 | 0.2212 | 0.4782 | 0.9576 | 1.028 |

### 정확도 — 방향(yaw) 오차 (deg)

| 모델 | 정규화 | h1 | h15 | h30 | h60 | h120 |
|---|---|---|---|---|---|---|
| e5 (선정) | focusnorm | 0.008025 | 0.08815 | 0.1556 | 0.3236 | 0.7623 |
| e21 | focusnorm | 0.009986 | 0.1008 | 0.1703 | 0.3195 | 0.59 |
| p5cap C | p2norm | 0.01518 | 0.1332 | 0.1885 | 0.3774 | 1.052 |
| P5-T1 C | p2norm | 0.01619 | 0.2208 | 0.4938 | 1.058 | 2.076 |
| P5-T1 A | p2norm | 0.009741 | 0.1425 | 0.316 | 1.033 | 3.898 |
| P5-T1 B | p2norm | 0.009019 | 2.031 | 5.298 | 11.68 | 17.08 |
| hold | p2norm | 0.4059 | 6.555 | 14.27 | 34.35 | 64.77 |

### 정확도 — muscle MAE (공통 95채널)

| 모델 | 정규화 | h1 | h15 | h30 | h60 | h120 |
|---|---|---|---|---|---|---|
| e5 (선정) | focusnorm | 0.001408 | 0.00159 | 0.001844 | 0.002444 | 0.002458 |
| e21 | focusnorm | 0.001458 | 0.00167 | 0.00191 | 0.002193 | 0.002219 |
| p5cap C | p2norm | 0.001734 | 0.001978 | 0.002854 | 0.004319 | 0.008313 |
| P5-T1 C | p2norm | 0.001691 | 0.002513 | 0.005233 | 0.01088 | 0.03129 |
| P5-T1 A | p2norm | 0.0007947 | 0.003595 | 0.007468 | 0.0189 | 0.04945 |
| P5-T1 B | p2norm | 0.001625 | 0.03541 | 0.05457 | 0.06305 | 0.06528 |
| hold | p2norm | 0.004521 | 0.04377 | 0.06046 | 0.06725 | 0.07873 |

### 정확도 — chair 점유 정확도

| 모델 | 정규화 | h1 | h15 | h30 | h60 | h120 |
|---|---|---|---|---|---|---|
| e5 (선정) | focusnorm | 1 | 1 | 1 | 1 | 1 |
| e21 | focusnorm | 1 | 1 | 1 | 1 | 1 |
| p5cap C | p2norm | 1 | 1 | 1 | 1 | 1 |
| P5-T1 C | p2norm | 1 | 1 | 1 | 0.9614 | 0.9011 |
| P5-T1 A | p2norm | 1 | 0.9966 | 0.9663 | 0.9372 | 0.7363 |
| P5-T1 B | p2norm | 1 | 0.8687 | 0.6742 | 0.5362 | 0.3736 |
| hold | p2norm | 1 | 0.9327 | 0.8502 | 0.6329 | 0.6374 |

창 수: h1 326, h15 297, h30 267, h60 207, h120 91 (30 에피소드, 모든 모델 동일).

### 장기

| 모델 | 정규화 | root growth (91–120 / 1–30) | root 91–120 평균 (m) | h120 pelvis 오차 (deg) |
|---|---|---|---|---|
| e5 (선정) | focusnorm | 23.62 | 0.02479 | 1.021 |
| e21 | focusnorm | 20.56 | 0.03043 | 0.7671 |
| p5cap C | p2norm | 13.22 | 0.0441 | 2.168 |
| P5-T1 C | p2norm | 24.2 | 0.08291 | 11.82 |
| P5-T1 A | p2norm | 41.65 | 0.09609 | 18.79 |
| P5-T1 B | p2norm | 24.87 | 1.074 | 27.18 |
| hold | p2norm | 48.51 | 1.837 | 72.16 |

### 착석 — evaluate_p5 sit (n=10, hold 포함)

| 모델 | 정규화 | n | 성공률 | IoU 평균 | onset 절대오차 중앙값 (f) |
|---|---|---|---|---|---|
| e5 (선정) | focusnorm | 10 | 1 | 1 | 0 |
| e21 | focusnorm | 10 | 1 | 1 | 0 |
| p5cap C | p2norm | 10 | 1 | 0.9986 | 0 |
| P5-T1 C | p2norm | 10 | 1 | 0.8096 | 0 |
| P5-T1 A | p2norm | 10 | 1 | 0.6345 | 0.5 |
| P5-T1 B | p2norm | 10 | 1 | 0.4853 | 3 |
| hold | p2norm | 10 | 0 | 0 | - |

### 착석 — p5_long_analysis (n=10, 학습 모델 6개, hold 제외)

| 모델 | 정규화 | n | 끊김 이벤트 (post_onset_drops) | 기립 전 해제 이벤트 | IoU 평균 | 유지 길이 중앙값 (f) | late onset artifact |
|---|---|---|---|---|---|---|---|
| e5 (선정) | focusnorm | 10 | 0 | 0 | 1 | 67.5 | 0 |
| e21 | focusnorm | 10 | 0 | 0 | 1 | 67.5 | 0 |
| p5cap C | p2norm | 10 | 0 | 0 | 0.9986 | 68 | 0 |
| P5-T1 C | p2norm | 10 | 10 | 5 | 0.8096 | 53 | 2 |
| P5-T1 A | p2norm | 10 | 9 | 7 | 0.6345 | 41.5 | 5 |
| P5-T1 B | p2norm | 10 | 0 | 0 | 0.4853 | 130.5 | 2 |

| 모델 | 이벤트별 예측 유지 길이 (f) | 이벤트별 해제 오차 (f, 음수=GT보다 이른 해제) |
|---|---|---|
| e5 (선정) | 65 95 78 74 70 80 62 52 54 50 | 0 0 0 0 0 0 0 0 0 0 |
| e21 | 65 95 78 74 70 80 62 52 54 50 | 0 0 0 0 0 0 0 0 0 0 |
| p5cap C | 65 95 78 74 71 80 62 52 54 50 | 0 0 0 0 1 0 0 0 0 0 |
| P5-T1 C | 58 50 55 46 54 61 59 49 52 48 | -6 -45 -23 -28 -16 -19 -2 -3 -2 -2 |
| P5-T1 A | 41 42 45 141 38 36 41 46 46 39 | -23 -53 -32 67 -31 -44 -20 -6 -7 -11 |
| P5-T1 B | 125 169 136 148 149 145 117 124 123 111 | 58 62 58 67 61 68 66 70 66 59 |

### 반응성 (walk 문맥 46 프로브, 1초 지점)

| 모델 | 정규화 | dir agree | speed order | straight/Teacher | run/Teacher | yaw R/Teacher | yaw L/Teacher | 회전 지연 R (f) | 회전 지연 L (f) | 출발 지연 (f) | 달리기 지연 (f) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| e5 (선정) | focusnorm | 1 | 1 | 1.009 | 1.032 | 0.9968 | 0.9969 | 2 | 2 | 4 | 3 |
| e21 | focusnorm | 1 | 1 | 1.013 | 1.026 | 0.9983 | 1.001 | 2 | 2 | 4 | 3 |
| p5cap C | p2norm | 1 | 1 | 1.024 | 1.019 | 0.9984 | 0.9971 | 2 | 2 | 4 | 3 |
| P5-T1 C | p2norm | 1 | 1 | 1.013 | 1.049 | 1.009 | 0.995 | 2 | 2 | 4 | 3 |
| P5-T1 A | p2norm | 1 | 1 | 1 | 1.013 | 0.9976 | 1.007 | 2 | 2 | 4 | 3 |
| P5-T1 B | p2norm | 1 | 1 | 0.7709 | 0.4745 | 0.9728 | 0.4216 | 2 | 2 | 5 | 3 |
| hold | p2norm | 0 | 0 | 0 | 0 | 0 | -0 | - | - | - | - |

### 효율 (batch 1, FP32, warm-up 50, 200회 평균)

| 모델 | 정규화 | 파라미터 | state_dict bytes | CPU step ms | CPU roll60 ms | CUDA step ms | CUDA roll60 ms | CPU 스레드 |
|---|---|---|---|---|---|---|---|---|
| e5 (선정) | focusnorm | 130676 | 534150 | 0.3629 | 23.34 | 1.492 | 98.16 | 2 |
| e21 | focusnorm | 136820 | 558726 | 1.458 | 50.19 | 3.442 | 229 | 2 |
| p5cap C | p2norm | 130676 | 534150 | 0.3557 | 23.38 | 1.47 | 95.96 | 2 |
| P5-T1 C | p2norm | 130676 | 534150 | 0.3719 | 23.05 | 1.519 | 98.94 | 2 |
| P5-T1 A | p2norm | 138804 | 563364 | 0.3554 | 22.81 | 1.408 | 92.14 | 2 |
| P5-T1 B | p2norm | 130676 | 534150 | 0.3769 | 24.25 | 1.507 | 99.12 | 2 |
