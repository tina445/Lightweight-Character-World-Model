# python/

World Model의 데이터 파이프라인, 학습, 평가 코드. 현재 Phase 3 (모델 B/C 구현 완료, 학습은 train-eval).

| 모듈 (계획) | 담당 | Phase | 내용 |
|---|---|---|---|
| `tools/validate_recording.py` | model-dev | 1 | `data/raw/*.json` 계약 검증과 요약 통계 (`docs/state_contract.md` 4절) |
| `preprocess.py` | model-dev | 2 | JSON → NPZ, 6D와 sin/cos 변환, 에피소드 split, train-only 정규화 |
| `dataset.py` | model-dev | 2 | context 8 + horizon 8 윈도우 Dataset |
| `model.py` | model-dev | 3 | A Direct GRU / B Latent (Encoder-GRU-Decoder) / C (B와 같은 구조), 파라미터 50만 이하 확인 |
| `rollout.py` | model-dev | 3 | GT 누설 없는 자기회귀 rollout, 분기 rollout (z와 h 독립 복제) |
| `train.py` | train-eval | 3 | single-step / multi-step 학습, 설정과 이력 로그 |
| `evaluate.py` | train-eval | 3 | horizon별 정확도, 효율 측정, 그림 |
| `export.py` | model-dev | 4 | 예측 → 계약 스키마 JSON (`results/prediction_sequences/`) |
| `configs/` | train-eval | 3 | 실험 설정 |

## 환경 (2026-12-17 확인)
- **Miniforge**: `C:\Users\user\miniforge3` (conda 26.9.4, base Python 3.14.10, conda-forge).
- 프로젝트 env `lcwm`(Python 3.13, numpy, matplotlib, torch `2.14.1+cu130`)은 사용자 승인 후 `train-eval`이 만든다 (TASK_BOARD P2-E1). 아직 없다.
- GPU는 RTX 5060 8 GB (Blackwell, driver CUDA UMD 13.3)다. Unity Editor 실행 중에는 약 3 GB가 이미 쓰인다.
- 쓰지 않는 것: 기존 env `noreg`(다른 용도, torch CPU 빌드), 시스템 Python 3.15(`py`).

## 실행 규칙
- 저장소 루트에서 실행한다.
  - 표준 라이브러리만 쓰는 도구: `C:/Users/user/miniforge3/python.exe python/tools/validate_recording.py data/raw`
  - 학습과 평가: `conda run -n lcwm python python/train.py --config python/configs/<name>.yaml`
- 데이터와 결과 경로는 저장소 루트 기준 상대 경로를 쓴다.

## Phase 3 모델·rollout 인터페이스 (P3-M1, model-dev)

`python/`을 `sys.path`에 넣고 `import model as M, rollout as ro, dataset as ds`로 쓴다. 모델 B와 C는 같은 모듈 `M.LatentWorldModel`이고 손실 가중치만 다르다. 전체 파라미터 **120,113개**다 (`python/tools/test_model.py` `test_param_budget_and_shapes`, 50만 이하).

### 모델 생성
```python
norm  = M.load_norm_torch("data/normalization/p2_cmu_v1.json")   # 평균·표준편차·이진·상수 채널, 파일 SHA-256
model = M.build_model(norm).to(dev)                             # Encoder 113→128→64→32, GRUCell(42→128), Proj 128→32,
                                                                # Decoder 32→64→128→{연속 112 | 이진 logit 1}
M.check_param_budget(model)                                     # 50만 초과 시 ValueError, 수를 반환
norm_dev = M.norm_to(norm, dev)                                 # 손실 계산 시 같은 device로
```
- 입력·출력 공간: 정규화된 상태(`(x-mean)/std`). 디코더 출력의 `chair_occupied`(index 112)는 **logit**이다.
- 상수 채널 54개(train std<1e-6)는 `fix_constant=True`(기본)일 때 디코더 출력에서 0(=train 평균)으로 고정되고 손실에서 빠진다.
- 역정규화: `M.denormalize(x, norm, binary="prob"|"hard"|"keep")`. 모델 출력은 `prob`(sigmoid) 또는 `hard`(≥0.5), GT 상태는 `keep`. 정규화: `M.normalize(raw, norm)`.

