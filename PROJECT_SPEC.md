# PROJECT_SPEC — Lightweight Character World Models via Structured Latent State Prediction

> 이 문서는 사용자가 제공한 연구·개발 명세의 원문을 정리한 **단일 기준 문서(Source of Truth)** 이다.
> 내용 변경은 사용자 승인 후에만 하며, 변경 시 하단 "Spec Change Log"에 기록한다.
> 실제 조사·구현·검증 결과는 이 문서가 아니라 `DEVELOPMENT_LOG.md` 및 `docs/`에 기록한다.

---

## 0. 전체 프로젝트 개요 및 연구 명세

### 0.1 프로젝트명 및 배경

**Lightweight Character World Models via Structured Latent State Prediction**
구조화된 잠재 상태 예측을 활용한 경량 인터랙티브 3D 캐릭터 World Model.

- 메타버스컴퓨팅 기말고사 대체 프로젝트. 논문 형식 보고서 + 실제 구동 장면 유튜브 영상 링크 제출.
- 보고서·영상 포함 전체 개발 기간 약 **2일**, **RTX 5060 8GB 단일 GPU** 환경.
- AnimeGamer 같은 영상 생성형 World Model은 이전 세계 상태와 사용자 행동으로 새로운 상태와 영상을 생성하지만,
  대규모 영상 생성 모델은 소비자용 GPU에서 학습·반복 추론이 어렵고, 영상 결과를 3D 엔진에서 직접 조작하거나 모션 데이터로 재사용하기 어렵다.
- 본 연구는 AnimeGamer 가중치를 양자화·증류하지 않고, **행동 조건부 미래 상태 생성**이라는 설계 사상을 **구조화된 상태 공간**으로 재해석한다.
  영상 대신 캐릭터의 위치·자세·이동·환경 상호작용 상태를 소형 신경망으로 예측하고, Unity와 VRM이 이를 3D 장면으로 렌더링한다.

### 0.2 연구 목표 및 질문

- 구조화된 캐릭터 상태로 소비자용 GPU에서 행동 조건부 World Model 구현.
- Autoencoder 잠재 공간 압축이 직접 상태 예측 대비 전체 모델 크기·추론 비용에 미치는 영향 평가.
- Multi-step Rollout 학습이 장기 자기회귀 예측의 오차 누적을 줄이는지 평가.
- 의자 위치·상태를 조건으로 제공하여 같은 착석 명령에도 환경에 따른 상태 전이를 학습.
- 예측 상태를 VRM에 적용하고 자유 시점 렌더링, 미래 분기 시각화, 모션 재사용 가능성 검증.

> **핵심 제약:** 기존 Animator는 학습 데이터를 생성하는 **Teacher로만** 사용한다. 추론 단계에서는 학습된 모델의 출력이
> 직접 캐릭터 상태를 결정해야 하며, 애니메이션 클립 선택 또는 규칙 기반 이동으로 예측을 대체하지 않는다.

### 0.3 시스템 아키텍처

```
[Unity Teacher Environment]
Mixamo FBX → Humanoid Retargeting → VRM + Animator
                                      ↑
                          Action + Room / Chair
                                      ↓
                          State / Action Recorder
                                      ↓
                             JSON → NPZ Dataset
                                      ↓
[Python / PyTorch World Model]
State Encoder → Latent State + Action + Environment
                                      ↓
                                 GRU Dynamics
                                      ↓
                               Next Latent State ──→ 다음 단계 입력
                                      ↓
                                 State Decoder
                                      ↓
                             Predicted State JSON
                                      ↓
[Unity Simulation Environment]
VRM Pose Renderer → Playback / Comparison / Imagination
                                      ↓
                     Interactive Mode (후속 목표)
```

- TeacherScene과 SimulationScene을 분리하고 **동일한 VRM 및 상태 스키마**를 사용한다.
- SimulationScene은 Teacher의 Animator Controller와 이동 규칙에 의존하지 않는다.
- VRM 머리카락·의상 Spring Bone은 렌더링에 위임하며 모델 예측 성과로 간주하지 않는다.

### 0.4 기술 환경 및 에셋

