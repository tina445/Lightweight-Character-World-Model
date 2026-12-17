# AnimeGamer: Infinite Anime Life Simulation with Next Game State Prediction — 요약

- 저자: Junhao Cheng, Yuying Ge, Yixiao Ge, Jing Liao, Ying Shan (ARC Lab Tencent PCG, City University of Hong Kong)
- arXiv:2504.01014 (2025). 코드: https://github.com/TencentARC/AnimeGamer. 가중치: https://huggingface.co/TencentARC/AnimeGamer
- 원문 PDF: `pdf/animegamer_cheng2025_arxiv2504.01014.pdf`

> 작성·대조 방법 (2026-12-17): arXiv HTML(v2) 기반 초안 작성 후 원문 PDF(`pdf/animegamer_cheng2025_arxiv2504.01014.pdf`, arXiv:2504.01014v2, 30 May 2025, 18쪽)로 구조·세부·Table 1·Table 2·Section 5·Appendix A~C를 직접 대조했다. 원문에 기재되지 않은 항목(학습 하드웨어, sliding window 세부 하이퍼파라미터, Table 1의 DINO-I 수치)은 미기재로 명시했다.

## 1. 문제 정의
- "무한 애니메이션 인생 시뮬레이션": 사용자가 자연어로 지시하면 애니메이션 영화 캐릭터의 **다음 게임 상태**를 생성한다 (Section 1, p. 1–2).
- 게임 상태 (Section 3.1, p. 3) = **동적 애니메이션 샷**(캐릭터 동작 비디오 클립) + **캐릭터 상태**(stamina, social, entertainment 값).
- 입력: 현재 지시 + 과거 지시와 과거 게임 상태 표현. MLLM이 다음 샷 표현과 상태 값을 예측한다 (Section 3.2, p. 4).

## 2. 구조
- **행동 인지 멀티모달 표현 인코더 (`E_a`):** 샷 첫 프레임의 CLIP 임베딩(시각 참조)과 짧은 동작 설명의 T5 임베딩을 각각 MLP와 LayerNorm에 통과시켜 토큰 차원으로 이어 붙인다 (Section 3.2, Fig. 4, p. 4–5).
- **Motion scope (`f_ms`):** Memflow(`[16]`)로 프레임별 optical flow를 계산해 절댓값으로 변환하고, 배경 제거 임계값 `r = 0.2`를 적용한 잔여 영역의 평균을 샷의 motion scope로 삼는다. 이를 **5단계(5 levels)** 이산 타깃으로 분할해 MLLM이 예측하고, 디코더에는 sinusoidal + FC(SiLU) 임베딩으로 timestep 임베딩에 더해 조건으로 넣는다 (Section 3.2 p. 4, Appendix A p. 10).
- **확산 비디오 디코더 (`D_a`):** `CogVideoX-2B`(`THUDM/CogVideoX-2b`) 기반으로 기존 텍스트 특징을 행동 인지 표현으로 대체하고 3D-Attention에 LoRA(rank 64, lr `2e-4`)를 적용한다 (Section 3.2 p. 4, Appendix C.1 p. 11 각주 6).
- **MLLM:** `Mistral-7B` 가중치로 초기화하고 LoRA(rank 32, alpha 32, lr `5e-5`, 15,000 steps)로 학습한다 (repo는 `Mistral-7B-Instruct-v0.1`). `N = 226`개의 learnable query(`<IMAGE i>`)로 연속 샷 표현을 출력하고, 상태와 motion scope는 이산 특수 토큰(`<VS>`, `<MS>`, `<ST>`, `<SC>`, `<ET>`)으로 생성한다 (Section 3.2 p. 4, Appendix A p. 10, Appendix C.1 p. 11).
- **3단계 학습 (Section 3.2 p. 4–5, Appendix C.1 p. 11):**
  1. 샷 오토인코딩: WebVid 100k 샘플 사전학습 후 `E_a`만 10,000 steps warm-up하고, `E_a`와 `D_a`를 diffusion loss(Eq. 2)로 80,000 steps 공동 학습한다.
  2. 다음 게임 상태 예측: 샷 표현 MSE + 상태/motion scope CE, `L = L_CE + α·L_MSE` (Eq. 3, p. 5; 15,000 steps).
  3. 디코더 적응: MLLM 예측을 입력으로 `D_a`만 10,000 steps(lr `5e-5`) 미세조정해 잠재 불일치 아티팩트를 줄인다.
- **추론 (Section 3.2, p. 5):** 과거 행동 인지 멀티모달 표현을 linear resampler로 MLLM 입력 공간에 투영하며, 선행 연구(`[53]`)를 따라 sliding window와 "train-short-test-long" 방식을 적용한다. *(윈도우 크기 등 구체적 추론 하이퍼파라미터는 원문 PDF 미기재 확인.)*

