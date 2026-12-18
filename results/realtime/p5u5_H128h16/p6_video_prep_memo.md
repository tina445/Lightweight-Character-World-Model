# P6 시연 영상 녹화 수단 조사 및 장면 목록 초안 (P5-U5 조사 메모)

- 작성 일시: 2026-12-18 (조사 전용; 패키지·툴 설치 미수행)
- 근거: `TrainWorld/Packages/manifest.json`, 시스템 설치 도구 조회, `PROJECT_SPEC.md` 0.5·0.8·0.9

## 1. 현재 환경의 MP4 녹화 수단 조사

| 수단 | 현재 상태 (2026-12-18 실측) | 장단점 및 P6 활용 적합성 | 설치/승인 필요 |
|---|---|---|---|
| **OBS Studio** (`C:\Program Files\obs-studio\bin\64bit\obs64.exe`, `obs-ffmpeg-mux.exe` 포함) | **설치됨** (즉시 사용 가능) | Unity Editor Game View(1280×720 또는 1920×1080, 30fps, H.264 MP4)를 실시간 녹화 가능. `InteractiveScene` 실시간 조작 시연(HUD·FPS·지연·키 입력 반영)과 `SimulationScene` 연속 재생 모두에 바로 적용 가능. | **없음 (즉시 가능)** |
| **Unity Recorder** (`com.unity.recorder`) | **미설치** (`TrainWorld/Packages/manifest.json`에 없음; 내장 `com.unity.modules.screencapture` 1.0.0만 존재) | 프레임 드롭 없는 결정론적 30 Hz MP4를 Unity Editor 내부에서 직접 생성 가능(`SimulationScene` Playback/Comparison에 유리). | Unity Registry 패키지 추가 승인 필요 |
| **CLI `ffmpeg` / Python 영상 인코더** (`cv2`, `imageio`, `imageio_ffmpeg`, `av`) | **모두 미설치** (`ffmpeg` PATH·Miniforge 부재; `lcwm` env에는 `PIL`, `matplotlib`만 존재) | 기존 PNG 프레임 시퀀스(`results/roundtrip/p4_sim/**`, `InteractiveDirector` 캡처)를 무손실 30fps MP4로 일괄 변환 가능. | `ffmpeg` 또는 `imageio-ffmpeg` 설치 승인 필요 |
| **Windows Xbox Game Bar** (`Microsoft.XboxGamingOverlay`) | `Get-AppxPackage` 미탐지 (미설치 또는 비활성) | Window 캡처용이나 현재 사용 불가 확인. | 권장하지 않음 |

### 권장 녹화 전략
1. **기본 경로(설치 없음)**: 이미 설치된 **OBS Studio**로 Unity Game View(1280×720, 30fps, MP4)를 녹화하고, 필요 시 자막/타이틀 카드를 편집한다. (실시간 시연과 오프라인 재생 모두 즉시 커버)
2. **선택 보강(사용자 승인 시)**: 결정론적 30 Hz 오프라인 비교 클립(`SimulationScene`)의 프레임 드롭을 완전히 없애려면 `ffmpeg` 또는 `com.unity.recorder` 중 1개 설치를 사용자에게 제안한다.

## 2. P6 시연 영상 장면 목록 초안 (목표 길이: 약 2분 30초 ~ 3분 30초)

> 연구 무결성 원칙: 모든 모델 예측 장면에 **모델명(A/B/C 또는 선정 C), `"모델 예측"` / `"Teacher GT"`, `Animator Controller: None (VRMPoseRenderer)`** 를 화면에 명시한다. 사전 제작 모션을 모델 출력으로 표시하지 않으며, 경계 보정(`enableRoomBounds`)을 켠 장면은 "표시 전용 보정"임을 명시하고 원본 무보정 한계 장면도 정직하게 포함한다.

