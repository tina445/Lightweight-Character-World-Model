# Lightweight Character World Models via Structured Latent State Prediction

구조화된 3D 캐릭터 상태 공간(Unity Humanoid 113차원, 30 Hz)에서 행동 조건부 미래 상태를 예측하고, **Animator Controller 없이** VRM 1.0 아바타로 직접 렌더링하는 경량 캐릭터 World Model 프로젝트다.  
메타버스컴퓨팅 기말고사 대체 프로젝트(소비자용 단일 GPU: RTX 5060 8 GB).

- **실행·재현 상세 가이드 (환경·명령·Unity 씬·제외 파일·한계):** [docs/report/reproducibility_guide.md](docs/report/reproducibility_guide.md)
- **연구 명세:** [PROJECT_SPEC.md](PROJECT_SPEC.md) · **데이터 계약 (`v0.1`):** [docs/state_contract.md](docs/state_contract.md)
- **방법론·실험 기록:** [docs/methodology.md](docs/methodology.md) · [docs/experiment_notes.md](docs/experiment_notes.md)
- **에셋 출처·라이선스:** [docs/asset_sources.md](docs/asset_sources.md) · **참고 문헌:** [docs/references/README.md](docs/references/README.md)
- **보고서 초안·영상 자료:** [docs/report_draft.md](docs/report_draft.md) · [docs/report/video_shotlist.md](docs/report/video_shotlist.md)
- **진행 기록·작업 현황:** [DEVELOPMENT_LOG.md](DEVELOPMENT_LOG.md) · [docs/agents/TASK_BOARD.md](docs/agents/TASK_BOARD.md)

---

## 1. 핵심 설계와 현재 상태

> **현재 단계:** **Phase 5 보강 재학습(`P5-T3` `e5` 선정)·최종 `test` 1회 보고(`P5-T5`)·실시간 검증(`P5-U8` 자동 5세션·`P5-U9` 수동 단일 세션) 완료, Phase 6 논문 `v3` 및 재현 문서 정합화(`P6-D8`). 시연 영상은 미촬영(`video_shotlist.md` 8장면 116초 기준).**  
> 독립 검증 게이트 `P1-V1`, `P2-V1`, `P3-V1`, `P4-V1`, `P5-V1`, `P5-V2b`, `P5-V3b` 및 `P5-T3`/`P5-T5`/`P5-U8`/`P5-U9` 완료.  
> **연구 무결성 원칙:** Unity Teacher Animator는 학습 데이터 생성 전용이며, 추론·시각화·실시간 씬(`SimulationScene`, `InteractiveScene`)에서는 `Animator.runtimeAnimatorController = null`, `Animator.enabled = false`를 유지한다. 모든 학습·평가는 출처가 확인된 **CMU Graphics Lab MoCap** 기반 기록만 사용하며 Mixamo 원본·파생·혼합 기록은 제외한다.

### 검증 완료 결과 요약

