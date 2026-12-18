# P5 최종 모델 선정 규칙과 test 최종 평가 절차 (사전 고정안 v2, lead 2026-12-18)

상태: **v2 — verifier P5-V3b 검토(msg_5500becb90f5) 반영.** 2절 선정 규칙은 P5-T3 e5/e21의 val 결과를 보기 전(학습 진행 중, 첫 평가 05:35 이전)에 고정했다. test 절차(3절 이후)는 4.2의 test 레이아웃 생성과 sha 고정 뒤 verifier 재확인으로 확정한다. 확정 뒤에는 결과를 보고 바꾸지 않는다. 바꿔야 하면 사유·시각을 이 문서와 DEVELOPMENT_LOG에 남기고 사용자 확인을 받는다.

## 1. 목적
P5-T3의 두 변형(`p5focus_C_H128h16e5_full_s0`, `p5focus_C_H128h16e21_full_s0`) 중 최종 모델 1개를 val만으로 정하고, 최종 모델과 비교 모델을 test로 한 번 평가해 Phase 6 보고서 수치로 쓴다.

## 2. 최종 모델 선정 규칙 (val, test 미사용)
- 체크포인트: 각 run의 `best.pt` (val_own_total 기준 저장본). 다른 epoch는 쓰지 않는다.
- 장치: 정확도·장기·착석·반응성·무입력은 CPU, 2스레드(`--threads 2` 또는 `torch.set_num_threads(2)`). CUDA는 효율 측정에만.
- 공개: P5-M6 스모크(02:37, e21 epoch 3·e5 epoch 6), P5-V3b(02:41 e21 저장본), P5-M7(e5 epoch 11·e21 epoch 6)이 학습 도중 스냅샷을 CPU로 읽었다. 이 수치는 선정 근거로 쓰지 않는다.

### 2.1 사용 지표, 집합, 산출 열
| 지표 | 도구·집합 | 산출 열 |
|---|---|---|
| 정확도 | `evaluate_p5.py run/table --config python/configs/eval_p5focus_val.json` (p5_focus_v1 val 52 ep, p5e1-v1 창) | val summary CSV `h60_root_m` |
| 반응성 | 같은 run | `walk_dir_agree_rel_1s`, `walk_speed_order_1s` |
| 장기 착석 (조건) | `p5_long_analysis.py` p2 val (착석 10건, p5cap과 같은 집합) | compare CSV `drop_before_stand`, `mid_drop` (이벤트 수) |
| 장기 착석 (보고만) | `p5_long_analysis.py --dataset p5_focus_v1` | 같은 열. **조건·선택에 쓰지 않는다** |
| 무입력·기립 | `tools/p5_idle_probe.py` (train 프로브, 900스텝) | idle_probe_summary `idle_spont_onsets`, `stand_release_delay`가 None이 아닌 수 / `n_stand` |

### 2.2 통과 조건 (두 변형 모두 같은 조건으로 판정, 네 조건 모두 만족해야 후보)
1. `idle_spont_onsets` = 0.
2. 기립 해제 수 = `n_stand` (9/9).
3. p2 val에서 `drop_before_stand` = 0 그리고 `mid_drop` ≤ 1.
4. `walk_dir_agree_rel_1s` = 1 그리고 `walk_speed_order_1s` = 1.

### 2.3 선택
- 둘 다 통과: `h60_root_m`이 작은 쪽. 단 |a − b| / min(a, b) < 0.05이면 동률로 보고 **파라미터가 적은 e5**를 고른다.
- 하나만 통과: 통과한 쪽.
- 둘 다 실패: 자동 선정하지 않는다. 각 조건 값을 lead에 보고하고 사용자 결정으로 넘긴다.
- 2차 지표(h120 pelvis, h60 muscle, root growth, 지연, focus val 착석)는 보고만 하고 선택에 쓰지 않는다.

