# 시연 영상 촬영 순서표 — 이동 MVP 우선 (`video_shotlist.md`)

- 담당: `docs-recorder` · 기준 시각: 2026-12-17 11:04 KST
- 제출 요건 근거: `docs/references/course_project_2026.md` (구동 장면 YouTube 링크 필수), `PROJECT_SPEC.md` 0.5 · 0.9 · 0.10.
- 현재 상태: **전체 장면 `[미촬영]`** (**Phase 1 완료 — `P1-V1` CMU 대체 기준 AC1~8 PASS [`msg_7f56367c5aef`]**, Phase 2 사용자 승인 대기, 모델 학습 `[미구현]`).

## 1. 촬영·편집 절대 원칙 (무결성 및 크레딧)
1. **역할·모드 정직 표기:** Teacher Animator 재생 장면과 학습 모델 추론 장면을 화면 자막으로 명확히 구분한다. **사전 제작 모션이나 Animator 출력을 모델 예측 결과로 표시하지 않는다.**
2. **CMU 단독 원칙:** 영상에 사용하는 모든 모션·기록·모델 예측은 출처가 확인된 **CMU MoCap(`gbionics/cmu-fbx`, rev `d18e9d3d…`)** 기반만 사용한다. Mixamo 샌드박스 캡처(`results/roundtrip/p1t2b_sandbox/*.png`)는 영상·보고서에 넣지 않는다.
3. **구배치 스틸 사용 금지:** `results/roundtrip/teacher_scene/seat_check_side_front.png`는 1차 빌더의 좌석 밑면 오측정(`0.48 m` → 배율 `0.7305`)으로 캐릭터가 좌석에 약 6 cm 묻힌 구배치이므로 최종 영상·보고서 정상 시연 컷으로 쓰지 않는다 (`DEVELOPMENT_LOG.md` 05:25). *(한계·디버깅 설명용으로만 선택 참조 가능.)*
4. **엔딩·설명란 필수 크레딧:**
   - VRM 아바타: 작성자 `tina` (VRoid Studio 2.17.1), VRM Public License 1.0 (`creditNotation: required`).
   - 모션 데이터(필수 사사 문구): *"The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217."* (변환 경로: cgspeed BVH → RancidMilk FBX → Hugging Face `gbionics/cmu-fbx`).
   - 환경·소프트웨어: `Pack Gesta Furniture #1`, `3D Game Asset - Table & Chair Sets` (Unity Asset Store), UniVRM 0.131.5 (MIT).

---

## 2. Part A — 이동 MVP 촬영 순서표 (Phase 1 검증 완료 직후 촬영)

목표 분량: 약 1분~1분 30초 (이동 중심 MVP 우선, Unity Editor 복구·P1-T3~T6 통과 후 촬영).