| 항목 | 기술 및 초기 선택 |
|---|---|
| GPU | RTX 5060 8GB |
| Unity | 기존 TrainWorld 프로젝트, Unity 6.3 LTS (실제 버전 확인) |
| 캐릭터 | 확보된 VRM, UniVRM |
| 애니메이션 | 확보된 Mixamo Humanoid FBX |
| 환경 | 방과 가구, 단일 상호작용 대상 의자 |
| 모델 | Python, PyTorch, MLP Autoencoder + GRU |
| 데이터 교환 | JSON, 학습용 NPZ |
| 시각화 | Unity, Matplotlib |
| 실시간 통신 | 필요 시 로컬 HTTP 또는 TCP 중 하나 |

- Mixamo FBX는 애니메이션 공급원으로만 사용한다. **VRM 자체를 FBX로 변환하지 않는다.**
- 각 캐릭터의 Humanoid Avatar를 유지하며 Retargeting한다. Source Avatar는 스켈레톤이 일치할 때 공유하고, 그렇지 않으면 개별 FBX Avatar를 검증한다.
- Standing Up 에셋이 없으므로 Sitting Down의 **시간적 역변환**을 Teacher 기립 동작으로 사용한다.
  역재생 시작·종료점, 골반 높이, 착석 유지 자세 및 상태 전환을 검증한다. 역재생이 불안정하면 별도 역방향 클립을 사용한다.
  실제 인간의 기립 동역학과 동일하다고 주장하지 않는다.

### 0.5 최종 결과물 및 사용자 시나리오

사용자는 전진, 정지, 달리기, 좌우 회전, 착석, 기립 명령을 입력한다. World Model은 현재 상태와 행동으로부터 다음 자세와 위치를 예측하고
이를 반복하여 미래 모션을 생성한다. 의자 근처와 원거리의 착석 결과가 달라지는 것을 확장 목표로 한다.

| 모드 | 결과물 |
|---|---|
| Playback | 모델이 생성한 JSON 시퀀스를 VRM에서 재생 |
| Comparison | 동일 행동에 대한 Teacher 기준 모션과 모델 예측 비교 |
| Imagination | 동일 초기 상태에서 서로 다른 행동의 미래 경로와 자세 비교 |
| Interactive | 실시간 사용자 입력에 따른 연속 상태 예측 (후속 목표) |

미래 예측은 0.5초, 1초, 2초 후의 자세 복제본과 LineRenderer 이동 경로로 표현한다.
**실제 학습 모델의 출력을 사용하며 사전 제작 모션을 생성 결과로 표시하지 않는다.**

### 0.6 상태 및 데이터 계약

HumanPoseHandler를 우선 검증하고 실패 시 HumanBodyBones 기반 Local Rotation 방식으로 전환한다. **하나의 실험에는 하나의 표현 방식만 사용한다.**

| 상태 그룹 | 초기 표현 |
|---|---|
| Root Position / Velocity | 각 3차원 |
| Root Yaw | sin, cos |
| Body Position / Rotation | 3차원 위치, 6D Rotation |
| Humanoid Muscles | HumanTrait API로 채널 수와 순서 확인 (통상 95개) |
| Chair Occupied | 이진 동적 상태 |
| Environment Condition | 의자 또는 SitAnchor 위치 3차원, Yaw sin, cos |
| Action | moveForward, turn, run, sit, stand |

- HumanPose 기준 동적 상태는 113차원 예시이며, 환경 조건과 행동은 각각 5차원으로 별도 입력한다.
- 착석 미구현 버전에서는 관련 필드를 제외하거나 비활성화하고 스키마에 기록한다.
- Bone Rotation 방식에서는 실제 본 목록 및 Local Rotation과 필요한 Hips 위치 등을 기록하여 왕복 재현을 검증한다.
- HumanPose의 bodyPosition/bodyRotation은 Root Transform과 구분하고 Unity API의 좌표계와 humanScale을 확인한다.
- Root 및 의자 위치는 동일한 에피소드 좌표계와 단위를 사용한다.
- 회전 학습에는 6D 표현을, 렌더링 JSON에는 정규화된 Quaternion(x,y,z,w)을 사용한다.
- 좌표계, 상태 및 행동 차원, 채널 순서, 샘플링 주기, 표현 버전, 정규화 통계를 메타데이터에 기록한다.
- 한 에피소드의 **T개 행동과 T+1개 상태**를 기록한다.
- **30Hz** 목표. 행동 적용 후 Animator 및 UniVRM의 자세 업데이트가 완료된 상태를 수집한다.
- sit/stand 입력의 순간 명령 또는 유지 입력 의미를 통일한다.
- 초기 자세, 위치, 방향, 행동 지속 시간, 의자 배치를 다양화한다.
- 초기 데이터 1,000~5,000프레임, 본 학습 30,000~60,000프레임 목표.
- 에피소드 단위 80/10/10 학습·검증·테스트 분할, 정규화 통계는 학습 데이터에서만 계산.
- 테스트에는 학습에 쓰지 않은 행동 시퀀스 및 가능하면 새로운 의자 배치를 포함.