| # | 구간 / 모드 | 씬 | 시연 내용 (PROJECT_SPEC 0.5·0.8 대응) | 목표 길이 |
|---|---|---|---|---:|
| 1 | **개요 & Animator 비의존 확인** | `SimulationScene` / Inspector | 프로젝트 구조(Teacher → Latent GRU World Model → VRM Pose Renderer), `PredictionVRM`의 `Animator.runtimeAnimatorController = None`, `Animator.enabled = false` 직접 확인 | 15초 |
| 2 | **오프라인 Playback — 전진·정지·속도 전환** | `SimulationScene` (Playback) | 테스트 에피소드(`p2_cmu_v1_7200` 등)에서 정지 → 걷기(전진) → 달리기(속도 전환) → 정지를 모델 예측 JSON으로 VRM 재생 + 자유 시점 카메라 회전 | 20초 |
| 3 | **오프라인 Comparison — B vs C (및 A 비교)** | `SimulationScene` (Comparison Overlay & Side-by-Side) | 동일 행동 윈도우에서 `Teacher GT`(파랑) vs **Model C**(주황) vs **Model B**(마젠타) 비교: 직진·달리기·좌/우 회전에서 B의 노출 편향 발산 대비 C의 안정성 시각화 (HUD 실시간 Root/Yaw 오차 표시) | 30초 |
| 4 | **오프라인 Comparison — 착석·기립** | `SimulationScene` (Comparison Side-by-Side & Overlay) | `sit_stand` 윈도우에서 의자 앞 접근 → 착석 → 유지 → 기립까지 GT와 Model C 나란히 비교 (`chair_occupied` 0→1→0 전환 확인) | 20초 |
| 5 | **Imagination — 동일 초기 상태 6개 미래 분기** | `SimulationScene` (Imagination) | 동일 초기 상태(t=8)에서 서로 다른 6개 행동(`정지 / 직진 / 달리기 / 좌회전 / 우회전 / 착석`)의 +0.5s / +1.0s / +2.0s 자세 복제본과 색상별 `LineRenderer` 이동 경로, 3각도 자유 시점 회전 (Model C vs B 대비) | 25초 |
| 6 | **실시간 조작 — 기본 이동·회전·속도 전환·정지** | `InteractiveScene` (P5-T3 최종 선정 모델, CPU 서버) | 키보드/자동 실입력으로 `W` 전진 → 정지 → `W+A/D` 좌·우 회전 → `W+Shift` 달리기 → 정지. HUD의 30 Hz 스텝, 왕복 RTT(~2 ms), 추론 지연(~1.6 ms), 렌더 FPS(~100 FPS) 표시 | 25초 |
| 7 | **실시간 조작 — 의자 원거리 착석 거부 vs 의자 근처 착석·유지·기립** | `InteractiveScene` | ① 의자 원거리/뒤쪽에서 `E` 입력 시 착석 불가 안내 및 조건부 게이트 차단 확인 → ② 의자 앞으로 접근 후 `E` 착석 → ③ 수 초간 무입력 착석 유지(자발 해제 없음) → ④ `E` 기립 후 자유 이동 복귀 | 35초 |
| 8 | **실시간 복구 & 한계 정직 공개** | `InteractiveScene` | ① `R` 리셋 및 서버 연결 끊김→안전 정지→자동 재연결 복구 → ② 원본 모델의 장기 표류/벽 통과 한계와 시연용 표시 경계 보정(`B` 토글) 비교 → ③ 30초 무입력 안정성 요약 | 20초 |
| 9 | **정량 결과 & 결론 카드** | 슬라이드 / 그림 (`results/figures/`, FK MPJPE) | A/B/C 파라미터·추론 비용·Horizon 오차·Unity FK MPJPE·실시간 지연 요약 표와 연구 한계(Teacher 모방 범위, SpringBone은 렌더링 효과) 정리 | 15초 |

### P6 착수 전 확인 사항
- 최종 실시간 녹화(장면 6~8)는 현재 학습 중인 **P5-T3 우수 모델(`p5focus_C_H128h16e5` 또는 `e21`)** 의 최종 실시간 검증 통과 후 수행한다.
- 장면 6~8은 사람 수동 키보드 조작 녹화(`manual`)와 재현용 자동 시나리오(`auto`) 중 어느 쪽을 주 영상으로 쓸지 P6 시작 전 확정한다.
