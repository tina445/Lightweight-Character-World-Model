# P6-U1 Unity 비교·분기 촬영 사전 준비 점검 보고

- **점검 일시**: 2026-12-18 13:05 KST
- **담당 역할**: `unity-teacher`
- **상태**: **사전 준비 완료 (본 촬영 미착수 — M2 검증 완료 및 lead 촬영 시작 지시 대기)**
- **금지 준수 확인**: C# 수정, 원본 씬 저장, 설치, 직접 조작 촬영, 전체 디스플레이 캡처, 기존 P4 test 파일 로드, `test` 경로·원자료 접근, 평가/학습, `git`, 기존 산출물/OBS 설정 변경, 공용 보드/로그 수정 없음.

---

## 1. Unity Editor · `SimulationScene` 점검 결과

- **현재 열린 씬 보존**: `Assets/LCWM/Scenes/TeacherScene.unity` (`isDirty=False`, `isPlaying=False`, `sceneCount=1`).
- **`SimulationScene.unity` 읽기 전용 Animator 감사** (Additive 열기→닫기, 무저장):
  - `animators=2` (`PredictionVRM`, `GroundTruthVRM`), `animators_with_controller=0`, `enabled_animators=0`, `forbidden_components=0` (**PASS**).
- **대상 val 3사례 방 레이아웃 자동 매칭 확인 (`P2ManifestLookup.TryGetLayout`)**:
  - `p2_cmu_v1_8400` (`IdleWalkRunStop`): **`True`** (chair `(-1.92, 0.00, 0.79)`, table `(-1.88, 0.01, -1.04)`, decor `7`)
  - `p2_cmu_v1_8404` (`WalkLeftWalkStop`): **`True`** (chair `(-2.40, 0.00, 1.46)`, table `(-2.56, 0.01, -0.34)`, decor `7`)
  - `p2_cmu_v1_8402` (`WalkApproachSitStand`): **`True`** (chair `(0.96, 0.00, 1.29)`, table `(-0.79, 0.01, 1.04)`, decor `7`)
  - → 기존 `SimulationDirector.ApplyEnvironment()`로 C# 수정 없이 3개 val 사례의 정확한 실내 가구·의자 배치가 자동 복원된다.
- **`results/prediction_sequences/p6_e5/` 존재 여부**: 현재 `False` (M2 생성·검증 대기 중).

---

## 2. `SimulationScene` 임시 경로 연결 방안 (C# 무수정 · 씬 무저장 · P4 test 미로드)