### 데이터
```python
split = ds.load_split("data/processed/p2_cmu_v1/train.npz", "data/normalization/p2_cmu_v1.json")
dset  = ds.WindowDataset(split, context=8, horizon=8)  # states [17,113] 정규화, actions [16,5], env [5] 정규화
# DataLoader 기본 collate 사용. batch["states"|"actions"|"env"]를 device로 옮긴다 (episode, start는 메타).
```
윈도우는 한 에피소드 안에서만 만들어진다. `states[k+1]`은 `actions[k]`의 결과다.

### 손실
```python
cfg = M.default_loss_config("B")   # 또는 "C"
loss, logs = M.compute_loss(model, batch, norm_dev, cfg)   # logs: total, recon, single, multi, <항>/<그룹> (float)
```
| 키 | B 기본 | C 기본 | 의미 |
|---|---|---|---|
| `w_recon` | 1.0 | 1.0 | Decoder(Encoder(s_t)) vs s_t, 윈도우의 모든 상태 |
| `w_single` | 1.0 | 1.0 | teacher-forced: z_t=Encoder(GT s_t), h 이월, s_(t+1) 예측 |
| `w_multi` | 0.0 | 1.0 | `ro.rollout` (context 8 → horizon 8 예측), 미래 GT 비입력 |
| `w_latent` | 0.0 | 0.0 | 선택: \|Proj(h_(t+1)) − Encoder(s_(t+1))\|² (teacher-forced 경로) |
| `context`, `horizon` | 8, 8 | 8, 8 | multi 항 길이. 윈도우는 `actions ≥ C+H−1`, `states ≥ C+H` 필요 |
| `group_weights` | 모두 1.0 | 모두 1.0 | root_position, root_velocity, root_yaw, body_position, body_rotation_6d, muscles |
| `w_binary` | 1.0 | 1.0 | chair_occupied BCEWithLogits |
| `rot_loss` | `"mse"` | `"mse"` | `"chordal"`이면 body_rotation_6d를 역정규화→Gram-Schmidt 회전행렬의 \|R−R̂\|_F² |

각 항은 그룹 손실의 가중 평균(`Σ w_g·L_g / Σ w_g`)이고, 총손실은 `Σ w_항·L_항`이다. 가중치가 0인 항은 계산하지 않는다.

### Rollout (미래 GT 비입력)
```python
ctx, act, tgt = ro.split_window(batch["states"], batch["actions"], 8, H)  # ctx [B,8,113], act [B,8+H-1,5], tgt [B,H,113]
out = ro.rollout(model, ctx, act, batch["env"])    # out["states"] [B,H,113] = ŝ_8..ŝ_(8+H-1), out["z"], out["h"]
# horizon k 예측 = out["states"][:, k-1]. tgt는 지표 계산에만 쓰고 rollout에 넘기지 않는다.
```
- 평가용 긴 horizon(15/30/60/120)은 `WindowDataset(split, context=8, horizon=H)`로 윈도우를 만들고 같은 호출을 쓴다.
- 단계별 API: `z, h = ro.warmup(model, ctx, act[:, :8], env)` (GT를 읽는 유일한 곳) → `ro.rollout_from(model, z, h, future_actions, env)`. env는 `[B,5]` 또는 단계별 `[B,T,5]`.
- 분기: `ro.branch_rollout(model, z, h, [a_fwd, a_left, ...], env)` 또는 `ro.clone_latent(z, h, n)`. 각 분기는 z와 h의 독립 복제본을 쓴다.
- single-step 경로(teacher-forced): `ro.teacher_forced(model, states, actions, env)`.

### 체크포인트
```python
M.save_checkpoint(path, model, norm, kind="B"|"C", loss_config=cfg, train_config=..., optimizer=opt, epoch=e, metrics={...})
model, norm, ck = M.load_checkpoint(path, map_location=dev)   # 정규화 파일 SHA-256 불일치 시 ValueError
```
저장 dict (`format: "lcwm-ckpt-1"`): `kind, model_class, model_config, state_dict, param_count, norm_path, norm_sha256, dataset, representation("humanpose"), state_names, loss_config, train_config, epoch, metrics, optimizer, extra`. `torch.load(..., weights_only=False)`로 읽는다.

### 테스트
`C:/Users/user/miniforge3/envs/lcwm/python.exe -m unittest -v python/tools/test_model.py` (17건): 형상·파라미터 수, 미래 상태 NaN·난수 치환 시 rollout 불변, Encoder가 context 8프레임만 읽음, 에피소드 경계 미교차·배치 표본 독립, 분기 독립, 역정규화 왕복, 상수 채널 손실 제외, CPU·CUDA 일치, 체크포인트 왕복, 단일 배치 overfit(B·C, 300 step) 손실 감소.