| 단계 | 핵심 내용 및 검증 근거 | 주요 결과 경로 |
|---|---|---|
| **Phase 1** (`P1-V1` PASS) | CMU MoCap (`gbionics/cmu-fbx`, rev `d18e9d3d…`) 10원본 → 30 Hz Humanoid 12클립, 계약 `v0.1`(`humanpose` 113차원), Animator 비의존 Round-trip `G1` PASS(Hips `≤ 5.33e-7 m`, 본 회전 평균 `≤ 0.0479°`), 검증 배치 `p1t7_v3` 12/12 PASS | `docs/state_contract.md`, `results/roundtrip/p1t6b/p1t6b_summary.json`, `data/metadata/p1p2_p1t7_v3/` |
| **Phase 2** (`P2-V1` PASS) | 실내 환경(`CmuRoom`, `Chair2`/`Table1`) **300 에피소드 / 48,749 상태**(`p2_cmu_v1`, 300/300 PASS), 에피소드 단위 분할(`train` 240 / `val` 30 / `test` 30) 및 `train` 전용 정규화 | `data/metadata/p2_cmu_v1_preprocess.json`, `data/normalization/p2_cmu_v1.json` |
| **Phase 3** (`P3-V1` PASS) | 기본 `LatentWorldModel`(`120,113 params`) B(single-step) vs C(multi-step `h=8`) 본 학습 및 `test` 1회 평가(`h=60` root `0.5784` vs `2.0060 m`, `h=120` `0.7710` vs `2.0344 m`, Peak VRAM `105.2 MiB`) | [results/p3t1_test_table.md](results/p3t1_test_table.md), `results/metrics.csv`, `results/efficiency.csv` |
| **Phase 4** (`P4-V1` PASS) | `test` 56개 예측 JSON 내보내기(`python/export.py`), `SimulationScene.unity`(Animator 0) Playback·Comparison·Imagination 6분기 시각화 및 Unity FK Core 20 MPJPE(C 평균 World `841.53 mm`/Pelvis-Rel `31.78 mm` vs B `2513.07`/`93.34 mm`) | `results/roundtrip/p4_sim/README.md`, `results/roundtrip/p4_sim/fk_mpjpe_summary.csv` |
| **Phase 5-1** (`P5-V1` PASS, `val`) | 상대 루트 변화량·상대 앵커(`r_t`) 도입, Direct GRU `P5-A`(`138,804`) vs Latent `P5-B/C`(`130,676`): `h=60` root `0.584 → 0.052 m`, 분기 속도 Teacher 대비 `0.99~1.04`배 회복 | [results/p5/p5_val_table.md](results/p5/p5_val_table.md) |
| **Phase 5-2** (`P5-V2b` PASS, `val`) | C 확장 5종(`H256`/`H384`/`H512`/`H128h16`/`H128sitw`) 비교 → **`C H128h16`**(`130,676 params`, `horizon=16`) 선정(착석 중간 끊김 `0/10`, 무입력 자발 점유 `0`, 최소 표류 `0.770 m`, 기립 `9/9`, `h=60` root `0.0296 m`·yaw `0.41°`) | [results/p5cap/p5cap_val_table.md](results/p5cap/p5cap_val_table.md), `results/p5cap/long_analysis/long_analysis_compare.csv`, `results/p5cap/idle_probe/idle_probe_summary.csv` |
| **Phase 5 실시간·보강** (`P5-U4`/`D4`/`M5`/`M6`/`U5`/`U6`/`M7`/`V3b` PASS) | `H128h16` CPU 1스레드 실시간 5세션(3,045스텝) 자발 점유·해제 `0`·착석 150스텝(5.37s) 유지·기립 `+11`스텝·RTT 중앙 `2.0~2.2 ms`; 취약 동작 210건 보강(`p5_focus_v1`, 통합 480건·89,546 상태); 21채널 거리 센서 `FocusC`(`136,820 params`, 레이아웃 서브밀리미터 일치); 착석 표류 원인 규명(`P5-M7`) | `results/realtime/p5u5_H128h16/README.md`, `results/realtime/p5u6_layout_audit/README.md`, `results/p5m7_sit_drift/README.md`, `data/metadata/p5_focus_v1_preprocess.json` |
| **Phase 5-3 `val` 선정** (`P5-T3`) | 480건 보강셋(`p5_focus_v1`, `focusnorm`)에서 5ch `e5`(`130,676`, ep 45) vs 21ch `e21`(`136,820`, ep 46) 비교 → 둘 다 4조건 통과(자발 점유 0, 기립 9/9, `p2 val` 착석 0/0, 방향·속도 1/1), `focus val` `h=60` root 더 작은 **`e5` 최종 선정**(`0.01416` vs `0.01706 m`; `e21`은 골반·95근육·착석밀림 우세) | `results/p5focus/p5t3_selection.md`, `results/p5focus/p5t3_selection.json` |
| **최종 `test` 1회 보고** (`P5-T5`) | `p2_cmu_v1 test`(30건, 단일 시드, 착석 `n=10`, `val` 선정 `e5`와 보고 구분): **`e5`** `h=60` root `0.01315 m`·`h=120` `0.02872 m`·착석 IoU `1.000`(끊김 `0/10`)·CPU2 60f `23.34 ms`; **`e21`** `h=60/120` yaw(`0.319°/0.590°`)·공통 95근육(`0.00219/0.00222`)·`h=120` 골반(`0.767°`)·growth(`20.56`) 우세 | [results/test_final/test_final_results.md](results/test_final/test_final_results.md), `results/test_final/test_final_results.csv` |
| **선정 `e5` 실시간 검증** (`P5-U8`·`P5-U9`) | CPU 1스레드, Animator 0, 경계 OFF: **자동 5세션(`P5-U8`, 3,045스텝)** 자발 점유·해제 0·30초 표류 `0.114 m`·정착 후 밀림 `0.018~0.027 m`(`full` 달리기 후 자동 접근 900f 타임아웃); **수동 키보드 단일 세션(`P5-U9`, 5,174스텝)** RTT 중앙 `1.505 ms`·추론 `1.187 ms`·착석 수락 7 중 성공 4·각도 거절 별도 1·기립 `4/4`·최장 `51.5 s` 유지(`R` 미관찰, 종료시각·FPS 제외) | `results/realtime/p5u8/README.md`, `results/realtime/p5u9/README.md`, `results/realtime/p5u9/manual_session_analysis.json` |
| **보고서·영상 준비** (`P6-D8`·`P6-D7`) | IEEE 2단 Word 초안 **`v3`**(`v2` 보존, v3 구조도·흐름도 2종 + 정량 그림 7종), 마크다운 초안·재현 가이드 정합화 완료; 8장면 116초 시연 영상 편집안 확정(**미촬영**) | `docs/report/LCWM_state_based_world_model_draft_v3.docx`, `docs/report/figures/fig_*_v3.png`, `docs/report/video_shotlist.md` |