### 2.4 실시간 재검증과의 관계
- 시나리오: P5-U5와 같은 자동 5종(`drift_idle` 900스텝, `sit_hold150`, `full`, `keys_sit`, `ref_nostand`, `enableRoomBounds=false`)에 사람 키보드 조작 세션을 더한다. 사람 조작은 관찰로만 기록하고 판정에 쓰지 않는다.
- 판정(자동 세션 로그): (a) sit 입력 없이 `chair_occupied`가 0.5 이상으로 바뀐 횟수 ≥ 1, (b) 착석 중 stand 입력 없이 0.5 미만으로 바뀐 횟수 ≥ 1.
- (a) 또는 (b)가 나오면 다른 변형을 같은 시나리오로 재검증하고, 그 변형이 (a)·(b) 모두 0이면 바꾼다. 바꿀 때는 기록하고 사용자 확인을 받는다.
- 프로토콜·서버·통신 오류는 모델 성질이 아니므로 선정을 바꾸는 사유가 아니다. 서버를 고쳐 같은 모델로 다시 한다.
- 두 변형 모두 (a) 또는 (b)가 나오면 사용자 결정으로 넘긴다. 정성 인상으로는 바꾸지 않는다.

## 3. test 데이터와 사용 이력
- `data/processed/p2_cmu_v1/test.npz` (에피소드 7200~7229). p5_focus_v1 train·val은 p2 train·val 270건과 focus 210건이며, 실행 전 test id가 어느 분할에도 없음을 다시 확인한다.
- 사용 이력 공개: P3-T1에서 B/C 정량 평가에 1회 사용했다. P4-X1/U1에서 test 에피소드로 예측 JSON, 비교 재생, FK MPJPE, 시각화를 만들었고, 그 관찰(첫 프레임 root 튐 등)이 이후 설계에 참고됐을 수 있다. 보고서에 이 이력을 그대로 적는다.

## 4. 실행 전 준비 (결과 생성 전에 끝냄)
### 4.1 설정 파일
- 모델 정규화가 다르므로 설정을 2개 만든다. 창·프로브·지표 규칙은 같고 정규화·데이터 경로만 다르다.
  - `eval_p5_test_p2norm.json`: p2_cmu_v1 정규화 모델 (p5cap_C_H128h16, p5t1_A/B/C).
  - `eval_p5_test_focusnorm.json`: p5_focus_v1 정규화 모델 (e5, e21).
- 창·프로브 manifest는 test에서 한 번 생성하고 sha로 고정해 두 설정이 같은 파일을 가리키게 한다.
- 정지(hold) 기준선은 `eval_p5_test_p2norm.json`으로 돌린다.
### 4.2 test 레이아웃 (21채널용)
- 현재 layouts(411개)에 test 레이아웃이 없다. P5-D4와 같은 manifest 재구성 규칙으로 test 30건의 레이아웃을 생성한다. 입력은 p2_cmu_v1 manifest의 test accepted 행과 씬 정의만 쓰고 GT 상태(npz·raw 상태열)는 읽지 않는다. 입력 파일 목록을 생성 전에 이 문서에 추가한다.
- 학습에 쓴 `data/metadata/p5_focus_v1_layouts.json`(sha 5dfdc797…)은 바꾸지 않는다. test 레이아웃은 별도 파일로 둔다. test.npz의 episode_id = layout_id 연결 규칙과 dataset 검사 통과 방법은 생성 작업에서 정해 이 절에 적는다.
- 생성은 test 평가 전에 하고, 파일 sha를 기록한다. 이 작업은 코드·데이터 생성이므로 별도 승인 후 model-dev가 한다. (사용자 승인 2026-12-18, val 평가 완료 후 시작)
- 입력 파일 (model-dev 조사, msg_a167d4ef9a39, lead 승인):
  - 재구성 코드: `python/preprocess_p5_focus.py` (sha256 6e89d436166fb7e4…) `reconstruct_p2_layout` — P5-D4와 같은 함수
  - 매개변수: `data/metadata/p5_focus_v1_m5_config.json` (sha256 aadce625e9afb27d…) — P5-D4와 같은 값
  - 씬 배치: `results/roundtrip/p2_cmu_v1/manifest.json` (sha256 01d3d737aa7f0698…), seed 7200~7229 중 reason=accepted 30행의 seed, reason, episode_id, decor, tableBounds, tableYaw 필드만
  - 읽지 않음: `data/processed/p2_cmu_v1/test.npz`, `data/raw/p2_cmu_v1/p2_cmu_v1_72xx.json`
