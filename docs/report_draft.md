# 구조화 잠재 상태 예측을 통한 경량 캐릭터 상태 기반 월드 모델
*(Lightweight Character State-Based World Models via Structured Latent State Prediction)*

> **작성 기준 (2026-12-18 사용자 지시): IEEE 양식 참고.** 최종 보고서(Phase 6)는 IEEE 논문 양식(IEEEtran 관례: Abstract·Index Terms, 로마숫자 절 번호 `I.`–`V.`·영문 대문자 하위 절 `A.`–`I.`, 표 상단 `TABLE I.` 캡션, 그림 하단 `Fig. 1.` 캡션, 번호식 `[1]` 인용 및 IEEE References 형식)을 참고해 작성하며, `PROJECT_SPEC.md` 0.10의 5장 구조(Introduction, Related Work, Methodology, Experiments and Results, Conclusion and Future Work)를 유지한다.
>
> **문서 상태 (`P6-D8` v3 동기화 · Phase 전환 아님):** 본 문서는 2026-12-18 기준 편집 가능 IEEE 2단 Word 초안 `v3`([`docs/report/LCWM_state_based_world_model_draft_v3.docx`](report/LCWM_state_based_world_model_draft_v3.docx); `v2` 원본 보존)과 동기화된 마크다운 보고서다. **Phase 1~4, Phase 5-1/5-2, 보강 재학습 `P5-T3`(`val` 선정 `e5`), 최종 `test` 1회 보고(`P5-T5`), 실시간 자동(`P5-U8`)·수동(`P5-U9`) 검증 결과 및 그림 9종(v3 구조도·흐름도 2종 + 정량 그림 7종)**을 모두 근거 경로와 함께 반영했다. 시연 영상(8장면 116초)은 미촬영 상태이며 링크만 `[TODO]`로 남긴다.

- 메타버스컴퓨팅 기말고사 대체 프로젝트 보고서 초안 (`v3` 동기화)
- 시연 영상 링크: `[TODO: 8장면 116초 1080p OBS 촬영·편집 후 YouTube URL 기입]`
- 기준 명세: `PROJECT_SPEC.md` (0.10 보고서 5단계 구조), `docs/state_contract.md` (`schema_version: 0.1`), `docs/methodology.md`, `docs/experiment_notes.md`, `docs/asset_sources.md`, `docs/report/LCWM_state_based_world_model_draft_v3.docx`

---

## Abstract

대규모 픽셀 비디오 생성 기반 캐릭터 World Model은 고사양 다중 GPU를 요구하며 3D 엔진에서의 관절 제어·자유 시점 관찰·모션 재사용이 어렵다. 본 연구는 픽셀 예측 대신 명시적 3D 구조화 상태의 진화를 학습하는 **상태 기반 월드 모델(State-Based World Model)** 관점을 채택하여, Unity Humanoid 113차원 구조화 상태(30 Hz), 5차원 행동, 5차원 의자 환경 조건(및 21차원 정적 거리 센서 대조)을 결합한 경량 잠재 전이 모델을 소비자용 단일 GPU(RTX 5060 8 GB)에서 학습·검증하고 **Animator Controller 없이** VRM 1.0 아바타로 직접 3D 재현한다. CMU Graphics Lab MoCap 기반 300개 실내 에피소드(48,749 상태)에서 120,113 파라미터 기본 모델의 `test` 평가 결과, multi-step rollout(`P3-C`)은 single-step(`P3-B`) 대비 1~4초 장기 오차와 `test` 고정 6창 Unity FK Core 20 MPJPE(`841.53 mm` vs `2,513.07 mm`)를 크게 낮췄다. 이어 상대 루트 변화량·상대 앵커·`horizon=16` 확장과 취약 동작 210건 보강(통합 480건, 89,546 상태)을 거쳐 5채널 `e5`(`130,676`)와 21채널 `e21`(`136,820`)을 비교한 결과, 사전 고정 `val` 규칙에서 두 변형 모두 4개 안정성 조건을 통과하고 `h=60` 루트 오차가 더 작은 **`e5`(`0.01416 m` vs `0.01706 m`)가 최종 선정**되었다. 별도로 수행한 최종 `test` 1회 보고(`p2_cmu_v1` 30에피소드, 단일 시드, 착석 `n=10`)에서 `e5`는 `h=60` 루트 `0.01315 m`·`h=120` `0.02872 m`·착석 IoU `1.000`(끊김 `0/10`)·CPU 2스레드 60f `23.34 ms`를 달성했고, `e21`은 `h=60/120` yaw(`0.319°/0.590°`), 공통 95근육 MAE(`0.00219/0.00222`), `h=120` 골반(`0.767°`), `root growth`(`20.56`)에서 우세했다. 선정 `e5`의 실시간 CPU 1스레드 검증에서는 자동 5세션(`3,045`스텝, 자발 점유·해제 `0`, 30초 표류 `0.114 m`; 달리기 후 자동 접근 1회 타임아웃)과 사용자 수동 키보드 단일 세션(`5,174`스텝, RTT 중앙 `1.505 ms`, 추론 `1.187 ms`, 착석 수락 7건 중 성공 4·각도 거절 별도 1, 기립 `4/4`, 최장 `51.5 s` 유지, `R` 미관찰)을 분리 검증했다.

**Index Terms—** State-Based World Model, Character World Model, Structured Latent State Prediction, Autoregressive Rollout, Humanoid Motion, VRM, Unity.

---

## I. Introduction

최근 게임·가상현실·메타버스 분야에서 이전 세계 상태와 사용자 행동을 입력받아 다음 세계 상태를 생성하는 **World Model** 연구가 활발하다. 대표적으로 AnimeGamer [1]는 멀티모달 LLM과 확산 비디오 디코더를 결합해 자연어 지시에 따른 애니메이션 캐릭터 영상과 게임 상태를 예측했다. 그러나 대규모 픽셀 비디오 생성 기반 World Model은 소비자용 단일 GPU(8 GB VRAM) 환경에서 학습·반복 추론하기 어렵고(공식 GitHub README 저 VRAM 데모 기준 24 GB 이상 GPU 2장, 단일 GPU 60 GB 이상 요구 [2]), 출력이 2D 픽셀 영상으로 고정되어 3D 엔진에서 자유 시점 관찰·관절 단위 제어·모션 데이터 재사용을 수행하기 어렵다. 한편 최근에는 픽셀 렌더링과 상태 진화를 분리하여 명시적 상태를 결과 결정의 주체로 두려는 상태 기반(state-based) world model 흐름도 제기되고 있다 [3].

본 연구는 영상 생성 모델의 가중치를 양자화·증류하지 않고, **"행동 조건부 미래 상태 예측"이라는 설계 사상을 3D 구조화 캐릭터 상태 공간으로 재해석**한다. Unity Humanoid Teacher 환경에서 생성한 30 Hz 구조화 상태 시퀀스(루트 위치·속도·방향, 골반 자세, Humanoid 근육 95채널, 의자 점유 상태)를 입력으로 받아, 소형 신경망(파라미터 12만~14만, 8 GB 소비자용 RTX 5060 단일 GPU에서 학습 가능)이 행동·환경 조건에 따른 미래 상태를 자기회귀(autoregressive)로 예측하고, Unity의 VRM 1.0 아바타(`character.vrm`)가 이를 **Animator Controller 없이** 직접 3D 렌더링하는 파이프라인을 구축·검증한다.

본 연구에서 검증하는 핵심 연구 질문은 다음과 같다 (`PROJECT_SPEC.md` 0.2):
1. 구조화된 3D 캐릭터 상태 공간에서 소비자용 단일 GPU(RTX 5060 8 GB)로 학습·추론 가능한 행동 조건부 World Model을 구현할 수 있는가?
2. Autoencoder 기반 잠재 공간 압축(모델 B/C)이 직접 상태 예측(모델 A) 대비 모델 크기·추론 비용·정확도에 어떤 영향을 미치는가?
3. Multi-step rollout 학습(모델 C, `horizon=8` 및 `horizon=16`)과 상대 루트 변화량 표현이 장기 자기회귀 예측의 오차 누적과 행동 반응성을 얼마나 개선하는가?
4. 의자 앵커 및 정적 실내 장애물 조건을 입력해 같은 명령에서도 환경에 따른 상태 전이(착석·기립·정지 유지)를 학습하고, VRM 아바타로 자유 시점 렌더링·미래 분기 시각화·실시간 상호작용이 가능한가?

**핵심 무결성 제약:** Unity Teacher Animator는 오직 학습 데이터 생성 전용으로만 사용한다. 추론·시각화·실시간 경로(`SimulationScene.unity`, `InteractiveScene.unity`)에서는 `Animator.runtimeAnimatorController = null`, `Animator.enabled = false` 상태를 유지하며, 사전 제작 클립 재생이나 규칙 기반 이동으로 모델 출력을 대체하지 않는다. 또한 본 연구는 Unity Teacher가 생성한 데이터로 학습하므로 범용 영상 생성, 새로운 인간 동작 창조, 실제 물리 동역학 일반화를 입증하려는 연구가 아니며, AnimeGamer와 동일 조건 정량 비교를 수행하지 않으므로 정량적 품질 우위를 주장하지 않는다.

---

## II. Related Work

본 절은 원문 PDF 대조 완료본(`docs/references/animegamer.md`, `docs/references/mvae_2103.14274.md`)과 프로젝트 페이지·arXiv 초록 확인본(`docs/references/state_world_models_2610.26811.md`)에 근거하며 IEEE 번호식 인용(본문 첫 인용 순)을 따른다.

### A. 영상 생성형 캐릭터 World Model: AnimeGamer
AnimeGamer [1]는 자연어 지시에 따라 애니메이션 캐릭터의 동적 애니메이션 샷(비디오 클립)과 캐릭터 상태(stamina, social, entertainment)를 예측하는 멀티모달 World Model을 제안했다 (Section 1, 3.1, p. 1–3). CLIP·T5 특징을 결합한 행동 인지 멀티모달 표현(`E_a`)을 `Mistral-7B` 기반 MLLM이 예측하고(`N = 226` 연속 샷 표현 및 이산 상태·Memflow optical flow 5단계 motion scope 토큰, Appendix A p. 10), `CogVideoX-2B` 기반 확산 비디오 디코더(`D_a`, LoRA rank 64, Appendix C.1 p. 11)가 픽셀 영상으로 복원한다 (Section 3.2, p. 4–5).

애니메이션 영화 10편에서 추출한 약 20,000개 클립(16프레임, 480×720)과 2,000라운드 벤치마크에서 `CLIP-I` 0.8132, `DreamSim` 0.7403, `GPT-4V` 종합 8.36, 추론 시간 24 s/turn을 보고했다 (Table 1–2, p. 6) [1]. 그러나 공식 저장소 README 기준 저 VRAM 데모에도 GPU 2장(각 24 GB 이상), 단일 GPU 60 GB 이상의 VRAM이 필요하며 [2], 저자들도 닫힌 도메인 설정과 미학습 캐릭터 일반화를 한계로 지적했다 (Section 5, p. 9) [1]. 또한 픽셀 출력 특성상 3D 엔진 내 관절 조작·자유 시점 렌더링·모션 재사용이 직접 불가능하다. 본 연구는 AnimeGamer [1], [2]와 구조·요구 자원 관점에서만 대비하며 **정량적 품질 우위를 주장하지 않는다.**