---

## 2. 저장소 구조

```text
TrainWorld/                     Unity 6000.3.11f1 프로젝트 (URP 17.3.0, Input System 1.19.0)
  Packages/com.vrmc.*           UniVRM 0.131.5 (embedded: gltf / univrm / vrm)
  Assets/Character/             character.vrm (VRM 1.0, 포함) · Mixamo FBX 8종 (git 제외)
  Assets/LCWM/                  프로젝트 C# 코드, CMU 12클립, 씬 3종 (Teacher/Simulation/Interactive)
  Assets/Furniture_ges1/        Unity Asset Store 방·가구 (EULA로 git 제외 — 재임포트 필요)
  Assets/Tables and Chairs/     Unity Asset Store 테이블·의자 (EULA로 git 제외 — 재임포트 필요)
python/                         전처리, 모델(P3/P5/FocusC), 학습, 평가, 내보내기, 실시간 TCP 서버
  configs/                      Phase 3·5 학습·평가 JSON 설정
  tools/                        계약 검증기, 배치 집계, 프로브, 보고서 그림, 단위 테스트
  environment.yml               Miniforge lcwm 환경 정의 (Python 3.13, torch 2.14.1+cu130, OpenBLAS)
data/
  metadata/  normalization/     스키마 메타, 허용 출처, 분할 설정, train 전용 정규화 통계 (git 포함)
  raw/       processed/         Unity 원시 JSON, 전처리 NPZ (대용량으로 git 제외)
checkpoints/                    실행별 config.json·summary.json (가중치 *.pt는 git 제외)
results/                        정량 비교표·CSV, 효율 측정, Unity FK·실시간 요약, IEEE 보고서 그림
docs/                           방법론, 실험 노트, 에셋 출처, 계약 v0.1, 참고 문헌, report/, agents/
```

---

## 3. 환경 요약 및 빠른 재현 절차

전체 단계별 명령(정적 대조 및 미실행 구분 포함)은 **[docs/report/reproducibility_guide.md](docs/report/reproducibility_guide.md)**를 따른다.

### 3.1 필수 소프트웨어

