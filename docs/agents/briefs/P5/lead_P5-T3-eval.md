# P5-T3 평가와 최종 모델 선정 (Claude 작업자용, lead 2026-12-18)

train-eval(Antigravity)이 사용량 한도로 멈춰, 사용자 지시("중단된 작업 재개")에 따라 이 평가를 Claude 작업자가 맡는다. 저장소 CLAUDE.md를 따른다.

## 시작 조건
사용자 승인 e466. 두 모델 모두 무입력·기립 idle_probe만 CPU 1스레드로 실행한다. 아래 일반 2스레드 지침보다 이 예외가 우선한다.
`p5focus_C_H128h16e5_full_s0`, `p5focus_C_H128h16e21_full_s0` 학습이 모두 끝난 뒤 (pid 10388, 29180 종료, history 마지막 행 확인). 다른 GPU 작업이 없어야 한다.

## 선정 규칙
`docs/agents/briefs/P5/lead_P5-test-protocol.md` **2절을 그대로 적용**한다 (2026-12-18 02:55 고정, DEVELOPMENT_LOG 기록). best.pt만, CPU 2스레드, 지정 산출 열, 동률식 |a−b|/min(a,b) < 0.05 → e5, focus val 착석은 보고만. 결과를 본 뒤 규칙을 바꾸지 않는다.

## 실행 (lcwm env, 저장소 루트, PY=C:/Users/user/miniforge3/envs/lcwm/python.exe)
```
$PY = 'C:/Users/user/miniforge3/envs/lcwm/python.exe'
$env:OMP_NUM_THREADS = '2'
$env:MKL_NUM_THREADS = '2'
& $PY -c "import torch; print(torch.get_num_threads()); assert torch.get_num_threads()==2"
& $PY python/evaluate.py windows --config python/configs/eval_p5_focus_v1.json
& $PY python/evaluate_p5.py probes --config python/configs/eval_p5focus_val.json
& $PY python/evaluate_p5.py run --device cpu --config python/configs/eval_p5focus_val.json --model p5:checkpoints/p5focus_C_H128h16e5_full_s0/best.pt --run-id p5focus_C_H128h16e5_full_s0 --name C-H128h16-e5
& $PY python/evaluate_p5.py run --device cpu --config python/configs/eval_p5focus_val.json --model p5:checkpoints/p5focus_C_H128h16e21_full_s0/best.pt --run-id p5focus_C_H128h16e21_full_s0 --name C-H128h16-e21
& $PY python/evaluate_p5.py table --config python/configs/eval_p5focus_val.json
& $PY python/p5_long_analysis.py --runs p5focus_C_H128h16e5_full_s0 p5focus_C_H128h16e21_full_s0 --threads 2 --out results/p5focus/long_analysis_p2val
& $PY python/p5_long_analysis.py --dataset p5_focus_v1 --runs p5focus_C_H128h16e5_full_s0 p5focus_C_H128h16e21_full_s0 --threads 2 --out results/p5focus/long_analysis
& $PY python/tools/p5_idle_probe.py --checkpoint p5focus_C_H128h16e5_full_s0 --out results/p5focus/idle_probe/e5
& $PY python/tools/p5_idle_probe.py --checkpoint p5focus_C_H128h16e21_full_s0 --out results/p5focus/idle_probe/e21
& $PY python/tools/p5_sit_drift_analysis.py --focus-root checkpoints --out results/p5focus/sit_drift
```
- 정확도·장기·착석·반응성·무입력은 CPU 2스레드. 도구가 CUDA를 기본으로 쓰면 CPU 옵션을 쓰고, 효율(지연) 파트만 CUDA로 다른 GPU 작업이 없을 때 잰다. 도구 사용법은 python/README.md "P5-M6" 절.
- 평가 시작 시 사용한 코드 파일(evaluate.py, evaluate_p5*.py, p5_focus_runtime.py, model_p5*.py, rollout_p5.py, p5_long_analysis.py, tools/p5_idle_probe.py)과 best.pt의 sha256을 `results/p5focus/eval_frozen.json`에 먼저 기록한다.

## 비교·보고
- 2.2 조건 값과 판정 표, 2.3 선택 결과, 산출 파일 sha256.
- 보고만: h120 pelvis, h60 muscle, root growth, 지연, focus val 착석, 착석 밀림(no-stand 150스텝) — e5, e21, 그리고 p2 val 기준 이전 선정 모델 `p5cap_C_H128h16_full_s0`와의 비교(보강 데이터 효과).
- p5focus 표는 val 집합이 달라 results/p5·p5cap과 직접 비교하지 않는다. test 분할 사용 금지. 코드 수정·git 금지(도구 버그는 보고만).
- DEVELOPMENT_LOG.md 끝에 기록하고, docs/agents/TASK_BOARD.md P5-T3 행 상태를 갱신한다.

## P5-L4 실행 전 필수 확인 (선정식·임계값 유지)
- 학습 두 건 모두 last.pt, summary.json, best.pt 및 정상 종료 확인. 작업별 종료 코드가 0이 아니면 중단하고 보고. PowerShell 별도 세션에서 위 환경·스레드 확인부터 실행하고 명령, 장치, 버전, 실제 스레드 수를 로그에 보존. 효율 측정만 CPU/CUDA 허용. 과거 CPU 6스레드 지연과 직접 비교 금지.
- idle_probe는 내부 1스레드 강제이므로 2스레드 준수로 기재 금지. 코드 변경 없이 기존 도구로 별도 기록하고 사용자 승인 예외와 조건별 값을 기록하고 선정 진행. sit_drift도 보고 전용이며 snapshot_mid_training 하드코딩 대신 종료 증거와 해시를 함께 명시. 기존 결과 덮어쓰기 금지.
- 사전 해시에 realtime_p5.py, dataset.py, evaluate_efficiency.py, preprocess.py, tools/p5_sit_drift_analysis.py, 두 평가 설정, p5_focus_v1_layouts.json, 사용한 train/val NPZ, 프로토콜과 본 브리프도 포함. test 접근 금지.
- 비교 CSV 자동 생성 가정 금지. 원본 JSON과 대응 값을 판정표에 기록. long_analysis_p2val/summary.json의 runs.<id>.sit.events_with_mid_drop → mid_drop, events_drop_before_stand → drop_before_stand. 기존 10건만 판정. mid_drop은 GT 점유 중 예측 점유 시작 후 해제된 이벤트 수이며 기립 입력 후 GT보다 한 프레임 빠른 해제도 포함한다. 원래 ≤1 유지. focus 집합 별도 보고.
- 각 idle_probe 하위 폴더의 <run>.json에서 idle_900[*].spontaneous_onset_count 합, sit_controls 3개 각각 early_stand_53, normal_stand_62, recorded_stand_110의 release_delay_after_stand가 null 아닌 건수(0 포함)를 집계. 총 9개 확인. fixed_probes.json 두 개의 조건 동일성 검증. 누락 시 판정 보류.
- 동률식은 val summary CSV의 h60_root_m 기록값으로 계산. params_total 확인. 분모 0이나 규칙과 모순이 있으면 자동 결정 금지. 실시간은 U5와 동일한 서버 1스레드, gate와 steps.csv 독립 재계산을 함께 기록. 불일치 시 2.4 원문 기준으로 검토.