## Phase 4 export (P4-X1, model-dev)

`python/export.py`는 P3 체크포인트(`checkpoints/p3t1_{C,B}_full_s0/best.pt`)로 `python/rollout.py` 경로를 그대로 써서 test split을 예측한다. 역정규화한 결과는 계약 0.1 HumanPose 에피소드 JSON으로 쓰며, Unity `EpisodeFile.Load`(`VRMPoseRenderer.cs`)가 기존 재생 경로로 그대로 읽는다.

```
C:/Users/user/miniforge3/envs/lcwm/python.exe python/export.py            # 기본: --out results/prediction_sequences/p4 --models C,B
C:/Users/user/miniforge3/envs/lcwm/python.exe -m unittest -v python/tools/test_export.py
```

### 폴더 구조 (`results/prediction_sequences/p4/`)
```
manifest.json                                   전체 파일 목록(sha256, mode, role, model), 선택 규칙, 입력 해시, 생성 명령
comparison/<category>__<episode>__s<start>/     category: straight, run, stop, turn_left, turn_right, sit_stand
  gt.json        원본 128 상태 구간 (context 8 + 120)
  pred_C.json    context 8 GT + C 예측 120 (주 결과)
  pred_B.json    context 8 GT + B 예측 120 (비교)
imagination/<episode>__s<start>/                시작점 2개 (WalkApproachSitStand 7202, 7205)
  C/<branch>.json, B/<branch>.json   branch: stop, straight, run, turn_left, turn_right, sit. 상태 69 = context 8 + 공유 1 + 분기 60
  gt_sit.json    sit 분기와 행동이 같은 원본 구간 (참고용)
playback/<episode>/                             7200, 7201, 7202, 7204 (시퀀스 4종 각 첫 seed)
  gt.json, pred_C.json, pred_B.json  context 8 GT 이후 에피소드 끝까지 자기회귀 예측
```

### 파일 형식
- 모든 파일은 계약 0.1 에피소드다. states는 T+1개, actions는 T개다. `states[k].debug.source`는 `"gt"`(context나 원본)이거나 `"model"`(예측)이다.
- 예측 파일 meta:
  - `generated_by_model: true`, `generator.type: "model"`. `preprocess.py`는 `seeded`만 받으므로 이 파일은 학습 데이터로 들어갈 수 없다.
  - `meta.prediction`에는 다음을 기록한다: `model`(C/B), `checkpoint`·`checkpoint_sha256`·`checkpoint_epoch`, `test_npz_sha256`, `normalization_sha256`, `preprocess_metadata_sha256`, `source_episode_id`·`source_seed`·`source_file`·`source_sha256`, `source_start_state`, `context_source_states`, `predicted_state_index_range`, `action_source`(`gt_actions` 또는 `branch:<name>`), `action_sequence`(run-length), `future_gt_input: false`, `command`.
  - comparison 파일에는 `horizon_markers`(h15·30·60·120 → 상태 인덱스 7+k)도 있다.
  - imagination 파일에는 `horizon_markers`(0.5·1·2초 = 분기 15·30·60스텝 → 상태 인덱스 8+k, 즉 23·38·68)와 `branch_point_state_index: 8`도 있다. 상태 8은 context만으로 예측한 s_hat_C이며 모든 분기에서 같다.
- GT 파일 meta: `generated_by_model: false`. `meta.ground_truth`에 원본 파일·해시·구간을 기록한다.
- 원본 기록과 다른 점 (`meta.export`에도 기록):
  1. `t`와 `time`을 윈도우 기준으로 다시 매긴다 (`time = t/30`).
  2. `states[0].root_velocity`는 0이다 (계약 t=0 규칙). 원래 값은 `debug.source_root_velocity`에 둔다.
  3. 예측 프레임의 `root_velocity`는 예측 `root_position`의 차분이다 (계약 정의). 모델의 속도 채널 출력은 `debug.model_root_velocity`에 둔다.
  4. 예측 `chair_occupied`는 sigmoid ≥ 0.5로 정한다. 확률은 `debug.chair_occupied_prob`에 둔다.
  5. `meta.action_semantics.observed_chair_delays_steps`(원본 에피소드 전체의 Teacher 측정값)는 뺀다.