| 순서 | 장면 ID | 제목 | 목표 길이 | 씬 / 모드 | 촬영 내용 및 동작 시퀀스 | 화면 자막·오버레이 (근거 확인 후 기입) | 상태 |
|---|---|---|---|---|---|---|---|
| 1 | `M1` | 오프닝 및 Teacher 환경 소개 | 10–15 s | `TeacherScene.unity` | 방(12×12 m)과 VRM 1.0 캐릭터(`character.vrm`, URP MToon10 정상 렌더링)를 궤도/자유 시점으로 1회 조망. 본 연구가 픽셀 영상 대신 3D 구조화 상태를 예측함을 소개 | 프로젝트 제목, "Unity 6000.3.11f1 + UniVRM 0.131.5 / CMU MoCap 30 Hz" | `[미촬영]` |
| 2 | `M2` | Teacher 이동 동작 시연 (이동 MVP 핵심) | 20–25 s | `TeacherScene.unity` (Teacher Play) | `EpisodeRunner` 고정 30 Hz로 연속 이동 시연: `Idle`(`113_21` `f122–267`) → `Walk`(`16_15` `f16–50`) → 좌회전(`turn < 0`) → `Run`(`09_01` `f2–24`) → 우회전(`turn > 0`) → 정지(`Idle`) | "Teacher (Data Generation Only)" 배지, 실시간 행동 입력(`moveForward`, `turn`, `run`), 30 Hz 표시 | `[미촬영]` |
| 3 | `M3` | Animator 없는 State Round-trip 재현 (이동 MVP 핵심) | 20–25 s | `TeacherScene.unity` (Teacher vs Replay) | `M2`에서 기록한 `data/raw/p1t6b_indoor04.json` 등을 `VRMPoseRenderer` + `SequencePlayer`(Animator Controller 없음, Animator 비활성)로 재생. 좌(Teacher 원본)·우(JSON 재현 VRM) 병렬 비교 및 측면·정면 카메라 전환 | "Animator Controller OFF — JSON State Replay Only", 실측 오차(`results/roundtrip/p1t6b/p1t6b_summary.json`, G1 PASS): Root `0.0 m` / yaw `0.0°`, Hips `≤ 5.33e-7 m`, 본 회전 평균 `≤ 0.0332°` (개별 본 최대 `≤ 0.6031°`) | `[미촬영]` |
| 4 | `M4` | *(선택/확장)* 의자 착석·기립 및 재현 | 15–20 s | `TeacherScene.unity` (`Chair2` 배율 `0.6661` + `ChairURP`, `sit_accept 0.7 m/60°`) | 의자 접근(`0.7 m/60°`) → 26스텝 C1 smoothstep 정렬 → `SittingDown`(`113_15` `f42–94`) → `SittingIdle`(`f94–136`) → `StandingUp`(`f136–172`) → 이동 복귀 + 동일 시퀀스 Round-trip 비교 (`p1t6b_seat05`, `p1t6b_seat_wide01`) | "Chair Interaction (CMU 113_15, Chair2 scale 0.666, 0.7 m/60°)", `chair_occupied` 0→1(+27f)→0(+11f) 표시, Round-trip 오차(`p1t6b_summary.json`, Hips `≤ 4.81e-7 m`, 본 회전 평균 `≤ 0.0479°`) 기입 | `[미촬영]` |

---

## 3. Part B — World Model 추론 시연 촬영 순서표 (Phase 4~5, `[미구현]`)

목표 분량: 약 1분 30초~2분 (MVP-1 제출 필수: `W1`~`W3`; MVP-2 확장: `W4`).

| 순서 | 장면 ID | 제목 | 목표 길이 | 씬 / 모드 | 촬영 내용 및 동작 시퀀스 | 화면 자막·오버레이 | 상태 |
|---|---|---|---|---|---|---|---|
| 5 | `W1` | Playback Mode (모델 예측 단독 재생) | 20–25 s | `SimulationScene` `[미구현]` | 학습된 Model C 출력 JSON을 Animator Controller 없이 VRM에 적용해 연속 이동(전진→가속→회전→정지) 재생. 자유 시점 카메라 이동으로 3D 공간 일관성 시연 | "Autoregressive Rollout (No Future GT, No Animator)", 모델 크기·추론 지연 `[미측정]` | `[미구현]` |
| 6 | `W2` | Comparison Mode (Teacher vs B vs C) | 25–30 s | `SimulationScene` `[미구현]` | 동일 초기 Context(8f)와 동일 행동 시퀀스에 대해 Teacher 기준 / Model B(Single-step) / Model C(Multi-step horizon 8) [및 확보 시 Model A]를 나란히 재생해 장기(1~4초) 드리프트·자세 안정성 차이 비교 | "Same Context & Action Sequence", 구간별(1/15/30/60/120f) 오차 요약 `[미측정]` (`results/metrics.csv` 근거) | `[미구현]` |
| 7 | `W3` | Imagination Mode (행동별 미래 분기) | 25–30 s | `SimulationScene` `[미구현]` | 동일 초기 상태에서 `z`, `h`를 독립 복제한 4가지 행동(직진 Walk / 가속 Run / 좌회전 / 우회전 또는 정지)의 0.5 s·1.0 s·2.0 s 후 반투명 VRM 자세 복제본과 `LineRenderer` 이동 경로 동시 시각화 | "Future Branching from Identical Initial State (0.5s / 1.0s / 2.0s)" | `[미구현]` |
| 8 | `W4` | *(MVP-2 확장)* 의자 조건부 분기 / Interactive Mode | 15–20 s | `SimulationScene` `[미구현]` | 의자 근처 vs 원거리에서 동일 `sit` 명령 시 상태 전이 차이, 또는 실시간 키보드 입력 연속 예측 | 추론 지연·렌더링 FPS 분리 표기 `[미측정]` | `[미구현]` |
| 9 | `W5` | 결과 요약 및 크레딧 | 10–15 s | 슬라이드 / 엔딩 카드 | 핵심 정량 표(`results/metrics.csv` `[미측정]`), 한계 요약(Teacher 데이터 범위), VRM·CMU/NSF·Asset Store·UniVRM 크레딧 | 필수 사사 문구 전체 노출 | `[미제작]` |