- **Unity:** `6000.3.11f1` (URP `17.3.0`, Input System `1.19.0`, embedded UniVRM `0.131.5`). Editor가 열려 있을 때 `-batchmode` 실행 금지.
- **Python:** Miniforge (`conda-forge`), `lcwm` 환경 (`Python 3.13.18`, `torch 2.14.1+cu130` [CUDA 13.0], `numpy 2.5.5`, `matplotlib 3.11.2`, OpenBLAS — `python/environment.yml`).
  - 검증된 수동 구축: `conda create -n lcwm -c conda-forge python=3.13 numpy matplotlib "libblas=*=*openblas" -y` 후 `pip install torch==2.14.1 --index-url https://download.pytorch.org/whl/cu130` (`[기실행 근거 있음 · 본 문서 미재실행]`).
  - `conda env create -f python/environment.yml` 클린 재생성은 `[미검증]`.
- **GPU (개발 기준):** NVIDIA GeForce RTX 5060 (8 GB VRAM, driver `610.88`).

### 3.2 Unity 씬 3종 요약

| 씬 (`TrainWorld/Assets/LCWM/Scenes/`) | 역할 | Animator Controller | 주요 메뉴 / 조작 |
|---|---|---|---|
| `TeacherScene.unity` | CMU → VRM 30 Hz 데이터 생성 전용 | 사용 (`TeacherController.controller`) | `LCWM/Setup/Build Teacher Scene`, `ActionSequenceGenerator`, `LCWM/P5 Focus/1~5` |
| `SimulationScene.unity` | 오프라인 예측 Playback · GT 비교 · 6분기 Imagination · FK MPJPE | **미사용 (`0`)** | `LCWM/Simulation/Build SimulationScene`, `Run P4 Evidence & FK MPJPE` · 키: `Space`, `←/→`, `Home`, 우클릭 드래그/휠 |
| `InteractiveScene.unity` | 로컬 TCP CPU 추론 서버(`127.0.0.1:18765`, `p5-live-1`) 실시간 조작 | **미사용 (`0`)** | `LCWM/Interactive/Play - Keyboard, Real Server` · 키: `W/A/D/Shift/E/R/B/F12`, 우클릭 드래그/휠 (`B` 통과 방지는 표시 전용·기본 OFF) |

### 3.3 핵심 명령 요약 (저장소 루트 기준, 정적 대조 완료)

아래 명령은 소스 코드와 정적으로 대조했으며, 본 문서 작성 시점에는 재실행하지 않았다(`$PY = C:\Users\user\miniforge3\envs\lcwm\python.exe`).

```powershell
# 1) 계약 v0.1 검증 및 전처리 [기실행 근거 있음 · 본 문서 미재실행]
& $PY python/tools/validate_recording.py data/raw/p2_cmu_v1 --require-eligible
& $PY python/preprocess.py --config data/metadata/p2_cmu_v1_split.json
& $PY python/preprocess_p5_focus.py --config data/metadata/p5_focus_v1_m5_config.json

# 2) 모델 학습 (Phase 3 B/C, Phase 5-1 A/B/C, Phase 5-2 선정 모델 H128h16) [기실행 근거 있음 · 본 문서 미재실행]
& $PY python/train.py --config python/configs/train_p3_base.json --kind C --stage full
& $PY python/train_p5.py --config python/configs/train_p5_base.json --kind C --stage full
& $PY python/train_p5_capacity.py --variant H128h16

# 3) 오프라인 평가 및 IEEE 보고서 그림 7종 재생성 [기실행 근거 있음 · 본 문서 미재실행]
& $PY python/evaluate_p5.py run --config python/configs/eval_p5cap_val.json --model p5:checkpoints/p5cap_C_H128h16_full_s0/best.pt --run-id p5cap_C_H128h16_full_s0 --name P5-C
& $PY python/evaluate_p5.py table --config python/configs/eval_p5cap_val.json
& $PY python/tools/make_report_figures.py --out results/figures/report

# 4) Phase 4 예측 JSON 내보내기 및 최종 선정 e5 실시간 CPU 1스레드 추론 서버 [기실행 근거 있음 · 본 문서 미재실행]
& $PY python/export.py --out results/prediction_sequences/p4 --models C,B
& $PY python/realtime_p5.py --checkpoint p5focus_C_H128h16e5_full_s0 --seed 8288 --threads 1
```