- 회전은 `root_rotation`(예측 sin·cos의 yaw 쿼터니언)과 `body_rotation`(예측 6D의 Gram-Schmidt)이다. 둘 다 단위 `[x,y,z,w]`이고 w ≥ 0이다. float32 값은 최단 왕복 10진 표기로 쓴다.

### 선택 규칙 (예측 오차를 읽지 않는다. 전문은 manifest.json)
- **comparison**: 범주별 이벤트를 정한다.
  - 직진 = 첫 moveForward>0, 달리기 = 첫 run=1, 정지 = 마지막 moveForward>0 다음 행동. 셋 다 IdleWalkRunStop.
  - 좌/우 회전 = 첫 turn<0 / >0. 각각 WalkLeftWalkStop / WalkRightWalkStop.
  - 착석·기립 = 첫 sit=1. WalkApproachSitStand.
  - 해당 시퀀스의 test 에피소드를 seed 오름차순으로 보고, 앞 범주가 쓴 에피소드는 건너뛴다. 128 상태 윈도우가 들어가는 첫 에피소드를 고른다.
  - 시작 i = 이벤트 − 8이다. 에피소드 끝을 넘으면 len − 128로 당긴다. 이벤트 행동은 context 밖에 있어야 한다.
- **imagination**: WalkApproachSitStand 첫 2개 seed를 쓴다. context는 기록된 착석 직전 8상태이고, 분기는 그 착석 시점에서 시작한다.
- **playback**: 시퀀스 4종의 각 첫 seed를 쓴다.

### 테스트 (`python/tools/test_export.py`)
- 형식: 내보낸 파일 56개 전부를 `validate_recording.py`로 검사한다. GT 파일은 모든 규칙을 통과해야 한다.
  - 예측 파일에서는 R5 `check_chair_transitions`(chair_occupied 변화가 수락된 sit/stand로 설명되는지)만 예외로 둔다. 이 검사는 Teacher 컨트롤러 상태기계의 성질이기 때문이다.
  - 이 검사에 걸리는 예측은 모델 오류로 테스트 출력에 나열한다 (2026-12-17 실행: B 4개 파일).
  - R9 경고(수평 속도 > 5 m/s)는 예측 파일에만 있다 (아래 한계).
- 역정규화 왕복: test 30개 에피소드에서 원본 JSON → 벡터 → 정규화 → 역정규화 → 필드 순으로 되돌린다. 오차는 위치 4.8e-7 m, muscle 1.2e-7, 회전 4.8e-6°였다. 내보낸 값은 predictor 출력과 float32 정밀도로 같다.
- 결정성: 같은 입력으로 두 번 실행한 파일이 바이트 단위로 같다. 별도 프로세스 재실행에서도 57개 파일 SHA-256이 같았다.
- 미래 GT 없음: 각 윈도우의 context 이후 상태를 잡음으로 바꿔도 모든 예측 파일의 상태가 같다.

### 알려진 한계 (측정값)
- 첫 예측 프레임(상태 8)의 root 위치가 마지막 context 상태에서 튄다. 수평 거리 기준 C는 중앙값 0.112 m·최대 0.362 m, B는 중앙값 0.037 m·최대 0.174 m다 (예측 파일 각 22개).
- 재생하면 시작 직후 순간 이동처럼 보일 수 있다. P3 평가의 h1 root 오차와 같은 현상이다.

## P5-M6 FocusC(21채널) 평가·실시간 서버 어댑터 (model-dev)

체크포인트 종류는 자동으로 판별된다 (`python/p5_focus_runtime.py`).

- `model_class == "FocusC"`이면 env는 packed 정적 레이아웃 `[B, 9+6N]`이다.
  - 구성: 정규화 앵커 5채널 + 벽 bounds + 장애물.
  - 레이아웃 파일은 체크포인트 train config의 `layouts`(`data/metadata/p5_focus_v1_layouts.json`)를 쓴다.
  - 16방향 거리는 `FocusC.step` 안에서 매 스텝 **예측** pos/yaw로 다시 계산한다. 미래 GT는 쓰지 않는다.
- 그 밖의 체크포인트는 기존 `[B,5]` 앵커 경로를 그대로 쓴다. 비트 단위로 동일한 것을 아래 A/B로 확인했다.
- 데이터 정규화는 체크포인트의 통계를 따른다.
  - p2_cmu_v1 체크포인트는 예전과 같은 호출이다.
  - p5focus 체크포인트는 p5_focus_v1 통계를 쓴다.