## 3. 데이터와 평가
- 데이터 (Section 3.3 p. 5, Appendix B p. 10): 애니메이션 영화 10편, 16프레임 480×720 클립 약 20,000개 (2초 단위 분할). InternVL(부록 B는 `Intern-VL-26B`)로 동작, 배경, 상태를 라벨링했다. *(참고: 본문 3.3절 p. 5는 클립당 4프레임 균일 샘플링이라 적고, 부록 B p. 10은 본문에 8프레임·프롬프트에 4프레임으로 표기되어 있음.)*
- 벤치마크 (Section 4.2, p. 5–6): GPT-4o로 만든 2,000 라운드 (10라운드 게임 구성, 캐릭터 20, 동작 940, 환경 133).
- 지표 (Section 4.3, p. 6): 본문은 캐릭터 일관성으로 CLIP-I, DINO-I, DreamSim을 언급하나, Table 1에는 CLIP-I와 DreamSim만 보고된다 *(DINO-I 수치 원문 미기재)*. 의미 일관성 CLIP-T·CLIP-TE, 동작 강도 ACC-F·MAE-F(optical flow `[16]`), 상태 갱신 ACC-S·MAE-S, GPT-4V(부록 D는 GPT-4o 프롬프트 표기) 판정, 사용자 연구(20명, 50샘플, Appendix E p. 12).
- 기준선 (Section 4.1 p. 5, Appendix C.2 p. 11): Gemini-1.5 라우터 + GC(CogVideoX-2B LoRA) / GFC(FLUX.1-dev LoRA + CogVideoX-5B-I2V) / GSC(StoryDiffusion/SDXL + CogVideoX-5B-I2V, tuning-free).
- 대표 수치 (Table 1·Table 2, p. 6 원문 대조 완료):
  - **Table 1 (p. 6, 자동 지표):** `CLIP-I` **0.8132** (기준선 GC 0.7960, GSC 0.7862, GFC 0.7662), `DreamSim` **0.7403** (GC 0.6416, GFC 0.5797, GSC 0.5019), `CLIP-T` **0.4161** (GC 0.3339), `CLIP-TE` **0.4012** (GC 0.3158), `ACC-F` **0.6744** / `MAE-F` **0.4238** (GC 0.4249 / 0.7223), `ACC-S` 0.6773 / `MAE-S` **0.5872** (GC 0.6779 / 0.5888), **추론 시간 `24 s/turn`** (기준선 GC 25, GSC 50, GFC 63 s/turn).
  - **Table 2 (p. 6, MLLM/인간 평가):** `Overall` `GPT-4V` **8.36** (GC 6.42, GSC 5.35, GFC 4.96) · `Human` **10.00** (GC 7.38); `Instruction Following` GPT-4V 9.14; `Contextual Consistency` 8.41; `Character Consistency` 9.11; `Style Consistency` 7.52; `State Update` GPT-4V 8.39 / Human 9.94 (GC 8.39 / 9.94와 동일 — Section 4.4 p. 6에서 Gemini-1.5 라우터와 유사하다고 보고).

## 4. 계산 자원과 공개 범위 (repo README, 2026-12-17 스냅샷)
- 추론 환경: Python 3.10, Mistral-7B와 CogVideoX 3D-VAE 체크포인트.
- 저 VRAM 데모: MLLM과 디코더를 **GPU 2장(각 24 GB 이상)**에 나눠 올린다. 단일 GPU는 **60 GB 이상**이 필요하다 (README 문구).
- 공개: 추론 스크립트(`inference_MLLM.py`, `inference_Decoder.py`, `app.py`)와 Gradio 데모, 영화별("Qiqi's Delivery Service", "Ponyo on the cliff" — README 표기) 학습 가중치.
- 미공개 (README TODO): 데이터 처리 파이프라인, 학습 코드, 논문 설정(영화 혼합) 가중치.
- 학습 하드웨어: 원문 PDF 전체(p. 1–18)에 학습용 GPU 모델·수량·학습 시간 미기재 확인.

## 5. 한계 (저자 언급)
- 맞춤 캐릭터로 학습하고 닫힌 도메인(closed domains)에서 평가하는 설정을 따랐으며, 열린 도메인(open domains)으로의 확장은 탐구하지 않았다 (Section 4.1 p. 5, Section 5 p. 9). 이 과제에 공개된 방법이 거의 없어 기준선을 저자가 직접 구성했다 (Section 4.1 p. 5).
- 결론에서 처음 보는 캐릭터(unseen characters)로의 일반화를 향후 과제로 명시했다 (Section 5, p. 9).

## 구조 대비 (본 프로젝트의 관점, 논문의 주장 아님)
- **출력 표현:** AnimeGamer는 잠재 샷 표현을 예측하고 비디오 확산 모델이 픽셀로 디코딩한다. 본 프로젝트는 root 자세와 muscle 값을 예측하고 3D 엔진이 바로 적용한다.
- **조작과 검사:** 구조화 상태는 관절 단위로 읽고 제한하고 덮어쓸 수 있다. 샷 표현은 불투명해서 디코딩된 영상으로만 검사할 수 있다.
- **일관성의 출처:** AnimeGamer는 MLLM 토큰으로 시각적 이력에 조건을 건다. 본 프로젝트는 상태 이력에 조건을 걸고, 외형은 렌더러와 아바타가 담당한다.
- **행동 조건의 단위:** AnimeGamer는 자연어 지시와 스칼라 motion scope를 쓴다. 본 프로젝트는 명시적 행동 벡터(moveForward, turn, run, sit, stand)를 쓴다.
- **하드웨어:** 공개된 요구 사양(GPU당 24 GB 이상) 대비 본 프로젝트는 8 GB GPU를 목표로 한다. **요구량 비교일 뿐 품질 비교가 아니다.**
- **평가:** AnimeGamer의 지표는 이미지·영상 기반이라 본 프로젝트의 상태 공간 지표와 직접 비교할 수 없다.