> `P5-T3` 보강 재학습·`val` 선정(`results/p5focus/p5t3_selection.md`), `P5-T5` 최종 `test` 1회 평가(`results/test_final/`), `P5-U8`/`P5-U9` 실시간 검증 및 14개 Python 단위·회귀 테스트 전체 목록은 [docs/report/reproducibility_guide.md](docs/report/reproducibility_guide.md) 4절을 참조한다.

---

## 4. 에셋 취득 조건, 크레딧 및 공개 제외 파일

상세 출처·해시·약관 원문 대조는 [docs/asset_sources.md](docs/asset_sources.md), 전체 `.gitignore` 대조표는 [docs/report/reproducibility_guide.md](docs/report/reproducibility_guide.md) 6절에 정리되어 있다.

| 구분 | 에셋 / 패키지 | 출처 및 라이선스 | 공개 저장소 처리 |
|---|---|---|---|
| VRM 아바타 | `TrainWorld/Assets/Character/character.vrm` | 작성자 `tina`(저장소 소유자 본인, VRoid Studio 2.17.1) · [VRM Public License 1.0](https://vrm.dev/licenses/1.0/) (`creditNotation: required`) | **포함** (작성자 허용; 제3자 재배포·수정 금지 조건 유지) |
| 모션 (채택) | CMU FBX (`gbionics/cmu-fbx`, rev `d18e9d3d14c08318eaa6c0602a6ead7fac40e58c`; 10원본 → 12클립) | [CMU Graphics Lab MoCap](https://mocap.cs.cmu.edu/) → cgspeed BVH → RancidMilk `Anims_Only FBX` → HF [`gbionics/cmu-fbx`](https://huggingface.co/datasets/gbionics/cmu-fbx) | **유일 학습·평가 모션 출처.** 연구·상업 제품 포함 및 수정·재배포 무료, **변환본 포함 데이터 자체 직접 재판매 금지**, 출처·`NSF EIA-0196217` 사사 필수 |
| 모션 (제외) | `TrainWorld/Assets/Character/Y Bot@*.fbx` (8종 + `.meta` 8개) | Adobe Mixamo ([Adobe Terms](https://www.adobe.com/legal/terms.html) 제17조(C)·18.1조, Community FAQ) | **제외** (`.gitignore` 16개 경로) · **학습·평가·시연 전면 제외** |
| 방·가구 | `TrainWorld/Assets/Furniture_ges1/` | [Pack Gesta Furniture #1](https://assetstore.unity.com/packages/3d/props/furniture/pack-gesta-furniture-1-28237) (id `28237`, `Gesta2`, v`1.1`) · Asset Store Standard EULA | **제외** (`.gitignore`) — 복제 후 Asset Store 재임포트 필요 |
| 테이블·의자 | `TrainWorld/Assets/Tables and Chairs/` | [3D Game Asset - Table & Chair Sets](https://assetstore.unity.com/packages/3d/props/3d-game-asset-table-chair-sets-199726) (id `199726`, `Eight Corners`, v`1.0.0`) · Asset Store Standard EULA | **제외** (`.gitignore`) — 복제 후 Asset Store 재임포트 필요 |
| VRM 로더 | UniVRM `0.131.5` (`TrainWorld/Packages/com.vrmc.*`) | VRM Consortium / ousttrue · MIT License | **포함** (embedded) |

### CMU MoCap 필수 사사 (Acknowledgements)
> "The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217."

### 공개 저장소 제외 파일 요약 (`.gitignore`)
- **라이선스·약관 제외:** Asset Store 패키지 2종(`Furniture_ges1/`, `Tables and Chairs/` + `.meta`), Mixamo FBX 8종(+ `.meta`), 참고 문헌 원문 PDF(`docs/references/pdf/`).
- **대용량·재생성 산출물 제외:** `data/raw/*`, `data/processed/*`, `checkpoints/**/*.{pt,pth,ckpt}`, `results/prediction_sequences/*`, `results/roundtrip/**`의 원시 캡처·프레임 CSV(요약 JSON/CSV·README·verification report는 포함), 원시 로그·실시간 세션 덤프(`results/**/logs/`, `results/{p5/interactive,realtime}/**/sessions/`), Unity 생성물(`TrainWorld/Library`, `Temp`, `Logs`, `UserSettings` 등).

---

## 5. 주요 한계 및 미검증 범위

1. **평가 이력·단일 시드·미실행 범위:** `p2_cmu_v1 test`(시드 `7200~7229`)는 과거 Phase 3 정량 평가와 Phase 4 시각화·FK MPJPE에 사용된 이력이 있어 완전 미접촉 평가가 아니다. 모든 학습은 `seed=0` 단일 시드이며 `test` 착석 사건은 `n=10`이다. 예약 시드 `7230~7299`는 미생성, Phase 5 Unity FK MPJPE와 `conda env create -f python/environment.yml` 클린 재생성은 `[미검증]`이다.
2. **잠재 압축 경량화 미입증 및 `e5`/`e21` 트레이드오프:** `P5-A`(`138,804`)와 `P5-C`(`130,676`) 크기 차 6%·지연 A 우세로 잠재 압축 자체의 경량화 이점은 입증되지 않았다. 최종 비교에서도 `val` 선정 `e5`는 루트 위치·속도에서 우세한 반면 `e21`은 `yaw`·공통 95근육 MAE·`h=120` 골반·장기 성장비·착석 밀림에서 우세하다. 정규화 그룹(`focusnorm`/`p2norm`) 간 근육 비교는 공통 95채널만 사용하며, 반응성 지연은 보행 중 직진/정지 `4f`와 정지 출발 `e5 7f`를 구분한다. AnimeGamer 및 State World Models와 정량적 품질 우위를 주장하지 않는다.
3. **효율 측정 조건 한계:** 최종 `test` 효율은 CPU 2스레드 및 **Unity Editor 3개 동시 실행 상태**(직전 GPU `3%`, `2,510/8,151 MiB`) 참고치이며, Python 추론 지연에는 Unity 렌더링 FPS가 포함되지 않는다(`P3-V1` 재측정 10~20% 변동).
4. **실시간·환경·미디어 한계:** 선정 `e5`의 실시간 검증은 자동 5세션(`P5-U8`, `full` 달리기 후 자동 접근 900f 타임아웃)과 수동 단일 세션(`P5-U9`, `5,174`스텝, 착석 수락 7 중 성공 4·게이트 각도 거절 별도 1·기립 `4/4`, `R` 미관찰, `summary.json` 종료시각·FPS 무효 제외)을 분리 보고한다(원인 추정 단정 금지). `p2_cmu_v1`은 의자 활성·높이 `0.4807 m` 고정이며 Teacher에 강체 물리 충돌이 없다(`InteractiveRoomBounds`는 표시 전용·기본 OFF). 기존 `p4_sim/seq_*`(`1280×720`, 3~13장)는 참고 스틸이며 8장면 116초 시연 영상은 **미촬영**(1080p OBS 예정, [docs/report/video_shotlist.md](docs/report/video_shotlist.md))이다.

---

## 6. 멀티 에이전트 협업 및 라이선스

본 저장소는 역할별 에이전트 정의(`.claude/agents/`)와 협업 규칙([docs/agents/collaboration.md](docs/agents/collaboration.md))에 따라 관리되며, 프로젝트 코드 라이선스는 [LICENSE](LICENSE)(MIT License)를 따른다(단, 외부 에셋·모션·VRM은 4절 및 [docs/asset_sources.md](docs/asset_sources.md)의 개별 조건 적용).