### 0.7 후속 World Model 기술 명세

결정론적 Action-conditioned Latent Dynamics Model을 구현한다. 대규모 Diffusion, Transformer, 강화학습, Dreamer 전체 구현은 제외한다.

```
z_t       = Encoder(s_t)
h_(t+1)   = GRU(concat(z_t, a_t, c_t), h_t)
z_(t+1)   = Projection(h_(t+1))
s_hat_(t+1) = Decoder(z_(t+1))
```

s: 동적 상태, a: 사용자 행동, c: 환경 조건, z: 잠재 상태, h: GRU 은닉 상태.
Context 이후에는 예측된 z와 h를 재사용하며 **미래의 Ground Truth를 입력하지 않는다.** 분기 예측은 z와 h를 각각 독립적으로 복제한다.

| 구성 | 초기 설정 |
|---|---|
| Encoder | State → 128 → 64 → 32, MLP/ReLU |
| Dynamics | GRU 1층, Hidden Size 128, 출력 Projection |
| Decoder | 32 → 64 → 128 → State, 연속/이진 출력 분리 |
| Context Length | 8 |
| Training Rollout Horizon | 8 |
| Batch Size | 64 |
| Optimizer / LR | Adam / 0.001 |
| Max Epoch | 50, Early Stopping |
| Precision | FP32 |
| 모델 크기 목표 | 전체 50만 파라미터 이하 |

- 손실: Reconstruction + Single-step Prediction + Multi-step Rollout 가중 합.
- 연속 상태는 그룹별 MSE 또는 회전 손실, 이진 상태는 BCEWithLogitsLoss. 그룹별 가중치 및 정규화 적용.
- 단일 배치 Overfit → 소규모 학습 → 본 학습 순으로 검증하고 설정은 로그에 기록.

### 0.8 비교 실험 및 평가

| 모델 | 구조 | 학습 방식 |
|---|---|---|
| A — Direct | 상태 직접 입력/출력 GRU | Single-step |
| B — Latent | Encoder + GRU + Decoder | Single-step |
| C — Proposed | B와 동일 구조 | Multi-step |

- A vs B: 잠재 공간 도입 효과. B vs C: 다단계 학습 효과.
- 데이터 분할, 초기 Context, 행동 시퀀스, 환경 조건을 동일하게 유지.
- Encoder·Decoder 포함 전체 파라미터 수와 실제 추론 비용을 측정하며 압축 효과를 미리 가정하지 않는다.
- 최소 제출 시 B/C 우선 비교. **A가 없으면 직접 상태 예측 대비 경량화 효과를 입증했다고 주장하지 않는다.**
- 정확도: Root Position Error, 방향 각도 오차, Muscle MAE 또는 관절 회전 오차, 가능하면 MPJPE. 착석 구현 시 점유 상태 및 상호작용 성공률.
- 예측 구간: 1, 15, 30, 60, 120프레임 (30Hz 기준 최대 4초).
- 효율: 전체 파라미터 수, 가중치 크기, 실제 학습 시간, Peak VRAM, 단일 단계 및 60프레임 Rollout 지연. CUDA 측정 시 Warm-up과 동기화 적용.
- 정성 평가: 전진, 정지, 회전, 속도 전환, 행동별 미래 분기, 가능하면 의자 근처/원거리 착석 및 기립.
- Unity 렌더링 FPS와 모델 추론 속도 및 통신 포함 지연 시간을 구분한다.
- AnimeGamer는 연구 배경과 구조적 비교 대상으로만 활용. 동일 조건에서 직접 실행하지 않았다면 정량적 성능 우위를 주장하지 않는다.
- Teacher가 생성한 데이터로 학습하므로 범용 영상 생성, 새로운 인간 동작 창조, 실제 물리 동역학 일반화를 입증하는 연구가 아니다.

### 0.9 전체 MVP 및 개발 로드맵