- 출력: `data/metadata/p2_cmu_v1_test_layouts.json` (layout_format p5-focus-layouts-1, dataset "p5_focus_v1"(FocusC 정규화 검사 통과용), source_dataset "p2_cmu_v1", split "test", 입력 sha 기록, target_chair_excluded true)
- 연결 규칙: layout_id = episode_id = "p2_cmu_v1_<seed>" (p2 train·val과 같은 규칙). 도구는 test split의 episode_ids로 이 파일을 찾는다.
### 4.2b test를 읽는 도구 변경
- 현재 `evaluate_p5.py` probes/run은 split "val"로 고정돼 있고(250~252행), `p5_long_analysis.py`는 val 경로가 하드코딩돼 있다(35~48행). split을 설정으로 받도록 바꾸는 코드 변경이 필요하다. 별도 승인 후 model-dev가 하고, val 경로 결과가 비트 동일함을 회귀로 확인한 뒤 4.3 sha 목록에 넣는다.
### 4.3 고정 sha 목록
`results/test_final/frozen.json`에 먼저 기록:
- 두 설정 파일, 창·프로브 manifest, test layouts, 각 best.pt
- 평가 코드 파일: evaluate.py, evaluate_p5*.py, p5_focus_runtime.py, model_p5*.py, rollout_p5.py, p5_long_analysis.py
- 2절 결과: 선정 모델, 2.2 각 조건 값, 산출 파일 sha

verifier가 실행 전 확인한다.

## 5. 평가 대상 (고정)
1. 2절로 선정된 최종 모델, 2. P5-T3의 다른 변형, 3. `p5cap_C_H128h16_full_s0`, 4. `p5t1_C_full_s0`, 5. `p5t1_A_full_s0`, `p5t1_B_full_s0`, 6. 정지(hold) 기준선 (P3·P5와 같은 정의).
- 각 seed 0 하나. 단일 시드 한계를 표에 적는다.

## 6. 실행 규칙
- 정확도·장기·착석·반응성은 CPU(스레드 수 고정)로 돌린다. CUDA는 효율 측정에만, 다른 GPU 작업이 없을 때 warm-up과 동기화를 적용해 쓴다.
- 대상 전체를 한 번 실행한다. 오류로 중단되면 같은 설정으로 다시 돌리되 부분 결과를 보고 대상·지표를 바꾸지 않는다. 이전 부분 산출물은 지우지 않고 `results/test_final/logs/`에 보존한다.
- MPJPE(FK)는 포함하지 않는다 (Unity 필요, P4에서 별도 측정). 보고서에는 P4 값을 출처와 함께 따로 적는다.

## 7. 보고 지표 (전부 보고)
- 정확도: h1, h15, h30, h60, h120의 root position 오차(m), 방향 오차(deg), muscle MAE, chair 점유 정확도.
- 장기: root growth, h120 pelvis 오차.
- 착석: test 착석 이벤트 수 n과 함께 끊김(`post_onset_drops`), 기립 전 해제(`first_drop_before_stand`), IoU, 유지 길이. n이 작으면 통계적 결론을 내리지 않는다.
- 반응성: dir agree, speed order, run/Teacher, yaw/Teacher, 회전 지연.
- 효율: 파라미터 수, 가중치 크기, 단일 스텝·60프레임 rollout 지연(CPU, CUDA).
- 무입력 프로브(idle_probe)는 train 프로브라 test 표에 넣지 않는다. 넣을 경우 "train 프로브"로 표기한다.

## 8. 산출과 시점
- `results/test_final/` 아래 frozen.json, 표(md·csv), 설정, 로그. DEVELOPMENT_LOG 기록, verifier가 재계산으로 독립 판정한다.
- 시점: 2절 선정 → 실시간 최종 재검증 → verifier 판정 → 4절 준비와 verifier 확인 → 사용자 확인 → test 1회 실행.