### B. 상태 기반 World Model: State World Models
픽셀 생성과 상태 진화를 분리하고 명시적 상태를 결과 결정의 주체로 두는 흐름의 사례로 State World Models [3] (동료 심사 전 preprint)가 있다. 이 연구는 기존 영상 기반 world model이 한 장의 이미지에서 행동 조건부 영상을 생성하지만 화면에 보이지 않는 숨은 상태에 따라 결과가 달라지는 규칙을 일관되게 지키지 못한다고 지적한다 [3]. 이를 위해 제안된 `Stateful Harness`는 명시적 의미 상태(원소 모드, 체력, 퀘스트 진행 등의 숨은 변수 장부)와 코드로 작성된 결정적 규칙이 매 턴 행동 결과를 먼저 확정하고, 고정된(학습하지 않은) 영상 생성 모델은 확정된 결과를 픽셀로 렌더링만 하며, 편집 가능한 3D 장면이 배치와 카메라를 안내하는 추론 시 오케스트레이션 구조다(별도의 학습된 동역학 모델 없음) [3]. 같은 첫 프레임과 행동에 서로 다른 숨은 상태를 둔 50쌍의 `WorldState-Bench`에서, 규칙만 프롬프트로 제공한 경우 11개 백엔드 중 최고 `32%`에 그친 반면 전체 하네스는 `92%`(`PairFollow`)를 보고했으며, 저자 스스로 렌더링 충실도와 장기 지속성을 미해결 과제로 남겼다 [3]. 또한 해당 연구는 텍스트 행동으로만 캐릭터를 조작하며 캐릭터 모션·휴머노이드 자세·골격 제어는 다루지 않는다 [3].

본 연구는 화면(픽셀)이 아니라 **명시적 상태**를 예측·유지의 단위로 삼고 상태 진화와 렌더링을 분리한다는 점에서 [3]과 문제의식을 공유한다. 반면 [3]이 의미 상태·수작업 결정적 규칙·고정 영상 생성 모델을 조합하는 데 비해, 본 연구는 구조화된 휴머노이드 상태(113차원: root, 몸 자세, 근육, 의자 점유)의 연속 전이를 **학습된 경량 잠재 모델(GRU)**로 직접 예측하고 Unity에서 Animator Controller 없이 3D VRM 아바타로 재생한다는 점에서 구별된다. 두 연구는 문제 설정과 평가 과제가 다르므로 정량 우위나 직접 비교를 주장하지 않는다.

### C. 자기회귀 잠재 포즈 모델: Motion VAEs (MVAE)
Motion VAEs(MVAE) [5]는 30 Hz 모션캡처 데이터(30,129프레임, Fig. 3 p. 5)로부터 현재 포즈를 조건으로 다음 포즈 분포를 예측하는 **1차 자기회귀 조건부 VAE**를 제안했다 (Section 3, p. 3–4). 지면 투영 root 선·각속도와 캐릭터 로컬 관절 위치·속도·6D 방향을 z-score 정규화해 3층 FFN 인코더(잠재 32차원)와 6-expert Mixture-of-Experts 디코더(`β = 0.2`)로 학습하고, 실행 시 PPO 강화학습 정책이 잠재 `z`를 제어한다 (Section 3.1–3.4, 5, p. 4–7) [5].

MVAE [5]는 표준 지도 학습 자기회귀 모델의 오차 누적을 억제하기 위해 rollout 길이 `L = 8`의 **Scheduled Sampling**을 도입했으며(Section 3.4, Fig. 4, p. 5), 단일 디코더의 평균 포즈 붕괴(Section 7.2, p. 10)와 RL 우회전 편향·좁은 공간 탐색 난점(Section 7.5–7.6, p. 11)을 분석했다. 본 연구는 MVAE [5]의 30 Hz 포즈 표현·6D 회전·z-score 정규화·`L = 8` 다단계 rollout 사상을 참고하되, RL 제어 대신 명시적 사용자 행동 벡터(`a_t`)와 환경 조건(`c_t`)을 입력받는 **결정론적 GRU World Model**을 구성해 단일 모델에서 행동 조건부 미래 분기와 실시간 조작을 직접 수행한다.

---

## III. Methodology

### A. 전체 시스템 아키텍처
본 시스템은 (1) Unity Teacher 데이터 생성, (2) Python/PyTorch World Model 학습·평가·추론, (3) Unity Simulation 및 Interactive VRM 렌더링의 3단계로 분리되며, Unity와 Python은 단일 데이터 계약(`docs/state_contract.md`, `schema_version: 0.1`)과 로컬 TCP 프로토콜(`p5-live-1`)로만 통신한다(Fig. 1).

![Fig. 1. 상태 기반 경량 캐릭터 월드 모델의 종단간 데이터 흐름 및 연구 무결성 경계](report/figures/fig_dataflow_pipeline_v3.png)

*Fig. 1. 상태 기반 경량 캐릭터 월드 모델의 종단간 데이터 흐름 및 연구 무결성 경계(계약 `v0.1`, 30 Hz; 최신 선정 `e5`·최종 `test`·실시간 검증 반영).* (`docs/report/figures/fig_dataflow_pipeline_v3.{png,svg}`)