| 단계 | 주요 작업 | 완료 기준 |
|---|---|---|
| MVP-0 / Phase 1 (현재) | 에셋 연동, Teacher, 상태 기록·재현 | 기록된 VRM 움직임을 Animator Controller 없이 재현 |
| Phase 2 | 에피소드 생성, Python 전처리 | 유효한 State/Action/Next State 데이터 |
| Phase 3 | GRU 및 잠재 모델 학습, B/C 비교 | Ground Truth 미래 입력 없이 자기회귀 Rollout |
| MVP-1 / Phase 4 | JSON 출력, VRM 재생, 비교 및 분기 시각화 | 실제 모델 모션과 평가 결과 확보 |
| MVP-2 / Phase 5 | A 추가 비교, 의자 상호작용, 실시간 입력 | 전체 연구 목표의 추가 검증 |
| Phase 6 | 논문 및 시연 영상 자료 정리 | 재현 가능한 코드, 실제 수치, 스크린샷 및 구동 영상 |

- MVP-1은 제출 가능한 핵심 결과, 실시간 통신 없이도 작동. MVP-2는 최종 목표.
- 의자 상호작용은 Teacher 데이터 수집 단계부터 고려하되, 에셋 또는 자세 검증 실패 시 이동 중심 MVP 우선.
- ONNX, VRMA 내보내기, 복수 캐릭터, 자연어 입력, 복잡한 충돌·물리 시스템은 확장 목표.
- 순수 작업 시간 약 20시간 가정, 보고서·영상에 최소 5시간 확보. MVP-1 결과 확보 전 UI 디자인·부가 기능 금지.

### 0.10 프로젝트 산출물 및 개발 원칙

기존 Unity 프로젝트 구조를 유지하며 Python 학습 코드, 데이터, 체크포인트, 실험 결과를 분리한다.

```
PROJECT_SPEC.md
README.md
DEVELOPMENT_LOG.md
python/      (dataset, preprocess, model, train, evaluate, rollout, export)
data/        (raw, processed, metadata, normalization)
checkpoints/ (가중치, 모델 설정)
results/     (metrics.csv, training_history.csv, prediction_sequences, figures)
docs/        (asset_sources.md, methodology.md, experiment_notes.md)
```

- 보고서: Introduction, Related Work, Methodology, Experiments and Results, Conclusion and Future Work 5단계 구조.
  전체 구조도, 시연 영상 주요 장면, 실제 예측 결과 캡처, 정량 지표 및 한계 분석 포함. 에셋 출처·라이선스 기록.
- 실제 구현과 검증 여부, 발견된 문제, 사용자에게 필요한 Inspector 설정을 `DEVELOPMENT_LOG.md`에 기록.
- **측정하지 않은 결과를 임의로 작성하지 않는다.**
- 기존 프로젝트와 에셋을 먼저 조사하고 필요 이상으로 범용 아키텍처를 추가하지 않는다.
- Phase 1 검증 완료 전에는 모델 학습 및 후속 단계 구현을 확장하지 않는다.

---

## Phase 1 — Teacher Environment and State Pipeline (현재 실행 범위)

**목표:** Mixamo 애니메이션을 VRM 캐릭터에 적용하고, 캐릭터의 행동과 Humanoid 상태를 기록한 후
Animator Controller 없이 재현할 수 있는 학습 데이터 파이프라인을 구축한다. **이번 단계에서는 World Model 학습을 진행하지 않는다.**

사용자 완료 사항: Unity 프로젝트 생성, 방·가구 에셋 확보, 의자 에셋 확보, UniVRM 설치, VRM 캐릭터 Import, Mixamo 기반 Humanoid 애니메이션 FBX 확보.
이미 확보된 에셋을 다시 다운로드하거나 VRM을 FBX로 변환하지 않는다.

### Task 1. 프로젝트 및 에셋 조사
Unity 버전·렌더링 파이프라인, UniVRM 버전·VRM 규격, VRM Humanoid Avatar, Mixamo FBX, AnimationClip 목록·Rig 설정, 방·의자 Prefab 확인.
실제 에셋 이름과 경로를 기준으로 구현한다.

### Task 2. Humanoid Retargeting
- Mixamo FBX를 Humanoid AnimationClip으로 설정. 기준 Mixamo Avatar를 활용하거나 필요한 경우 개별 Avatar 생성.
- VRM 캐릭터는 자신의 Humanoid Avatar 유지.
- Idle, Walk, Run 및 착석 애니메이션을 VRM 캐릭터에서 재생.
- 별도 Standing Up 애니메이션이 없으면 Sitting Down을 역재생.
- 애니메이션 전환 및 Root Motion 설정 검증.

