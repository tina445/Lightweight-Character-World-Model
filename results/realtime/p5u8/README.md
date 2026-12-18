# P5-U8 선정 모델 `p5focus_C_H128h16e5_full_s0` (e5) 실시간 자동 5세션 재검증

- **실행 일시**: 2026-12-18 08:29~08:32 KST
- **담당 역할**: `unity-teacher`
- **선정 근거 대조**: `results/p5focus/p5t3_selection.json` (`selected = "p5focus_C_H128h16e5_full_s0"`, `reason = "both pass, smaller h60_root_m"`), `results/p5focus/eval_frozen.json` (`sha256: f1db6e5c726c7d0e2cf8538e45b4ccd16672cde7c7cdf3e35c7408c95faba45e`)
- **실행 조건**:
  - CPU 추론 서버 1스레드 (`OMP_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, `python/realtime_p5.py --checkpoint p5focus_C_H128h16e5_full_s0 --seed 8288 --threads 1`, `127.0.0.1:18765`, 프로토콜 `p5-live-1`)
  - 고정 문맥 에피소드: `p2_cmu_v1_8288` (`train` 분할, `seed=8288`, `context_t=7`), `enableRoomBounds=false` (`display_bounds.ever_enabled=false` 전 세션 확인)
  - 씬: `TrainWorld/Assets/LCWM/Scenes/InteractiveScene.unity` (`playModeStartScene`으로 실행, 기존 열린 `TeacherScene.unity` `isDirty=False` 무변경·무저장 보존)
  - 종료 확인: 본인이 띄운 서버 프로세스만 종료 후 포트 `18765` 해제 확인. 구현·씬·`DEVELOPMENT_LOG.md`·`TASK_BOARD.md`·`git`·`test` 분할 미접근.
- **자동 vs 수동 분리**: 본 5세션은 모두 `input_source="auto"`(키보드와 동일한 `InteractiveGate` 경로) 기준이다. **실제 사용자 키보드 수동 조작은 `[미검증]`**이다.

---

## 1. 최종 판정 (`lead_P5-test-protocol.md` §2.4)

- **자동 5세션 판정: PASS** (총 5세션, **3,045 스텝**, 통신 유효 세션 **5/5**, 무효 세션 **0**).
  - **(a) 자발 점유 (`sit` 없이 `0→1`)**: `steps.csv` 독립 재계산 **0건** / `gate.spontaneous_occupancies` **0건** (차이 **0**).
  - **(b) 기립 없이 점유 해제 (`stand` 없이 `1→0`)**: `steps.csv` 독립 재계산 **0건** / `gate.occupancy_lost_without_stand` **0건** (차이 **0**).
  - **`StandPending` 중 재점유 깜빡임**: **0건**.
  - **§2.4 `e21` 추가 재검증 발동 여부**: **미발동** (`(a)=0` 및 `(b)=0` 동시 충족).
- **기회 누락 기록**:
  - `full` (`u2_20261218_083030_auto-full_real`)에서 2초 달리기(`4.630 m`) 후 의자에서 `5.762 m` 떨어진 상태의 단순 자동 접근(`Approach(900)`)이 `sit` 가능 각도를 맞추지 못해 타임아웃되어(`approach FAILED: sit not available within 900 steps`), **`full` 내부의 `sit1` 착석·기립 구간은 실행되지 않았다(`sit_accepted=0`, `stand_accepted=0`)**.
  - 착석·유지·기립·무기립 대조 자체는 `sit_hold150`, `keys_sit`, `ref_nostand` 3세션(총 408 점유 스텝, 착석 3/3·기립 2/2)에서 모두 정상 수행·검증되었다.

---

## 2. 감사 및 SHA-256 해시 대조 (`eval_frozen.json` 전 항목 일치)

### 2.1 Animator 비의존 감사 (`results/realtime/p5u8/scene_audit.json`)
- `pass: true`, `animator_count: 1`, `animators_with_controller: 0`, `enabled_animators: 0`, `vrm_pose_renderer_count: 1`, `interactive_director_count: 1`, `forbidden_components: []`.

### 2.2 체크포인트·서버 소스·데이터 해시 (`all_hashes_match_eval_frozen = true`)

| 파일 | SHA-256 (실측 = `eval_frozen.json`) | 일치 |
|---|---|---|
| `checkpoints/p5focus_C_H128h16e5_full_s0/best.pt` (ep 45, 130,676 params) | `051896d21dbdef831469e0a003d017115f1c7c5e7999383d89654c4861d390c3` | 일치 |
| `python/realtime_p5.py` | `f9b111b6369ce9fa87fda9556214ad5d015b8221326c4cb9b5c89a2168d242fd` | 일치 |
| `python/p5_focus_runtime.py` | `d3a9f2b5aff09423eb8d9869f1c92dd371492c45aeb6c4103f4c1d38a864b921` | 일치 |
| `python/model_p5.py` | `0db661afce5ca3bf5336e344b9a474536e710c01e460d6fb7c46585b14f45c93` | 일치 |
| `python/model_p5_focus.py` | `4082a859c8f34b2f41d8cefbd9f77ba19c0af0b99392021324c9403118a4162f` | 일치 |
| `python/rollout_p5.py` | `db1c25b43b9b1b8d01ccdba8e226492f17878343bdd251e5ace7f7070c3d93a5` | 일치 |
| `data/normalization/p5_focus_v1.json` | `3d3c0a9dd8c4ecd3b2c71fefb8f81583429ef36ff1ffe60b389ad324494c7438` | 일치 |
| `data/metadata/p5_focus_v1_layouts.json` | `5dfdc79731a57108d1fdec5c3566e4140d2cdef1c8bce29a0908ec7ab8783919` | 일치 |
| `data/processed/p2_cmu_v1/train.npz` | `ecfe4bce612b9d88dc4cb8b230456908570acac4140b6b0a7b4a813f5f6b164e` | 일치 |
| `data/processed/p5_focus_v1/train.npz` | `91de8fd7c41238ee164788182e1d79a1c0f12fe6f6f89f49533cdd2096561900` | 일치 |

---

## 3. 자동 5세션별 정량 요약 (`e5_analysis_summary.json`)

| 세션 (`e5/sessions/`) | 시나리오 | 스텝 (`ok/sent`) | 통신 오류·타임아웃 | 평균 FPS | 지연 스텝 | RTT 중앙/p95/최대 (ms) | 추론 중앙/p95/최대 (ms) | 입력→화면 중앙/최대 (ms) | gate 자발점유/해제 | `steps.csv` 재계산 (차이) |
|---|---|---:|---|---:|---:|---|---|---|---|---|
| `u2_20261218_082906_auto-drift_idle_real` | `drift_idle` (30초 무입력) | 900/900 | 0 / 0 | 194.39 | 1 | 1.580 / 2.043 / 2.560 | 1.251 / 1.665 / 1.915 | - (n=0) | 0 / 0 | **0 / 0** (0 / 0) |
| `u2_20261218_082957_auto-sit_hold150_real` | `sit_hold150` (150스텝 유지→기립) | 270/270 | 0 / 0 | 166.49 | 1 | 1.595 / 2.046 / 3.466 | 1.262 / 1.682 / 2.074 | 36.07 / 87.95 (n=4) | 0 / 0 | **0 / 0** (0 / 0) |
| `u2_20261218_083030_auto-full_real` | `full` (이동·회전·달리기·접근·리셋·재연결) | 1,426/1,426 | 0 / 0 | 192.50 | 1 | 1.613 / 2.029 / 3.104 | 1.278 / 1.656 / 2.119 | 38.58 / 90.25 (n=70) | 0 / 0 | **0 / 0** (0 / 0) |
| `u2_20261218_083146_auto-keys_sit_real` | `keys_sit` (키 접근→착석→유지→기립) | 249/249 | 0 / 0 | 168.86 | 1 | 1.597 / 2.051 / 3.262 | 1.263 / 1.667 / 1.981 | 38.91 / 90.70 (n=7) | 0 / 0 | **0 / 0** (0 / 0) |
| `u2_20261218_083218_auto-ref_nostand_real` | `ref_nostand` (기준 착석·무기립 대조) | 200/200 | 0 / 0 | 155.60 | 1 | 1.670 / 2.094 / 2.413 | 1.324 / 1.731 / 1.992 | 41.32 / 42.32 (n=3) | 0 / 0 | **0 / 0** (0 / 0) |

---

## 4. 세부 동작·표류·착석·응답 실측

### 4.1 응답 스텝 (계약 0.1 기준: 착석 `+27`, 기립 `+11`)
- **착석 응답 (`sit=1` → 첫 `occ=1`)**: `sit_hold150` `seq 48→74` (**+27스텝**, `seq_diff=26`), `keys_sit` `seq 48→74` (**+27스텝**), `ref_nostand` `seq 48→74` (**+27스텝**) — 3/3 계약 일치.
- **기립 응답 (`stand=1` → 첫 `occ=0`)**: `sit_hold150` `seq 225→235` (**+11스텝**, `seq_diff=10`), `keys_sit` `seq 184→194` (**+11스텝**) — 2/2 계약 일치.

### 4.2 30초 무입력 표류 (`drift_idle`, 기준 `reset s7`)
- `10초(seq 300)`: `0.0384 m`, `Δyaw -0.92°`, `body_y 0.9804`
- `20초(seq 600)`: `0.0762 m`, `Δyaw -1.85°`, `body_y 0.9879`
- `30초(seq 900)`: **`0.1139 m`** (최대 `0.1139 m`), **`Δyaw -2.87°`**, `body_y ∈ [0.9755, 0.9910]`, `occ=1` 스텝 **0/900**.
- *(참고: P5-U5 `p5cap_C_H128h16`는 30초 `0.273 m` / `yaw +13.1°`였음.)*

### 4.3 착석 유지 및 착석 중 밀림 (U5 대비 대폭 개선)
| 세션 | 점유 구간 (스텝 / 초) | 순수 유지 이동 `seq 74→pre_stand` (최대) | 정착 후 밀림 `seq 100→pre_stand` | `SitAnchor` 거리 (`seq 74` → `100` → `pre_stand`) | 착석 `body_y` 범위 | 종료 상태 (`end_occ`, `end_sit_dist`, `front_side`) |
|---|---|---|---|---|---|---|
| `sit_hold150` | `seq 74..234` (161 / 5.37 s; 순수 유지 151) | `0.1914 m` (`0.1914 m`) | **`0.0269 m`** | `0.1608 → 0.0044 → 0.0312 m` | `[0.6556, 0.6936]` | `occ=0`, `body_y=0.9790`, `0.187 m`, `front_side=1` |
| `keys_sit` | `seq 74..193` (120 / 4.00 s; 순수 유지 110) | `0.1825 m` (`0.1826 m`) | **`0.0178 m`** | `0.1608 → 0.0044 → 0.0221 m` | `[0.6556, 0.6936]` | `occ=0`, `body_y=0.9865`, `0.174 m`, `front_side=1` |
| `ref_nostand` | `seq 74..200` (127 / 4.23 s; 무기립) | `0.1886 m` (`0.1886 m`) | **`0.0232 m`** | `0.1598 → 0.0062 → 0.0293 m` | `[0.6555, 0.6930]` | `occ=1`, `body_y=0.6863` (종료까지 유지) |

- 첫 점유 시점(`seq 74`, `SittingDown` 도중)에서 `seq 100`(`SittingIdle` 진입)까지 약 `0.16 m` 이동은 의자 앵커로 정착하는 정상 착석 이동(`anchor_dist 0.161 m → 0.004 m`)이며, **정착 이후 124스텝(4.13초) 동안 추가 밀림은 `0.0269 m`**에 그쳤다(U5 `0.386 m` 대비 대폭 해소). 기립 후에도 의자 앞쪽(`front_side=1`, 거리 `0.174~0.187 m`)에 안정적으로 선다(`04_hold_150_seq224.png`, `05_hold_after_e_seq270.png`).

### 4.4 전 조작·달리기 후 접근 (`full`, 연결 #1·리셋·재연결)
- `idle (1..30)`: 변위 `0.0015 m`, 평균 `0.0023 m/s`, `Δyaw 0.00°`
- `walk (31..120)`: 변위 `1.7911 m` (경로 `1.8106 m`, `0.6035 m/s`, `Δyaw +0.16°`)
- `stop (121..165)`: 변위 `0.0319 m` (`0.0242 m/s`, `Δyaw -0.21°`)
- `A without W (166..195)`: 게이트 차단, 변위 `0.0033 m` (`Δyaw -0.26°`)
- `left (196..255)`: 경로 `1.2083 m` (`0.6042 m/s`, **`Δyaw -164.94°`**)
- `right (256..315)`: 경로 `1.2687 m` (`0.6344 m/s`, **`Δyaw +164.90°`**)
- `run (316..375)`: 변위 `4.6301 m` (**`2.3163 m/s`**, `Δyaw +0.25°`)
- `post_run_stop (376..420)`: 변위 `0.1243 m` (`0.0873 m/s`, `Δyaw +0.21°`)
- **달리기 후 접근 (`Approach(900)`, `seq 421..1351`)**: 시작 시 의자 거리 `5.7616 m` / 각도 `102.05°` → 최소 거리 `seq 815`에서 **`0.0651 m`** (`front_side=1`)까지 근접했으나 각도가 **`112.09° > 60°`**로 수락 조건 미충족, 종료 시(`seq 1351`) `0.6954 m` / `150.88°`로 900스텝 타임아웃(`any_sit_available=false`).
- **리셋·재연결**: `resets=3`, `connects=2`, `disconnects=1`, `segment_lengths=[1351, 15, 60]` — 리셋 및 의도적 연결 끊김 후 자동 재연결·전진 30스텝 정상 복구 확인.

---

## 5. 근거 파일 목록
- `results/realtime/p5u8/scene_audit.json`
- `results/realtime/p5u8/e5_analysis_summary.json`
- `results/realtime/p5u8/e5/server_stdout.log`
- `results/realtime/p5u8/e5/sessions/` (5개 세션의 `summary.json`, `steps.csv`, `events.csv`, `bounds.csv`, 세션 내 자동 캡처 PNG)