### B. Teacher 환경, 모션 출처 및 상태 계약 (`schema_version: 0.1`)
- **캐릭터 및 환경:** VRM 1.0 아바타 [4] `TrainWorld/Assets/Character/character.vrm` (VRoid Studio 2.17.1, VRM Public License 1.0 [7], 54/55 Humanoid 본 매핑[`Jaw` 누락], `HumanTrait.MuscleCount = 95`, `humanScale = 0.861705`, UniVRM 0.131.5 [6] URP MToon10 20개 머티리얼 고정)과 실내 방(`Furniture_ges1` URP/Lit 복사본, `Chair2` 배율 `0.6661`·`SitAnchor`, `Table1` 배율 `0.78`)을 사용한다. VRM을 FBX로 변환하거나 메시·본을 수정하지 않으며, Spring Bone(237 joint)은 렌더링 효과로만 두고 모델 성과에 포함하지 않는다.
- **모션 출처 결정 (CMU 단독 채택, Mixamo 제외):** 초기 Wave 1에서 Mixamo FBX 8종을 조사했으나, [Adobe General Terms of Use](https://www.adobe.com/legal/terms.html) 제17조(C)·18.1조(영문 기준) 및 Adobe Community FAQ에 따라 파생 데이터의 직간접 ML 학습·테스트 및 원본 재배포가 제한되므로 루트 `.gitignore`에서 16개 경로를 제외하고 **모든 학습·평가·시연에서 제외**했다. 대체 출처로 **CMU Graphics Lab MoCap [8] (`gbionics/cmu-fbx` [9], rev `d18e9d3d14c08318eaa6c0602a6ead7fac40e58c`, 10개 원본 → 12개 30 Hz 클립)**을 채택하고 13개 확보본의 HF LFS SHA-256 일치(`sha256_vs_hf.txt`)를 확인했다 (`docs/asset_sources.md`).
- **상태·행동 계약 (`docs/state_contract.md` v0.1):** 고정 30 Hz(`Time.captureDeltaTime = 1/30`, 실측 최대 편차 `< 1.739e-9 s`), `Vrm10Instance.LateUpdate` 이후 `StateRecorder.LateUpdate`(실행 순서 32000)에서 최종 자세를 기록하며, `states[t]` → 수락된 `actions[t]` → `states[t+1]`(`T`개 행동, `T+1`개 상태) 정렬을 강제한다. 착석 수락 조건은 `0.7 m / 60°` + 좌석 지지·전방 접근·장애물 검사이며, 수락된 `sit` 기준 점유 시작 `+27`스텝, `SittingIdle` 진입 `+53`스텝, 수락된 `stand` 기준 해제 `+11`스텝을 관측했다.

### C. 데이터셋 수집 및 전처리 (`p2_cmu_v1` 및 `p5_focus_v1`)
모든 에피소드는 `python/tools/validate_recording.py --require-eligible`로 형식·출처(R8)·시간·쿼터니언·속도 규칙을 검증한다(TABLE I).

**TABLE I.** 데이터셋 수집 및 전처리 분할 요약 (`p1t7_v3`, `p2_cmu_v1`, `p5_focus_v1`).

| 데이터셋 | 목적 | 총 에피소드 / 상태 | `train` | `val` | `test` | 비고 / 근거 |
|---|---|---:|---|---|---|--|
| `p1t7_v3` (Phase 1) | 파이프라인 검증 배치 | 12 / 1,759 | — | — | — | 시드 `7101~7112`, 12/12 PASS (`data/metadata/p1p2_p1t7_v3/`) |
| `p2_cmu_v1` (Phase 2) | 본 학습·비교 기준 데이터셋 | 300 / 48,749 | 240건 / 38,898상태 (`8100~8339`) | 30건 / 4,928상태 (`8400~8429`) | 30건 / 4,923상태 (`7200~7229`) | 300/300 PASS, `P2-V1` V1~V10 PASS (`data/metadata/p2_cmu_v1_preprocess.json`) |
| `p5_focus_v1` (Phase 5) | 취약 동작 7종 보강 통합셋 | 480 / 89,546 | 428건 / 79,960상태 (`240+188`) | 52건 / 9,586상태 (`30+22`) | **미포함** (`test` 미접근) | 신규 210건(45,720상태, 210/210 PASS) + 기존 270건, 480건 전원 OBB·내벽 레이아웃 보유 (`P5-U4`/`P5-D4`) |

- **벡터 인코딩 (`s` 113 / `c` 5 / `a` 5):** `s`(113) = `root_position`(3, world m) + `root_velocity`(3, world m/s) + `root_yaw` sin/cos(2) + `body_position`(3, root-local/`human_scale`) + `body_rotation_6d`(6, 회전 행렬 앞 2열, Gram-Schmidt 역변환) + `muscles`(95) + `chair_occupied`(1, 이진). `c`(5) = `sit_anchor_position`(3) + `sit_anchor_yaw` sin/cos(2). `a`(5) = 수락된 `moveForward`, `turn`, `run`, `sit`, `stand`. `debug` 필드는 읽지 않는다.
- **정규화 및 누설 방지:** 평균·표준편차는 오직 `train` 분할에서만 산출하고(`chair_occupied`는 `0/1` 유지, `a`는 비정규화, `std < 1e-6` 상수 채널 `state` 54개·`env` 1개는 `std=1.0` 고정), float32 역변환 최대 회전 오차는 `2.96e-6°`다. `p5_focus_v1`은 `long_idle`(180~300f), `chair_front_no_sit`, `sit_early_stand`(Δ53~60 60건), `sit_varied_long`(Δ61~180 50건), `sit_repeat`, `loco_repeat`, `obstacle_stop` 7개 시나리오 210건을 보강하며, 평가 예약 시드 `7200~7299` 중 `7230~7299`는 미생성 예약 상태다.

### D. World Model 아키텍처 진화 (Phase 3 → Phase 5)
모든 자기회귀 rollout은 `context = 8` 프레임(`s_0..s_7`)만 Encoder/초기화에 입력하고, 이후 스텝에서는 **미래 Ground Truth를 일절 입력하지 않는다** (미래 GT NaN/난수 치환 시 출력 비트 동일 검증 완료). 내부 구조도는 Fig. 2에, 모델별 파라미터 구성은 TABLE II에 정리한다.

![Fig. 2. 상태 기반 경량 캐릭터 월드 모델 내부 구조도](report/figures/fig_world_model_architecture_v3.png)

*Fig. 2. 상태 기반 경량 캐릭터 월드 모델 내부 구조도(`LatentDeltaModel` / `FocusC`, 30 Hz; 최신 `e5` 최종 선정·`FocusC e21` 21채널 대조 반영).* (`docs/report/figures/fig_world_model_architecture_v3.{png,svg}`)

**TABLE II.** World Model 아키텍처 진화 및 파라미터 비교 (Phase 3 → Phase 5).

| 세대 / 모델 | 파일 | 핵심 구조 | 환경 입력 `c` | 손실 구성 | 파라미터 수 | 비고 |
|---|---|---|---|---|---:|---|
| P3-B (Single-step) | `python/model.py` | MLP Enc(`113→128→64→32`) + GRU(`128`) + Proj(`32`) + Dec(`32→64→128→113`) | 5ch (앵커) | `L_recon + L_single` | 120,113 | 절대 world root 직접 복원 |
| P3-C (Multi-step) | `python/model.py` | P3-B와 동일 | 5ch (앵커) | `+ L_multi (h=8)` | 120,113 | P3·P4 주 모델 |
| P5-A (Direct GRU) | `python/model_p5.py` | 상태 직접 입력 GRU(`128`) + 공통 상대 이동 헤드(`MLP→3`) | 5ch + `r_t`(4ch) | `L_single + L_delta` | 138,804 | 압축 없음, 착석 확률 되먹임 |
| P5-B / P5-C | `python/model_p5.py` | P3 구조 + 상대 앵커 `r_t`(4ch) + 공통 상대 이동 헤드 `(dx, dz, dyaw)` 누적 | 5ch + `r_t`(4ch) | B: `recon+single+delta`, C: `+multi(h=8)` | 130,676 | `h=1` 튐 해소, 반응성 개선 |
| P5-C `p5cap H128h16` | `python/model_p5.py` | P5-C와 동일 구조 (`p2_cmu_v1`) | 5ch + `r_t`(4ch) | C + `multi(h=16)` | 130,676 | `P5-T2` 1차 확장 선정 |
| **`e5 H128h16` (최종 선정)** | `python/model_p5.py` | `LatentDeltaModel` (`p5_focus_v1`, `focusnorm`) | 5ch + `r_t`(4ch) | C + **`multi(h=16)`** | **130,676** | `P5-T3` `val` 프로토콜 최종 선정 (best ep 45) |
| `FocusC e21` (21ch 대조) | `python/model_p5_focus.py` | `LatentDeltaModel` + 매 스텝 예측 `(pos, yaw)` 기반 16방향 거리 센서 | **21ch** (5 앵커 + 16 레이) | `H128h16`와 동일 | 136,820 | `P5-T3` 대조 완료 (best ep 46, yaw·95근육·밀림 우세) |

- **상대 루트 변화량 및 상대 앵커 (`P5-M1`):** P3/P4에서 32차원 잠재 병목으로 절대 world root를 복원할 때 `h=1` 점프가 발생함에 따라, Phase 5에서는 현재 누적 자세 기준 상대 이동량 `(dx, dz, dyaw)`를 전용 MLP 헤드(`[h_(t+1), a_t, r_t] → 64 → 3`)로 예측·적분하고, 현재 자세 기준 의자 앵커의 로컬 위치·상대 yaw `r_t`(4차원)를 GRU에 입력했다.
- **21채널 정적 장애물 거리 센서 (`P5-M5`):** `FocusC`는 정적 방 내벽(`[-5.752563, -5.782439, 5.711513, 5.782439]`)과 목표 의자 제외 정적 가구 OBB를 packed 텐서 `[N, 9+6*M]`으로 전달받아, 매 스텝 예측 `(pos, yaw)`에서 시계방향 `22.5°` 간격 16방향 거리(`[0, 5] m` 클램프 후 `/5` 정규화)를 재계산해 5채널 앵커와 결합한다(CPU 회귀 14/14 PASS, 1 mm 레이 마칭 대비 최대 오차 `0.00099 m`).

### E. 평가 프로토콜 및 Unity Simulation/Interactive 환경
- **오프라인 정량 평가 (`p3e1-v1`, `p5e1-v1`):** 고정 윈도우 manifest(`val` 324 / `test` 326, `context=8`, 시작 0·간격 15)에서 `h = 1, 15, 30, 60, 120` 프레임의 root 위치(m), yaw(°), active/전체 muscle MAE, 골반 world 회전(°), `chair_acc`/`chair_bal_acc`를 역정규화 공간에서 산출한다. Phase 5 `p5e1-v1`에서는 GT 미사용 분기 반응성 프로브(`walk` 48 / `idle` 60 시작점, `stop`/`straight`/`run`/`turn_left`/`turn_right`, train Teacher 기준 속도·각속도 대비 비율), 에피소드 전체 장기 성장비, `val` 착석 10건 IoU, `p5_idle_probe.py`(900스텝 무입력 표류·자발 점유·기립 해제)를 추가했다.
- **Unity FK MPJPE 및 시각화 (`SimulationScene.unity`):** `P4-X1`이 내보낸 계약 0.1 예측 JSON(`results/prediction_sequences/p4/`, 56파일)을 `VRMPoseRenderer`(`HumanPoseHandler.SetHumanPose`, `Animator.enabled = false`, `runtimeAnimatorController = null`)로 재생해 Playback·Comparison(Overlay/SideBySide)·Imagination(6분기 +0.5/+1.0/+2.0 s 복제본 + `LineRenderer`)을 시각화하고, Core 20 관절의 World MPJPE·Pelvis-Rel MPJPE·관절 회전 오차를 직접 측정했다.
- **실시간 Interactive (`InteractiveScene.unity` + `python/realtime_p5.py`):** 로컬 CPU TCP 소켓으로 키보드 입력(`W/A/D/Shift/E/R`)을 전송해 스텝별 예측 상태를 VRM에 적용한다. `InteractiveGate`는 계약 0.1에 맞춰 수락된 `sit` 이후 `+53`스텝 경과 및 `chair_occupied==1`일 때만 `stand=1`을 허용하며, 시연용 벽·가구 통과 방지(`InteractiveRoomBounds`)는 모델 출력을 변조하지 않는 **표시 전용 옵션(기본 OFF)**으로 분리했다.

---

## IV. Experiments and Results

### A. Phase 1 파이프라인 및 Animator 비의존 Round-trip 검증
- **계약 및 Round-trip 재현 (`G1` PASS `msg_9774c83a3e12`, `P1-V1` PASS `msg_7f56367c5aef`):** `P1-T6b` 보정 후 별도 VRM에서 Animator를 끄고 Controller를 제거한 JSON 재현 3건(`p1t6b_indoor04`, `p1t6b_seat05`, `p1t6b_seat_wide01`, `results/roundtrip/p1t6b/p1t6b_summary.json`)에서 Root 위치·yaw 오차 `0.0`, Hips 위치 최대 `≤ 5.33e-7 m`, 프레임별 본 회전 평균 최대 `≤ 0.0479°`, 개별 본 최대 `≤ 1.1797°`를 달성해 G1 기준(Root `< 1 mm`, Hips `< 1 cm`, 본 평균 `< 1°`·최대 `< 5°`)을 통과했다.
- **Phase 4 `SimulationScene` GT 재생 일치 (`results/roundtrip/p4_sim/gt_roundtrip_summary.json`):** `p2_cmu_v1_{7200,7201,7202}` 총 455프레임(54매핑 본) 재생에서 Root·Yaw `0.0`, Hips vs Teacher Ref 최대 `≤ 0.000478 mm`, 54본 위치 평균 `0.0113~0.0144 mm`(최대 `≤ 1.0243 mm`), 회전 평균 `0.0049~0.0060°`(최대 `≤ 1.1750°`)를 확인했고, `scene_audit.json`·`playmode_check.json`에서 `animators_with_controller=0`, `enabled_animators=0`을 검증했다.

### B. Phase 3 기본 모델 B vs C 정량 비교 및 효율 (`test` 1회 평가 확정)
근거: `results/p3t1_test_table.md`, `results/metrics.csv`, `results/efficiency.csv`, `results/figures/report/fig01_learning_curves.png` (검수 `DEVELOPMENT_LOG.md` 03:35), `results/figures/p3t1_full_{curves,val_horizon,test_horizon}.png`, `P3-V1` PASS (`DEVELOPMENT_LOG.md` 14:40).

사용자 승인(`e198`) 및 사전 기록(`DEVELOPMENT_LOG.md` 14:18)에 따라 `checkpoints/p3t1_{B,C}_full_s0/best.pt` (`epoch 47`, `val` 선택, 파라미터 `120,113`)로 `test`(시드 `7200~7229`, 고정 윈도우 326개; `h=120`은 길이 부족 4건 제외 91개)를 1회 평가했다(TABLE III). 확정 모델군 전체의 50 epoch `val` 학습 수렴 추세는 Fig. 3에 함께 제시한다.

![Fig. 3. 확정 모델군의 50 epoch 검증 손실 학습 곡선](../results/figures/report/fig01_learning_curves.png)

*Fig. 3. 확정 모델군의 50 epoch 검증 손실(`val_own_total`, 로그 축) 학습 곡선. (a) Phase 3 기본 모델(`P3-B` vs. `P3-C`), (b) Phase 5-1 상대 루트 변화량 모델(`P5-A/B/C`), (c) Phase 5-2 `C` 확장·변형 5종과 기준 `H128 h=8`. 별표(`*`)는 각 실행의 최저 검증 손실 epoch를 표시한다. 모델 A/B/C와 착석 가중 변형(`H128 sit-w`)은 손실 항 구성이 다르므로 절대 손실값 비교가 아닌 수렴 추세 확인용이다(단일 시드 `seed=0`, `p2_cmu_v1` `val`).* (`results/figures/report/fig01_learning_curves.png`)

**TABLE III.** Phase 3 기본 모델 B vs C `test` 1회 최종 평가 및 재구성 오라클 진단 (`p3e1-v1`, `results/p3t1_test_table.md`).

| Horizon | n | 지표 | 정지 기준선 | P3-B (Single-step) | P3-C (Multi-step) | P3-C 재구성 오라클 (진단) |
|---:|---:|---|---:|---:|---:|---:|
| 1 (0.03s) | 326 | root (m) / yaw (°) | **0.0134** / **0.41** | 0.0491 / 0.73 | 0.0724 / 1.12 | 0.0590 / 0.89 |
|  |  | active muscle MAE / chair bal | 0.0100 / 1.000 | **0.0047** / 1.000 | 0.0051 / 1.000 | 0.0051 / 1.000 |
| 15 (0.5s) | 297 | root (m) / yaw (°) | 0.2212 / 6.55 | 0.9517 / 13.06 | **0.1164** / **2.45** | 0.0611 / 0.92 |
|  |  | active muscle MAE / chair bal | 0.0967 / 0.869 | 0.0505 / 0.983 | **0.0083** / **1.000** | 0.0054 / 1.000 |
| 30 (1.0s) | 267 | root (m) / yaw (°) | 0.4782 / 14.27 | 1.4515 / 25.69 | **0.2662** / **6.16** | 0.0627 / 0.94 |
|  |  | active muscle MAE / chair bal | 0.1336 / 0.733 | 0.0768 / 0.742 | **0.0171** / **0.995** | 0.0056 / 1.000 |
| 60 (2.0s) | 207 | root (m) / yaw (°) | 0.9576 / 34.35 | 2.0060 / 45.07 | **0.5784** / **14.06** | 0.0694 / 1.00 |
|  |  | active muscle MAE / chair bal | 0.1486 / 0.460 | 0.1100 / 0.564 | **0.0251** / **0.991** | 0.0059 / 1.000 |
| 120 (4.0s) | 91 | root (m) / yaw (°) | 1.0281 / 64.77 | 2.0344 / 69.94 | **0.7710** / **15.68** | 0.0729 / 1.02 |
|  |  | active muscle MAE / chair bal | 0.1739 / 0.433 | 0.1441 / 0.493 | **0.0352** / **0.972** | 0.0053 / 1.000 |

- **분석:** (1) `h=15~120` 전 구간·전 지표에서 multi-step 학습(`P3-C`)이 single-step(`P3-B`)과 정지 기준선을 크게 능가했다. 반면 `P3-B`는 노출 편향으로 `h=15`부터 정지 기준선보다 발산했다. (2) `h=1`에서는 정지 기준선이 root·yaw에서 최선이며, 재구성 오라클(`Decoder(Encoder(GT))`) 진단상 B·C의 `h=1` 오차 중 **75.0~81.5%(root)·77.3~88.1%(yaw)**가 절대 world root를 32차원 잠재 병목에서 복원할 때 생기는 표현 한계였다.
- **효율 (`results/efficiency.csv`):** 파라미터 `120,113`, `state_dict` `487,713 B` (ckpt `1,472,037 B`), 50 epoch 학습 시간 B `900.7 s` / C `1,830.5 s` (val 평가 포함), Peak VRAM `105.2 MiB` alloc (`120/124 MiB` reserved), `batch=1` FP32 60f rollout 지연 CUDA `35.23~35.26 ms` / CPU(6 threads) `10.31~10.37 ms` (`P3-V1` 재측정에서 시스템 부하 차이로 +10~20% 편차 관측).

### C. Phase 4 Unity FK 기반 MPJPE 및 VRM 시각화 (`P4-V1` PASS)
근거: `results/roundtrip/p4_sim/{fk_mpjpe_summary.csv,README.md}`, `results/prediction_sequences/p4/manifest.json`, `DEVELOPMENT_LOG.md` (14:40~15:10).

Comparison 6개 윈도우(`straight`, `run`, `stop`, `turn_left`, `turn_right`, `sit_stand`, 각 `h=1..120`, 모델당 720 rollout 프레임)를 Animator 비활성 `VRMPoseRenderer`에 적용해 Unity FK로 **Core 20 관절** 오차를 직접 산출했다 (`P4-V1` 독립 재계산 최대 `0.001 mm` 차이, TABLE IV):

**TABLE IV.** Phase 4 Unity FK 기반 Core 20 관절 MPJPE 및 회전 오차 비교 (`results/roundtrip/p4_sim/fk_mpjpe_summary.csv`).

| 모델 | Horizon | n | Root (m) | World MPJPE (mm) | Pelvis-Rel MPJPE (mm) | World Rot (°) | Local Rot (°) |
|---|---|---:|---:|---:|---:|---:|---:|
| **P3-C** | h=1 / h=15 / h=60 / h=120 | 각 6 | 0.056 / 0.092 / 0.569 / 2.021 | 55.97 / 90.91 / 567.39 / 2006.93 | 2.29 / 5.40 / 44.11 / 45.79 | 0.97 / 1.73 / 19.47 / 31.06 | 0.37 / 0.66 / 3.90 / 3.18 |
| **P3-C** | **전체 평균 (h1..120)** | **720** | **0.8442** | **841.53** | **31.78** | **16.84** | **2.78** |
| **P3-B** | h=1 / h=15 / h=60 / h=120 | 각 6 | 0.047 / 0.729 / 2.655 / 3.370 | 47.38 / 748.93 / 2670.77 / 3400.19 | 2.17 / 59.93 / 118.04 / 92.84 | 0.90 / 19.80 / 60.54 / 78.30 | 0.36 / 7.34 / 11.40 / 6.33 |
| **P3-B** | **전체 평균 (h1..120)** | **720** | **2.4942** | **2513.07** | **93.34** | **54.91** | **9.85** |

- **관찰된 한계 (Phase 5 개선 동기):** (1) 첫 예측 프레임(상태 8)의 수평 root 튐(C 중앙값 `0.112 m`·최대 `0.362 m`, FK `h=1` World `55.97 mm` vs Pelvis-Rel `2.29 mm`), (2) `P3-B`의 장기 발산 및 R5 착석 전이 위반 4건·Imagination `sit` 실패, (3) `P3-C`의 분기 행동 반응성 약함(`P4-V1` +2초 이동량: 직진 `0.38~1.18 m`, 좌회전 `0.31~0.33 m`, 달리기 `2.3~2.8 m`)이 Phase 5 개선의 직접 동기가 됐다.

### D. Phase 5-1 (`P5-T1`): 모델 A 도입 및 상대 루트 변화량 A/B/C 비교 (`val` 전용, `P5-V1` PASS)
근거: `results/p5/{p5_val_table.md,p5_val_summary.csv}`, `results/figures/report/{fig02_horizon_errors,fig03_branch_reactivity}.png`, `DEVELOPMENT_LOG.md` (16:40 `P5-T1`, 16:45 `P5-V1`, 03:35 그림 검수). 비교 결과는 TABLE V, 예측 길이별 오차 곡선은 Fig. 4, GT 미사용 분기 반응성 비교는 Fig. 5에 제시한다.

**TABLE V.** Phase 5-1 (`P5-T1`) 상대 루트 변화량 A/B/C vs P3-C `val` 비교 (`p5e1-v1`, `results/p5/p5_val_table.md`).

| 모델 | params | CUDA roll60 ms (공유 GPU) | h15 root m | h60 root m | h120 root m | h60 yaw ° | h60 muscle | h120 muscle | h120 chair | walk 1s 직진 / 달리기 m | run / yaw (/Teacher) | 착석 IoU (10건) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| P3-C | 120,113 | 34.78 | 0.1223 | 0.5838 | 0.7660 | 13.73 | 0.0125 | **0.0143** | **0.967** | 0.480 / 1.464 | 0.24 / 0.40 | **0.973** |
| P5-A (Direct) | 138,804 | 90.27 | **0.0073** | 0.0535 | **0.1232** | 1.16 | 0.0233 | 0.0497 | 0.714 | 0.619 / 2.201 | 1.02 / 1.00 | 0.555 |
| P5-B (Latent) | 130,676 | 93.82 | 0.0932 | 0.5411 | 0.8789 | 11.65 | 0.0641 | 0.0631 | 0.418 | 0.456 / 1.114 | 0.48 / 0.97 | 0.466 |
| P5-C (Latent+Multi) | 130,676 | 94.80 | 0.0077 | **0.0517** | 0.1269 | **1.11** | **0.0111** | 0.0380 | 0.890 | 0.623 / 2.292 | 1.04 / 1.01 | 0.753 |

![Fig. 4. 예측 길이별 자기회귀 오차 비교](../results/figures/report/fig02_horizon_errors.png)

*Fig. 4. `p2_cmu_v1` `val` 고정 평가 윈도우(`p3e1-v1`, `context=8`, 미래 GT 미입력; 윈도우 수는 `h=1` 324개에서 `h=120` 91개로 감소)에서 예측 길이 `h = 1, 15, 30, 60, 120`프레임(0.03~4.0 s)별 자기회귀 오차 비교(로그 축): (a) Root 위치 오차(m), (b) Root Yaw 오차(°), (c) 활성 근육 MAE. 상대 루트 변화량 도입으로 `h=1` Root 위치 오차가 `P3-B/C` `0.057/0.082 m`에서 `P5-A/C` `0.00033/0.00051 m`로 줄었고, `horizon=16` 학습(`P5-C H128h16`)이 `h=30~120` 장기 오차를 전 지표에서 가장 낮게 유지한다(`test` 분할 미사용).* (`results/figures/report/fig02_horizon_errors.png`)

![Fig. 5. GT 미사용 행동 분기 반응성 비교](../results/figures/report/fig03_branch_reactivity.png)

*Fig. 5. GT 미사용 행동 분기 반응성 비교(`p5e1-v1`, `p2_cmu_v1` `val` 걷기 문맥 48시작점). (a) `stop`/`straight`/`run` 1초(30스텝) 전진 변위(m), (b) `train` Teacher 정상 속도·각속도 기준 대비 모델 응답 비율(점선 1.0이 Teacher 기준). `P3-C`는 `0.24~0.40`배에 머물렀으나 상대 루트 변화량 모델(`P5-A`, `P5-C`, `H128h16`)은 `0.998~1.039`배로 반응성을 회복했다.* (`results/figures/report/fig03_branch_reactivity.png`)

- **발견:** 상대 루트 변화량 도입으로 `P5-C`·`P5-A`의 `h=60` root 오차가 `0.584 → 0.052 m`로 10배 이상 줄고, 분기 속도가 train Teacher의 `0.99~1.04`배(방향 일치·속도 순서 `1.00`, 회전 지연 `2`f)로 회복됐다. 그러나 (1) **P5-A(`138,804`)와 P5-C(`130,676`)의 크기 차이는 6%뿐이고 지연도 A가 약간 작아 잠재 압축을 통한 경량화 효과는 입증되지 않았으며**, (2) `P5-C`에서 `h=120` 자세·착석 유지 악화(val 10건 중 7건 기립 입력 전 조기 이탈, 무입력 900스텝 자발 점유 13회·최대 표류 `2.654 m`, `P5-M3`/`P5-M4` 진단)가 드러났다.

### E. Phase 5-2 (`P5-T2`): C 확장·변형 5종 비교 및 `C H128h16` 1차 선정 (`val` 전용)
근거: `DEVELOPMENT_LOG.md` (2026-12-18 01:56, 03:35 그림 검수), `results/p5cap/{p5cap_val_table.md,p5cap_val_summary.csv}`, `results/p5cap/idle_probe/idle_probe_summary.csv`, `results/p5cap/long_analysis/long_analysis_compare.csv`, `results/figures/report/{fig04_capacity_scaling,fig05_long_sit_stability,fig06_idle_drift,fig07_efficiency_latency}.png`. 5종 비교는 TABLE VI에 요약하며, 파라미터 스케일링(Fig. 6), 장기 착석 안정성(Fig. 7), 무입력 900스텝 표류(Fig. 8), 배치 1 추론 지연 비교(Fig. 9)를 함께 제시한다.

**TABLE VI.** Phase 5-2 (`P5-T2`) C 확장·변형 5종 비교 및 `C H128h16` 1차 선정 (`results/p5cap/*`).

| run | 변경 항목 | params | CUDA roll60 ms (공유) | h60 root m | h120 root m | h60 yaw ° | h60 muscle | root growth | 무입력 표류 max/mean (m) | 자발 점유 | 착석 IoU / 중간 끊김 | 기립 해제 (9건) | Walk `h121~180` mus / pelv° |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|
| `p5t1_C` (기준) | `H128, h=8` | 130,676 | 92.93 | 0.0517 | 0.1269 | 1.11 | 0.0111 | 22.95 | 2.654 / 1.373 | 13 | 0.753 / 10 | 7/9 | 0.0179 / 1.32 |
| `H256` | `hidden=256` | 308,852 | 93.17 | 0.0393 | **0.0720** | 0.75 | 0.0079 | 39.65 | 0.959 / 0.613 | **0** | **0.999** / **0** | **9/9** | 0.0235 / 1.48 |
| `H384` | `hidden=384` (>500k) | 585,332 | 93.63 | 0.0399 | 0.0798 | 0.61 | 0.0128 | 42.33 | 1.524 / 0.658 | **0** | 0.984 / 8 | 6/9 | 0.0392 / 2.98 |
| `H512` | `hidden=512` (>500k) | 960,116 | 94.31 | 0.0458 | 0.1044 | 0.97 | 0.0125 | 71.32 | 0.944 / 0.671 | **0** | 0.991 / 6 | **9/9** | 0.0362 / 2.90 |
| **`H128h16` (1차 선정)** | **`horizon=16`** | **130,676** | **91.60** | **0.0296** | 0.0827 | **0.41** | **0.0041** | **12.66** | **0.770 / 0.385** | **0** | 0.995 / **0** | **9/9** | **0.0066 / 0.58** |
| `H128sitw` | 착석 가중 (`w=4.49`) | 130,676 | 92.54 | 0.0628 | 0.1295 | 1.27 | 0.0154 | 50.59 | 1.127 / 0.787 | **0** | 0.961 / 10 | 7/9 | 0.0366 / 2.79 |

![Fig. 6. 파라미터 수 대비 정확도 및 장기 오차 성장 비교](../results/figures/report/fig04_capacity_scaling.png)

*Fig. 6. 파라미터 수 대비 정확도 및 장기 오차 성장 비교(`p2_cmu_v1` `val`, 세로 점선 500k 명세 상한). (a) `h=60` Root 위치 오차(m), (b) `h=60` 전체 95근육 MAE, (c) 에피소드 장기 Root 오차 성장비(`h91-120 / h1-30`). 은닉 폭 확장(`H128→H512`, 파란 점선)은 장기 오차 성장비를 `23.0`에서 `71.3`으로 키웠고 `H384`·`H512`는 500k 예산을 초과한 반면, 파라미터를 `130.7k`로 유지하고 학습 horizon만 `16`으로 늘린 `H128 h=16`(검정 마름모)이 세 지표 모두 최선이다.* (`results/figures/report/fig04_capacity_scaling.png`)

![Fig. 7. Phase 5-2 모델군의 장기 착석 유지 안정성 비교](../results/figures/report/fig05_long_sit_stability.png)

*Fig. 7. Phase 5-2 모델군의 장기 착석 유지 안정성 비교(IoU·이탈 건수는 `p2_cmu_v1` `val` 착석 10건, 기립 해제는 `train` 고정 프로브 9건). (a) 착석 점유 IoU와 기립 해제 성공률(9건 중 성공 수 표기), (b) 기립 입력 전 조기 이탈 건수와 중간 끊김이 있는 에피소드 수. 기존 `H128 h=8`은 10건 중 7건이 조기 이탈했으나, `H128h16`(선정)과 `H256`은 조기 이탈·중간 끊김 모두 `0/10` 및 기립 해제 `9/9`를 달성했다.* (`results/figures/report/fig05_long_sit_stability.png`)

![Fig. 8. 무입력 900스텝 프로브 표류 및 자발 착석 점유](../results/figures/report/fig06_idle_drift.png)

*Fig. 8. `train` 고정 문맥의 무입력 900스텝(30 s) 프로브(`p5_idle_probe.py`, CPU 1스레드)에서 프로브별 최대 루트 표류 거리의 최댓값·평균(m) 및 자발 착석 점유 발생 수. 기존 `H128 h=8`은 최대 `2.654 m` 표류와 자발 점유 `13`회(1,172스텝)가 발생했으나, `P5-T2` 5종은 모두 자발 점유 `0`회를 기록했고 `H128h16`(선정)이 최소 표류(`max 0.770 m`, `mean 0.385 m`)를 보였다.* (`results/figures/report/fig06_idle_drift.png`)

![Fig. 9. 확정 모델군의 배치 1 FP32 추론 지연 비교](../results/figures/report/fig07_efficiency_latency.png)

*Fig. 9. 확정 모델군의 배치 1 FP32 추론 지연 비교(50 warm-up 후 200회 평균±표준편차, CUDA 동기화 적용, CPU 6스레드). (a) 단일 스텝 지연(ms; 30 Hz 프레임 예산 33.3 ms 대비 평균 최대 `1.49 ms`), (b) 60프레임(2 s) 자기회귀 rollout 지연(ms). 소형 모델·배치 1에서 CPU(`10.6~29.1 ms`)가 공유 GPU CUDA(`34.8~94.3 ms`)보다 빨랐으며, `H128h16`(선정)은 `H128 h=8`과 같은 구조(`130,676` 파라미터)로 지연도 같은 수준이다(CPU rollout `25.7` vs. `26.3 ms`; Unity 렌더링 FPS 미포함, GPU 공유 상태 측정).* (`results/figures/report/fig07_efficiency_latency.png`)

- **선정 근거 (`checkpoints/p5cap_C_H128h16_full_s0/best.pt`):** 모델 용량(`hidden`)을 2~7배 늘리는 것보다 파라미터·추론 비용을 유지한 채(`130,676 params`) multi-step 학습 horizon만 `8 → 16`으로 늘린 `C H128h16`이 `h=60` 정확도, 장기 성장비(`12.66`), Walk 장기 위상(`muscle 0.0066`, `pelvis 0.58°`), 무입력 최소 표류(`0.770 m`)에서 최선이었고(`H256`은 `h=15·120` 루트 및 `val` 착석 IoU `0.999` 우세, 착석 끊김 `0/10`·기립 `9/9` 동률), 1차 확장 선정 후보로 채택했다.

### F. Phase 5-3 (`P5-T3`): 보강 데이터셋(`p5_focus_v1`) 5채널(`e5`) vs 21채널(`e21`) 재학습 및 `val` 선정
근거: `results/p5focus/p5t3_selection.{md,json}`, `results/p5focus/eval_frozen.json`, `results/p5focus/p5focus_val_summary.csv`, `results/p5focus/sit_drift/sit_drift_report.json` (`test` 분할 미접근).

480건 보강 통합셋(`p5_focus_v1`, `focusnorm`)에서 5채널 `e5`(`p5focus_C_H128h16e5_full_s0`, `130,676 params`, best ep `45`, 50 ep `13,479.6 s`, peak VRAM `140.5 MiB`)와 21채널 `FocusC` `e21`(`p5focus_C_H128h16e21_full_s0`, `136,820 params`, best ep `46`, `22,141.6 s`, peak VRAM `145.5 MiB`)을 학습하고 사전 고정 `val` 규칙으로 선정했다(TABLE VII).

**TABLE VII.** `P5-T3` 5채널(`e5`) vs 21채널(`e21`) 사전 고정 `val` 선정 결과 및 보고 전용 비교 (`results/p5focus/p5t3_selection.{md,json}`, `test` 미접근).

| 구분 | 지표 (분할 · 조건) | `e5` (최종 선정, 130,676) | `e21` (21ch 대조, 136,820) | `p5cap H128h16` (참고) |
|---|---|---|---|---|
| 통과 조건 (사전 고정) | 자발 점유(`train` 7프로브, CPU 1스레드 예외) / 기립 해제(`9건`) | **0 / 9/9 PASS** | **0 / 9/9 PASS** | 0 / 9/9 |
| 통과 조건 (사전 고정) | `p2 val` 착석 조기이탈 / 중간끊김(`n=10`) · 분기 `dir/order` | **0 / 0 · 1 / 1 PASS** | **0 / 0 · 1 / 1 PASS** | 0 / 0 · 1 / 1 |
| **선정 지표** | **`focus val` `h=60` root (m) [동률식 `0.2048 ≥ 0.05`]** | **`0.01416` (최종 선정)** | `0.01706` | — (분할 상이) |
| `focus val` (52 ep) 보고 전용 | `h=120` root (225창) / `h=120` pelvis (°) / `h=60` 95근육 | `0.0260 m` / `0.528°` / `0.00224` | `0.0329 m` / **`0.341°`** / **`0.00207`** | — (분할 상이) |
| `focus val` 보고 전용 | 착석(`n=19`) IoU / 끊김 / CPU 2스레드 60f (ms) | `1.0` / `0` / **`23.14 ms`** | `1.0` / `0` / `47.73 ms` | — |
| `p2 val` (30 ep) 보고 전용 | `h=120` root (`n=91`) / `h=120` pelvis (°) / `h=120` 95근육 | **`0.0236 m`** / `0.575°` / `0.00253` | `0.0361 m` / **`0.350°`** / **`0.00200`** | `0.0827 m` / `1.600°` / `0.00795` |
| 착석 밀림 (보고 전용) | 150f 착석 밀림 평균/최대 (`p2 val n=10`, m) · 60–150f mm/step | `0.177 / 0.199` · `0.248` | **`0.149 / 0.185`** · **`0.197`** | `0.464 / 0.507` · `2.354` |

- **선정 및 `e21` 우세 병기:** 두 변형 모두 4개 안정성 통과 조건을 충족했고 `h=60` root 오차가 더 작은 **`e5`가 최종 선정**되었다(`CUDA 60f` Unity 동시 실행: `e5 97.69 ms` vs `e21 225.71 ms`). 다만 보고 전용 `val` 지표에서 `e21`은 골반 회전·95근육 MAE·착석 밀림(`focus val` `0.154` vs `0.181 m`, `drift_idle` 900f `0.087` vs `0.114 m`)에서 우세했다. 학습 데이터와 정규화가 다르므로 `p5cap` 대비 차이를 보강 데이터만의 단독 효과로 단정하지 않는다.

### G. 최종 동결 모델 `test` 1회 통합 보고 (`P5-T5`, 보고 전용)
근거: `results/test_final/test_final_results.{csv,md}`, `results/test_final/test_final_provenance.json`, `results/test_final/frozen.json` (106개 입력 전·후 해시 불변, `e567` 승인 단일 실행). **`val` 선정(`e5`)과 `test` 보고를 엄격히 구분**한다(TABLE VIII).

**TABLE VIII.** 최종 `test` 1회 통합 보고 (`p2_cmu_v1 test` 30에피소드, 공통 95근육 MAE, 단일 시드 `seed=0`, 착석 `n=10`, `results/test_final/test_final_results.csv`).

| 모델 (정규화) | params | h15 root (m) | h60 root (m) | h120 root (m) | h60 / h120 yaw (°) | h60 / h120 95근육 MAE | h120 pelv (°) | root growth | 착석(`n=10`) IoU / 끊김 | `walk(46)` 1s run / yawR | CPU2 / CUDA 60f (ms, 참고) |
|---|---:|---:|---:|---:|---|---|---:|---:|---|---|---|
| **`e5` 선정 (`focusnorm`)** | **130,676** | **0.00308** | **0.01315** | **0.02872** | `0.324 / 0.762` | `0.00244 / 0.00246` | `1.021` | `23.62` | **`1.000 / 0`** | `1.032 / 0.997` | **`23.34 / 98.16`** |
| `e21` 대조 (`focusnorm`) | 136,820 | 0.00425 | 0.01801 | 0.04069 | **`0.319 / 0.590`** | **`0.00219 / 0.00222`** | **`0.767`** | `20.56` | **`1.000 / 0`** | `1.026 / 0.998` | `50.19 / 228.97` |
| `p5cap C` (`p2norm`) | 130,676 | 0.00624 | 0.02961 | 0.08782 | `0.377 / 1.052` | `0.00432 / 0.00831` | `2.168` | **`13.22`** | `0.999 / 0` | `1.019 / 0.998` | `23.38 / 95.96` |
| `P5-T1 C` (`p2norm`) | 130,676 | 0.00795 | 0.05543 | 0.13512 | `1.058 / 2.076` | `0.01088 / 0.03129` | `11.819` | `24.20` | `0.810 / 10` | `1.049 / 1.009` | `23.05 / 98.94` |
| `P5-T1 A` (`p2norm`) | 138,804 | 0.00749 | 0.05454 | 0.11481 | `1.033 / 3.898` | `0.01890 / 0.04945` | `18.790` | `41.65` | `0.635 / 9` | `1.013 / 0.998` | `22.81 / 92.14` |
| `P5-T1 B` (`p2norm`) | 130,676 | 0.09631 | 0.54171 | 0.80158 | `11.680 / 17.080` | `0.06305 / 0.06528` | `27.183` | `24.87` | `0.485 / 0*` | `0.474 / 0.973` | `24.25 / 99.12` |
| 정지 `hold` (`p2norm`) | — | 0.22125 | 0.95763 | 1.02810 | `34.354 / 64.771` | `0.06725 / 0.07873` | `72.159` | `48.51` | `0.000 / —` | `0.000 / 0.000` | — |

- **핵심 구분 및 주의:** (1) `e5`는 `h=1~120` 루트 위치와 지연(CPU 2스레드 `0.363 / 23.34 ms`)에서 최선이고 착석 10건 IoU `1.000`·끊김 `0`·해제오차 `0`을 달성했다. (2) **`e21`은 `h=60/120` yaw, 공통 95근육 MAE, `h=120` 골반 회전, `root growth`에서 `e5`보다 우세**했다. (3) 정규화 그룹 간 활성 채널 수 차이(43 대 44)로 공통 **95채널 `muscle_mae`**만 비교했다. (4) 반응성 지연은 **보행 중(`walk 46`) 직진/정지 분기 `4f`**(달리기 `3f`, 회전 `2f`)와 **정지 출발(`idle 60`) `e5` 직진/정지 `7f`**(중앙 `7.0f`, 평균 `6.82f`; 달리기 `4f`, 회전 `2f`)를 구분한다. (5) 효율은 CPU 2스레드·**Unity Editor 3개 동시 실행 상태**(직전 GPU `3%`, `2,510/8,151 MiB`) 참고치이며, `test` 분할은 과거 Phase 3·4에 사용된 이력이 있다.

### H. 선정 모델(`e5`) 실시간 검증: 자동 5세션(`P5-U8`) vs. 수동 1세션(`P5-U9`) 분리
근거: `results/realtime/p5u8/{README.md,e5_analysis_summary.json,scene_audit.json}`, `results/realtime/p5u9/{README.md,manual_session_analysis.json,scene_audit.json}` (`e5` ep 45, CPU 1스레드, `enableRoomBounds=false`, Animator 0). **수동 단일 세션과 자동 평가를 분리해 보고**한다(TABLE IX).

**TABLE IX.** 선정 모델 `e5` 실시간 CPU 1스레드 검증 요약 (`P5-U8` 자동 5세션 vs. `P5-U9` 사용자 수동 단일 세션 분리).

| 검증 구분 | 세션·스텝 | 통신오류 / 자발점유·해제 | RTT / 추론 중앙 (ms) | 입력→화면 중앙 (ms) | 착석·기립 실측 | 표류·밀림 및 미관찰·제외 사항 |
|---|---|---|---:|---:|---|---|
| 자동 평가 (`P5-U8`, `auto`) | 5세션 / `3,045`스텝 | `0` / `0 · 0` | `1.58~1.67` / `1.25~1.32` | `36.1~41.3` | 착석 `3/3` (`+27f`), 기립 `2/2` (`+11f`) | 30초 표류 `0.114 m`(`-2.87°`), 정착 후 밀림 `0.018~0.027 m`; `full` 달리기 후 자동 접근 실패(900f 타임아웃, `112.1°`) |
| **수동 단일 세션 (`P5-U9`, `manual`)** | 1세션 / **`5,174`스텝** (활성 `172.37 s`) | `0` / `0 · 0` | **`1.505` / `1.187`** | **`24.605`** (`n=149`) | **착석 수락 7 중 성공 4**(`+27~28f`), **각도 거절 별도 1**(`107.0°`), **기립 4/4**(`+11f`) | 최장 `51.53 s`(`1,546f`) 유지(정착 후 밀림 `0.105 m`); **`R` 미관찰**; **`summary.json` 종료시각(`-25.5 s`)·FPS 제외** |

- **주의 및 관찰 사실:** `P5-U8` `full`에서는 2초 달리기(`4.630 m`) 후 `5.762 m` 거리에서의 단순 자동 접근이 최소 거리 `0.065 m`·각도 `112.09° > 60°`로 900스텝 타임아웃되어 해당 세션 내부 착석·기립은 미실행되었다. `P5-U9` 수동 세션에서는 Unity Editor Stop 시 `OnDestroy()` 시계 초기화 영향으로 유효하지 않은 `summary.json` 종료 시각(`wall_s`)과 렌더 `FPS` 항목을 보고에서 제외했다. 수동 착석 수락 7건 중 근거리(`≤0.24 m`)는 `3/3` 성공, 중원거리(`0.436~0.541 m`)는 `1/4` 성공·`3/4` 60스텝 타임아웃이었으나 유사 거리(`0.519 m`) 성공 사례가 공존하므로 원인을 단일 요인으로 단정하지 않는다.

### I. 종합 한계 분석
1. **`test` 분할 과거 사용 이력 및 단일 시드·소표본:** `p2_cmu_v1` `test`는 Phase 3 정량 평가 및 Phase 4 시각화·FK MPJPE에 과거 사용된 이력이 있어 완전 미접촉 평가가 아니다. 모든 학습이 단일 시드(`seed=0`)이고 `test` 착석 사건은 `n=10`뿐이므로 착석 지표 차이의 통계적 결론을 내리지 않는다. 주요 모델이 50 epoch 상한 종료되어 추가 수렴 여지가 남는다.
2. **잠재 압축 경량화 미입증 및 `e5`/`e21` 트레이드오프:** `P5-A`(`138,804`)와 `P5-C`(`130,676`)의 크기 차 6%·지연 A 우세로 잠재 압축 경량화는 미입증이며, `P5-T3`에서도 `e5`는 루트 위치·속도, `e21`은 yaw·공통 95근육·골반·착석 밀림에서 각각 우세하다.
3. **지연 측정 조건 및 미측정 범위:** 최종 `test` 효율은 Unity Editor 3개 동시 실행(GPU `3%`, `2,510/8,151 MiB`) 참고치이며, Phase 5 모델군의 Unity FK MPJPE는 미측정이다. 그룹 간 근육은 공통 95채널만 비교했다.
4. **실시간 검증 및 물리·미디어 범위:** 수동 검증은 단일 세션(`5,174`스텝)이며 착석 수락 `4/7`·`R` 미관찰·종료시각/FPS 기록 이상(제외)·자동 `full` 접근 실패가 관찰되었다. `p2_cmu_v1`은 의자 활성·좌석 높이 `0.4807 m` 고정이며 Teacher에 강체 물리 충돌이 없다(`InteractiveRoomBounds` 기본 OFF). 예약 시드 `7230~7299`는 미생성이고, 8장면 116초 시연 영상은 미촬영(`1080p` OBS 예정)이다. *(참고: `P5-U2` 23:12~23:13 일회성 스크립트 glob의 비의도적 `test` 열람 이력은 `DEVELOPMENT_LOG.md` 23:29 정정 기록됨.)*

---

## V. Conclusion and Future Work

본 연구는 픽셀 비디오 생성 대신 명시적 3D 구조화 캐릭터 상태(Unity Humanoid 113차원, 30 Hz)의 진화를 예측하는 경량 상태 기반 월드 모델 파이프라인을 설계·구현·검증했다.

- **핵심 검증 성과:**
  1. CMU Graphics Lab MoCap 기반 300건 기준셋과 480건 보강 통합셋에서 Animator Controller 비의존 VRM 1.0 Round-trip 재현(Root `0.0 m`, Hips `≤ 0.48 µm`, 54본 회전 평균 `≤ 0.006°`)을 검증했다.
  2. `120,113` 파라미터 기본 모델의 `test` 평가와 Unity FK Core 20 MPJPE(`841.53 mm` vs `2,513.07 mm`)로 multi-step rollout의 장기 안정성 효과를 확인했다.
  3. 상대 루트 변화량·상대 앵커·`horizon=16` 확장·480건 보강 재학습을 거쳐 사전 고정 `val` 규칙으로 5채널 `e5`(`130,676`)를 최종 선정했고, 별도 최종 `test` 보고에서 `e5` `h=60` 루트 `0.01315 m`·`h=120` `0.02872 m`·착석 IoU `1.000`(끊김 `0/10`)·CPU 2스레드 60f `23.34 ms`와 21채널 `e21`의 yaw·공통 95근육·골반·착석 밀림 우세 트레이드오프를 확인했다.
  4. 실시간 CPU 1스레드 검증에서 자동 5세션(`3,045`스텝, 자발 점유·해제 `0`, 30초 표류 `0.114 m`)과 수동 키보드 단일 세션(`5,174`스텝, RTT `1.505 ms`, 추론 `1.187 ms`, 착석 `4/7`·기립 `4/4`, 최장 `51.5 s` 유지)을 분리 확인했다.
- **향후 과제:** 다중 시드 분산 검증, 미접촉 신규 시드(`7230~7299`) 및 Phase 5 Unity FK MPJPE 평가, 중원거리 착석 응답 안정화와 수동 `R` 리셋·종료 시각 로깅 수정, 다양한 실내 가구·물리 접촉 동역학 일반화를 남긴다.

---

## References

[1] J. Cheng, Y. Ge, Y. Ge, J. Liao, and Y. Shan, "AnimeGamer: Infinite Anime Life Simulation with Next Game State Prediction," *arXiv preprint arXiv:2504.01014*, May 2025.

[2] TencentARC, "AnimeGamer Official Repository README (Low-VRAM Gradio Demo Requirements)," GitHub. [Online]. Available: https://github.com/TencentARC/AnimeGamer (accessed Dec. 17, 2026).

[3] C. Y. Ki, Y. Zhang, W. Zheng, X. Wang, Z. Zhu, L. Chen, J. Zhou, and J. Lu, "State World Models: Execute the Rules, Generate the Pixels," *arXiv preprint arXiv:2610.26811*, v2, Dec. 2026 (preprint, submitted to ICLR 2027; abstract and project page). [Online]. Available: https://ivg-yanranzhang.github.io/StateWorldModel/ (accessed Dec. 18, 2026).

[4] VRM Consortium, "VRM 1.0 Specification (`VRMC_vrm specVersion 1.0`)," glTF 2.0 3D Humanoid Avatar Format.

[5] H. Y. Ling, F. Zinno, G. Cheng, and M. van de Panne, "Character Controllers Using Motion VAEs," *ACM Trans. Graph.*, vol. 39, no. 4, Art. no. 40, pp. 40:1–40:12, Jul. 2020, doi: 10.1145/3386569.3392422 (arXiv:2103.14274).

[6] VRM Consortium, "UniVRM (`com.vrmc.gltf`, `com.vrmc.univrm`, `com.vrmc.vrm`), v0.131.5," MIT License (embedded Unity packages).

[7] VRM Consortium, "VRM Public License 1.0," avatar license referenced in `character.vrm` (`VRMC_vrm.meta.licenseUrl`). [Online]. Available: https://vrm.dev/licenses/1.0/

[8] Carnegie Mellon University Graphics Lab, "CMU Graphics Lab Motion Capture Database," NSF Grant EIA-0196217. [Online]. Available: https://mocap.cs.cmu.edu/ (accessed Dec. 17, 2026).

[9] gbionics, "cmu-fbx (CMU MoCap FBX Dataset, rev. d18e9d3d14c08318eaa6c0602a6ead7fac40e58c)," Hugging Face Datasets, Mar. 2026. [Online]. Available: https://huggingface.co/datasets/gbionics/cmu-fbx (accessed Dec. 17, 2026).

---

## 부록 A. 그림·표 목록 (IEEE 캡션 형식: 표 상단 `TABLE I.` / 그림 하단 `Fig. 1.`, `v3.docx` 동기화)

### A.1 본문 수록 그림 9종 (`v3` 구조도·흐름도 2종 + `P6-F1` 검수 정량 그래프 7종)

| 본문·`v3.docx` 번호 | 파일 경로 | 레이아웃 / 해상도 | 배치 절 | 내용 요약 |
|---|---|---|---|---|
| **Fig. 1** | `docs/report/figures/fig_dataflow_pipeline_v3.{png,svg}` | Double-col (`3093×2292`, 432 DPI) | Section III.A | 종단간 데이터 흐름 및 연구 무결성 경계 (`e5` 선정·최종 `test`·실시간 반영 사본) |
| **Fig. 2** | `docs/report/figures/fig_world_model_architecture_v3.{png,svg}` | Double-col (`3093×2112`, 432 DPI) | Section III.D | 상태 기반 경량 캐릭터 월드 모델 구조도 (`e5` 최종 선정·`FocusC e21` 대조 반영 사본) |
| **Fig. 3** | `results/figures/report/fig01_learning_curves.{png,pdf}` | Double-col (`6.99 × 2.27 in`, 300 DPI) | Section IV.B | 확정 모델군 50 epoch `val_own_total` 로그 학습 곡선 (`P3`, `P5-1`, `P5-2`) |
| **Fig. 4** | `results/figures/report/fig02_horizon_errors.{png,pdf}` | Double-col (`6.97 × 2.62 in`, 300 DPI) | Section IV.D | `p2_cmu_v1` `val` `h=1..120` Root 위치·Yaw·활성 근육 MAE |
| **Fig. 5** | `results/figures/report/fig03_branch_reactivity.{png,pdf}` | Double-col (`6.98 × 2.48 in`, 300 DPI) | Section IV.D | GT 미사용 걷기 문맥 48시작점 1s 전진 변위 및 Teacher 대비 속도·각속도 비율 |
| **Fig. 6** | `results/figures/report/fig04_capacity_scaling.{png,pdf}` | Double-col (`7.01 × 2.47 in`, 300 DPI) | Section IV.E | 파라미터 수 대비 `h=60` Root/95근육 오차 및 장기 Root 오차 성장비 (500k 상한) |
| **Fig. 7** | `results/figures/report/fig05_long_sit_stability.{png,pdf}` | Double-col (`6.83 × 2.38 in`, 300 DPI) | Section IV.E | `P5-T2` 장기 착석 IoU·기립 해제(`train` 9건)·조기 이탈·중간 끊김(`val` 10건) |
| **Fig. 8** | `results/figures/report/fig06_idle_drift.{png,pdf}` | Single-col (`3.32 × 2.48 in`, 300 DPI) | Section IV.E | 무입력 900스텝(30 s) 프로브 최대/평균 루트 표류 및 자발 착석 점유 수 |
| **Fig. 9** | `results/figures/report/fig07_efficiency_latency.{png,pdf}` | Double-col (`6.98 × 2.56 in`, 300 DPI) | Section IV.E | 배치 1 FP32 단일 스텝 및 60프레임 rollout 지연(공유 GPU CUDA vs CPU 6스레드) |

### A.2 기타 확보된 시각 자료 (Unity 캡처·보조 그래프, 저장소 파일 존재 확인)
| 구분 | 내용 | 근거 파일 경로 | 비고 |
|---|---|---|---|
| Phase 1 보정·착석 | CMU 보정 전후 프레임 비교 및 좌석 접촉 측면 확인 | `results/roundtrip/p1t6b/indoor03_vs_indoor04_strips.png`, `results/roundtrip/p1t6b/p1t6b_seat05_contact_side_check.png`, `p1t6b_seat_wide01_contact_side_check.png` | `mixamo_vs_cmu_*.png`·`seat_check_side_front.png` 사용 금지 |
| Phase 2 환경 | P2 실내 방(`CmuRoom`) 원경 및 3인칭 시점 | `results/roundtrip/p2_cmu_v1/8100_wide_30.png`, `results/roundtrip/p2_cmu_v1/8101_actor_30.png` | 300건 생산 환경 근거 |
| Phase 3 보조 플롯 | P3-B/C 단독 50 epoch 학습 곡선 및 `val`/`test` horizon 곡선 | `results/figures/p3t1_full_curves.png`, `results/figures/p3t1_full_val_horizon.png`, `results/figures/p3t1_full_test_horizon.png` | `results/metrics.csv` 원천 |
| Phase 4 Playback | `SimulationScene` Animator 비의존 VRM 단독 재생 (Model C/B) | `results/roundtrip/p4_sim/playback/playback_C_7200_walk_run.png`, `playback_C_7202_sit_stand.png`, `playback_B_7200_walk_run.png` | `seq_playback_*` PNG 시퀀스 보유 |
| Phase 4 Comparison | Model C/B vs Teacher GT 반투명 겹침(Overlay)·나란히 비교(SideBySide) | `results/roundtrip/p4_sim/comparison/comp_C_{straight,run,stop,turn_left,turn_right,sit_stand}_overlay.png`, `comp_C_{run,sit_stand}_side.png`, `comp_B_{run,sit_stand}_overlay.png` | Play 런타임: `results/roundtrip/p4_sim/playmode_runtime_check.png` |
| Phase 4 Imagination | 동일 초기 상태 6분기 +0.5/+1.0/+2.0 s 복제본 및 경로 (3각도) | `results/roundtrip/p4_sim/imagination/imag_{C,B}_p2_cmu_v1_7202__s052{,_top,_alt_angle}.png`, `..._7205__s054{,_top,_alt_angle}.png` | C 분기 반응성 약함·복제본 겹침 한계 함께 설명 |
| Phase 5 Interactive (1차) | `InteractiveScene` 자동 실서버 및 표시 전용 통과 방지 캡처 | `results/p5/interactive/unity/sessions/u2_20261217_*/`, `results/p5/interactive/bounds/sessions/u2_20261217_*/` | 기존 `p5t1_C` 기준(최종 모델 재캡처 필요) |

### A.3 이미 확보된 정량 표 원천 (본문 상단 캡션 `TABLE I.`–`TABLE IX.` 대응)
| 번호 | 내용 | 원천 파일 |
|---|---|---|
| TABLE I | 데이터셋 분할·분포 (`p1t7_v3`, `p2_cmu_v1` 300건, `p5_focus_v1` 480건) | `data/metadata/p2_cmu_v1_preprocess.json`, `data/metadata/p5_focus_v1_preprocess.json`, `results/roundtrip/p5_focus_v1/verification_report.json` |
| TABLE II | World Model 아키텍처 진화 및 파라미터 비교 (Phase 3 → Phase 5 `e5`/`e21`) | `python/model.py`, `python/model_p5.py`, `python/model_p5_focus.py`, `results/p5focus/p5t3_selection.json` |
| TABLE III | Phase 3 B/C `test`(1회) 정확도, 재구성 오라클, 효율 (및 `val` 표) | `results/p3t1_{val,test}_table.md`, `results/metrics.csv`, `results/efficiency.csv` |
| TABLE IV | Phase 4 Unity FK Core 20 MPJPE 및 관절 회전 오차 (C vs B) | `results/roundtrip/p4_sim/fk_mpjpe_summary.{csv,json}` |
| TABLE V | Phase 5 `P5-T1` A/B/C vs P3-C `val` 비교 (정확도·분기 반응성·착석) | `results/p5/{p5_val_table.md,p5_val_summary.csv}` |
| TABLE VI | Phase 5 `P5-T2` C 확장 5종 비교 및 `H128h16` 1차 선정 (`val`·`idle_probe`·`long_analysis`) | `results/p5cap/{p5cap_val_table.md,p5cap_val_summary.csv}`, `results/p5cap/idle_probe/idle_probe_summary.csv`, `results/p5cap/long_analysis/long_analysis_compare.csv` |
| TABLE VII | `P5-T3` 5채널(`e5`) vs 21채널(`e21`) 사전 고정 `val` 선정 및 보고 전용 비교 | `results/p5focus/p5t3_selection.{md,json}`, `results/p5focus/p5focus_val_summary.csv`, `results/p5focus/sit_drift/sit_drift_report.json` |
| TABLE VIII | `P5-T5` 최종 `test` 1회 통합 보고 (`e5`/`e21`/`p5cap`/`P5-T1 A·B·C`/`hold`) | `results/test_final/test_final_results.{csv,md}`, `results/test_final/test_final_provenance.json` |
| TABLE IX | 선정 `e5` 실시간 CPU 1스레드 검증 (`P5-U8` 자동 5세션 vs `P5-U9` 수동 단일 세션 분리) | `results/realtime/p5u8/e5_analysis_summary.json`, `results/realtime/p5u9/manual_session_analysis.json` |
| (보조) | Phase 1·4 Animator 비의존 GT Round-trip 오차 (Section IV.A 본문 수록) | `results/roundtrip/p1t6b/p1t6b_summary.json`, `results/roundtrip/p4_sim/gt_roundtrip_summary.json` |

### A.4 잔여 미실시·선택 항목 (`[TODO]`)
| 구분 | 필요한 항목 | 선행 조건 | 담당 |
|---|---|---|---|
| 시연 영상 | 8장면 116초 1080p OBS 촬영·편집 및 YouTube 업로드 (`docs/report/video_shotlist.md`) | 사례 1~3 동일 시작점 쌍 생성 + 수동 키보드 1080p OBS 녹화 | `unity-teacher`·사용자 |
| 선택 보강 | Phase 5 최종 선정 `e5` Unity FK Core 20 MPJPE 및 `SimulationScene` 비교·분기 재생성 | 사용자 승인 시 | `model-dev`·`unity-teacher` |

---

## 부록 B. 시연 영상 촬영·편집 계획 — 8장면 116초 (`docs/report/video_shotlist.md` 동기화)

사용자 확정 8장면 116초(`00:00~01:56`, **내레이션 없음 · 큰 글씨·짧은 자막**) 편집안 기준본([`docs/report/video_shotlist.md`](report/video_shotlist.md))과 동기화한 요약이다. `ffmpeg`와 Unity Recorder는 미설치이며, 기존 `results/roundtrip/p4_sim/{playback,comparison}/seq_*/` PNG(`1280×720`, 3~13장)는 참고 스틸일 뿐 본편 30 fps 연속 영상 소스가 아니다. 본편은 `P5-T3` 학습 종료 후 OBS Studio로 Unity Game View `1920×1080`(1080p)을 전용 녹화(가림·오디오 음소거·드롭 0건 점검 포함, 현재 `[미실시 · 미검증]`)해 제작한다. 기존 3분 장편·내레이션 대본은 `docs/report/video_shotlist.md` 7절에 참고용으로 분리 보관했다.

- **절대 원칙:** (1) GT(좌)와 모델 예측(우)·`ANIMATOR OFF`를 화면 배지로 명확히 구분하며 사전 제작 모션이나 Animator 출력을 모델 출력으로 표시하지 않는다. (2) CMU MoCap 기반 기록·예측만 사용하며 금지 컷(`results/roundtrip/p1t2b_sandbox/*.png`, `results/roundtrip/p1t6b/mixamo_vs_cmu_*.png`, `results/roundtrip/teacher_scene/seat_check_side_front.png`)은 제외한다. (3) Spring Bone은 렌더링 효과이며 모델 성과가 아니다. (4) 사례 1~3(각 18초)은 **동일 모델·에피소드·시작 프레임·8f 문맥·카메라·배속**을 유지하며, P4 폴더명 대조상 비교·분기 공통 시작점은 `p2_cmu_v1_7202__s052`뿐이므로 `7205__s054` 등 다른 지점을 같은 사례처럼 연결하지 않는다(임의 `test` 재실행 금지). (5) 장면 6 실시간 시연은 **실제 사용자 키보드 입력만** 촬영하며 자동 세션으로 대체하지 않는다.

| # | 타임코드 | 길이 | 장면 제목 | 구성·원천 및 핵심 자막 | 현재 상태 |
|---:|---|---:|---|---|---|
| 1 | `00:00~00:05` | 5 s | 타이틀 (국영문 연구 주제) | Word v2 제목: **구조화 잠재 상태 예측을 통한 경량 캐릭터 상태 기반 월드 모델** / *Lightweight Character State-Based World Models via Structured Latent State Prediction* | `[제목 확정 · 카드 미제작]` |
| 2 | `00:05~00:13` | 8 s | 시스템 구조 한 장 | 논문 도식(`docs/report/figures/`) 복잡도 축소 1장: `현재 상태(113)+행동(5)+환경(5) → 잠재 GRU → 다음 상태 → VRM 재현 (Animator OFF)` | `[원본 도식 존재 · 단순화 카드 미제작]` |
| 3 | `00:13~00:31` | 18 s | 사례 1: 직진·달리기 | GT(좌)/예측(우) 동기 비교(8 s, 실제 `4.27 s`) → `t=8` 복귀(2 s) → 미래 GT 없는 6행동 예측(8 s, 실제 `2.00 s`, `+0.5/1/2 s` 반투명 자세+궤적) | `[미확보 — 동일 시작점 분기 쌍 부재 · 최종 모델 검증 후 확보]` |
| 4 | `00:31~00:49` | 18 s | 사례 2: 방향 전환 | 사례 1과 동일한 3단 구조(동기 비교 → `t=8` 복귀 → 6행동 예측), 동일 모델·시작점·카메라·배속 일치 | `[미확보 — 동일 시작점 분기 쌍 부재 · 최종 모델 검증 후 확보]` |
| 5 | `00:49~01:07` | 18 s | 사례 3: 착석·기립 | 사례 1·2와 동일한 3단 구조(`P4 P3-C` 기준 유일 공통 시작점 `7202__s052` JSON 존재; 천장 `y ≤ 3.35 m` 가림 점검) | `[P4(P3-C) JSON 확보 · 1080p 미녹화 · 최종 모델 쌍 검증 후 확보]` |
| 6 | `01:07~01:37` | 30 s | 실시간 사용자 키보드 입력 시연 | `InteractiveScene` + `realtime_p5.py` 최종 모델, 실제 키보드(`W/A/D/Shift/E`) 이동·회전·달리기·착석 유지·기립 + 실제 키 표시(**자동 세션 대체 금지**) | `[미확정 — 최종 모델 수동 키보드 검증·1080p 녹화 필요]` |
| 7 | `01:37~01:45` | 8 s | 핵심 성능 한 장 | 검증 완료 후 2초(`h=60`) 위치 오차·착석 유지 등 1~2개 대표 지표(단위·분할·분모 명시; **미확정 수치 추정 금지**) | `[미확정 — 최종 검증 후 확정치 기입]` |
| 8 | `01:45~01:56` | 11 s | 엔딩 (상단 제목 + 하단 크레딧 동시 표시) | **별도 종료 타이틀 없음** · 상단 Word v2 연구 제목 + 하단 필수 크레딧 전문(VRM `tina`, CMU/NSF `EIA-0196217`, Asset Store 2종, UniVRM) 11초 동시 표시 | `[문구 확정 · 카드 미제작]` |

- **시간 합계:** `5 + 8 + 18 + 18 + 18 + 30 + 8 + 11 = 116초 (01:56)`. 세부 조작·폴더 대조표·점검표 및 구 3분 장편 참고 대본은 [`docs/report/video_shotlist.md`](report/video_shotlist.md)에 따른다.

---

## 부록 C. 에셋 출처·라이선스 및 필수 크레딧 요약 (`docs/asset_sources.md` 재점검 반영)

- **VRM 아바타 (`character.vrm`):** 작성자 `tina`(저장소 소유자 본인, VRoid Studio 2.17.1), VRM Public License 1.0 (`creditNotation: required` — 보고서·영상 크레딧 필수).
- **모션 데이터 (유일 채택 출처 — CMU Graphics Lab MoCap):**
  > *"The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217."*
  - 변환 경로: CMU Graphics Lab → cgspeed (Bruce Hahn) BVH → RancidMilk (`Anims_Only FBX`, Quaternius CC0 리타게팅) → Hugging Face `gbionics/cmu-fbx` (rev `d18e9d3d14c08318eaa6c0602a6ead7fac40e58c`). 변환본 포함 데이터 자체 직접 재판매 금지.
- **제외 모션 (Mixamo):** Adobe General Terms of Use 제17조(C)·18.1조 및 Community FAQ에 따라 `.gitignore` 16개 경로 제외 및 학습·평가·시연 전면 제외.
- **실내·가구 에셋 (Unity Asset Store, Asset Store Standard EULA, `.gitignore` 제외; 확인 출처: `%APPDATA%\Unity\Asset Store-5.x` `.unitypackage` gzip 헤더 메타데이터):**
  1. `Pack Gesta Furniture #1` (Asset Store id `28237`, `https://assetstore.unity.com/packages/3d/props/furniture/pack-gesta-furniture-1-28237`) — Publisher `Gesta2` (publisher id `3681`, 캐시 폴더명 `Gest`), v`1.1` (`version_id 300541`, `pubdate 15 Sep 2017`, `unity_version 5.5.2f1`), 경로 `TrainWorld/Assets/Furniture_ges1`, 라이선스 Asset Store Standard EULA
  2. `3D Game Asset - Table & Chair Sets` (Asset Store id `199726`, `https://assetstore.unity.com/packages/3d/props/3d-game-asset-table-chair-sets-199726`) — Publisher `Eight Corners` (publisher id `55122`), v`1.0.0` (`version_id 702981`, `pubdate 12 May 2022`, `unity_version 2020.3.23f1`), 경로 `TrainWorld/Assets/Tables and Chairs`, 라이선스 Asset Store Standard EULA
- **소프트웨어:** Unity `6000.3.11f1` (URP `17.3.0`, Input System `1.19.0`), UniVRM `0.131.5` (MIT, `com.vrmc.gltf`/`univrm` LICENSE.md 확인), Miniforge `conda 26.9.4` / Python `3.13.18` / PyTorch `2.14.1+cu130` / NumPy `2.5.5` / Matplotlib `3.11.2` / OpenBLAS `0.3.34` (`python/environment.yml`).