### 명령 (lcwm env, 저장소 루트, `PY=C:/Users/user/miniforge3/envs/lcwm/python.exe`)

```
# 1회 준비: p5_focus_v1 val 창 manifest, 반응성 프로브 manifest (val/train 행동·GT 문맥만 읽음)
$PY python/evaluate.py windows --config python/configs/eval_p5_focus_v1.json
$PY python/evaluate_p5.py probes --config python/configs/eval_p5focus_val.json
# p5e1-v1 val 표 (e5·e21 같은 val 52 ep). efficiency 파트는 config대로 cuda+cpu를 잰다
$PY python/evaluate_p5.py run --config python/configs/eval_p5focus_val.json --model p5:checkpoints/p5focus_C_H128h16e5_full_s0/best.pt --run-id p5focus_C_H128h16e5_full_s0 --name C-H128h16-e5
$PY python/evaluate_p5.py run --config python/configs/eval_p5focus_val.json --model p5:checkpoints/p5focus_C_H128h16e21_full_s0/best.pt --run-id p5focus_C_H128h16e21_full_s0 --name C-H128h16-e21
$PY python/evaluate_p5.py table --config python/configs/eval_p5focus_val.json
# 장기 착석 분석: p5_focus_v1 val (착석 19건) 또는 기존 p2_cmu_v1 val (--dataset 생략, 착석 10건, p5cap과 같은 val)
$PY python/p5_long_analysis.py --dataset p5_focus_v1 --runs p5focus_C_H128h16e5_full_s0 p5focus_C_H128h16e21_full_s0 --threads 2 --out results/p5focus/long_analysis
$PY python/p5_long_analysis.py --runs p5focus_C_H128h16e5_full_s0 p5focus_C_H128h16e21_full_s0 --threads 2 --out results/p5focus/long_analysis_p2val
# 무입력 표류·착석 유지 (train 프로브, CPU 1스레드; 완료 체크포인트만 열림)
$PY python/tools/p5_idle_probe.py --checkpoint p5focus_C_H128h16e21_full_s0 --out results/p5focus/idle_probe
# 실시간 서버 (p5-live-1, 127.0.0.1:18765)
$PY python/realtime_p5.py --checkpoint p5focus_C_H128h16e21_full_s0
```

- `--checkpoint-path <복사본.pt>`(realtime·idle probe)와 `--ckpt-root <폴더>`(long analysis)는 학습 중인 파일 대신 복사본을 읽는다.
- p5focus 결과는 `results/p5focus/...`에 쓴다. 기존 `results/p5`·`results/p5cap` 수치와는 val 집합이 달라 직접 비교하지 않는다.
  - 예외: long analysis의 `--dataset` 생략 실행은 p5cap과 같은 p2 val이다.

### 실시간 서버 (FocusC)

- 방 레이아웃은 서버에 고정된 에피소드(기본 seed 8288)의 레이아웃이다. 레이아웃 id `p2_cmu_v1_8288`, 출처 `p2_cmu_v1_manifest_reconstruct`.
- 요청·응답 형식은 그대로다. FocusC일 때만 reset 응답에 필드 두 개가 추가된다. 클라이언트는 무시해도 된다.
  - `environment.layout`: `layout_id`, `bounds [xmin,zmin,xmax,zmax]`, `obstacles [[x,z,half_x,half_z,yaw_rad],...]`
  - `info.env_mode`, `info.layouts_sha256`
- 5채널 체크포인트의 응답은 예전과 같다.
- Unity 장면이 이 레이아웃과 다르면, 모델이 보는 벽·장애물과 화면이 어긋난다.

### 테스트

- `python/tools/test_p5_focus_runtime.py` (11개, CPU 1스레드)
  - 합성 FocusC 체크포인트로 확인한다:
    - 판별
    - 레이아웃 packing (앵커 5채널이 기존과 같음)
    - 다른 정규화 거부
    - predict = rollout_p5
    - 매 스텝 거리 입력의 pos/yaw = 예측 carry (GT 아님)
    - 레이아웃 변화가 예측에 반영됨
    - 서버 = 오프라인 rollout
    - long analysis env
  - 5채널 adapter·서버 env가 기존과 같은지도 확인한다.
- 기존 회귀 테스트 `evaluate_p5_tests`·`evaluate_p5cap_tests`·`test_realtime_p5`·`test_p5_idle_probe`·`test_p5_focus_model`은 수정 후 모두 통과한다.