### Task 3. Teacher Environment 구축
TeacherScene: 단일 VRM 캐릭터, 방, 바닥, 의자, 착석 기준점.
Teacher Animator Controller 상태: Idle, Walk, Run, SittingDown, SittingIdle, StandingUp. Locomotion은 Blend Tree.
StandingUp이 없으면 SittingDown 역재생 후 Locomotion으로 정상 전환되는지 확인.

### Task 4. TeacherController 구현

```csharp
public struct ActionData
{
    public float moveForward;
    public float turn;
    public bool run;
    public bool sit;
    public bool stand;
}
```

이동·정지, 좌우 회전, 속도에 따른 애니메이션 전환, 의자 위치에 따른 착석 가능 여부 판단, 착석·기립,
착석 상태 이동 제한, 에피소드 초기화, 외부 코드에서 행동 입력 가능.
향후 자동 데이터 생성기에서도 동일하게 사용할 수 있어야 한다.

### Task 5. Humanoid State Pipeline 구현
클래스: `CharacterState`, `HumanoidPoseAdapter`, `StateRecorder`, `VRMPoseRenderer`, `SequencePlayer`.
HumanPoseHandler 기반을 우선 검증, 실패 시 HumanBodyBones Local Rotation. 두 방식을 동시에 완성할 필요는 없다.
수집 대상: Root Position, Root Rotation, Root Velocity, Humanoid Pose, Chair Position·Orientation, Chair Occupied, Action, Timestamp.
30Hz 목표. Animator와 UniVRM 업데이트 순서를 확인하고 실제 최종 자세를 기록.

```
State(t) → Action(t) → Simulation Update → State(t+1)
```

### Task 6. State Round-trip 검증
Teacher 움직임을 기록하여 JSON 저장 → 별도 VRM 캐릭터에서 Animator Controller·이동 제어 없이 기록된 상태만으로 재현.
검증 동작: Idle, Walk, Run, 방향 전환, SittingDown, SittingIdle, StandingUp. 확보되지 않은 애니메이션은 제외하고 기록.
Root 위치, 관절 자세, 골반 위치, 착석 위치 및 회전 데이터가 원본과 일치하는지 확인.

### Task 7. 자동 데이터 수집 준비
Round-trip 검증 성공 후 `ActionSequenceGenerator` 구현.
예: Idle → Walk → Run → Stop / Walk → Turn Left → Walk → Stop / Walk → Approach Chair → Sit → Stand.
행동 전환 시점, 이동 속도, 초기 위치·방향 다양화. 초기 약 1,000~5,000프레임 검증용 데이터만 생성.
데이터 구조와 상태 전이가 정상임을 확인하기 전에는 대규모 데이터셋을 생성하지 않는다.

### Acceptance Criteria
- [ ] VRM 캐릭터에서 Mixamo 애니메이션이 정상적으로 재생된다.
- [ ] TeacherController에서 행동 벡터를 입력받을 수 있다.
- [ ] Humanoid 상태를 코드에서 추출할 수 있다.
- [ ] 상태와 행동을 시간 순서에 맞게 기록할 수 있다.
- [ ] 기록된 모션을 JSON 파일로 저장할 수 있다.
- [ ] Animator Controller 없이 기록된 자세를 재현할 수 있다.
- [ ] 자동 행동 시퀀스로 데이터를 생성할 수 있다.
- [ ] 검증용 데이터셋을 확보한다.

### Phase 1 개발 원칙
- 기존 프로젝트를 유지하고 필요한 코드와 설정만 추가.
- UI 디자인, 실시간 네트워크 통신, 모델 학습, ONNX 연동, 복잡한 환경 시뮬레이션 제외.
- 각 기능의 실제 검증 여부와 발견된 문제를 `DEVELOPMENT_LOG.md`에 기록.
- 직접 실행할 수 없는 Unity Editor 작업은 사용자가 수행할 Inspector 설정과 검증 절차를 구체적으로 안내.

최종 파이프라인:

```
Mixamo Animation → VRM Teacher Character → State + Action Recording → JSON Dataset → VRM Pose Rendering
```

---

## Spec Change Log

| 날짜 | 변경 | 승인 |
|---|---|---|
| 2026-12-17 | 최초 작성 (사용자 작업 지시 원문 정리) | 사용자 제공 |