- **사전 발견 위험**: 저장된 `SimulationScene.unity`의 `SimulationDirector` 기본값이 `autoLoadOnStart=True`, `playOnStart=True`, `comparisonGtPath/comparisonPredPath/imaginationBranchPaths = results/prediction_sequences/p4/...7202__s052...` (P4 `test` 경로)로 되어 있어, **그대로 Play를 누르면 P4 test 파일이 자동 로드**된다.
- **안전 연결 절차 (C# 변경·원본 씬 저장·P4 test 로드 모두 0건)**:
  1. Edit Mode에서 `TeacherScene.unity`(`isDirty=False`) 확인 후 `SimulationScene.unity`를 `OpenSceneMode.Single`로 연다(저장 금지).
  2. **Play 진입 전** Unity MCP(`Unity_RunCommand`)로 메모리 상의 `SimulationDirector` 필드만 초기화한다: `autoLoadOnStart = false`, `playOnStart = false`, `playbackJsonPath = ""`, `comparisonGtPath = ""`, `comparisonPredPath = ""`, `imaginationBranchPaths = Array.Empty<string>()`.
  3. Play Mode 진입 후 Unity MCP로 `results/prediction_sequences/p6_e5/`의 3사례(8400 s020, 8404 s026, 8402 s061) 각각에 대해:
     - 비교: `director.SetupComparison(gtPath, predPath, ComparisonStyle.SideBySide, "e5 · 학습 미사용·선정 val", 8)` (필요 시 `Overlay` 확인, 30 Hz 동기 재생)
     - 6분기: `director.SetupImagination(branchPaths, branchLabels, "e5 · 학습 미사용·선정 val", 8, new[]{15, 30, 60})` (`+0.5/+1.0/+2.0s` 반투명 복제본 + `LineRenderer` + `(+2s)` 배지)
     - `SimulationDirector`는 `displayModelOverride`를 상단 `SimulationHud`와 3D 월드 배지에 모두 표시하며, `"Animator Controller: None"`, `30 Hz` 프레임/초, 분기 `t=8→+15/+30/+60f = 0.5/1/2s`를 기본 출력한다. 본 촬영 직전 각 사례별로 배지 겹침·가구 가림·천장 상한(`SimulationCameraRig` `y ≤ 3.35 m`)을 육안 확인한다.
  4. 촬영 종료 후 Play 종료 → 저장 없이 `TeacherScene.unity`를 `OpenSceneMode.Single`로 재개해 `SimulationScene.unity` 원본 무변경·원복을 검증한다.

---

## 3. OBS Studio · Game View 단독 `1920×1080` 무음 캡처 점검 (읽기 전용)

- **OBS 상태**: OBS Studio `33.0.1` 실행 중 (`pid 46936`, `C:\Program Files\obs-studio\bin\64bit\obs64.exe`), `obs-websocket` 활성(`port=4455`, `auth_required=True`). 기존 프로파일·장면(`제목 없음` / `장면`) **미수정 보존**.
- **디스플레이 및 디스크**:
  - 단일 모니터 `1920×1080` (`WorkingArea 1920×1032`, 작업 표시줄 `48 px`).
  - 현재 Unity `GameView`는 도킹 상태(`671×677`, `SimCamera pixelRect = 671×377`).
  - `C:` 여유 공간 **`388.71 GB`**.
- **현재 OBS 장면(`장면`)의 그대로 사용 불가 항목 2건**:
  1. `디스플레이 캡쳐`(`monitor_capture`)가 `visible=True` 상태 → **전체 디스플레이 캡처 금지** 위반 소지.
  2. `데스크탑 오디오`(`wasapi_output_capture`, `스피커(EarPods)`)가 `enabled=True, muted=False, volume=1.0` 상태 → **시스템 오디오 배제** 위반 소지.
- **Game View 단독 `1920×1080` 무음 캡처 가능 여부 및 크롭·해상도 제약**:
  - **OBS 설정 보존 방안**: 기존 `제목 없음` 프로파일/장면을 건드리지 않고, 본 촬영 시 **별도 임시 OBS 장면 모음/프로파일(예: `LCWM_P6_Mute`)**을 사용하여 `monitor_capture`를 완전 제거하고 **`Window Capture`(WGC, 커서 비표시)**로 Unity 창만 지정, 모든 오디오(데스크톱·마이크) 음소거/비활성화한다.
  - **해상도·크롭 정직 보고 (단일 `1920×1080` 모니터 + C# 무수정·설치 금지 제약)**:
    - Unity Game View 해상도 프리셋을 `1920×1080`으로 고정하고 Game View를 최대화(`Shift+Space`) 또는 분리(Undock) 최대화하면 Unity 내부 렌더는 `1920×1080`이나, 단일 `1920×1080` 화면(`WorkingArea 1920×1032`)에서 창 제목 표시줄·Game View 툴바·에디터 바(`~60–120 px`)가 차지해 화면상 순수 뷰포트는 약 `1623×913` ~ `1800×1012` px로 표시된다.
    - 따라서 OBS `Window Capture` + **상하좌우 크롭(Unity UI 크롬 제거) → `1920×1080` 출력 캔버스 맞춤** 방식은 가능하나 **약 1.07~1.18배 업스케일**(순수 무크롭 1:1 픽셀 캡처는 단일 1080p 모니터 + 설치/C# 변경 금지 조건에서 불가)이 발생한다. (작업 표시줄 자동 숨김 + 분리된 Game View 최대화 시 유효 해상도를 최대 `~1800×1012` 이상으로 끌어올릴 수 있음.)
  - **인코더·FPS·드롭**: 현재 OBS 프로파일은 `NVENC H.264`(`obs_nvenc_h264_tex`, `p5`, `hybrid_mp4`, `1920×1080`, `60 fps`) 지원. 실제 프레임 드롭 0건·오디오 무음 검증은 본 촬영 착수 시 짧은 테스트 녹화 로그/통계로 확인 필요(`[미검증]`).
- **권장 저장 위치**: `C:\Users\user\Videos\lcwm_p6_e5\` (기존 `C:\Users\user\Videos`의 4개 파일 보존, 대용량 MP4 저장소 외부 분리, 파일 덮어쓰기 방지).
- **필요한 사용자/리드 확인 사항**:
  1. 본 촬영 시 OBS에서 기존 `제목 없음` 설정을 보존한 채 **별도 임시 장면 모음/프로파일(`Window Capture` 전용 + 오디오 전면 음소거 + 저장 경로 `C:\Users\user\Videos\lcwm_p6_e5\`)**을 사용할지(사용자 수동 전환/녹화 시작·정지 또는 별도 승인).
  2. 단일 1080p 모니터에서 `Window Capture` + Unity UI 크롭 후 `1920×1080` 맞춤(미세 업스케일)으로 진행할지 확정.