---

## 4. 촬영 전 체크리스트 및 기존 캡처 분류

### 촬영 전 확인 사항 (G1 판정 후)
- [ ] 해상도 1920×1080, 30 fps 또는 60 fps 녹화 설정 통일 (`Teacher` 기록 자체는 고정 30 Hz).
- [ ] URP 머티리얼 분홍색 없음 확인 (`character.vrm` MToon10 20개 및 `Chair2` Play 인스턴스 `ChairURP` 적용 확인 완료, 08:53).
- [ ] UI 오버레이에 실제 측정된 근거 수치만 기입(`results/roundtrip/summary.json`, `wave2_motion_summary.json`, `results/metrics.csv`).
- [ ] YouTube 업로드 후 보고서 서론/실험 절에 링크 기입.

### 현재 저장소 스틸컷·시각 자료 분류 (2026-12-17 기준)
- **Wave 2 / `P1-T6b` 보정·착석 검증 참고 자료 (내부 검증·보고서 참고용, 구동 영상 대체 불가):**
  - `results/roundtrip/p1t6b/indoor03_vs_indoor04_strips.png` (`wave2_indoor03` → `p1t6b_indoor04` 보정 전후 프레임 비교; `p1t6b_summary.json`과 짝)
  - `results/roundtrip/p1t6b/p1t6b_seat05_contact_side_check.png`, `p1t6b_seat_wide01_contact_side_check.png` (`P1-T6b` 착석 `0.7 m/60°`·`Chair2` 배율 `0.6661` 측면 접촉 확인; `*_contact_frames.csv`와 짝 — 안정 수평 평균 `15.04`/`14.94 mm`, 순수 피부 수직 평균 `+1.21`/`+1.39 mm`)
  - `results/roundtrip/wave2_motion_frames.svg` (1차 보정 전후 프레임 시트; `wave2_motion_summary.json`과 짝)
  - `results/roundtrip/teacher_scene/seat04_contact_side_check.png` (`wave2_seat04` 보정 전 측면 접촉 참고; `seat04_contact_frames.csv`와 짝 — `t=94~195` 수평 평균 `87.44 mm`, 피부 최소 간격 평균 `+2.46 mm`)
- **CMU 변환 참고용 (내부 검증 스틸, 최종 구동 영상 대체 불가):**
  - `results/roundtrip/cmu_sandbox_check/16_{08,17,33,44}_vrm_4frames.png` (1차 4개 Generic 30 Hz VRM 재현 확인)
  - `results/roundtrip/cmu_analysis/{113_15,140_06,16_55}_side_frames.png` (원본 구간 분석용; `140_06`은 제외, `16_55`는 초기 실험 보존)
- **최종 시연·정상 결과 컷 사용 금지:**
  - `results/roundtrip/p1t6b/mixamo_vs_cmu_{before,after}_{34,side}.png` — 격리 PreviewScene 오프라인 육안 비교 전용(Mixamo 포함이므로 시연 영상·보고서 정상 결과 컷 사용 금지).
  - `results/roundtrip/teacher_scene/seat_check_side_front.png` — 0.48 m 밑면 오측정 구배치(6 cm 묻힘).
  - `results/roundtrip/p1t2b_sandbox/*.png` — Mixamo 기반 Wave 1 참고 캡처(학습·평가·시연 제외).
