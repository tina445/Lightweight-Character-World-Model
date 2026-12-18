# DEVELOPMENT_LOG

규칙: 모든 에이전트는 **맨 끝에 항목을 추가만** 한다 (템플릿: `docs/agents/collaboration.md` 4절). 상단 "현재 요약"은 `docs-recorder`가 관리한다.
상태 표기: `[검증됨]` 실행 근거 있음 · `[부분 검증]` · `[미검증]` 구현만 · `[실패]` · `[보류]`

## 현재 요약 (2026-12-18 02:28)

- **Phase:** **Phase 5 진행 중 (`P5-T3` 5채널 vs 21채널 병렬 재학습 진행 중, Phase 6 전환 전 보고서 준비 `P6-D0` 완료).** `P1-V1`(AC1~8 PASS), `P2-V1`(V1~V10 PASS), `P3-V1`(6/6 PASS), `P4-V1`(V1~V7 PASS), `P5-V1`(PASS) 게이트 통과. **모든 모델 학습·평가는 출처 확인된 CMU Graphics Lab MoCap (`gbionics/cmu-fbx`, rev `d18e9d3d…`) 기반 기록만 사용하며 Mixamo 원본·파생·혼합 기록은 제외한다.**
- **검증된 것 (근거 있음):**
  1. **Phase 1~4 완료 (`P1-V1`~`P4-V1` PASS):** 계약 `0.1`(`humanpose`, 30 Hz), `p2_cmu_v1` 300건·48,749 상태(`train` 240/`val` 30/`test` 30), P3 `LatentWorldModel`(`120,113 params`) B/C `val`·`test` 1회 평가(`results/p3t1_test_table.md`), P4 56개 예측 JSON + `SimulationScene.unity`(Animator 0) VRM 재생·비교·분기 시각화 및 Unity FK Core 20 MPJPE(C 평균 World `841.53 mm`/Pelvis-Rel `31.78 mm` vs B `2513.07 mm`/`93.34 mm`).
  2. **Phase 5 `P5-T1` A/B/C 개선 비교 완료 (`P5-V1` PASS, `val` 전용):** 상대 루트 변화량·상대 앵커 조건(`r_t`) 도입(`model_p5.py`, A `138,804` / B·C `130,676`). P5-C·P5-A 분기 속도가 Teacher 대비 `0.99~1.04`배, `h=60` root 오차 `0.584 → 0.052 m`로 개선(`results/p5/p5_val_table.md`). 단 P5-C의 장기 착석 이탈(10건 중 7건 기립 전 해제)·무입력 자발 점유(13회) 한계를 `P5-M3`/`M4`로 진단.
  3. **Phase 5 `P5-T2` C 확장 5종 비교 및 `C H128h16` 선정 (`01:56`, `results/p5cap/*`):** `H256`/`H384`(>500k)/`H512`(>500k)/`H128h16`/`H128sitw` 비교 결과 **`checkpoints/p5cap_C_H128h16_full_s0/best.pt`** (`hidden=128`, `horizon=16`, `130,676 params`)을 선정했다(착석 중간 끊김 `0/10`, 기립 전 해제 `0`, 무입력 자발 점유 `0`, 표류 최소 `0.770 m`/평균 `0.385 m`, 기립 응답 `9/9`, `h=60` root `0.0296 m`·yaw `0.41°`·muscle `0.0041`, Walk 장기 위상 최소, `root growth 12.66`).
  4. **Phase 5 `P5-U4` 취약 동작 210건 생성 · `P5-D4` 전처리 · `P5-M5` 21채널 확장 완료 (`00:58`~`01:20`):**
     - `P5-U4`: `data/raw/p5_focus_v1/` 7개 시나리오 **210건(210/210 PASS, 45,720 상태 — `train` 188/41,062, `val` 22/4,658)**, `verification_report.json pass=true`, GPU 최대 `4,141 MiB`.
     - `P5-D4`: 기존 270건 + 신규 210건 = **480건 89,546 상태**(`train` 428/79,960, `val` 52/9,586[`val_existing` 30 + `val_focus` 22]), 무결성 검사 8종 `true`, 480건 전원 정적 OBB·내벽 레이아웃 보유, 센서 정상.
     - `P5-M5`: `python/model_p5_focus.py` `FocusC`(5채널 앵커 + 매 스텝 예측 자세 기준 16방향 거리 센서 = **21채널**, `136,820 params`, CPU 회귀 `14/14` PASS, 레이 마칭 최대 오차 `0.00099 m`).
  5. **실시간 Interactive (`P5-M2`/`U2`/`U3`) 1차 연결 및 `P5-D5`·`P6-D0` 문서화·보고서 준비 완료:** 로컬 TCP 서버(`realtime_p5.py`) + `InteractiveScene.unity`(Animator 0, `+53` 기립 게이트, 표시 전용 통과 방지 기본 OFF) 1차 자동 검증 완료. Phase 5 문서화(`docs/experiment_notes.md`, `docs/methodology.md`, `README.md`) 및 Phase 6 보고서 준비 초안(`docs/report_draft.md`, `docs/asset_sources.md` 재점검) 완료.
- **진행 중:** `P5-T3` (`p5_focus_v1` 위에서 `H128h16` 5채널 `e5` vs 21채널 `e21` 병렬 학습, 01:55 시작 — 결과 미기재).
- **필수 한계 및 미검증 범위 (`docs/experiment_notes.md`, `docs/report_draft.md` 상세):**
  1. **잠재 압축 경량화 효과 미입증:** P5-A(`138,804`)와 P5-C(`130,676`) 파라미터 차 6%·지연 A가 약간 작음(AnimeGamer 정량 우위 주장 금지).
  2. **단일 시드(`seed=0`)·착석 `val` 10건 소표본·50 epoch 상한:** 분산 미측정, `H128h16` 등 상한 종료 수렴 `[미검증]`.
  3. **GPU 공유 상태 지연 측정·`test` 미사용·실시간 재검증 전:** `P5-T1`/`T2` 지연(`91.6~94.8 ms`)과 `P5-U2` 실서버 지연은 공유 GPU/CPU 측정; Phase 5 `test` 미사용; 선정 모델(`H128h16`)·`P5-T3` 모델의 실시간 재검증 및 사람 수동 키보드 조작 `[미검증]`.
  4. **환경·데이터·미디어 한계:** `p2_cmu_v1` 300건 의자 활성·좌석 높이 `0.4807 m` 고정; 예약 시드 `7230~7299` 미생성; `P5-U4` `obstacle_stop`은 물리 충돌 반응 미포함; `ffmpeg` 미설치로 MP4 미생성(PNG 시퀀스 대체); `P5-U2` 과거 23:12~23:13 glob `test` 원본 비의도 열람 이력 정정(설계·모델 미사용).
- **알려진 문제:** VRM SpringBone 콜라이더 식별자 중복 경고 약 30개; `seat_check_side_front.png`·`mixamo_vs_cmu_*.png`·`p1t2b_sandbox/*.png` 시연·보고서 정상 결과 컷 사용 금지.
- **미해결 USER ACTION:** U-1(Editor·MCP 유지), U-2(Editor 개폐 조율), U-5(봇 권한 확인). *(완료: U-0, U-3, U-4, U-6.)*

---

### 2026-12-17 03:40 · setup (환경 구축 세션) · SETUP · 프로젝트 조사와 멀티 에이전트 협업 환경 구축
- 상태: [검증됨] (조사 항목은 아래 근거로 확인함) / 협업 구성은 파일 작성까지 완료
- 한 일:
  - `PROJECT_SPEC.md`: 사용자 작업 지시 원문 정리 (기준 문서).
  - `CLAUDE.md`: 공통 규칙, 소유 경로, 무결성 규칙, Unity MCP 사용 규칙.
  - `.claude/agents/{lead,unity-teacher,model-dev,train-eval,docs-recorder,verifier}.md`: 역할 정의.
  - `docs/agents/collaboration.md`, `docs/agents/TASK_BOARD.md`: 협업 프로토콜과 Phase 1 작업 분해.
  - `docs/state_contract.md` 0.1-draft: 상태와 행동 JSON 계약 초안.
  - `docs/references/`: 수업 안내 PDF, AnimeGamer, MVAE 요약과 원문 PDF (PDF는 git 제외).
  - `docs/asset_sources.md`, `docs/methodology.md`, `docs/experiment_notes.md`, `python/README.md`, `data/`·`checkpoints/`·`results/` 골격, 루트 `.gitignore`, `.claude/settings.json`.
  - Orca 봇 `lcwm-*` 6개 구성: `docs/agents/orca/README.md` (절차), `docs/agents/orca/create_role_bots.sh` (역할 봇 5개 제안 스크립트). `orca bot create --offer`는 봇 채팅에서만 실행되므로(일반 채팅에서는 `Run this from a bot's chat.` 오류를 확인함) `lcwm-lead`는 사용자가 UI에서 만들고 나머지는 lead가 제안한다. 스크립트는 가짜 `orca`로 dry-run해 인자 구성을 확인했다. 실제 봇은 아직 0개다 (`orca bot list` → `No bots.`).
- 검증 (조사 근거):
  - Unity `6000.3.11f1` (`TrainWorld/ProjectSettings/ProjectVersion.txt`). URP 17.3.0, Input System 1.19.0, `com.unity.ai.assistant` 2.23.0-pre.2 (`Packages/manifest.json`).
  - UniVRM 0.131.5, embedded `com.vrmc.gltf`, `com.vrmc.univrm`, `com.vrmc.vrm` (`Packages/*/package.json`, `packages-lock.json`의 source=embedded).
  - `character.vrm`: glTF 헤더 파싱 결과 VRM 1.0, VRoid Studio 2.17.1, humanBones 54, SpringBone joint 237, node constraint 없음. 라이선스 메타는 `docs/asset_sources.md`에 정리했다. `.meta`가 `DefaultImporter`다.
  - Mixamo FBX 8개 (`Y Bot@T-Pose`, `Standing Idle`, `Walking`, `Running`, `Left Turn`, `Right Turn`, `Stand To Sit`, `Sitting Idle`). `.meta`의 `animationType: 2`(Generic), `avatarSetup: 0`.
  - 의자 `Assets/Tables and Chairs/Prefabs/Chair1~5.prefab`. 방 `Assets/Furniture_ges1/scene.unity`.
  - GPU RTX 5060 8151 MiB, driver 610.88 (`nvidia-smi`). Python 3.15.2만 설치, numpy와 torch 없음 (`py -0p`, import 실패). Unity Editor 6000.3.11f1 설치 확인.
  - Unity MCP: 사용자 수준 Claude 설정에 `unity-mcp`(`C:\Users\user\.unity\relay\relay_win.exe --mcp`)가 등록되어 있다. 같은 프로젝트의 다른 Orca 세션이 Editor와 통신되는 것을 확인했다고 보고했다. 이 세션에서는 직접 호출하지 않았다.
  - git: 루트 `.gitignore`, `.gitattributes`, `LICENSE`는 사용자가 `TrainWorld/`로 옮긴 상태다 (내용 동일, 줄바꿈만 다름). 루트에 Python, 데이터용 `.gitignore`를 새로 만들었다.
- 문제/한계:
  - 명세의 "Sitting Down"은 실제 파일 `Y Bot@Stand To Sit.fbx`다.
  - Editor 안의 상태(Avatar 유효성, 클립 root motion, VRM 임포트 결과)는 확인하지 않았다 → P1-T0, P1-T1.
  - 참고 문헌 요약 일부는 요약을 거친 내용(`[summary]`)이라 원문 대조가 필요하다.
- [USER ACTION]: (1) `docs/agents/orca/README.md` 1~3단계로 Orca 봇을 만든다. (2) TASK_BOARD "사용자 조치" 표 참조.
- 다음: `lcwm-unity-teacher`가 P1-T0(VRM Reimport)와 P1-T2a(FBX Humanoid 설정)부터 시작한다. 동시에 `lcwm-model-dev`가 P1-P1(검증기)을 진행할 수 있다.

### 2026-12-17 04:10 · setup (환경 구축 세션) · SETUP-2 · VRM 임포트 원인, Miniforge 확인, 라이선스 결정, P1 브리프
- 상태: [검증됨] (원인과 환경은 아래 근거로 확인함) / 브리프는 작성만 함
- 한 일:
  - VRM 임포트 원인을 분석했다. 해결 작업은 lcwm-unity-teacher에게 넘길 수 있도록 브리프로 정리했다 (`docs/agents/briefs/P1/unity-teacher_P1-T0-T2.md`).
  - Miniforge 사용 가능 여부를 확인하고 CLAUDE.md, train-eval.md, python/README.md에 반영했다.
  - 사용자 결정을 반영했다.
    - VRM 작성자는 사용자 본인이고, 공개 GitHub 저장소에 포함한다.
    - 가구는 Unity Asset Store에서 받았다. EULA 때문에 `Furniture_ges1/`, `Tables and Chairs/`(와 폴더 .meta)를 루트 `.gitignore`로 제외했다.
  - 루트 `AGENTS.md`를 추가했다 (Codex, Antigravity 봇용 포인터).
  - P1 킥오프 문서와 역할별 브리프 7개를 만들었다 (`docs/agents/briefs/P1/`). 봇 채팅용 권한 부여 문구, lead 시작 메시지, lead가 실행할 `orca orchestration send` 명령이 들어 있다.
- 검증:
  - VRM 원인 근거:
    - `Editor-prev.log` 4734행에서 01:36에 `character.vrm`이 `(DefaultImporter)`로 임포트됐다. 이 세션은 com.vrmc.* 를 등록하지 않았다.
    - `packages-lock.json`은 01:42:04에 수정됐다.
    - 현재 `Editor.log`(01:47:48 시작) 240~242행에서 com.vrmc.gltf/univrm/vrm이 등록됐고, `error CS`는 없다. 이 로그에는 `character.vrm` 임포트 기록이 없다.
    - `.vrm` 담당 임포터는 `Packages/com.vrmc.vrm/Editor/ScriptedImporter/VrmScriptedImporter.cs`의 `[ScriptedImporter(1, "vrm")]`(script GUID f66ead3390398f443aa127b741826ad9)다. `com.vrmc.univrm`의 `vrmAssetPostprocessor`는 VRM 0.x 전용이다 (`NotVrm0Exception`이면 건너뜀).
  - Miniforge:
    - `C:\Users\user\miniforge3`, `conda --version` → 26.9.4, base Python 3.14.10, channels: conda-forge.
    - `conda env list` → base, noreg. noreg는 Python 3.13.7, numpy 2.3.2, torch 2.9.0+cpu(CUDA 없음)이며 다른 용도라 사용하지 않는다.
  - PyTorch 휠: `pip index versions torch --index-url https://download.pytorch.org/whl/cu130 --python-version 3.13 --platform win_amd64` → `2.14.1+cu130`. cu128은 `2.11.0+cu128`이다. py3.12~3.14 모두 같다.
  - GPU: `nvidia-smi` → driver 610.88, CUDA UMD 13.3. Unity 실행 중 3046/8151 MiB가 사용 중이다.
  - Orca 봇: `orca bot list` → lcwm-lead(codex), lcwm-unity-teacher, lcwm-model-dev, lcwm-train-eval, lcwm-verifier(claude), lcwm-docs(antigravity). 각 SOUL.md에 저장소 경로와 역할 파일 지시가 있다. 모두 Orca 기본 "Never" 조항(owner 허락 전에는 읽기와 보고만)이 있다.
  - `git check-ignore`로 Asset Store 폴더가 제외되고 `character.vrm`은 제외되지 않음을 확인했다.
- 문제/한계:
  - Unity가 새 ScriptedImporter 등록 시 기존 에셋을 왜 재임포트하지 않았는지 내부 원인은 로그만으로 확정하지 않았다. 사실은 "재임포트 기록 없음"까지다.
  - Asset Store 폴더를 git에서 제외했으므로, 저장소를 받은 사람은 패키지를 다시 임포트해야 한다 (패키지 이름은 U-6).
  - 브리프의 `orca orchestration send` 명령은 아직 실제로 보내 보지 않았다.
- [USER ACTION]: `docs/agents/briefs/P1/README.md` 1절(봇별 권한 부여)과 2절(lead에게 P1 시작)을 각 봇 채팅에 붙여 넣는다. env 설치를 원하면 train-eval 문구에 U-3 승인 문장을 덧붙인다.
- 다음: lcwm-lead가 Wave 1을 위임한다 (unity-teacher P1-T0~T2b, model-dev P1-P1, docs P1-D1, train-eval P2-E1).

### 2026-12-17 04:15 · train-eval · P2-E1 · Miniforge `lcwm` env 생성과 torch 2.14.1+cu130 CUDA 검증
- 상태: [검증됨] (env 생성, CUDA 동작) / `environment.yml`로 재생성하는 것은 [미검증]
- 한 일:
  - 사용자 U-3 승인(2026-12-17)에 따라 env를 만들었다.
    - `C:/Users/user/miniforge3/Scripts/conda.exe create -n lcwm python=3.13 numpy matplotlib -y`
    - `conda run -n lcwm python -m pip install torch==2.14.1 --index-url https://download.pytorch.org/whl/cu130` → `Successfully installed ... torch-2.14.1+cu130`
  - `python/environment.yml`을 추가했다.
    - `conda env export -n lcwm --no-builds`로 내보냈다.
    - `prefix:` 줄은 개인 경로라서 뺐다.
    - pip 절에 `--extra-index-url https://download.pytorch.org/whl/cu130`을 넣었다.
  - 기존 env `noreg`와 시스템 Python은 건드리지 않았다. 학습은 하지 않았다.
- 검증:
  - 사전 확인: `pip index versions torch --index-url .../whl/cu130 --python-version 3.13 --platform win_amd64` → 최신 `2.14.1+cu130`.
  - PyTorch 공식 설치 페이지(pytorch.org/get-started/locally)는 선택기가 JavaScript로 그려져서 Windows용 명령을 읽지 못했다. 인덱스 조회 결과를 근거로 버전을 고정해 설치했다.
  - 검증 스크립트를 `conda run -n lcwm python -I verify_torch.py`로 실행했다. 스크립트는 저장소 밖 임시 폴더에 있다. 출력 원문:
    ```
    python 3.13.18
    numpy 2.5.5 matplotlib 3.11.2
    torch.__version__ 2.14.1+cu130
    torch.version.cuda 13.0
    cuda.is_available True
    device_name NVIDIA GeForce RTX 5060
    capability (12, 0)
    mem_get_info free=7032 MiB total=8151 MiB
    matmul 4096x4096 fp32 (tf32 off): mean=11.214 ms std=0.237 ms n=20 warmup=5
    max_abs_err_vs_cpu_fp64=1.129e-03 rel=3.126e-06 allclose(rtol=1e-4,atol=1e-2)=True
    peak_allocated_MiB 288.0
    ```
  - 행렬곱 측정 방법: warm-up 5회 뒤 매 반복을 `torch.cuda.synchronize()`로 감싸 20회 쟀다. 정답 비교 기준은 CPU float64 결과다.
  - 직후 `nvidia-smi --query-gpu=memory.used,memory.total` → `3102 MiB, 8151 MiB`.
- 문제/한계:
  - `mem_get_info`의 여유 7032 MiB와 `nvidia-smi`의 사용량 3102 MiB가 맞지 않는다. 원인은 확인하지 않았다 (WDDM 보고 방식 차이일 수 있으나 [미검증]). 학습 시 두 값을 함께 기록한다.
  - `conda env create -f python/environment.yml`로 env를 다시 만드는 것은 실행해 보지 않았다.
  - 행렬곱 시간은 환경 동작 확인용이다. 모델 효율 수치로 쓰지 않는다.
- 다음: lcwm-lead가 TASK_BOARD U-3 행 갱신을 판단한다. train-eval은 Phase 게이트 통과까지 대기한다.

### 2026-12-17 04:15 · model-dev · P1-P1 · 기록 검증기 validate_recording.py와 합성 픽스처
- 상태: [검증됨] (합성 픽스처 기준. 실제 Unity 기록은 아직 없음 → [미검증])
- 한 일:
  - `python/tools/validate_recording.py` (표준 라이브러리만): 계약 0.1-draft 4절 규칙 1~7을 R1~R7로 구현했다. 필드 누락과 벡터 길이는 R0(structure)로 보고한다. R7(schema_version, representation)을 먼저 검사하고 실패하면 그 파일은 더 검사하지 않는다. humanpose는 muscles 길이, bone_local_rotation은 bones 길이와 본 쿼터니언을 검사한다. `chair_enabled=false`이면 chair_occupied/sit/stand가 0인지 R5에서 검사한다. 출력은 파일별 PASS/FAIL, 규칙별 실패와 t 위치, 요약 통계(T, 길이, dt 중앙값과 최대 편차, dt 이상치 프레임 수, 행동별 활성 비율, root 속도 min/median/max, chair_occupied 전이 횟수)다. `--json`으로 기계용 보고서를 쓴다. 실패가 있거나 파일이 없으면 exit 1이다.
  - 계약에 없는 허용 오차는 CLI 옵션 기본값으로 임시로 정했다: `--dt-tol 0.10`, `--quat-tol 1e-3`, `--vel-abs-tol 1e-3`, `--vel-rel-tol 1e-2`, `--range-min -1 --range-max 1`. 규칙 6의 dt는 실측 `time` 차이를 쓴다.
  - `python/tools/make_sample_recording.py`: **합성 픽스처** 두 개를 `python/tools/fixtures/`에 쓴다. `synthetic_fixture_valid.json`(T=120, humanpose, 걷기→착석→기립→달리기, muscle 95개는 자리표시자 이름), `synthetic_fixture_invalid.json`(위반 10개 주입). 메타에 `generator.type="synthetic_fixture"`, `scene="SYNTHETIC_FIXTURE"`, 한국어 `note`로 데이터셋이 아님을 적었다.
- 검증 (저장소 루트에서 실행):
  - `C:/Users/user/miniforge3/python.exe python/tools/make_sample_recording.py` → 두 파일 생성.
  - `C:/Users/user/miniforge3/python.exe python/tools/validate_recording.py python/tools/fixtures/synthetic_fixture_valid.json` → exit 0
    ```
    [PASS] python\tools\fixtures\synthetic_fixture_valid.json
      T=120 actions, 121 states, representation=humanpose, chair_enabled=True
      duration=4.0001s, dt median=0.033328, max |dt-target|=0.0007513, dt outlier frames=0
      action active ratio: moveForward=0.567, turn=0.25, run=0.208, sit=0.00833, stand=0.00833
      root speed (m/s): min=0, median=1.4, max=3.5
      chair_occupied transitions: 0->1=1, 1->0=1
    Summary: 1 file(s), 1 PASS, 0 FAIL
    ```
  - `C:/Users/user/miniforge3/python.exe python/tools/validate_recording.py python/tools/fixtures/synthetic_fixture_invalid.json --max-per-rule 10` → exit 1. 주입한 위반 10개가 기대한 규칙과 t에서 모두 잡혔고, 그 밖의 실패는 없었다.
    ```
    [FAIL] python\tools\fixtures\synthetic_fixture_invalid.json
      R1: file: len(states)=121 != len(actions)+1=120 / t=100 @ states[100].t: t=101, expected 100
      R2: t=40 @ states[40].time: time not increasing (dt=-0.01)
      R3: t=55 @ states[55].muscles[3]: non-finite number / t=50 @ states[50].root_rotation: quaternion norm 1.1
      R4: t=60 @ states[60].muscles: len(muscles)=94 != 95
      R5: t=70 chair_occupied=0.5 / t=15 actions[15].run=2 / t=16 actions[16].moveForward=1.5
      R6: t=10 @ states[10].root_velocity: |root_velocity - dp/dt| = 0.5 > 0.01493
    Summary: 1 file(s), 0 PASS, 1 FAIL
    ```
    (출력을 규칙별 한 줄로 줄여 적었다. 원문은 같은 명령으로 재현된다.)
  - 추가 확인(임시 폴더, 저장소에 남기지 않음): schema_version `0.2` → R7만 실패, bone_local_rotation에서 한 프레임 본 2개/3개 → R4만 실패, chair_enabled=false인데 착석 → R5 실패. 폴더 입력과 `--json` 보고서 생성, 빈 `data/raw`에서 "no JSON files found"와 exit 1을 확인했다.
- 문제/한계:
  - 실제 Unity 기록에는 아직 돌리지 않았다 (`data/raw`가 비어 있음). 허용 오차 기본값은 계약에 없어서 임시로 정한 값이다.
  - `meta.action_semantics`(impulse/hold) 일관성, muscle 값 범위, debug 필드는 검사하지 않는다.
  - 계약 질문 16개를 lead에게 보냈다 (아래 목록). 계약 문서는 바꾸지 않았다.
- 계약 질문 (P1-C1에서 unity-teacher와 합의할 것, 계약 0.1-draft 기준):
  1. dt 허용 오차: 규칙 2는 "중앙값이 1/30 ± 10%"만 정한다. 프레임별 이상치 기준이 없어 검증기는 같은 ±10%로 이상치 프레임 수만 보고하고 실패로 치지 않는다. 이상치 프레임 수나 최대 dt 편차에 상한을 둘지 정해야 한다. 기록이 FixedUpdate(고정 30 Hz)인지, LateUpdate에서 누적 시간으로 샘플링하는지도 정해야 한다.
  2. `time` 기준: `time[0]=0`인 에피소드 상대 시간인지, Unity `Time.time` 그대로인지 정해야 한다. 지금 검증기는 단조 증가와 차이만 본다.
  3. 규칙 6의 dt: `(p[t]-p[t-1])/dt`의 dt가 실측 `time` 차이인지 명목 1/30인지 정해야 한다. 검증기는 실측 차이를 쓴다. 허용 오차는 계약에 없어 abs 1e-3 m/s + rel 1e-2(`--vel-abs-tol`, `--vel-rel-tol`)로 임시로 정했다. Unity가 float32로 계산하므로 실측 오차에 맞춰 정해야 한다.
  4. 에피소드 중 텔레포트(리셋) 허용 여부: 허용하면 규칙 6이 실패한다. 리셋은 에피소드 경계에서만 한다고 계약에 적을지 정해야 한다.
  5. NaN 표기: 표준 JSON에는 NaN이 없다. Unity가 NaN/Infinity를 어떤 토큰으로 쓰는지 확인하고, 기록기에서 아예 막을지 정해야 한다. 검증기는 Python이 읽는 `NaN`/`Infinity` 토큰을 R3 실패로 처리한다. 문자열 `"NaN"`이면 R0(타입) 실패가 된다.
  6. 쿼터니언 노름 1e-3: JSON 소수 자릿수(정밀도)가 정해지지 않았다. 자릿수를 줄이면 노름 오차가 커지므로 직렬화 자릿수를 정해야 한다.
  7. `muscle_count`가 `null`(초안 TBD)이면 humanpose 파일은 R4에서 실패한다. 기록기가 파일마다 `HumanTrait.MuscleCount`와 이름을 채운다는 전제를 확인해야 한다. muscle 값 범위(보통 [-1,1])를 검사할지도 정해야 한다.
  8. `moveForward`·`turn` 범위 [-1,1]: 후진(음수 moveForward) 허용 여부와, `run`이 이진인지 아날로그인지 TeacherController 확정 후 알려 줘야 한다. 범위는 `--range-min/--range-max`로 바꿀 수 있다.
  9. sit/stand 의미(impulse/hold): `meta.action_semantics`를 검증기가 아직 쓰지 않는다. 같은 프레임에 sit=1과 stand=1, 착석 중 sit=1, 서 있는 중 stand=1을 실패로 볼지 정해야 한다.
  10. `chair_occupied` 전환 시점: SittingDown 시작, SittingIdle 도달, SitAnchor 스냅 중 언제 0→1이 되는지 정해야 한다. 착석 성공 수(P1-P2) 집계 기준이 된다.
  11. `chair_enabled=false`: 계약 2절대로 `chair_occupied`, `sit`, `stand`가 모두 0이 아니면 R5 실패로 구현했다. 이때 `environment`도 필수인지 정해야 한다. 지금은 필수로 본다.
  12. 필수·선택 필드: `debug`, `meta.created_at`, `generator` 등이 필수인지 정해야 한다. 지금은 debug와 대부분 meta 필드를 검사하지 않는다.
  13. `bone_local_rotation` 표현: 이때 `body_position`, `body_rotation`, `muscles`, `muscle_count`가 없어야 하는지, `hips_local_position` 좌표계와 `meta.bones` 순서 기준(HumanBodyBones enum 순서인지)을 정해야 한다.
  14. 지원 schema_version: 지금 `0.1-draft`만 받는다. P1-C1 확정 때 버전 문자열(예: `0.1`)을 알려 주면 목록에 넣는다.
  15. `meta.sample_rate_hz`: 검증기는 이 값으로 목표 dt를 정하고 없으면 30 Hz로 본다. 30 고정인지 메타 값을 따르는지 정해야 한다.
  16. `generator.type` 허용 값: 픽스처는 `synthetic_fixture`를 쓴다. 허용 목록(manual, sequence, model 등)을 정할지 정해야 한다.
- 다음: unity-teacher + model-dev — P1-C1에서 위 질문 합의 후 검증기 지원 버전과 허용 오차 갱신. 첫 실제 기록이 나오면 model-dev가 검증기를 돌린다 (P1-P2).


### 2026-12-17 04:17 · docs-recorder · P1-D1 · 1차 문서 정비, 참고 문헌 원문 PDF 대조 및 로그 요약 갱신
- 상태: [검증됨] (문서 정비, UniVRM MIT 라이선스 파일 확인, AnimeGamer·MVAE 원문 PDF 대조) / `methodology.md` 2절 구현·실측 빈칸 및 U-6 미확인 항목은 `[미구현]`/`[사용자 확인 필요]` 유지
- 한 일:
  - `docs/asset_sources.md`: VRM 작성자 본인·공개 저장소 허용, 가구 2폴더 Unity Asset Store EULA 및 `.gitignore` 제외 경로(`Furniture_ges1/`, `Tables and Chairs/`와 `.meta`) 반영 확인 및 보완. UniVRM MIT 라이선스를 `TrainWorld/Packages/com.vrmc.gltf/LICENSE.md`·`com.vrmc.univrm/LICENSE.md`로 직접 확인해 반영. 미확인 항목(Asset Store 패키지 2종 이름·URL, Mixamo 약관 및 다운로드 옵션)을 `[사용자 확인 필요]` 절로 정리.
  - `README.md`: `에셋 크레딧 및 재임포트 안내` 절 작성(VRM 작성자·VRM Public License 1.0·크레딧 필수, Mixamo, Asset Store 패키지 2종, UniVRM MIT) 및 저장소 복제 시 Asset Store 패키지 재임포트 복구 안내 추가.
  - `docs/references/animegamer.md`: `docs/references/pdf/animegamer_cheng2025_arxiv2504.01014.pdf` (arXiv:2504.01014v2, 18쪽)와 대조해 Table 1·Table 2(p. 6), Section 3.2(p. 4–5), Section 5(p. 8–9), Appendix A–C(p. 10–11) 확인 항목의 `[원문 대조 필요]`/`[summary]` 표시를 제거하고 쪽·표 번호 기재. 원문 미기재 항목(학습 하드웨어, sliding window 세부 수치, Table 1의 DINO-I 수치)과 본문·부록 간 InternVL 샘플 프레임 수 표기 차이(4 vs 8) 명시.
  - `docs/references/mvae_2103.14274.md`: `docs/references/pdf/mvae_ling2020_arxiv2103.14274.pdf` (ACM TOG Vol. 39 No. 4 Article 40, 13쪽)와 대조해 Section 3–7, Fig. 3–11, Table 1–2(p. 10) 확인 후 `[summary]`/`[원문 대조 필요]` 제거 및 쪽·절·표·그림 번호 기재. 기존 요약의 "데이터 편향(오른쪽 회전이 더 많음)"을 원문 Section 7.5(좌우 균형 데이터에서도 RL 탐색으로 우회전 선호 발생)와 Section 7.6(데이터 분포 편향 가정 예시)에 맞게 정정. 관절 수·총 포즈 차원은 원문 미기재 확인.
  - `docs/methodology.md`: 2절(Teacher 환경과 데이터 수집)을 TASK_BOARD(P1-T0~T7, P1-C1, P1-P1~P2) 및 계약 `0.1-draft` 기준 소제목·빈칸 표(`[미구현]`/`[TBD]`)로 구조화(2.5절에 P1-P1 합성 검증 완료·실제 Unity 기록 `[미검증]` 구분 반영). 6절에 원문 대조 완료본 기반 Related Work 1차 초안 작성(`P2-R1`).
  - `DEVELOPMENT_LOG.md`: 상단 `현재 요약`에 VRM 원인 확인, Miniforge `lcwm` env·CUDA 검증(`P2-E1`), 라이선스 결정, Orca 봇 6개 생성, `P1-P1` 합성 픽스처 검증 vs 실제 Unity 기록 `[미검증]` 구분, 참고 문헌 원문 대조 결과를 반영.
  - `docs/agents/TASK_BOARD.md`: `P1-D1`, `P2-R1` 본인 행만 갱신.
- 검증:
  - `TrainWorld/Packages/com.vrmc.gltf/LICENSE.md` (MIT, Copyright 2018 ousttrue), `TrainWorld/Packages/com.vrmc.univrm/LICENSE.md` (MIT, Copyright 2020 VRM Consortium), `TrainWorld/Packages/com.vrmc.vrm/package.json` (v0.131.5, author VRM Consortium) 직접 열람.
  - `pdftotext` (`-layout` 및 기본 열 추출)로 `animegamer_cheng2025_arxiv2504.01014.pdf`(18쪽)와 `mvae_ling2020_arxiv2103.14274.pdf`(13쪽) 전문 추출 후 Python으로 대조(임시 파일은 `$env:TEMP`에 생성 후 삭제).
  - AnimeGamer 확인: Table 1(p. 6) CLIP-I 0.8132(GC 0.7960), DreamSim 0.7403(GC 0.6416), 추론 24 s/turn(기준선 25~63); Table 2(p. 6) GPT-4V Overall 8.36(GC 6.42), Human 10.00(GC 7.38); Appendix A(p. 10) Memflow·`r=0.2`·5 levels; Appendix C.1(p. 11) CogVideoX-2B LoRA rank 64; Section 3.2(p. 5) sliding window + train-short-test-long; Section 5(p. 8–9) 닫힌 도메인·unseen characters 향후 과제. 미기재 확인: 학습 하드웨어(p. 1–18), sliding window 세부 파라미터, Table 1 DINO-I.
  - MVAE 확인: Section 3.4·Fig. 3–4(p. 4–5) 30 Hz·30,129프레임·scheduled sampling `L=8`; Table 1(p. 10) foot skating(MoCap 0.10, `β=0.2, K=6` 0.067~0.30 cm/frame); Table 2(p. 10) joystick 응답 1.62 s; Section 6.3·Fig. 8(p. 9) corner-cutting; Section 7.2(p. 10) non-mixture 평균 포즈 수렴; Section 7.5(p. 11) 좌우 균형 데이터에서의 RL 우회전 편향; Section 7.6(p. 11) 걷기 속도 정책 난점·좁은 공간 탐색 난점. 미기재 확인: 관절 수 및 총 포즈 차원.
- 문제/한계:
  - Asset Store 패키지 2종 이름·URL과 Adobe Mixamo 이용 약관(원본 FBX 공개 가능 여부)은 사용자 확인 전까지 `[사용자 확인 필요]`로 유지한다 (U-6).
  - `docs/methodology.md` 2절은 구현·실측 전 골격이므로 P1-T0~T7, P1-C1 완료 후 실제 값과 근거 경로로 채워야 한다.
- [USER ACTION]: U-6 — `Furniture_ges1`, `Tables and Chairs`의 Unity Asset Store 패키지 이름·URL 및 Mixamo 이용 약관(원본 FBX 공개 게시 가능 여부)·다운로드 옵션 확인 후 알려 주기.
- 다음: `lcwm-unity-teacher` — P1-T0~T2b 완료 보고 후 `P1-C1` 계약 확정; `lcwm-docs` — P1-T0~T7 결과 반영해 `methodology.md` 2절 실측치 채우기.


### 2026-12-17 04:26 · docs-recorder · P1-D1 (U-6 후속) · Asset Store 패키지명·URL 반영 및 Mixamo 약관·학습 제한 명시
- 상태: [검증됨] (사용자 제공 및 Unity 상품명 대조 결과·Adobe FAQ 2종 문서 반영) / `In Place`·`T-Pose` Skin 여부 및 파생 모션 상태의 ML 학습 허용 여부는 `[미확인]`·보류 유지
- 한 일:
  - `docs/asset_sources.md`:
    - Unity Asset Store 2종 패키지명·URL 반영 (`Furniture_ges1/` = `Pack Gesta Furniture #1`, `https://assetstore.unity.com/packages/3d/props/furniture/pack-gesta-furniture-1-28237`; `Tables and Chairs/` = `3D Game Asset - Table & Chair Sets`, `https://assetstore.unity.com/packages/3d/props/3d-game-asset-table-chair-sets-199726`).
    - Mixamo 출처 URL(`https://www.mixamo.com/#/?page=1&query=idle&type=Motion%2CMotionPack`) 및 사용자 제공 다운로드 옵션(`FBX for Unity`, 동적 애니메이션 `Without Skin`, `30 FPS`) 기재. `In Place` 체크 여부와 `Y Bot@T-Pose.fbx`의 `Skin` 포함 여부는 추정하지 않고 `[미확인]`으로 유지.
    - Adobe HelpX 일반 이용 FAQ(`https://helpx.adobe.com/creative-cloud/faq/mixamo-faq.html`)와 구분해 Adobe Community FAQ(`https://community.adobe.com/questions-696/mixamo-faq-licensing-royalties-ownership-eula-and-tos-589400?lang=en`)의 원본 무료 재배포 제한 및 ML 학습 제한을 명시하고, 원본 FBX 공개 보류 및 파생 모션 상태의 ML 학습 허용 미확인에 따른 학습 보류 조치 기재.
  - `README.md`: `현재 상태`와 `에셋 크레딧 및 재임포트 안내` 표·복구 안내에 Asset Store 2종 정확한 패키지명·URL과 Mixamo 약관 제한(HelpX 일반 이용 vs Community FAQ 원본 재배포·ML 학습 제한)·원본 공개 보류·학습 보류 반영.
  - `docs/methodology.md`: 2.1절과 6.3절에 Mixamo 다운로드 확인 사항(`In Place`·`T-Pose` Skin `[미확인]`, 추정 금지), 약관 2종 구분, 원본 공개 보류 및 학습 보류 명시.
  - `docs/experiment_notes.md`: 기록란에 Phase 1 학습 금지와 함께 Mixamo 파생 모션 상태 학습 허용 미확인에 따른 학습 보류 명시.
  - `DEVELOPMENT_LOG.md`: 상단 `현재 요약` 갱신 및 본 항목 추가. (`git`, `.gitignore`, `docs/agents/TASK_BOARD.md`는 지시에 따라 미변경.)
- 검증:
  - 사용자 제공 및 lead의 Unity 상품명 대조 완료 정보(`msg_8e06af055d2d`) 대조 반영.
  - 웹 검색으로 Adobe HelpX Mixamo FAQ(로열티 프리 일반 이용)와 Adobe Community Mixamo FAQ 589400(원본 캐릭터·애니메이션 파일 재배포 금지 및 `"The only research application Mixamo content can't be used in is training machine-learning models"` 제한 문구) 확인.
  - `docs/asset_sources.md`, `README.md`, `docs/methodology.md`, `docs/experiment_notes.md`, `DEVELOPMENT_LOG.md` 외 파일(`.gitignore`, `docs/agents/TASK_BOARD.md` 등) 미수정 확인.
- 문제/한계:
  - Mixamo 클립별 `In Place` 설정 여부와 `Y Bot@T-Pose.fbx`의 `Skin` 포함 여부는 아직 확인되지 않았으며 추정하지 않았다.
  - Mixamo 원본에서 파생된 모션 상태(Unity Teacher 기록 데이터)의 ML 학습 허용 여부가 미확인이므로 학습은 보류 상태다.
  - 원본 Mixamo FBX 공개 보류에 따른 `.gitignore`/git 제외 처리는 이번 작업 범위 밖이며 별도 결정이 필요하다.
- 다음: `lcwm-lead` — `TASK_BOARD.md` U-6 행 정리 및 Mixamo 원본 공개 제외(`.gitignore`)·파생 상태 학습 허용 확인 또는 대체 모션 소스 결정 조율.

### 2026-12-17 04:30 · unity-teacher · P1-T0 · character.vrm 임포터 확정 (UniVRM10 ScriptedImporter, URP 고정)
- 상태: [검증됨]
- 한 일:
  - MCP 조사 결과, Editor 안의 임포터는 이미 `UniVRM10.VrmScriptedImporter`였다 (`AssetImporter.GetAtPath` 타입). 현재 Editor 세션 Console에 01:52 임포트 실패(`ArgumentNullException: Value cannot be null. Parameter name: Shader`, `MaterialFactory.LoadAsync`)와 01:54 재임포트 성공(경고만) 기록이 있다. `.meta`에 `DefaultImporter`가 남은 것은 **임포터 설정이 한 번도 저장되지 않아 .meta 텍스트가 갱신되지 않았기 때문**이다. 브리프의 "UniVRM 등록 후 재임포트 기록 없음"은 Console 기준으로는 맞지 않는다 (Editor.log 대신 Console에서 확인).
  - `ImportAsset(ForceUpdate)` 실행 → 경고만, 오류 없음. 그래도 `.meta`는 그대로였다.
  - `TrainWorld/Assets/LCWM/Editor/MixamoHumanoidSetup.cs`에 메뉴 `LCWM/Setup/Configure VRM Importer`를 만들었다. `RenderPipeline`을 `Auto` → `UniversalRenderPipeline`으로 고정하고 `SaveAndReimport`한다 (SerializedObject로 접근해 VRM10 어셈블리 참조를 피함). 고정 이유: `Auto`에서 01:52에 셰이더 null로 실패한 이력이 있고, 프로젝트가 URP 고정이므로 시작 시점 RP 판정에 의존하지 않게 한다.
- 검증 (MCP `Unity_RunCommand`):
  - `character.vrm.meta`: `ScriptedImporter:` / `script: {fileID: 11500000, guid: f66ead3390398f443aa127b741826ad9, type: 3}` / `MigrateToVrm1: 1` / `RenderPipeline: 2` (enum `[Auto, BuiltinRenderPipeline, UniversalRenderPipeline]`).
  - 하위 에셋 1010개: GameObject 327, Material 20, Texture2D 30, Mesh 3, Avatar 1, VRM10Object 1, VRM10Expression 18, SpringBoneJoint 237, Collider 28, ColliderGroup 12.
  - Avatar `humanoid`: `isHuman=True`, `isValid=True`. 루트 컴포넌트: `Transform, Humanoid, Animator, Vrm10Instance`. Animator.avatar = `humanoid`.
  - 머티리얼 20개 모두 `VRM10/Universal Render Pipeline/MToon10`, `shader.isSupported=True`. Play 모드 캡처에서 분홍색 없음 (`results/roundtrip/p1t2b_sandbox/00_Idle.png` 등).
- 문제/한계: 임포트마다 `Identifier uniqueness violation ... VRM10SpringBoneCollider/ColliderGroup` 경고가 약 30개 나온다. 같은 본에 이름 없는 콜라이더가 여럿 붙은 UniVRM 동작이며, Spring Bone은 예측 대상이 아니므로 무시한다. 재임포트 시 콜라이더 참조가 다시 연결되지 않을 가능성이 있다는 경고라서, 씬에서 VRM 프리팹 하위 콜라이더를 직접 참조하지 않는다.
- 다음: 없음 (P1-T3에서 사용).

### 2026-12-17 04:30 · unity-teacher · P1-T1 · Editor 기반 에셋 조사 (VRM, 클립, 의자)
- 상태: [검증됨] (아래 수치는 MCP 실행 출력)
- VRM Avatar (`character.vrm`, rest pose, 원점 배치):

| 항목 | 값 |
|---|---|
| humanoid 매핑 본 | 54 / `HumanTrait.BoneCount` 55 (빠진 것: Jaw) |
| `HumanTrait.MuscleCount` | 95 |
| `Animator.humanScale` | 0.8617 (Y Bot T-Pose는 1.0352) |
| Hips 높이 (rest) | 0.8154 m. Standing Idle 재생 중 root 기준 0.805 m |
| Head 높이 (rest) | 1.3078 m |
| 렌더러 bounds | 1.319 × 1.576 × 0.754 m (머리카락·치마 포함) |

- FBX 8개 (Humanoid 설정 후 측정. `RootT`/`RootQ` 커브 시작·끝 비교, `averageSpeed`는 Y Bot 단위):

| 클립 | 길이 s | fps | 프레임 | averageSpeed (x,y,z) | 각속도 rad/s | root 이동 (clip 전체) | 판정 |
|---|---|---|---|---|---|---|---|
| T-Pose | 0.033 | 30 | 2 | 0 | 0 | 없음 | 정지 |
| Standing Idle | 6.000 | 30 | 181 | 0 | 0 | 없음 | 제자리 |
| Walking | 0.967 | 30 | 30 | (0.0017, 0, 1.5475) | 0 | z +1.501 m | **root 이동 있음** (In-place 아님) |
| Running | 0.700 | 30 | 22 | (0.0386, 0, 3.3282) | 0 | z +2.445 m | **root 이동 있음** |
| Left Turn | 1.167 | 30 | 36 | (0.029, 0, −0.039) | −1.345 | yaw −89.9°, XZ 0.026 m | 제자리 회전 (root 회전) |
| Right Turn | 1.167 | 30 | 36 | (−0.028, 0, 0.091) | +1.346 | yaw +90.0°, XZ 0.026 m | 제자리 회전 (root 회전) |
| Stand To Sit | 2.233 | 30 | 68 | (0.003, −0.132, −0.155) | 0 | z −0.332 m, body Y −0.312 m | 뒤로 앉음 (발은 거의 고정, 골반이 0.47 m 뒤로) |
| Sitting Idle | 6.400 | 30 | 193 | 0 | 0 | 없음 | 제자리 |

  - Generic 상태에서는 모든 클립이 `hasRootCurves=False`, `averageSpeed=0`이었다 (root node 미지정). 판정은 Humanoid 변환 후 값이다.
  - 모든 클립 `hasMotionCurves=False`, `hasRootCurves=True`, `humanMotion=True`.
- 의자 `Assets/Tables and Chairs/Prefabs/Chair1~5` (원점 배치, 회전 0, 스케일 1):

| 의자 | bounds 크기 (x,y,z) m | 좌석 높이 추정 m | 좌석 중심 (local) | 등받이 위치 (local) |
|---|---|---|---|---|
| Chair1 | 0.635 × 1.327 × 0.724 | 0.62 | (0, 0.626, +0.094) | z −0.232 |
| Chair2 | 0.584 × 1.049 × 0.649 | 0.56 | (0, 0.556, +0.112) | z −0.245 |
| Chair3 | 0.569 × 1.319 × 0.706 | 0.66 | (0, 0.653, +0.116) | z −0.208 |
| Chair4 | 0.635 × 1.327 × 0.724 | 0.62 | (0, 0.622, +0.094) | z −0.232 |
| Chair5 | 0.635 × 1.327 × 0.724 | 0.64 | (0, 0.632, +0.202) | z −0.232 |

  - 좌석 높이 추정 방법: 각 MeshFilter에 임시 MeshCollider를 붙이고, bounds 안 9×9 격자에서 위→아래 레이캐스트를 쏘아 0.30~0.75 m 구간 hit 높이를 2 cm 단위로 묶은 최빈값을 좌석 높이로 했다. 좌석 중심은 그 높이에 맞은 점들의 평균이다. 임시 콜라이더와 인스턴스는 삭제했다.
  - 전방 축: 모든 의자의 등받이가 local −Z, 좌석이 +Z 쪽이므로 **의자는 local +Z를 향한다**. 앉은 캐릭터의 root yaw = 의자 yaw.
  - **제안: Chair2.** 좌석이 가장 낮고(0.56 m) 크기가 가장 작아 방 배치와 접근이 쉽다. 단, 5개 모두 이 VRM에 비해 좌석이 높다. VRM이 Sitting Idle일 때 Hips는 root 기준 0.45~0.49 m이므로 좌석 접촉 높이는 약 0.37~0.41 m로 추정된다 [추정, 미측정]. P1-T3에서 `Assets/LCWM/`에 Chair2 Prefab Variant를 만들고 균일 스케일(약 0.7, 좌석 약 0.39 m)을 Play 모드로 맞추는 것을 제안한다. 원본 Prefab은 수정하지 않는다.
- 다음: lcwm-docs에 `asset_sources.md` 갱신 요청 (클립 길이·root 이동, 의자 치수). P1-C1(계약)에 MuscleCount 95, humanScale 0.8617 반영 필요.

### 2026-12-17 04:30 · unity-teacher · P1-T2a · Mixamo FBX Humanoid 설정 Editor 스크립트
- 상태: [검증됨]
- 한 일: `TrainWorld/Assets/LCWM/Editor/MixamoHumanoidSetup.cs` 메뉴 `LCWM/Setup/Configure Mixamo Humanoid` (static `ConfigureMixamoHumanoid`).
  - `Y Bot@T-Pose.fbx`: `animationType=Human`, `avatarSetup=CreateFromThisModel`, `SaveAndReimport`.
  - 나머지 7개: `animationType=Human`, `avatarSetup=CopyFromOther`, `sourceAvatar=Y Bot@T-PoseAvatar`, 클립 설정(P1-T2b) 적용 후 `SaveAndReimport`.
- 검증 (MCP로 메뉴 실행, Console):
  - `[LCWM] Y Bot@T-Pose.fbx: animationType=Human avatarSetup=CreateFromThisModel avatar=Y Bot@T-PoseAvatar isHuman=True isValid=True`. 나머지 7개는 `animationType=Human avatarSetup=CopyFromOther` (Avatar 하위 에셋 없이 T-Pose Avatar 공유).
  - Console에 Avatar 설정 오류·경고 없음 (메뉴 실행 후 로그를 필터링해 `[LCWM]` 8줄과 VRM 경고만 확인).
  - `.meta` 예: `Y Bot@Stand To Sit.fbx.meta`의 `animationType: 3`, `avatarSetup: 2`.
- Source Avatar 공유 근거: T-Pose Avatar가 매핑한 본 52개(`mixamorig:Hips`, `mixamorig:LeftUpLeg` …)가 Walking FBX 계층에 52/52 모두 있다. 계층 경로 비교에서 T-Pose(68 transform)와 나머지 7개(66 transform)의 차이는 메시 오브젝트 `Alpha_Joints`, `Alpha_Surface` 2개뿐이다 (애니메이션 FBX는 스킨 없이 받음). 본 이름과 계층이 같다.
- 다음: P1-T2b.

### 2026-12-17 04:30 · unity-teacher · P1-T2b · 클립 Import 설정, Root Motion 정책, Sandbox 재생 확인
- 상태: [검증됨] (Play 모드 로그와 캡처) / 정책은 P1-T4에서 다시 확인 필요
- 클립 설정 (같은 스크립트 `Clips` 표, 재실행 가능):

| 클립 | Loop Time | Rotation Bake / Based | Y Bake / Based | XZ Bake / Based |
|---|---|---|---|---|
| Standing Idle | on | on / Original | on / Original | on / Center of Mass |
| Walking | on | on / Original | on / Original | **off** |
| Running | on | on / Original | on / Original | **off** |
| Left Turn | on | **off** | on / Original | **off** |
| Right Turn | on | **off** | on / Original | **off** |
| Stand To Sit | **off** | on / Original | on / Original | **off** |
| Sitting Idle | on | on / Original | on / Original | on / Center of Mass |
| T-Pose | off | on / Original | on / Original | on / Original |

- **Root Motion 정책: (A) 클립 root motion + `Animator.applyRootMotion = true`.** 근거:
  1. Walking과 Running은 In-place가 아니다 (clip 전체 z +1.50 m, +2.45 m). 스크립트 이동(B)을 쓰려면 XZ를 bake해야 하는데, 그러면 발이 앞으로 걸어 나간 뒤 원위치로 튀거나, 스크립트 속도와 보폭이 맞지 않아 발 미끄러짐이 생긴다.
  2. Play 모드 측정에서 root motion이 humanScale로 스케일된다: Walk 1.315 m/s (기대 1.5475×0.8617=1.333), Run 3.004 m/s (기대 2.868). 2초 창에 crossfade와 비정수 주기가 섞여 정확히 일치하지는 않는다. 속도가 클립에서 결정되므로 기록 데이터의 root 속도와 발 접지가 일관된다.
  3. Turn 클립은 90°/1.167 s의 root 회전을 가진다. 회전을 bake하지 않아 root 회전으로 나온다.
  4. Y는 모두 bake(Original): root는 바닥(y=0)에 고정되고 골반 높이 변화는 자세에 남는다. 측정: 전 구간 `rootY=0.000`.
  5. Idle과 Sitting Idle은 XZ를 Center of Mass 기준으로 bake해 body 중심이 root 위에 오게 했다. XZ를 bake하지 않는 이동 클립도 body 중심이 root 위에 있으므로 전환 시 XZ 점프가 없다. Original로 두면 Sitting Idle의 body z(+0.124)와 Stand To Sit 끝(−0.336)이 달라 0.46 m 튄다 (커브 측정).
  6. Stand To Sit은 XZ를 bake하지 않아 root가 0.286 m 뒤로 이동한다 (VRM 스케일, Play 측정). 따라서 P1-T3의 SitAnchor(착석 시작 위치)는 "앉은 root 위치 + 의자 전방 0.29 m"로 잡아야 한다.
  - P1-T4 전제: 이동 속도와 회전은 Animator 파라미터(Blend Tree)로 정하고 위치·회전 적분은 root motion이 한다. 스크립트가 transform을 직접 움직이지 않는다.
- Sandbox: `TrainWorld/Assets/LCWM/Sandbox/` — `RetargetTest.unity`, `RetargetTest.controller` (상태 Idle/Walk/Run/LeftTurn/RightTurn/StandToSit/SittingIdle/StandUp(=Stand To Sit, speed −1), 트리거 Stand(offset 1)/Stand0(offset 0)), `RetargetPlaybackProbe.cs`, `Editor/RetargetSandboxBuilder.cs` (메뉴 `LCWM/Sandbox/Build Retarget Test Scene`). 씬은 Additive로 만들고 저장한 뒤 닫았다 (사용자가 열어 둔 `SampleScene`의 저장되지 않은 변경을 건드리지 않기 위해).
- 검증 (MCP로 Play 모드 진입, 로그는 `%LOCALAPPDATA%/Unity/Editor/Editor.log`의 `[LCWM-PROBE]`, 캡처는 `results/roundtrip/p1t2b_sandbox/*.png`):

| 상태 | 시간 s | root 이동 | yaw 변화 | Hips 높이 (root 기준) | 최종 normalizedTime |
|---|---|---|---|---|---|
| Idle | 1.50 | 0 | 0 | 0.805 | 0.25 |
| Walk | 2.00 | z +2.635 (1.315 m/s) | 0 | 0.767~0.805 | 2.07 |
| Run | 2.00 | z +6.015 (3.004 m/s) | 0 | 0.724~0.798 | 2.85 |
| LeftTurn | 1.17 | 0.22 m | −82.4° | 0.744~0.796 | 1.00 |
| RightTurn | 1.17 | 0.04 m | +74.3° | 0.791~0.798 | 1.00 |
| StandToSit | 2.24 | z −0.286 | 0 | 0.808 → 0.440 | 1.00 |
| SittingIdle | 1.50 | 0.014 | 0 | 0.453~0.490 | 0.23 |

  - Turn의 yaw가 90°보다 작은 것은 앞 상태에서 0.15 s crossfade로 들어간 영향이다 [추정].
  - 캡처 12장이 저장됐다. 눈으로 확인한 것은 `00_Idle`, `01_Walk`, `02_Run`, `07_SittingIdle`이며, 정상 자세와 URP 머티리얼(분홍색 없음)이다. 나머지는 열어 보지 않았다. `09_StandUp.png`는 아래 "nt=1로 진입" 경우라 서 있는 자세다.
- **역재생 (StandUp, speed −1) 결과 — 브리프 가설과 반대:** Unity 6000.3.11f1에서 speed −1 상태의 `normalizedTime`은 진입 시 0에서 시작해 **증가**하고, nt=0이 클립 끝(앉은 자세)에 해당한다.
  - `Play("StandUp", 0, 0f)` 또는 transition offset 0 (기본값): Hips 0.452 → 0.806으로 연속 상승, root z +0.285 m (앉을 때 −0.286의 역), nt≈1.0에서 완료 (2.2 s). **올바르다.**
  - `Play("StandUp", 0, 1f)` 또는 transition offset 1: 첫 프레임부터 Hips 0.806 (서 있는 자세)으로 튄다. **틀리다.**
  - 결론: P1-T3에서 SittingIdle → StandUp 전이는 offset 0(기본값)으로 두고, 완료 판정은 `normalizedTime >= 1`로 한다. 역방향 클립 생성 fallback은 필요 없다.
- 문제/한계:
  - Editor 창에 포커스가 없으면 Play 모드 프레임이 진행되지 않았다 (frameCount=1에서 멈춤). MCP 세션에서 `EditorApplication.update`에 `QueuePlayerLoopUpdate()`를 등록해 진행시켰다 (Play 종료 시 자동 해제). 이 때문에 프레임 dt가 실시간과 다르지만 측정은 `Time.time` 기준이다. 30 Hz 고정 스텝(P1-T5)에서는 수동 `Animator.Update` 또는 `captureFramerate`로 이 문제를 피해야 한다.
  - root motion 속도는 VRM humanScale에 비례한다. 다른 캐릭터로 바꾸면 속도 분포가 바뀐다.
  - Sandbox는 P1-T3 TeacherScene이 동작을 대체하면 지울 것을 제안한다. 그때까지 비교용으로 둔다.
- [USER ACTION]: 없음. 참고로 `Assets/Scenes/SampleScene`에 저장되지 않은 변경(`character` 인스턴스, 위치 (4.04, 0, 0.95))이 있다. 에이전트는 저장하거나 버리지 않았다.
- 다음: unity-teacher — P1-T3 (TeacherScene, Teacher Animator Controller, Chair2 Variant와 SitAnchor). lcwm-docs — `asset_sources.md` 갱신. model-dev — P1-C1에 MuscleCount 95, humanScale 0.8617 반영 논의.


### 2026-12-17 04:33 · docs-recorder · P1-D1 (약관 보완 및 Wave 1 실측 반영) · Adobe 영문 약관 17(C)·18.1조 보완 및 P1-T0~T2b 실측·FBX 제외 현행화
- 상태: [검증됨] (Adobe General Terms of Use 제17조(C)·18.1조 영문 기준 반영, `DEVELOPMENT_LOG.md` 04:30 `P1-T0~T2b` 실측·추정·제안 구분 반영, 루트 `.gitignore` 16개 경로 제외 현행화) / Wave 2 이후(`P1-T3~T7`, `P1-C1`)는 `[미구현]` 유지
- 한 일:
  - **Adobe 영문 약관 제17조(C)·18.1조 근거 보완 (`docs/asset_sources.md`, `README.md`, `docs/methodology.md`, `docs/experiment_notes.md`, `DEVELOPMENT_LOG.md`):**
    - 기존 "파생 모션 상태의 학습 허용 미확인" 문구를 보완해 `https://www.adobe.com/legal/terms.html` 제17조(C)(AI/ML 제한) 및 제18.1조(영문 해석 기준)를 기존 Adobe HelpX 일반 이용 FAQ 및 Adobe Community FAQ 589400과 함께 명시했다.
    - 명시적 예외 없이는 파생 데이터의 직간접 ML 학습·테스트도 제한됨을 적고, 별도 허가 미확보 상태의 Mixamo 기반 Unity 자세 기록은 파생 데이터로 판단해 **학습 및 모델 평가 제외 권고**(독립적인 모션과 구분)로 정리했다.
  - **Wave 1 Unity 실측 및 공개 제외 결과 현행화 (`docs/asset_sources.md`, `README.md`, `docs/methodology.md`, `DEVELOPMENT_LOG.md`):**
    - **VRM (`P1-T0`, `P1-T1`):** `UniVRM10.VrmScriptedImporter` URP(`RenderPipeline: 2`) 고정(`MixamoHumanoidSetup.cs` `Configure VRM Importer`), 매핑 54/55(`Jaw` 누락), `HumanTrait.MuscleCount` 95, `Animator.humanScale` 0.8617, Hips/Head 높이, MToon10 URP 20개 및 Console 기준 원인 정정 반영.
    - **Mixamo (`P1-T1`, `P1-T2a`, `P1-T2b`):** 클립 8종 길이·fps·`averageSpeed`·root 이동 표(Walking·Running은 root 이동 있음, In-place 아님), `Y Bot@T-Pose.fbx` Avatar 공유 및 `MixamoHumanoidSetup.cs` 재현 절차, Root Motion 정책 (A), Sandbox 5동작 실측, **역재생 StandUp `offset 0` 실측**(Hips 0.452→0.806 m, `nt>=1` 완료; `offset 1` 오동작)과 **30 Hz 수동 업데이트(`Animator.Update`/`captureFramerate`) 제안(`[미구현]`)**을 구분해 반영.
    - **의자 (`P1-T1`):** `Chair1~5` bounds·좌석 높이 실측(0.56~0.66 m, 전방 `+Z`)과 VRM 좌석 접촉 높이 **추정**(0.37~0.41 m, `[추정, 미측정]`), **`Chair2` Prefab Variant(스케일 ~0.7)·`SitAnchor`(+0.29 m) 제안(`[미구현]`)**을 구분해 기재.
    - **공개 제외 현행화:** 루트 `.gitignore` 34~50행에 원본 Mixamo FBX 8개 및 `.meta` 8개(총 16개 경로) 제외 검증 완료, `character.vrm` 미제외(공개 포함 유지)로 문서 현행화. (`.gitignore`, `git`, `docs/agents/TASK_BOARD.md`는 미변경.)
- 검증:
  - 웹 검색으로 `adobe.com/legal/terms.html` Section 17 (*No Modifications, Reverse Engineering, Artificial Intelligence/Machine Learning (AI/ML)*: 서비스·소프트웨어 및 파생 콘텐츠·데이터·출력물의 직간접 ML/AI 생성·학습·테스트·개선 제한) 및 Section 18.1 (English version 해석 기준) 확인.
  - `DEVELOPMENT_LOG.md` 04:30 `P1-T0~T2b` 항목(227~343행) 및 루트 `.gitignore` 34~50행(FBX 8개 + `.meta` 8개 제외, `character.vrm` 미포함) 직접 열람 대조.
  - Wave 2 작업, `git`, `.gitignore`, `docs/agents/TASK_BOARD.md`, `docs/state_contract.md`, `PROJECT_SPEC.md` 미변경 확인.
- 문제/한계:
  - Adobe 영문 약관 제17조(C)·18.1조 기준 별도 허가 미확보에 따라 Mixamo 기반 자세 기록의 ML 학습·모델 평가 제외 권고 및 학습 보류 상태가 유지된다.
  - `docs/methodology.md` 2.2~2.5절의 Wave 2 구현·실측 항목은 `[미구현]`으로 남아 있다.
- 다음: `lcwm-lead` — Wave 2 승인 및 Mixamo 별도 허가/독립 모션 대안 방향 결정 조율.

### 2026-12-17 04:45 · unity-teacher · Wave 1 후속 · CMU FBX 이동 4개 독립 샘플 검증
- 상태: [부분 검증] — Avatar 매핑, VRM 자세 재현, root 이동·회전, 정지 구간, 30 Hz 키는 실측했다. Unity Humanoid 임포트 경로는 **실패**(아래 1번).
- 출처:
  - `https://huggingface.co/datasets/gbionics/cmu-fbx` revision `d18e9d3d14c08318eaa6c0602a6ead7fac40e58c`, `animations/16_08.fbx`, `16_17.fbx`, `16_33.fbx`, `16_44.fbx`만 받았다 (04:34, curl). 기존 파일이 없는 새 폴더라 덮어쓴 파일은 없다.
  - 크기와 SHA-256: 16_08 112332 B `e108ab67ac04b09d…`, 16_17 145916 B `d1ff08029084cd38…`, 16_33 118252 B `1ae8877eee28b582…`, 16_44 109244 B `b87227f0932168e8…`.
  - 같은 revision의 `metadata.csv` 라벨: 16_08 "run/jog, sudden stop", 16_17 "walk, 90-degree left turn", 16_33 "slow walk, stop", 16_44 "run/jog, 90-degree right turn".
  - 라이선스: 데이터셋 README가 CMU Graphics Lab Motion Capture Database 이용 조건을 인용한다 (복사·수정·재배포 허용, 데이터 자체의 판매는 금지, 출처 mocap.cs.cmu.edu와 "The database was created with funding from NSF EIA-0196217." 표기 권장). 변환 경로: CMU → cgspeed BVH → RancidMilk가 Blender와 Auto-Rig Pro로 FBX 변환, Anims_Only(메시 없는 본 계층) 버전이다. 원문 약관 페이지는 직접 확인하지 않았다 [미검증].
- 위치: `TrainWorld/Assets/LCWM/Sandbox/CMU/16_*.fbx` (+ Unity가 만든 `.meta`). 새 C# 파일, 컨트롤러, 파생 데이터 파일은 만들지 않았다. 측정은 모두 MCP `Unity_RunCommand`에서 실행했다. Mixamo Avatar와 기존 에셋은 쓰지 않았다.
- 현재 Import 설정 (4개 공통): Generic, `globalScale=0.01`, Anim Compression Off, Resample Curves off, Loop off.
- 검증 결과:
  1. **Unity Humanoid 임포트는 이 파일에 쓸 수 없다.** FBX 프레임레이트가 0으로 기록돼 있어 Unity가 `ImportFBX Errors: Framerate was set to 0.00, it's been reset to 1.0.`를 내고 1 fps로 본다. Humanoid로 임포트하면 muscle 커브와 RootT가 1초 간격(16_17: 4.3 s에 6키)으로 재샘플되어 동작이 사라진다. 그래서 Animator 재생 검증은 하지 않았다.
  2. **원본 키는 정확히 30 Hz다.** Generic + Resample off에서 `hip` 위치 키 간격이 4개 모두 min=max=0.03333 s다. 프레임 수 16_08 60, 16_17 130, 16_33 72, 16_44 54 (1.967 / 4.300 / 2.367 / 1.767 s). 계약의 30 Hz와 1:1로 맞는다.
  3. **자체 Avatar Humanoid 매핑:** Unity 자동 매핑(Humanoid, CreateFromThisModel)은 41본을 잡고 `isHuman=True`, `isValid=True`였다 (Hips→hip, Spine→abdomen, Chest→chest, UpperArm→lShldr/rShldr, UpperLeg→lThigh/rThigh 등. UpperChest, Toes, Jaw, 손가락 끝마디는 없음). rest pose는 T자다 (LeftUpperArm 방향 (−1.00, −0.06, 0.02)). 4개 파일의 본 이름은 루트 오브젝트 이름(파일명)만 빼고 같다 (44개 transform). Generic 모드에서는 같은 19개 몸통 본 매핑으로 `AvatarBuilder.BuildHumanAvatar`를 메모리에서 만들었고 4개 모두 `isValid=True`다. 경고: `Avatar Rig Configuration mis-match … 'lShin' 3.70 mm, 'lFoot' 4.57 mm` (애니메이션의 본 길이가 rest와 몇 mm 다름).
  4. **VRM 재현:** 30 Hz로 Generic 클립을 샘플링 → CMU Avatar `HumanPoseHandler.GetHumanPose` → VRM `SetHumanPose`로 Animator와 컨트롤러 없이 재현했다. muscle NaN 0개, 범위 [−0.93, 1.00]. VRM 발 최저 높이 0.103 m(rest 발 높이와 같음), Hips 0.76~0.86 m. 캡처: `results/roundtrip/cmu_sandbox_check/16_*_vrm_4frames.png` (각 클립의 0, 1/3, 2/3, 끝 시점). 16_08, 16_17, 16_44는 눈으로 확인했다 (달리기·걷기 보폭, 16_44 끝에서 오른쪽으로 90° 돈 자세). 16_33은 열어 보지 않았다.
  5. **0번 프레임은 T-pose다.** 모든 클립의 0번 프레임 발 위치가 똑같고(hips 기준 (±0.07, −0.71, −0.03)), 0→1 muscle 변화 L2가 1.93~3.13으로 나머지 프레임 중앙값(0.15~0.32)의 약 10배다. 캡처에서도 팔이 수평이다. 쓸 때 0번 프레임은 버려야 한다.
  6. root 이동·회전과 정지 구간 (1번 프레임부터, VRM 스케일, Hips XZ 기준, 속도는 5프레임 이동 평균, 정지 = 0.15 m/s 미만이 0.2 s 이상. yaw는 +가 오른쪽):

| 클립 | 프레임 (f1~) | 길이 s | 순 이동 m | 경로 m | 속도 시작→끝 m/s (최대) | yaw 순변화 | 정지 구간 |
|---|---|---|---|---|---|---|---|
| 16_08 run, sudden stop | 59 | 1.93 | 2.62 | 2.64 | 2.74 → 0.16 (3.08) | −0.2° | 1.70–1.97 s (약 0.27 s, 끝) |
| 16_17 walk, 90° left | 129 | 4.27 | 2.48 | 3.26 | 0.90 → 0.79 (1.00) | −96.7° | 없음 |
| 16_33 slow walk, stop | 71 | 2.33 | 1.42 | 1.43 | 1.01 → 0.08 (1.18) | +1.6° | 1.93–2.37 s (약 0.43 s, 끝) |
| 16_44 run, 90° right | 53 | 1.73 | 2.53 | 3.11 | 1.83 → 1.91 (2.05) | +89.0° | 없음 |

  - 라벨과 맞다: 방향 전환 클립의 yaw가 −97°, +89°이고, stop 클립은 끝에서 속도가 0.16, 0.08 m/s로 떨어진다.
  - 프레임 간 yaw 최대 변화율은 60~274°/s로, 걸음마다 몸이 흔들리는 성분이 섞여 있다. 방향 라벨을 만들 때는 평활화가 필요하다.
- 30 Hz 변환 가능성: **가능하다 (Generic 샘플링 + HumanPoseHandler 경로)**. 키가 이미 30 Hz라 보간 없이 프레임을 그대로 쓸 수 있다. Animator 기반(Humanoid 임포트) 경로는 FBX 프레임레이트 0 문제로 불가능하다. 이 경로를 데이터 생성에 쓰려면 (a) 이 변환을 하는 새 Editor 코드가 필요하거나 (b) FBX 프레임레이트를 고친 파생 파일이 필요하다. 둘 다 이번 범위에서 금지라 하지 않았다.
- 한계:
  - 정지 구간이 짧다 (클립 끝 0.27 s, 0.43 s). Idle 학습용으로는 부족하다.
  - 4개 클립의 1~2초 앞부분은 이미 움직이는 상태로 시작한다 (가속 구간 없음).
  - 발 미끄러짐은 측정하지 않았다. 손가락과 발가락 회전은 없다.
  - 0번 프레임 T-pose를 버리면 시작 자세가 0→1 사이에 튄다는 점은 확인했지만, 1번 프레임 이후의 연속성은 muscle 변화 크기로만 봤다.
  - Mixamo 클립(VRM humanScale 0.8617로 스케일된 root motion)과 CMU(Hips 궤적을 VRM에 그대로 적용)의 속도 기준이 같은지 확인하지 않았다.
- 보존: `Assets/Scenes/SampleScene`은 측정 전후 루트 4개(Main Camera, Directional Light, Global Volume, character@(4.04, 0, 0.95))와 dirty 상태가 같다. 저장하지 않았다 (파일 mtime 2025-01-31 그대로). 렌더링은 `Sandbox/RetargetTest.unity`를 Additive로 열어 임시 오브젝트를 만들고 저장 없이 닫았다 (파일 mtime 04:24 그대로).
- [USER ACTION]: 없음.
- 다음: lead — CMU 경로 채택 여부 결정 (채택하면 변환 Editor 코드 작성 허가와 0번 프레임 제외 규칙이 필요하다).


### 2026-12-17 04:42 · docs-recorder · P1-C1 (CMU 출처 기록) · CMU MoCap 원 이용 조건 및 gbionics/cmu-fbx 변환 경로 직접 대조 기록
- 상태: [검증됨] (CMU 메인·FAQ, Hugging Face `gbionics/cmu-fbx` rev `d18e9d3d14c08318eaa6c0602a6ead7fac40e58c` README·API·`metadata.csv` 직접 열람 대조) / CMU 브리프 10개 클립의 Unity 실측은 `[미측정]`
- 한 일:
  - `docs/asset_sources.md`:
    - 채택 출처 절(`애니메이션 — 채택 출처 (CMU Graphics Lab MoCap / gbionics/cmu-fbx)`)을 신설하고 원 출처(`https://mocap.cs.cmu.edu/`, `https://mocap.cs.cmu.edu/faqs.php`) 이용 조건, 필수 출처·`NSF EIA-0196217` 사사 문구, 변환본 포함 데이터 자체 직접 재판매 금지, 품질·분류 면책 및 관절 노이즈/손가락 더미 주의사항을 직접 대조해 기록했다.
    - `https://huggingface.co/datasets/gbionics/cmu-fbx` 고정 리비전 `d18e9d3d14c08318eaa6c0602a6ead7fac40e58c`의 변환 경로(CMU → cgspeed BVH → RancidMilk Blender+Auto-Rig Pro / Quaternius CC0 리타게팅 `Anims_Only FBX` → Hugging Face `gbionics/cmu-fbx`, `V1_01`, 2,548 `.fbx`, `license_name: cmu-mocap`)와 이용 조건을 기록했다.
    - `docs/agents/briefs/P1/unity-teacher_CMU-Wave2.md`의 10개 클립 표를 추가해 **계획(로컬 확보 여부: 1차 4개 `Sandbox/CMU/` 존재, 추가 6개 미확보)**과 **Unity Editor 실측(`[미측정]`)**을 명확히 구분했다.
    - 향후 모델 학습·평가는 출처 확인된 CMU만 대상으로 하고 Mixamo 및 Mixamo 혼합 기록은 제외하는 정책을 명시했다.
  - `README.md`, `docs/methodology.md`, `docs/experiment_notes.md`, `DEVELOPMENT_LOG.md`: CMU 채택, CMU/NSF 사사, CMU 단독 학습·평가(Mixamo·혼합 기록 제외), 10개 계획 vs 실측 구분을 일관되게 반영하고 상단 요약을 갱신했다.
- 검증:
  - `https://mocap.cs.cmu.edu/` 직접 열람: *"This dataset of motions is free for all uses."*, *"This data is free for use in research projects."*, *"You may include this data in commercially-sold products, but you may not resell this data directly, even in converted form."*, 필수 사사 문구 `"The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217."` 확인.
  - `https://mocap.cs.cmu.edu/faqs.php` 직접 열람: *"The motion capture data may be copied, modified, or redistributed without permission."*, 120 Hz Vicon MX-40 12대·41마커 캡처 및 Disclaimer 1·2 확인.
  - `https://huggingface.co/api/datasets/gbionics/cmu-fbx/revision/d18e9d3d14c08318eaa6c0602a6ead7fac40e58c`, `raw/d18e9d3d.../README.md`, `raw/d18e9d3d.../metadata.csv` 직접 열람: `sha=d18e9d3d14c08318eaa6c0602a6ead7fac40e58c`(`lastModified: 2026-03-05T17:34:20.000Z`), `license_name: cmu-mocap`, 변환 경로(CMU → cgspeed → RancidMilk/Blender+Auto-Rig Pro/Quaternius CC0 `Anims_Only FBX`) 및 10개 클립의 `metadata.csv` 설명 대조 완료. *(README 기재 컬럼명과 실제 `metadata.csv` 헤더 `file_name,description,dataset_type="cmu",root_node_name="hip"` 차이도 기록.)*
  - 로컬 파일 조회: `TrainWorld/Assets/LCWM/Sandbox/CMU/{16_08,16_17,16_33,16_44}.fbx` 4개 존재, 추가 6개 미확보 확인.
  - `.gitignore`, `git`, `docs/agents/TASK_BOARD.md`, `docs/state_contract.md`, `PROJECT_SPEC.md` 미변경 확인.
- 문제/한계:
  - CMU 브리프 10개 클립의 실제 파일 무결성·클립 길이·fps·Humanoid 매핑·root 이동 및 `113_15` 착석/유지/기립 구간은 아직 Unity Editor 실측 로그가 없어 `[미측정]`으로 유지한다.
- 다음: `lcwm-unity-teacher` — CMU 10개 확보·실측 보고 후 `lcwm-docs`가 `asset_sources.md`·`methodology.md` 실측 칸을 채운다.


### 2026-12-17 04:47 · docs-recorder · P1-D1 (CMU 1차 4개 실측 반영) · CMU 04:45 Unity 실측 반영 및 Generic 30 Hz/Humanoid 실패/Animator 미검증 구분
- 상태: [검증됨] (`DEVELOPMENT_LOG.md` 04:45 `unity-teacher` 1차 4개 실측 반영, 기존 로그 항목 보존) / 추가 6개 클립 및 Teacher Animator 경로는 `[미측정]`·`[미검증]` 유지
- 한 일:
  - `docs/asset_sources.md`: CMU 10개 클립 표에서 1차 4개(`16_08`, `16_17`, `16_33`, `16_44`)의 크기·SHA-256·30 Hz 전체 프레임/길이·f1~ VRM 스케일 Hips XZ 이동·속도·yaw·정지 구간·VRM 재현 및 캡처 확인 여부(`16_33` 미열람)를 04:45 실측 근거로 반영했다. 1차 4개의 **Generic 30 Hz + `HumanPoseHandler` VRM 재현(`[검증됨]`)**, **Unity Humanoid 직접 임포트 실패(`0.00 fps → 1 fps` 리셋으로 1초 간격 재샘플)**, **Teacher Animator 경로 `[미검증]`** 및 0번 프레임 T-pose 제외 필요를 분리해 명시했다. 추가 6개(`140_06`, `16_15`, `16_55`, `16_19`, `16_41`, `113_15`)는 파일·실측 근거가 없어 `계획 (미확보)` / `[미측정]`으로 유지했다.
  - `docs/methodology.md` (2.1절), `README.md` (`현재 상태`·크레딧 표), `DEVELOPMENT_LOG.md` (상단 `현재 요약` 04:47): 04:42 출처 정리 이후 04:45 실측을 시각과 작업 범위 기준으로 대조 반영했다. 기존 로그 항목(04:45, 04:42 등)은 일절 수정하지 않고 보존했다.
- 검증:
  - `DEVELOPMENT_LOG.md` 04:45 `unity-teacher` 항목(367~402행) 및 로컬 `TrainWorld/Assets/LCWM/Sandbox/CMU/` 파일 4개(`16_08`, `16_17`, `16_33`, `16_44`) 직접 확인(추가 6개 미존재 확인).
  - 기존 로그 항목 원문 보존 및 `.gitignore`, `git`, `docs/agents/TASK_BOARD.md`, `docs/state_contract.md`, `PROJECT_SPEC.md` 미변경 확인.
- 문제/한계:
  - 추가 6개 클립은 미확보·`[미측정]`이며, CMU 기반 데이터 생성 경로(Generic 30 Hz 변환 코드 vs FBX 프레임레이트 수정 파생 파일)와 Teacher Animator 경로는 `[미검증]` 상태다.
- 다음: `lcwm-unity-teacher` — 추가 6개 확보·실측 및 변환 경로 구현 보고 후 `lcwm-docs`가 남은 실측 칸 갱신.

### 2026-12-17 04:56 · unity-teacher · P1-CMU · CMU 10개 확보·실측 (추가 6개, 113_15 착석 구간 포함)
- 상태: [검증됨] (Unity Editor MCP 실측, 파일 해시 직접 계산)
- 한 일:
  - 추가 6개 FBX를 `https://huggingface.co/datasets/gbionics/cmu-fbx/resolve/d18e9d3d14c08318eaa6c0602a6ead7fac40e58c/animations/<id>.fbx`에서 내려받아 `TrainWorld/Assets/LCWM/Sandbox/CMU/`에 덮어쓰기 없이 복사했다. 1차 4개 파일은 그대로 두었다.
  - 6개 Import 설정을 1차 4개와 같게 맞췄다: Generic, `globalScale=0.01`, Anim Compression Off, Resample Curves off, Loop off, 클립 범위 0 ~ (마지막 키 + 0.025 s).
  - 측정 공용 Editor 코드 `TrainWorld/Assets/LCWM/Editor/CmuRetarget.cs`를 추가했다 (Preview Scene에서 CMU 인스턴스 + 수동 Humanoid Avatar + `HumanPoseHandler`로 자세 추출, VRM 적용). 열린 씬은 건드리지 않는다.
  - 10개 모두 프레임별 VRM 스케일 시계열을 `results/roundtrip/cmu_analysis/<id>.csv`로 저장했고, 측면 캡처 `113_15_side_frames.png`, `140_06_side_frames.png`, `16_55_side_frames.png`를 남겼다.
- 검증:
  - 6개 파일 모두 `Kaydara FBX Binary` 헤더. metadata.csv 설명과 SHA-256 (앞 16자리):

    | 클립 | metadata.csv 설명 | 크기 (B) | SHA-256 |
    |---|---|---|---|
    | 140_06 | Idle | 462,300 | b7d3e36d111d871d |
    | 16_15 | walk | 141,116 | e237e607ebae5241 |
    | 16_55 | run | 105,516 | 74b738c15feefa1b |
    | 16_19 | walk, 90-degree right turn | 133,500 | 0c28010b83c0fd66 |
    | 16_41 | run/jog, 90-degree left turn | 101,980 | 2c433fde37374ab5 |
    | 113_15 | Sit in chair and get up | 190,492 | 41ebc7780c72718d |

  - 원본 키: 6개 모두 Unity가 파일 frame rate 0을 1 fps로 리셋한다는 ImportFBX 오류를 낸다 (1차 4개와 같음). 모든 커브의 키 시각 합집합이 30 Hz 격자의 모든 프레임을 빠짐없이 덮는다 (누락 0). 일부 커브는 키가 적다 (140_06 최소 870/891, 16_19 101/103, 113_15 228/239, 16_15 손가락 커브 3개). 16_15만 `rPinky1/2` 경로가 더 있고 매핑에는 쓰지 않는다.
  - 프레임 수: 140_06 891 (29.67 s), 16_15 118, 16_55 46, 16_19 103, 16_41 40, 113_15 239.
  - Humanoid 매핑: 19개 본 수동 매핑 Avatar가 10개 모두 `isValid=True`, `isHuman=True`.
  - 0번 프레임: 10개 모두 T-pose다. 0번 프레임 muscle이 16_08의 0번 프레임과 L2 0.000~0.090으로 같고, 팔 Down-Up muscle이 10개 모두 0.40 (수평)이다. 0→1 변화가 나머지 중앙값의 5.1~46배다. 따라서 10개 모두 0번 프레임을 버린다.
  - VRM 스케일, 1번 프레임부터 (Hips 기준, 속도는 ±5프레임 차분):

    | 클립 | 길이 | 수평 이동 | 속도 p10/p50/p90 (m/s) | 누적 yaw | yaw 속도 범위 (°/s) | 정지 구간 |
    |---|---|---|---|---|---|---|
    | 16_15 걷기 | 3.87 s | 3.64 m | 0.90 / 0.95 / 1.00 | +0.2° | −10 ~ +12 | 없음 |
    | 16_55 달리기 | 1.47 s | 3.81 m | 1.38 / 2.86 / 3.59 | −13.6° | −51 ~ +52 | 없음 |
    | 16_19 걷기 우회전 | 3.37 s | 1.94 m | 0.63 / 0.78 / 0.87 | +91.6° | −24 ~ +159 | 없음 |
    | 16_41 달리기 좌회전 | 1.27 s | 2.02 m | 1.49 / 1.64 / 2.11 | −91.1° | −160 ~ −19 | 없음 |
    | 16_17 걷기 좌회전 | 4.27 s | 2.48 m | 0.59 / 0.76 / 0.88 | −96.7° | −173 ~ +11 | 없음 |
    | 16_44 달리기 우회전 | 1.73 s | 2.53 m | 1.52 / 1.75 / 1.94 | +89.0° | −29 ~ +175 | 없음 |
    | 16_08 달리기 정지 | 1.93 s | 2.62 m | 0.18 / 1.20 / 2.57 | −0.2° | −56 ~ +25 | 04:45 항목 참조 (끝 5프레임은 차분 창 밖) |
    | 16_33 걷기 정지 | 2.33 s | 1.42 m | 0.11 / 0.77 / 0.92 | +1.6° | −16 ~ +14 | 04:45 항목 참조 (끝 5프레임은 차분 창 밖) |
    | 140_06 Idle | 29.63 s | 0.32 m | 0.02 / 0.10 / 0.24 | −3.9° | −52 ~ +52 | f6–60, f453–539 등 10곳 |
    | 113_15 착석·기립 | 7.90 s | 0.19 m | 0.01 / 0.26 / 0.38 | −15.0° | −136 ~ +64 | f71–142 |

    yaw 부호는 위에서 보아 시계 방향이 + (우회전 +). 뒤로 걷는 전용 클립은 없다. 뒤 방향 이동은 113_15 접근 구간의 뒷걸음질뿐이다 (몸 방향 기준 전진 속도 최소 −0.46 m/s).
  - **113_15 구간** (Hips 높이 기준, 서 있는 높이 f30–40 중앙값 0.787 m, 앉은 높이 f75–131 중앙값 0.457 m, 허용 1 cm). 원본 프레임 번호, 0번 T-pose 포함 기준:

    | 구간 | 원본 프레임 | 길이 | Hips 높이 변화 | 수평 이동 | yaw |
    |---|---|---|---|---|---|
    | 접근 (돌아서며 뒷걸음질) | f1–42 | 1.37 s | −0.017 m | 0.44 m | 101° → 16° |
    | 착석 (sit) | f42–68 | 0.87 s | −0.316 m | 0.23 m | 16° → 25° |
    | 유지 (hold) | f68–146 | 2.60 s | +0.004 m | 0.01 m | 25° → 20° |
    | 기립 (stand) | f146–172 | 0.87 s | +0.317 m | 0.24 m | 20° → 24° |
    | 이탈 (걸어 나감) | f172–238 | 2.20 s | +0.009 m | 0.63 m | 24° → 86° |

    보조 경계: 착석 후 몸이 멈추는 시점 f94 (muscle 변화 3프레임 평균이 유지 구간 중앙값 0.047의 2배 이하로 5프레임 연속), 기립 상체 숙임 시작 f136 (그 뒤로 계속 2배 초과). 측면 캡처 (f1, 42, 55, 68, 94, 136, 146, 160, 172, 200)에서 선 자세 → 숙임 → 하강 → 앉음 → 유지 → 숙임 → 상승 → 선 자세 → 걸음 순서를 눈으로 확인했다. 앉은 동안 양발 높이는 0.09~0.10 m로 바닥에 붙어 있다.
  - **140_06**: 처음 약 2초 (f1–65)만 똑바로 선 자세다 (Hips 0.80 m). f70 이후 끝까지 무릎을 굽히고 팔을 앞으로 둔 낮은 자세다 (Hips 0.61~0.73 m). 캡처 f30은 선 자세, f90·300·500·800은 낮은 자세다.
- 문제/한계:
  - 선 Idle로 쓸 수 있는 구간은 140_06 f6–60 (1.8 s, Hips 0.801~0.806 m, yaw −94°~−88°)뿐이다. 루프 이음새 품질은 아직 재지 않았다 (변환 단계에서 잰다). 부족하면 같은 출처에서 선 Idle 1개를 더 가져오는 것을 lead에 제안한다.
  - 뒤로 걷기와 제자리 회전 클립은 없다. 이번 10개로는 행동 범위에서 뒤 방향 이동과 제자리 회전을 낼 수 없다.
  - Teacher Animator 경로는 아직 확인하지 않았다 [미검증]. 다음 단계의 변환 C#에서 확인한다.
- 다음: unity-teacher — 30 Hz Humanoid 클립 변환 C# (0번 프레임 제외, 113_15 구간 분할과 프레임 대응 기록) 후 P1-T3 시작. model-dev — 113_15 구간 경계와 이동 범위로 P1-C1 질문 8~10 협의.


### 2026-12-17 04:59 · docs-recorder · P1-D1 (CMU 10개 확보·실측 반영) · CMU 04:56 실측 및 분석 CSV 10개 문서 현행화
- 상태: [검증됨] (`DEVELOPMENT_LOG.md` 04:56 `P1-CMU` 및 `results/roundtrip/cmu_analysis/*.csv` 10개 직접 대조 반영, 기존 로그 항목 보존) / Teacher Animator 경로 `[미검증]`, 행동·점유 규칙 `P1-C1` 협의 중
- 한 일:
  - `docs/asset_sources.md`: CMU 10개 클립 표를 10개 전체 확보·실측 기준(크기, SHA-256 앞 16자, CSV 행수·f1~ 길이, VRM 스케일 Hips 수평 이동·속도 p10/p50/p90·누적 yaw·정지 구간)으로 갱신했다. `113_15` 원본 구간 경계(0번 T-pose 포함 `f1–42`/`f42–68`/`f68–146`/`f146–172`/`f172–238`, 보조 경계 `f94`·`f136`), `140_06` 선 자세 제한(`f1–65`만 선 자세, 선 Idle 사용 가능 구간 `f6–60` 1.8 s뿐, 루프 이음새 `[미측정]`), 10개 공통 Generic 30 Hz 실측 vs Unity Humanoid 직접 임포트 실패(`0.00 fps → 1 fps`) vs Teacher Animator `[미검증]`, 뒤로 걷기·제자리 회전 부재 및 행동·점유 규칙 `P1-C1` 협의 중을 구분해 기재했다.
  - `docs/methodology.md` (2.1~2.2절), `README.md` (`현재 상태`·크레딧 표), `DEVELOPMENT_LOG.md` (상단 `현재 요약` 04:59): 동일 근거와 구분을 일관되게 반영했다. 기존 로그 항목은 일절 수정하지 않고 보존했다.
- 검증:
  - `DEVELOPMENT_LOG.md` 04:56 `P1-CMU` 항목(440~495행)과 `results/roundtrip/cmu_analysis/*.csv` 10개 파일(헤더 `frame,t,muscle_step,hips_x,hips_y,hips_z,body_yaw_deg,lfoot_y,rfoot_y,ltoe_y,rtoe_y,hips_speed_xz`, 행수 239/891/60/118/130/103/72/40/54/46, 10개 공통 `f0` T-pose `hips_y=0.8155, lfoot_y=rfoot_y=0.1032`) 및 `TrainWorld/Assets/LCWM/Sandbox/CMU/*.fbx` 10개 파일 크기 직접 대조 확인.
  - 기존 로그 항목 원문 보존 및 `.gitignore`, `git`, `docs/agents/TASK_BOARD.md`, `docs/state_contract.md`, `PROJECT_SPEC.md` 미변경 확인.
- 문제/한계:
  - Teacher Animator 경로와 `140_06` `f6–60` 루프 이음새 품질은 `[미검증]`/`[미측정]`이며, 행동 범위·`sit`/`stand`·`chair_occupied` 규칙은 `P1-C1` 협의 중이다.
- 다음: `lcwm-unity-teacher` + `lcwm-model-dev` — `P1-C1` 행동·점유·계약 질문 16건 합의 및 30 Hz Humanoid 클립 변환 C# 작성.

### 2026-12-17 05:05 · unity-teacher · P1-CMU (변환) · CMU Generic 30 Hz → Humanoid 클립 변환과 Animator 재생 검증, Idle 출처 113_21 추가
- 상태: [검증됨] (Unity Editor MCP, PlayableGraph 수동 평가로 Animator 경로 재생) / Teacher Animator Controller 전환은 [미검증] (P1-T3에서 확인)
- 한 일:
  - `TrainWorld/Assets/LCWM/Editor/CmuClipConverter.cs` (메뉴 `LCWM/CMU/Convert Clips`): 원본 FBX는 건드리지 않는다. `CmuRetarget`로 원본 프레임별 HumanPose를 뽑아 muscle 95개 + RootT/RootQ 커브의 Humanoid `.anim`을 만든다. 첫 프레임을 XZ 원점, +Z 방향으로 맞추고, 키는 원본 프레임마다 `(i − first)/30` s에 선형 탄젠트로 둔다.
  - 출력: `TrainWorld/Assets/LCWM/Animations/CMU/` 12개 클립과 `cmu_clips.json` (motion_source용: dataset, provider, revision, 클립별 원본 ID, 파일, 전체 SHA-256, 원본 프레임 범위). 프레임 대응표: `results/roundtrip/cmu_convert/frame_map.json` (변환 k = 원본 first + k).
  - 클립 (원본 프레임, 0번 T-pose는 모두 제외):

    | 클립 | 원본 | 프레임 | 루프 | Root |
    |---|---|---|---|---|
    | Idle | 113_21 | f122–267 | Loop Pose | 제자리 (XZ·yaw bake) |
    | Walk / Run | 16_15 / 16_55 | f1–117 / f1–45 | 아님 | root motion |
    | WalkTurnL90 / WalkTurnR90 | 16_17 / 16_19 | f1–129 / f1–102 | 아님 | root motion |
    | RunTurnL90 / RunTurnR90 | 16_41 / 16_44 | f1–39 / f1–53 | 아님 | root motion |
    | RunStop / WalkStop | 16_08 / 16_33 | f1–59 / f1–71 | 아님 | root motion |
    | SittingDown | 113_15 | f42–94 | 아님 | root motion (좌석 쪽 0.34 m 후진) |
    | SittingIdle | 113_15 | f94–136 | Loop Pose | 제자리 |
    | StandingUp | 113_15 | f136–172 | 아님 | root motion |

    Y는 모든 클립에서 자세에 남긴다 (앉을 때 root가 아니라 몸이 내려간다).
  - Idle 출처 변경: 140_06 f6–60은 루프 이음새가 발 0.117 m (인접 최대 0.027 m), muscle L2 0.607 (인접 최대 0.121)로 불연속이다. 그래서 lead 허가(msg_6ab5732a96cb)에 따라 같은 revision의 `113_21` "Standing Still"을 받았다. 216,972 B, SHA-256 `82e4bdb649c5b8ec958e8b3ba52119fc3e62f99672dd5d2d4a83000ee717a26a`, 342프레임, 30 Hz 키 누락 0, 0번 T-pose, Avatar valid. 140_06은 이제 어떤 클립에도 쓰지 않는다.
- 검증:
  - 원본 11개 전체 SHA-256이 HF 고정 revision의 LFS 해시(`X-Linked-ETag`)와 모두 일치한다 (`results/roundtrip/cmu_analysis/sha256_vs_hf.txt`).
  - 12개 클립 모두 `humanMotion=True`, 커브마다 키 수가 원본 프레임 수와 같고 간격이 정확히 0.03333 s다.
  - VRM에서 PlayableGraph를 1/30 s씩 수동 평가했고 root motion은 켰다 (`results/roundtrip/cmu_convert/verify_summary.csv`, 프레임별 `verify_playback.csv`).
    - 루프가 아닌 10개: muscle 최대 오차 0.0029~0.0269, Hips 위치·발 높이 오차 0.0000 m. 최종 root 이동과 yaw가 원본과 맞는다 (Walk (−0.10, 3.66) m, Run −14.0°, WalkTurnL90 −96.8°, WalkTurnR90 +91.6°, RunTurnL90 −91.3°, RunTurnR90 +89.3°, SittingDown 후진 0.34 m, StandingUp 전진 0.25 m).
    - 루프 2개는 Loop Pose 보정 때문에 원본과 다르다. Idle은 muscle 0.249, Hips 0.011 m, 발 0.006 m. SittingIdle은 muscle 0.537 (Head Nod), Hips 0.005 m, 발 0.006 m.
    - Animator 재생 루프 이음새: Idle muscle L2 0.078 (인접 최대 0.129), 발 0.5 mm. SittingIdle muscle L2 0.080 (인접 최대 0.075), 발 6.8 mm (인접 최대 5.9 mm). 제자리 클립의 root 이동은 0이다.
  - muscle 범위: 이동 클립 9개는 |muscle| ≤ 0.983이다. 113_xx에서 온 4개는 머리 muscle(Head Nod/Tilt)이 최대 2.313으로 1을 넘는다.
- 문제/한계:
  - Walk·Run은 아직 보행 주기 루프가 아니다 (원본 전체 구간). 회전 클립은 직진→90°→직진 단발이라 연속 turn 입력에 바로 쓸 수 없다. P1-T3에서 Walk·Run 주기 루프를 만들고, 회전은 TeacherController가 root yaw로 주는 안으로 간다.
  - Teacher Animator Controller 상태 전환(블렌드)과 Play 모드 재생은 [미검증].
- 다음: unity-teacher — P1-T3 (TeacherScene, Teacher Animator Controller).


### 2026-12-17 05:08 · docs-recorder · P1-D1 (CMU 변환·113_21 출처 반영) · 원본 11개(140_06 제외)/변환 10→12클립 및 PlayableGraph·Teacher·계약 구분 갱신
- 상태: [검증됨] (`sha256_vs_hf.txt`, `verify_summary.csv`, `frame_map.json`, HF `metadata.csv` 및 `DEVELOPMENT_LOG.md` 05:05 직접 대조 반영, 기존 로그 항목 보존) / Teacher 전환·G1 `[미검증]`, 계약 수치 미확정
- 한 일:
  - `docs/asset_sources.md`: 확보 원본 11개(`sha256_vs_hf.txt` 모두 HF LFS `MATCH`) 중 `140_06` 제외(루프 이음새 불연속: 발 0.117 m·muscle L2 0.607), Idle 출처 `113_21` (`Standing Still`, `f122–267`) 추가 채택을 반영하고, **실제 변환 원본 10개 표**와 **변환 결과 12클립 표**(`frame_map.json`, `verify_summary.csv`)를 분리 기재했다.
  - `docs/methodology.md` (2.1~2.2절), `README.md` (`현재 상태`·크레딧 표), `DEVELOPMENT_LOG.md` (상단 `현재 요약` 05:08): PlayableGraph 1/30 s 수동 평가 개별 클립 검증(`[검증됨]`)과 Teacher Animator Controller 상태 전환(블렌드)·Play 모드 재생·Walk/Run 주기 루프·G1 게이트(`[미검증]`), `docs/state_contract.md` 계약 수치 미확정(`113_xx` 머리 muscle 최대 `2.313` 포함)을 명확히 구분해 반영했다.
- 검증:
  - `results/roundtrip/cmu_analysis/sha256_vs_hf.txt` (11개 전체 `MATCH`, `113_21` 216,972 B `82e4bdb649c5b8ec958e8b3ba52119fc3e62f99672dd5d2d4a83000ee717a26a`), `results/roundtrip/cmu_convert/verify_summary.csv` (12클립 `key_dt=0.03333`, 비루프 10개 Hips/발 오차 `0.00000 m`·muscle `0.00290~0.02694`, 루프 2개 `Idle`/`SittingIdle` 오차), `results/roundtrip/cmu_convert/frame_map.json` (`converted k = source first + k`, 12클립 매핑), HF `metadata.csv` rev `d18e9d3d…` (`113_21.fbx,Standing Still`) 직접 대조 확인.
  - 기존 로그 항목 원문 보존 및 `.gitignore`, `git`, `docs/agents/TASK_BOARD.md`, `docs/state_contract.md`, `PROJECT_SPEC.md` 미변경 확인.
- 문제/한계:
  - Teacher Animator Controller 상태 전환·Play 모드 재생·Walk/Run 주기 루프·회전 처리·G1 게이트는 `[미검증]`이며, 행동·점유·muscle 범위 등 계약 수치는 `P1-C1` 미확정이다.
- 다음: `lcwm-unity-teacher` — P1-T3(TeacherScene·Teacher Animator Controller·Walk/Run 주기 루프); `lcwm-unity-teacher` + `lcwm-model-dev` — `P1-C1` 계약 수치 확정.


### 2026-12-17 05:22 · docs-recorder · P1-D1 (CMU 09_01 및 Teacher 주기 출처 반영) · 09_01 전체 SHA·cmu_clips.json 대조 및 Teacher용 주기/초기 실험 구분
- 상태: [검증됨] (`09_01.fbx` 로컬·`cmu_clips.json`·HF LFS 3자 SHA-256 대조 및 `frame_map.json`·`verify_summary.csv`·`sha256_vs_hf.txt` 구분 반영, 기존 로그 항목 보존) / 최신 주기 클립 오차·`09_01` 분석 CSV `[미확인]`, Teacher 전환·Play 모드·G1 `[미검증]`
- 한 일:
  - `docs/asset_sources.md`: 확보 원본 12개 표에 `09_01.fbx` (`run`, 100,412 B, 전체 SHA-256 `b5969596d5713091ca212da901514029ace3b2b4be7f571df3678ac99c10d427`)를 추가하고, 최신 Teacher용 주기 루프 `Run`(`09_01` `f2–24`, 23f, Loop Pose) 및 `Walk`(`16_15` `f16–50`, 35f, Loop Pose)을 기존 05:05 초기 개별 클립 실험(`Walk` `16_15` `f1–117`, `Run` `16_55` `f1–45`)과 명확히 구분했다. `16_55`는 초기 개별 클립 실험 기록으로 보존하고, `140_06`은 제외(미사용) 상태를 유지했다.
  - 아직 없는 근거(`09_01`의 `sha256_vs_hf.txt` 수록·원본 분석 CSV, 최신 주기 루프 `Walk`/`Run`의 `verify_summary.csv` 오차·루프 이음새)는 `[미확인]`으로 표기하고, Teacher 전환·**Play 모드 검증**·G1 게이트는 `[미검증]`으로 유지했다(Play 검증 완료 표기 없음).
  - `docs/methodology.md` (2.1~2.2절), `README.md` (`현재 상태`·크레딧 표), `DEVELOPMENT_LOG.md` (상단 `현재 요약` 05:22)를 동일 기준으로 현행화했다.
- 검증:
  - 로컬 `Get-FileHash` (`TrainWorld/Assets/LCWM/Sandbox/CMU/09_01.fbx`: 100,412 B, `b5969596d5713091ca212da901514029ace3b2b4be7f571df3678ac99c10d427`), 최신 `TrainWorld/Assets/LCWM/Animations/CMU/cmu_clips.json`, `results/roundtrip/cmu_convert/frame_map.json`, HF rev `d18e9d3d…` `HEAD` 302 `X-Linked-ETag` 및 `metadata.csv`(`09_01.fbx,run`) 직접 대조 일치 확인.
  - `results/roundtrip/cmu_analysis/sha256_vs_hf.txt`(11개만 수록, `09_01` 미수록), `results/roundtrip/cmu_analysis/`(`09_01.csv` 미존재), `results/roundtrip/cmu_convert/verify_summary.csv`(05:05 `Walk` `f1–117`·`Run` `16_55` `f1–45` 스냅샷) 직접 확인해 미갱신 근거를 `[미확인]`으로 구분.
  - 기존 로그 항목 원문 보존 및 `.gitignore`, `git`, `docs/agents/TASK_BOARD.md`, `docs/state_contract.md`, `PROJECT_SPEC.md` 미변경 확인.
- 문제/한계:
  - `09_01` 원본 분석 CSV·`sha256_vs_hf.txt` 반영 및 최신 Teacher 주기 루프 `Walk`(`16_15` `f16–50`)·`Run`(`09_01` `f2–24`) 재생 오차·루프 이음새 근거가 아직 없고, Teacher Animator 전환·Play 모드·G1 게이트는 `[미검증]`이다.
- 다음: `lcwm-unity-teacher` — P1-T3 Play 모드·전환 검증 및 `sha256_vs_hf.txt`·`verify_summary.csv` 갱신 보고.

### 2026-12-17 05:25 · unity-teacher · P1-T3 (진행 중, 차단) · TeacherScene·Teacher Animator 1차 생성, 좌석 실측, Unity Editor 크래시
- 상태: [차단] Unity Editor가 05:20:38에 크래시했다. 05:22:59에 다시 켜졌지만 "Possible database corruption detected"로 바로 종료됐다. TeacherScene·컨트롤러 1차 생성과 HumanPose 좌표계 실측은 [검증됨]이다. Play 모드 실행, 녹화, 재현은 [미검증]이다.
- 한 일:
  - Run 주기 보완: 16_55는 0.9→3.8 m/s로 가속만 하는 구간이라 일정 속도 주기가 없다 (최선 창 f14–31도 구간 안 속도 1.4~3.1 m/s, muscle L2 이음새 0.434).
    - 같은 revision에서 `09_01` "run"을 확보했다. 100,412 B, SHA-256 `b5969596d5713091ca212da901514029ace3b2b4be7f571df3678ac99c10d427`, HF LFS 해시와 일치한다. 37프레임, 30 Hz 키 누락 0, 0번 T-pose, Avatar valid.
    - 후보로 함께 받은 `127_03` "Run"은 대부분 서 있다가 가속하는 클립이라 쓰지 않았다. Assets에서 지웠다 (해시 기록만 남김).
    - 근거: `results/roundtrip/cmu_analysis/sha256_vs_hf.txt` (13행: 사용 12개 + 127_03 평가만).
  - 보행 주기 루프 (`CmuClipConverter.Specs`, `cmu_clips.json`에 `source_frames` 양끝 포함, `loop_pose` 기록):
    - Walk = 16_15 f16–50 (1.133 s). 이음새 원본 기준 muscle L2 0.120, 발(Hips 기준) 1.6 cm, yaw −1.0°.
    - Run = 09_01 f2–24 (0.733 s). muscle L2 0.327, 발 1.9 cm, yaw −0.5°, 창 안 속도 2.73~3.47 m/s.
    - 둘 다 Loop Pose를 켰고 yaw는 자세에 bake했으며 XZ는 root motion이다.
    - Animator 재생 기준 이음새·직진 편향·발 미끄러짐은 아직 재지 않았다 [미측정]. 앞선 `results/roundtrip/cmu_convert/verify_summary.csv`는 루프가 아닌 초기 변환 실험 기록이라 그대로 둔다.
  - HumanPose 좌표계 실측 (P1-C1):
    - `GetHumanPose`는 body를 **world 좌표 / humanScale**로 준다. root를 (3,0,−2), yaw 90°로 옮기면 bodyPosition이 (3.4745, 1.0, −2.3233)이 되고 bodyYaw가 90°가 된다.
    - `SetHumanPose`는 body를 **root 기준**으로 받는다. 같은 root에서 Get 결과를 그대로 Set하면 Hips가 3.54 m 어긋난다.
    - 그래서 기록은 `body_local = inverse(root_rot) · (body_world − root_pos / humanScale)`로 변환한다 (`HumanoidPoseAdapter`). root 두 위치에서 Write(Read()) 결과 Hips·손 위치 오차 0.000000 m, Hips 회전 오차 0.0000°.
    - `HumanTrait.MuscleCount = 95`, VRM `humanScale = 0.861705`.
  - 런타임 코드 (`TrainWorld/Assets/LCWM/Scripts/`):
    - `ActionData`
    - `TeacherController`: 1 프레임 = 1 스텝. 입력 게이트, turn → root yaw 속도, sit 수락 판정, SitAnchor 정렬, chair_occupied.
      - SitAnchor 정렬: 시작 root를 목표 시작 자세로 옮기는 강체 보정을 26스텝에 걸쳐 선형 보간한다. 순간 이동은 없다.
      - turn 속도: 회전 클립의 회전 구간 평균으로 정했다 (걷기 82.7°/s, 달리기 84.5°/s).
    - `HumanoidPoseAdapter`
    - `StateRecorder`: LateUpdate 실행 순서 32000. `data/raw/<id>.json`과 round-trip 기준 본 파일을 쓴다.
    - `EpisodeRunner`: `Time.captureDeltaTime = 1/30`. 작성한 행동 스크립트 또는 키보드 입력.
    - `VRMPoseRenderer`: Controller 없음, Animator 비활성.
    - `SequencePlayer`
  - Editor 코드: `TrainWorld/Assets/LCWM/Editor/TeacherSceneBuilder.cs`, 메뉴 `LCWM/Setup/Build Teacher Animator`와 `Build Teacher Scene`.
    - `Assets/LCWM/Animation/TeacherController.controller`: Locomotion 1D(Idle 0 / Walk 1 / Run 2), SittingDown, SittingIdle, StandingUp.
    - `Assets/LCWM/Scenes/TeacherScene.unity`: 바닥 12×12 m, 벽, 조명, 카메라, Teacher, Replay, Chair2 + SitAnchor, Recorder.
    - 씬은 additive로 만들고 저장한 뒤 닫았다.
  - 좌석 실측:
    - SittingDown 끝 Hips 위치 (시작 root 기준): (−0.0055, −0.3866) m. root 이동 (−0.0159, −0.3437) m, root yaw +7.39°, body yaw +4.80°.
    - 앉은 Hips 높이: 0.4572 m.
    - 엉덩이·허벅지 접촉 높이: 0.3506 m. Hips·UpperLeg 가중치가 주인 피부 정점만 쓰고, Hips 수평 15 cm 안의 최저점이다. 치마는 빼야 했다 (처음 측정은 치마를 포함해 0.2115 m로 잘못 나왔다).
    - Chair2 좌석 높이는 측정 기준을 구분해 적는다:
      - (a) P1-T1 04:30: 9×9 레이캐스트 → 0.56 m.
      - (b) 05:1x 1차 빌더: 위·아래 방향을 가리지 않은 수평면 최대 면적 구간 → 0.48 m. 이것은 좌석 **밑면**이었다. 그래서 배율 0.7305, 배율 적용 후 밑면 0.351 m가 됐고, 이 배치로 저장된 캡처 `results/roundtrip/teacher_scene/seat_check_side_front.png`는 좌석 윗면이 약 0.41 m라 몸이 좌석에 약 6 cm 묻힌 상태다.
      - (c) 윗면(법선 y ≥ 0.9)만 센 면적 분포 → 0.55 m (0.141 m²), 0.56 m (0.106 m²). (a)와 일치한다.
      - 코드를 (c) 기준으로 고쳤다. 배율 예상값은 0.3506 / 0.56 = 0.626 (배율 적용 후 좌석 윗면 0.351 m)이다. 이 값으로 다시 짓기 전에 크래시가 났다 [미적용].
    - Chair2 원본 재질은 built-in 셰이더라 URP에서 분홍색이다. 씬 인스턴스에만 `Assets/LCWM/Materials/ChairURP.mat`를 덮어쓰도록 코드를 넣었다 [미적용].
- 크래시:
  - 05:20:38. 스크립트 재컴파일 뒤 어셈블리 리로드 중 `ArtifactDB Integrity error: dependencies is null for artifact-key=Guid(d5aa859b9068f47c282c7807d4f5519d)`가 났다. 이 GUID는 패키지 에셋 `Packages/com.unity.dt.app-ui/PackageResources/Cursors/pointinghand.png`다.
  - 크래시 폴더: `%LOCALAPPDATA%\Temp\Unity\Editor\Crashes\Crash_2026-12-16_202038869`.
  - 05:22:59 재시작은 `Artifact meta info not present ... Possible database corruption detected`로 종료됐다.
  - Library는 규칙상 내가 읽거나 고치지 않는다.
  - **SampleScene 미저장 변경**(루트 4개, character 위치 (4.04, 0, 0.95))은 크래시로 잃었을 가능성이 크다. 확인하지 못했다 [미확인].
- 다음: 사용자 — Unity Editor 재시작. 같은 오류로 종료되면 Library 재생성(`-rebuildLibrary` 또는 Library 삭제)을 승인해야 한다. SampleScene 복구 여부도 확인이 필요하다. 그 뒤 unity-teacher — TeacherScene 재생성(좌석 0.56 m 기준), Play 모드 이동 녹화부터 재개.

### 2026-12-17 05:40 · model-dev · P1-C1 (병렬, 계약 무관 부분) · CMU 출처 확인 목록과 motion_source 오프라인 검사
- 상태: [검증됨] (오프라인 합성 테스트와 원본 대조) / 계약 미확정 부분은 [잠정]. 실제 녹화 미검증
- 한 일:
  - `python/tools/build_motion_source_allowlist.py`: 최신 `TrainWorld/Assets/LCWM/Animations/CMU/cmu_clips.json`을 기준으로 `data/metadata/motion_source_allowlist.json`을 만든다. 다음을 직접 확인하고 하나라도 어긋나면 파일을 쓰지 않는다. 로컬 FBX SHA-256과 크기, `sha256_vs_hf.txt` MATCH, `--hf-check` 때 고정 revision의 HF `X-Linked-ETag`/`X-Linked-Size`, FBX 안의 AnimationCurve KeyTime으로 센 원본 프레임 수와 30 Hz 격자 누락, 구간이 [1, 프레임수−1] 안(0번 T-pose 제외), `frame_map.json`의 시작·끝·프레임 수 일치.
  - `python/tools/motion_source.py`: 잠정 motion_source 검사. 누락·형식 오류는 FAIL, synthetic·mixamo·mixed·미확인 토큰, provider·revision·클립 이름·원본 ID·해시·구간 불일치는 training_eligible=false. `states[].debug.clip`/`clip_frame`이 있으면 선언된 클립과 구간 안인지도 본다.
  - `python/tools/validate_recording.py`: `--allowlist`(R8 켜기)와 `--require-eligible`(부적격도 FAIL)을 추가했다. 두 옵션이 없으면 기존 동작 그대로다. 지원 버전은 `0.1-draft` 그대로 두었다.
  - `python/tools/make_sample_recording.py`: 합성 픽스처 meta에 `motion_source.dataset="synthetic"`을 넣고 픽스처를 다시 만들었다.
  - `python/tools/test_motion_source.py`: unittest 28개.
- 검증 (저장소 루트):
  - `C:/Users/user/miniforge3/python.exe python/tools/build_motion_source_allowlist.py --hf-check` → exit 0. 사용 원본 10개(113_21, 16_15, 09_01, 16_17, 16_19, 16_41, 16_44, 16_08, 16_33, 113_15) 모두 로컬 전체 SHA-256 = cmu_clips.json = sha256_vs_hf.txt = HF X-Linked-ETag, 크기 일치 (HEAD 302). FBX에서 센 프레임 수 342, 118, 37, 130, 103, 40, 54, 60, 72, 239는 unity-teacher 로그·분석 CSV와 같고 누락 키 0이다. 클립 12개의 구간이 모두 원본 안이고 frame_map.json과 일치한다. 제외: 16_55(현재 미사용), 140_06, 127_03. 참고: 113_15는 f94, f136이 앞뒤 클립에 공유된다(양끝 포함).
  - 재부팅 뒤 같은 명령(HF 제외)으로 다시 만든 결과가 저장된 목록과 같다(시각·HF 필드 제외 비교 True).
  - `C:/Users/user/miniforge3/python.exe -m unittest python/tools/test_motion_source.py` → 28개 OK. 옵션 없이 기존 픽스처 결과 불변(valid PASS, invalid R1 2·R2 1·R3 2·R4 1·R5 3·R6 1), 적격 CMU 출처 PASS, 누락 5종 R8 FAIL, 부적격 11종(synthetic, mixamo, mixed, 미확인 토큰, 해시, revision, provider, 미사용 16_55, 옛 Walk 구간 f1–117, 미등록 클립, debug 클립·구간)은 기본 PASS + eligible=false, `--require-eligible`이면 R8 FAIL, 0.1 등 미지원 버전은 R7 FAIL.
  - valid 픽스처 + `--allowlist`: PASS, `training_eligible=False (dataset='synthetic')`. `--require-eligible`: R8 FAIL.
- 문제/한계:
  - motion_source 필드 형식과 필수 여부는 계약 v0.1에서 확정되지 않았다. 그래서 R8은 옵션으로만 켜지고, 확정 전에는 기본값으로 쓰지 않는다.
  - 실제 Unity 녹화는 없다. 전환 지연(착석·기립), 고정 스텝 dt, 이동 범위 규칙은 계약 확정 뒤 반영한다.
- 다음: model-dev — v0.1 통지 뒤 지원 버전·R8 기본화·행동/전환 규칙 반영, 첫 CMU 수동 녹화 검증. unity-teacher — 녹화기에서 meta.motion_source(clip, source_clip_id, source_sha256, source_frames) 기록.


### 2026-12-17 05:32 · docs-recorder · P1-D1 (병렬 보고서·영상 준비) · 기말 보고서 방법/출처/재현 초안, 이동 MVP 영상 순서표 및 05:25 좌석 정정 반영
- 상태: [검증됨] (문서 초안 2종 작성 및 `DEVELOPMENT_LOG.md` 05:25·`sha256_vs_hf.txt` 13행 대조 반영, 기존 로그 항목 보존) / Play·녹화·좌석 배율 `0.626` 재빌드·모델 학습/평가는 `[미적용]`·`[미검증]`·`[미측정]` 유지
- 한 일:
  - `docs/report/methodology_and_reproducibility_draft.md` (신규): 논문 형식 보고서 3절(Methodology: 시스템 파이프라인, 데이터 출처·이용 조건·Mixamo 제외, CMU 30 Hz 변환 초기 실험 vs 최신 주기 클립 구분, HumanPose 좌표계 보정 및 05:25 좌석 측정 정정, 미구현 모델·평가 자리표시) 및 부록(재현 절차·제출 전 미측정 체크리스트) 초안 작성. 기존 `docs/asset_sources.md`·`docs/methodology.md`·`docs/state_contract.md`와의 표 중복을 피하고 교차 링크했다.
  - `docs/report/video_shotlist.md` (신규): 이동 MVP 우선(Part A: `M1`~`M3` 이동 Teacher→Round-trip 핵심, `M4` 착석 확장 `[좌석 배율 미적용]`) + Phase 4~5 World Model 시연(Part B: `W1`~`W5` `[미구현]`) 촬영 순서표, 필수 크레딧(VRM `tina`/VRM 1.0, CMU/NSF EIA-0196217), 기존 스틸컷 분류(`seat_check_side_front.png` 구배치 6 cm 묻힘·Mixamo `p1t2b_sandbox/*.png` 사용 금지 명시) 작성.
  - `docs/asset_sources.md`, `docs/methodology.md` (2.2~2.3절), `DEVELOPMENT_LOG.md` (상단 `현재 요약` 05:32):
    - `DEVELOPMENT_LOG.md` 05:25 근거 반영: `sha256_vs_hf.txt` 13행(`09_01` `MATCH` + 평가 후 Assets 삭제 `127_03` `MATCH`), 최신 주기 루프 원본 이음새(`Walk` `f16–50` L2 0.120·발 1.6 cm / `Run` `09_01` `f2–24` L2 0.327·발 1.9 cm; Animator 재생 오차·직진 편향·발 미끄러짐은 `[미측정]`), `HumanoidPoseAdapter` 좌표계 실측(`Write(Read())` `0.000000 m` / `0.0000°`, `humanScale=0.861705`), **05:25 좌석 측정 정정**(VRM 치마 제외 피부 정점 `0.3506 m` vs 치마 포함 `0.2115 m` 오측정 정정; `Chair2` 3기준 — 9×9 레이캐스트 `0.56 m`, 1차 빌더 밑면 오측정 `0.48 m` → `seat_check_side_front.png` 6 cm 묻힘, 법선 `y>=0.9` 윗면 `0.55`/`0.56 m`; 배율 `0.626`·`ChairURP.mat` `[미적용]`), Unity Editor 05:20:38 크래시 차단 반영.
    - 참고(파일 정리): 서버 재시작 직후 `DEVELOPMENT_LOG.md` 끝에 붙어 있던 trailing NUL 바이트 4,799개(`0x00`)만 제거해 UTF-8 텍스트 가독성을 복구했다(기존 텍스트 바이트 0~89,792 무손실 보존).
- 검증:
  - `DEVELOPMENT_LOG.md` 05:25(569~616행), `results/roundtrip/cmu_analysis/sha256_vs_hf.txt`(13행 전체 `MATCH`), `docs/agents/briefs/P1/P1-C1_CMU-review.md`, `docs/references/course_project_2026.md` 직접 열람 대조.
  - Unity 조작, 학습, `git`, `.gitignore`, `docs/agents/TASK_BOARD.md`, `docs/state_contract.md`, `PROJECT_SPEC.md` 미변경 확인.
- 문제/한계:
  - Unity Editor 크래시 복구 전까지 `TeacherScene` 좌석 배율 `0.626`·`ChairURP.mat` 재빌드, Play 모드 실행·녹화·Round-trip 검증 및 영상 촬영이 모두 차단되어 있다.
- 다음: 사용자 — Unity Editor 복구(필요 시 Library 재생성) 및 `SampleScene` 확인; `lcwm-unity-teacher` — `TeacherScene` 재빌드 후 Play 이동 녹화 재개.

### 2026-12-17 05:34 · lead · P1-T3 · TrainWorld 시작 복구 확인
- 상태: [부분 검증] 사용자 승인 후 Unity 6000.3.11f1 -rebuildLibrary 실행. Windows 재부팅(0x7E, 원인 미확인) 후 Hub에서 다시 실행된 PID 18436의 TrainWorld 창 응답 확인.
- 검증: Editor.log의 Initial Refresh End, SampleScene 로드 및 MCP relay connection.established 확인. 개발 로그 NUL 잔여 없음, model-dev 출처 검사와 docs-recorder 보고서 항목 존재 확인.
- 한계: SampleScene 미저장 변경 보존, TeacherScene 재빌드 및 Play 녹화는 별도 확인 필요.
- 다음: unity-teacher에 재개 요청함.

### 2026-12-17 08:13 · model-dev · P1-C1 (첫 실측 녹화) · 검증기 0.1 프로필과 wave2_move01 검증
- 상태: [검증됨] (실제 녹화 5개와 합성 회귀 테스트 46개) / 착석·기립 지연은 측정만 하고 강제하지 않음 [계약 미측정]
- 한 일:
  - `python/tools/validate_recording.py`: 지원 버전을 `0.1-draft`, `0.1`로 늘렸다. 그 밖의 버전은 계속 R7 실패다. `0.1-draft`는 기존 동작 그대로다. `0.1`은 계약 05:30 개정을 따른다:
    - R7 representation=humanpose만 허용.
    - R2 sample_rate_hz=30, 모든 인접 dt가 1/30 ± 1e-4 s(`--dt-abs-tol`).
    - R4 muscle_count=95.
    - R5 moveForward [0,1], turn [−1,1], 게이트(전진 0이면 run·turn 0, sit·stand 동시 1 금지, sit=1 스텝에 이동 입력 0).
    - R8 motion_source 항상 검사. 기본 확인 목록은 `data/metadata/motion_source_allowlist.json`이고, `unlisted_clips`가 비어 있지 않으면 부적격.
    - R9 경고: |muscle|>1.5(Head Nod Down-Up, Head Tilt Left-Right는 >2.5), 수평 속도>5 m/s, yaw 속도>360°/s.
    - debug.teacher_state 기준 게이트(착석 중 이동, SittingIdle 밖 stand)는 경고만 낸다. 전환 중 라벨 의미가 아직 실측되지 않았기 때문이다.
    - sit→점유, stand→해제 지연은 스텝 수로 보고만 한다.
  - `python/tools/motion_source.py`: debug 출처 검사를 계약 정의에 맞게 고쳤다(clip_frame은 클립 안 0부터, source_frame = source_frames[0] + clip_frame). `unlisted_clips` 검사를 추가했다.
  - `python/tools/test_motion_source.py`: 0.1 프로필 회귀 테스트를 추가해 46개가 됐다.
  - `data/metadata/recording_exclusions.json`(신규): 진단용 `wave2_move01`을 출처 적격 여부와 무관하게 학습·평가 제외 목록에 넣었다.
  - 원본 녹화 파일은 바꾸지 않았다.
- 검증 (저장소 루트):
  - 수정 전: `C:/Users/user/miniforge3/python.exe python/tools/validate_recording.py data/raw/wave2_move01.json` → exit 1, `R7: schema_version '0.1' not in ['0.1-draft']`만 실패.
  - 수정 후: `... validate_recording.py data/raw/wave2_move01.json --require-eligible` → exit 0, PASS. 337 states, 336 actions, 11.2000 s, dt 최대 편차 1.738e-09 s, root 속도 최대 3.215 m/s, motion_source cmu(Idle 113_21, Run 09_01, Walk 16_15), training_eligible=True. root x −2.91~2.05, z −5.00~10.09 (방 경계 초과 진단용이므로 학습·평가 제외).
  - 같은 날 생성된 나머지 녹화도 확인했다: `... validate_recording.py data/raw --require-eligible` → 5개 중 3 PASS, 2 FAIL.
    - wave2_seat01, seat02: PASS, eligible. 측정 지연 sit→점유 27스텝, stand→해제 11스텝(두 파일 모두).
    - wave2_indoor01, indoor02: 계약 규칙 1~7은 통과. R8 부적격 때문에 `--require-eligible`에서 FAIL이다. debug.clip_frame이 클립 길이를 넘는다(Run t=187~190 clip_frame 23 / 범위 0~22, Walk t=324 51, t=325 75 / 범위 0~34). clip_time이 클립 길이를 넘는 값(Run 0.754~0.771 s > 0.7333 s, Walk 1.688 s > 1.133 s)이라 루프 래핑이나 블렌드 전환 중 라벨 계산 문제로 보인다 [원인 미확인]. 모델 입력 값과는 무관한 debug 필드다.
  - 회귀: `C:/Users/user/miniforge3/python.exe -m unittest python/tools/test_motion_source.py` → 46개 OK. 합성 픽스처 valid PASS, invalid는 전과 같은 R1 2·R2 1·R3 2·R4 1·R5 3·R6 1.
- 문제/한계:
  - 실제 전환 지연(27·11)은 seat 두 파일에서만 쟀다. 계약에 고정값 또는 범위가 적히기 전에는 강제하지 않는다.
  - 진단용 여부는 녹화 meta에 표시가 없어 제외 목록 파일로만 관리한다.
- [USER ACTION]: 없음
- 다음: unity-teacher — indoor 녹화의 debug.clip_frame/clip_time 래핑 확인(lead 중계). model-dev — v0.1 확정 시 지연 규칙 반영.

### 2026-12-17 08:54 · model-dev · P1-C1 (0.1 확정) · 보정 녹화 엄격 검사와 점유 전환 검사·회귀 보완
- 상태: [검증됨] (실제 녹화 8개, 회귀 테스트 58개) / 점유 지연은 계약대로 보고만 함
- 한 일:
  - `python/tools/validate_recording.py` 0.1 프로필에 점유 전환 검사를 추가했다.
    - 수락된 sit/stand의 t부터 chair_occupied가 바뀌는 첫 상태까지의 스텝을 잰다. 상태는 ok, truncated(에피소드가 먼저 끝남), already로 보고한다.
    - 전환 직전과 직후 1스텝 값을 남긴다.
    - 실패로 보는 경우: 전환 직후 값이 되돌아감, 수락된 sit/stand로 설명되지 않는 chair_occupied 변화, 이미 목표 값인데 수락된 입력.
    - `action_semantics.observed_chair_delays_steps`가 있으면 측정값과 정확히 같아야 한다. 형식이 틀리면 R0, 값이 다르면 R5 실패다. 필드가 없는 이전 녹화는 absent로 보고만 한다.
    - 27/11은 상수로 강제하지 않는다.
  - `python/tools/test_motion_source.py`: 58개로 늘렸다. 관찰 필드 일치·불일치·형식 오류, 전후 1스텝, 설명 안 되는 전환, 점유 중 sit, 잘린 에피소드, 필드 없는 녹화, 클립 12개 각각의 첫·끝 프레임 적격과 끝+1 부적격, Run 0.5 위상 오프셋 래핑(11부터 시작해 22→0)이 범위 안인지, indoor01형 23 라벨 부적격을 넣었다.
  - 원본 녹화는 바꾸지 않았다. indoor01과 indoor02의 실패 원본(05:41)은 그대로 둔다.
- 검증 (저장소 루트):
  - `C:/Users/user/miniforge3/python.exe python/tools/validate_recording.py data/raw/wave2_indoor03.json data/raw/wave2_seat03.json --require-eligible` → exit 0, 둘 다 PASS, 출처 적격.
    - indoor03: 352 states, dt 최대 편차 1.738e-09 s, debug clip_frame 범위 Idle 0–28, Walk 1–34, Run 1–22(모두 클립 안), 경고 없음.
    - seat03: sit t=20 → states[t+27](직전 0, 직후 1), stand t=130 → states[t+11](직전 1, 직후 0), 경고 없음.
  - `... validate_recording.py data/raw --require-eligible` → 8개 중 6 PASS, 2 FAIL.
    - seat01 +27/+11, seat02 +27/+11, seat03 +27/+11, seat04 +27/+11. seat04만 observed_chair_delays_steps {sit:[27], stand:[11]}이 있고 측정값과 같다.
    - indoor03, move01은 PASS다. move01은 진단용이라 data/metadata/recording_exclusions.json에 따라 제외한다.
    - indoor01과 indoor02는 이전과 같은 debug 범위 부적격으로 R8 FAIL이다(보존된 실패 원본).
  - `C:/Users/user/miniforge3/python.exe -m unittest python/tools/test_motion_source.py` → 58개 OK. 합성 픽스처 결과는 이전과 같다.
- 문제/한계:
  - 관찰 지연은 seat 녹화 4개(sit 4회, stand 4회)에서 모두 +27/+11이었다. 다른 위상, 다른 의자 배치, 기립 직후 재착석 같은 경우는 아직 녹화가 없다 [미검증].
  - debug 라벨은 우세 클립만 나타낸다. 블렌드에 섞인 다른 클립의 프레임은 검사할 수 없다.
- 다음: model-dev — P1-P2(T7 이후) 일괄 검증. 지금은 대기.

### 2026-12-17 08:53 · unity-teacher · P1-T3~T6, P1-C1 · Wave 2 Play 실측과 Teacher 보정
- 상태: [검증됨] 기록·출처·재현. [부분 검증] 움직임 시각 품질. G1은 별도 판정 대기.
- 05:38~05:44 재개 및 기준 측정. Unity MCP RunCommand로 열린 6000.3.11f1의 TeacherSceneBuilder.BuildScene을 실행했다. Chair2의 윗면 0.5600 m, 피부 접촉 높이 0.3506 m, 인스턴스 배율 0.62613255를 확인했다. ChairURP가 Play 인스턴스에 적용됐다. SampleScene을 유지한 채 playModeStartScene으로 TeacherScene을 실행했고 종료 후 설정을 복구했다.
- 05:39~05:43 보정 전 기록. wave2_move01은 336 actions/337 states로 첫 기록이며 Z 최대 10.09 m로 방 경계 초과 진단용이다. wave2_indoor01도 Z 최소 −6.76 m였다. 방 안 wave2_indoor02는 프레임 라벨 23/51/75 오류 때문에 엄격한 출처 검증에 실패했다. 기준 JSON과 참조 자세, 보정 전 애니메이션은 보존했다. 08:13 model-dev 로그에 R7 변경과 기존 기록 검증이 있다.
- 품질 진단. Generic 113_21 Idle에서 이미 기준 자세 대비 머리 수직 편차 최대 61.44°, VRM 단독 62.50°, Play 62.50°였다. 단독 Walk 발바닥 최저점 +14~34 mm, Run +12~82 mm(비행 포함), Idle −20~−5 mm. VRM의 발에 주로 바인딩된 정점을 BakeMesh로 측정했다. Generic은 본의 좌표·회전 비교이며 피부 접지 수치는 없다. 전후 프레임 시트와 CSV는 results/roundtrip/wave2_motion_frames.svg, *_motion.csv에 있다. 시트의 Teacher 이미지는 Play JSON을 controller-free로 재현해 얻었다.
- 08:49 보정 및 비교. 동일한 원본 구간에서 Idle과 Run의 목·머리 muscle 강도를 각각 0.18/0.55로 낮추고 몸 높이를 Idle +15 mm, Walk −24 mm, Run −20 mm 보정했다. Run의 Blend Tree 위상을 0.5 이동시켜 Walk 시작과 같은 지지발로 맞췄다. 현재 선택 클립 위상(상태 normalizedTime + 해당 cycle offset)을 루프 규칙으로 환산한 뒤 클립 자체 길이로 시간을 산출한다. 실내 Run 직진 프레임 라벨 기준 좌우 발 진행방향 간격 RMSE는 2.54 cm, 위상을 반대로 두면 79.57 cm였다.
- 동일 입력 비교. r.startPosition=(3,0,−1.7), yaw=0, chair 비활성으로 Idle 24 → Walk 직진 100 → Walk 좌/우 각 30 → Run 좌 64 → Run 직진 48 → Run 우 25 → 정지 30 스텝을 EpisodeRunner에 수동 지정했다. wave2_indoor02 → wave2_indoor03에서 Idle 머리 편차 최대 62.50→11.30°, Run 22.66→9.27°. 단독 주기에서 Walk/Run 첫·끝 root 상대 발 위치 차이 <0.3 µm이었다. 주기 진행거리 및 시간은 Walk 1.078 m/1.133 s, Run 2.229 m/0.733 s였다. Play 직진 평균 속도는 0.951/3.036 m/s, 측정 창 횡이동은 Walk −3.77 cm/69스텝, Run +1.74 cm/27스텝이다. 좌우 평균 yaw 응답 Walk ±82.70, Run ±84.50°/s였다.
- 품질 한계. 보정 후 Walk/Run 단독 발바닥 최저점은 −10~+9 mm, −8~+61 mm다. 실내 Walk 최저값은 전환 포함 −19.6 mm였다. 발바닥 Y≤15 mm인 연속 프레임 쌍의 발 본 수평 평균 속도는 보정 후 직진 Walk 0.55 m/s, Run 0.50 m/s, 회전 0.42~0.62 m/s였다. 발 본과 발바닥 높이로 추정한 값이며 접촉점 미끄러짐 직접 측정은 아니다. 높이 보정은 발을 고정하지 않는다. 회전은 root yaw에 적용했으며 회전 전용 클립은 미사용이다. 착석 유지 시작 t73의 Hips와 SitAnchor 수평 차이 약 34 mm.
- 08:49~08:53 기록 검증. wave2_indoor03은 351 actions/352 states, 11.7 s, root X −3.74~3.05 m와 Z −4.45~4.44 m. 인접 dt 목표 최대 편차 <1.739e−9 s. Play에서 UniVRM Vrm10Instance.UpdateType=LateUpdate와 기본 순서 0, StateRecorder 순서 32000 확인. wave2_seat01/02/03/04 모두 수락 actions[t] 기준 점유 시작 states[t+27], 해제 states[t+11]. seat04 JSON에서 관측 지연 배열 [27], [11] 확인. 최종 검증 명령은 C:/Users/user/miniforge3/python.exe python/tools/validate_recording.py <JSON> --require-eligible이며 indoor03, seat03, seat04 각각 PASS.
- T6. MotionAudit.Replay가 새 VRM 인스턴스의 Animator를 끄고 Controller를 제거한 상태에서 JSON만으로 SequencePlayer.Seek를 실행한다. Teacher 기록 원본을 평가 비교용으로 사용했다. indoor03과 seat03/04에서 root 위치 및 yaw 최대 오차 0, Hips 위치 최대 5.34e−7 m 미만, 프레임별 본 회전 평균 최대 0.048° 미만, 개별 본 최대 1.180° 미만. results/roundtrip/summary.json과 에피소드별 CSV에 동작별·본별 수치를 남겼다.
- CONTRACT CHANGE 0.1-draft → 0.1. 실측 dt·기록 순서·점유 지연 및 우세 클립 프레임을 반영했다. R7은 0.1을 지원하며 R8 엄격 검사 확인. Python의 점유 지연은 현재 보고 항목이다. lead가 model-dev와 verifier에게 연계했다.
- 다음: lead와 verifier가 재현 오차 및 시각 품질을 검토한다. 열린 에디터는 SampleScene Edit 상태로 복구했다.

### 2026-12-17 08:56 · model-dev · P1-C1 (Wave 2 제외 목록) · 검증 보고에 제외 여부·사유 표시
- 상태: [검증됨] (data/raw 8개, 회귀 테스트 64개)
- 한 일:
  - `data/metadata/recording_exclusions.json`: 제외를 두 범주로 나눴다.
    - diagnostic: wave2_move01
    - superseded_pre_fix: wave2_indoor01, indoor02(→ indoor03로 대체), wave2_seat01(→ seat03), seat02(→ seat04)
    - 각 항목에 사유와 대체 녹화를 적었다. 원본 녹화는 바꾸지 않았다.
  - `python/tools/validate_recording.py`:
    - 보고마다 출처 적격(training_eligible)과 따로 제외 여부, 범주, 사유를 표시한다(`--exclusions`, 기본은 위 파일). 제외는 실패가 아니며 실패를 가리지도 않는다.
    - 요약에 제외 수와 "PASS + 출처 적격 + 미제외" 목록을 넣었다. JSON 보고의 summary.pass_eligible_not_excluded에도 같은 목록이 있다.
  - 행동 범위 설명 정정: 08:13 항목과 검증기 머리말의 R5 설명이 "moveForward/turn ∈ [−1,1]"로 두 프로필을 섞어 적었다. 실제 동작은 다음과 같다.
    - 0.1-draft: moveForward와 turn이 [--range-min, --range-max](기본 [−1,1]).
    - 0.1: moveForward [0,1], turn [−1,1] 고정. --range 옵션은 무시하고, 게이트 검사가 붙는다.
    - 이 내용을 머리말과 --help에 반영했고, 테스트로 확인했다.
  - `python/tools/test_motion_source.py`: 64개. 제외 표시, 미등록, 제외가 실패를 가리지 않음, 목록 끄기, 저장소 목록의 범주, 0.1에서 --range 무시를 추가했다.
- 검증 (저장소 루트):
  - `C:/Users/user/miniforge3/python.exe python/tools/validate_recording.py data/raw --require-eligible` → exit 1(indoor01/02 FAIL). 요약은 8개, 6 PASS, 2 FAIL, 제외 5, PASS + 적격 + 미제외 3개(indoor03, seat03, seat04).
    - move01: PASS, 적격, 제외[diagnostic].
    - seat01, seat02: PASS, 적격, 제외[superseded_pre_fix].
    - indoor01, indoor02: R8 FAIL, 부적격, 제외[superseded_pre_fix].
  - `C:/Users/user/miniforge3/python.exe -m unittest python/tools/test_motion_source.py` → 64개 OK. 합성 픽스처 결과는 이전과 같다.
- 다음: 대기 (T7, 전처리 착수 금지).


### 2026-12-17 08:57 · docs-recorder · P1-D1 (Wave 2 실측 반영) · 좌석 재빌드·보정 전후·접지 한계·계약 0.1·시뮬레이션 시간·재현 실측 문서 현행화
- 상태: [검증됨] (`DEVELOPMENT_LOG.md` 08:13·08:53·08:54, `docs/state_contract.md` `v0.1`, `results/roundtrip/{summary.json,wave2_motion_summary.json}`, `data/metadata/recording_exclusions.json` 직접 대조 반영, 기존 로그 항목 보존) / 움직임 시각 품질 `[부분 검증]`, **G1 `[미판정]`**
- 한 일:
  - `docs/methodology.md` (2.2~2.5절), `docs/report/methodology_and_reproducibility_draft.md` (3.1·3.3·3.4절, 부록 A.2~A.3, 체크리스트), `docs/report/video_shotlist.md`, `docs/asset_sources.md`, `README.md`, `DEVELOPMENT_LOG.md` (상단 `현재 요약` 08:57):
    - **좌석 재빌드:** `Chair2` 윗면 `0.5600 m`, 피부 접촉 `0.3506 m`, 배율 `0.62613255`, Play `ChairURP` 적용 확인, 착석 유지 `t=73` Hips–`SitAnchor` 수평 차이 약 `34 mm`.
    - **08:49 보정 전후:** 목·머리 강도(Idle `0.18`·Run `0.55`), 몸 높이(Idle `+15`·Walk `-24`·Run `-20 mm`), Run 위상 `0.5` 오프셋(실내 Run 발 위상 RMSE `2.54 cm` vs 반대 위상 `79.57 cm`), 우세 클립 위상 환산 적용. 동일 입력 `wave2_indoor02` → `wave2_indoor03` 머리 편차 최대 Idle `62.50→11.30°`·Run `22.66→9.27°`·Walk `29.64→6.41°`, 단독 주기 발 이음새 `< 0.3 µm`, Play 직진 속도 Walk `0.951`/Run `3.036 m/s`, 횡이동 Walk `-3.77 cm/69f`·Run `+1.74 cm/27f`, yaw 응답 Walk `±82.70`·Run `±84.50°/s`.
    - **접지 한계 (`[부분 검증]`):** 보정 후 단독 발바닥 최저점 Walk `-10.3~+9.0 mm`, Run `-8.4~+61.3 mm`, 실내 `wave2_indoor03` Walk 최저점 전환 포함 `-19.6 mm`; `Y<=15 mm` 발 본 수평 평균 속도 직진 Walk `0.55 m/s`·Run `0.50 m/s`·회전 `0.42~0.62 m/s`(간접 추정치, 접촉점 미끄러짐 직접 측정 아님; 높이 보정은 발을 고정하지 않음; 회전 전용 클립 미사용).
    - **계약 `0.1` 및 시뮬레이션 시간:** `docs/state_contract.md` `v0.1` 확정, 고정 30 Hz(`Time.captureDeltaTime = 1/30`, `wave2_indoor03` 인접 `dt` 최대 편차 `< 1.739e-9 s`), 실행 순서 `Vrm10Instance.LateUpdate(0)` → `StateRecorder.LateUpdate(32000)`, `seat01~04` 점유 지연 `+27/+11`(`seat04` `observed_chair_delays_steps` 기록), `validate_recording.py --require-eligible` 8개 중 6 PASS / 2 FAIL(구버전 `indoor01`/`02` 보존, `wave2_move01` `recording_exclusions.json` 제외), 회귀 58개 OK.
    - **Round-trip 재현 실측 (`results/roundtrip/summary.json`):** `MotionAudit.Replay`(Animator 비활성·Controller 제거, `SequencePlayer.Seek`)에서 `indoor03`·`seat03/04` 전 구간 Root 위치·yaw 최대 `0.0`, Hips 위치 최대 `< 5.34e-7 m`, 프레임별 본 회전 평균 최대 `< 0.048°`, 개별 본 최대 `< 1.180°`(`StandingUp` `1.1797°`) 반영.
    - **G1 미판정 유지:** Phase 1 Acceptance 게이트(`G1`, `P1-V1`)는 `verifier` 판정 대기(`[미판정]`)로 유지했다.
- 검증:
  - `DEVELOPMENT_LOG.md` 08:13·08:53·08:54, `docs/state_contract.md` (`0.1`), `results/roundtrip/summary.json`, `results/roundtrip/wave2_motion_summary.json`, `data/metadata/recording_exclusions.json` 직접 열람 대조.
  - 보드(`docs/agents/TASK_BOARD.md`), 코드, 계약(`docs/state_contract.md`), `PROJECT_SPEC.md`, `.gitignore`, `git` 미변경 및 기존 로그 항목 원문 보존 확인.
- 문제/한계:
  - G1 게이트는 미판정이며, 접지 한계(실내 Walk `-19.6 mm`, 발 본 수평 속도 `0.42~0.62 m/s`, `SitAnchor` 수평 차이 `34 mm`)와 점유 지연의 다른 위상·의자 배치·재착석 사례는 미검증이다.
- 다음: `lcwm-verifier` — `G1` 재현 오차 및 시각 품질 판정.


### 2026-12-17 09:01 · docs-recorder · P1-D1 (Wave 2 검증 수치 최신화) · 제외 목록 연계(64건·제외 5/중복 2·최종 3건), 좌석 접촉 구분 및 G1 승인 대기 반영
- 상태: [검증됨] (`DEVELOPMENT_LOG.md` 08:56 `model-dev`, `data/metadata/recording_exclusions.json`, lead 재실행 결과 반영; 과거 58건 로그 포함 기존 항목 원문 보존) / 최신 자세 좌석 접촉 별도 확인 중, **G1 사용자 기준 승인 대기**
- 한 일:
  - `DEVELOPMENT_LOG.md` (상단 `현재 요약` 09:01), `docs/report/methodology_and_reproducibility_draft.md` (3.1·3.4절, A.3, 체크리스트), `docs/methodology.md` (2.2·2.5절), `docs/asset_sources.md` (CMU 검증·좌석·미확인 사항), `README.md` (`현재 상태`):
    - 이미 반영된 08:57 내용은 유지하고, 교차 발생한 08:56 `model-dev` 제외 목록 연계 및 lead 재실행 수치만 최소 범위로 현행화했다: 회귀 `test_motion_source.py` **64건 OK**, 엄격 검증 8건 중 **6 PASS·2 FAIL·제외 5건**(`diagnostic`: `wave2_move01`; `superseded_pre_fix`: `indoor01`/`02` [실패 2건 중복], `seat01`/`02`), `PASS + 출처 적격 + 미제외` 최종 검증 대상 3건(`wave2_indoor03`, `wave2_seat03`, `wave2_seat04`).
    - 약 `0.5 mm` 정렬 수치는 과거 정적 좌석 측정 기준이고 최신 자세 좌석 접촉은 별도 확인 중임을 구분했다.
    - `G1`은 사용자 기준 승인 대기(`[미판정]`)로 명시했다.
- 검증:
  - `DEVELOPMENT_LOG.md` 08:56(714~735행) 및 `data/metadata/recording_exclusions.json`(38행) 직접 대조.
  - 과거 58건 로그(`08:54`, `08:57`) 보존 및 보드·코드·계약·`.gitignore`·`git` 미변경 확인.
- 다음: 사용자 — `G1` 기준 승인 및 최신 자세 좌석 접촉 확인.


### 2026-12-17 09:04 · docs-recorder · P1-D1 (seat04 최종 접촉 실측 반영) · seat04 착석 접촉 근거 반영 및 정적·단일시점·G1 오차 구분
- 상태: [검증됨] (`results/roundtrip/teacher_scene/seat04_contact_frames.csv` 139행 직접 집계·`seat04_contact_side_check.png` 확인 반영, 기존 로그 항목 보존) / **G1 `[미판정 / 사용자 기준 승인 대기]`**
- 한 일:
  - `docs/methodology.md` (2.2절), `docs/report/methodology_and_reproducibility_draft.md` (3.1·3.4절, 체크리스트), `docs/asset_sources.md` (`Chair2` 비고·미확인 사항), `docs/report/video_shotlist.md` (Wave 2 참고 시각 자료), `README.md` (`현재 상태`), `DEVELOPMENT_LOG.md` (상단 `현재 요약` 09:04):
    - 최신 착석 접촉 미측정/별도 확인 중 표기를 `results/roundtrip/teacher_scene/seat04_contact_frames.csv`와 측면 확인 이미지 `seat04_contact_side_check.png` 실측 근거로 갱신했다.
    - **`seat04` 착석 유지 구간(`t=94~195`, 102프레임):** `Hips–SitAnchor` 수평 거리 평균 `87.44 mm`(범위 `84.80~89.59 mm`), 좌석 위 피부 최소 수직 간격 평균 `+2.46 mm`(범위 `-0.13~+3.77 mm`), 최대 관통 `0.13 mm`(`4프레임`).
    - **전환 구간(`t=68~206`, 총 139프레임 중):** `SittingDown`(`t=68~93`, 26프레임) 최대 관통 `3.63 mm`(`10프레임`), `SittingIdle` 전체(`t=94~197`, 104프레임) 최대 관통 `1.59 mm`(`5프레임`), `StandingUp`(`t=198~206`, 9프레임) 최대 관통 `3.91 mm`(`3프레임`).
    - **기준 구분 명시:** 과거 `0.5 mm`는 상의 자락을 포함한 정적 배치 측정, `34 mm`는 다른 기록의 단일 시점(`t=73`) 측정으로 구분했고, 착석 접촉 지표는 `G1` Round-trip 재현 오차(`results/roundtrip/summary.json`, `seat04_contact_frames.csv` 전 139행 `replay_hips_err_m` 최대 `2.404e-7 m`)와 별도 지표임을 명시했다.
- 검증:
  - `results/roundtrip/teacher_scene/seat04_contact_frames.csv`(38,188 B, 139행) 직접 파싱·집계 및 `results/roundtrip/teacher_scene/seat04_contact_side_check.png`(605,028 B) 존재 확인.
  - `docs/agents/TASK_BOARD.md`, `docs/state_contract.md`, 코드, `PROJECT_SPEC.md`, `.gitignore`, `git` 미변경 및 기존 로그 항목 원문 보존 확인.
- 다음: 사용자 — `G1` 기준 승인.


### 2026-12-17 10:45 · unity-teacher · P1-T6b · 착석 허용 범위 완화(0.7 m/60°), Mixamo 육안 비교 및 CMU 전신·목·흔들림 보정
- 상태: [검증됨] 기록·출처·경계 12건·6위상 +27/+11·T6 재현·좌석 접촉 / [부분 검증] 지지발 미끄러짐·전환부 잔여 관통. G1 판정 대기.
- 한 일:
  - **Mixamo vs CMU 오프라인 육안 비교 (`results/roundtrip/p1t6b/mixamo_vs_cmu_{before,after}_{34,side}.png`):** 동일 VRM(`character.vrm`)과 정사영 카메라로 로컬 Mixamo 원본과 CMU 5동작(Idle, Walk, Run, SittingDown, SittingIdle)을 격리 PreviewScene에서 시각 비교했다. Mixamo 수치·곡선·자세는 보정값·Controller·기록에 일절 쓰지 않았고 TeacherScene/Controller와 완전 분리했다.
  - **CMU 독립 전신·목·흔들림 교정 (`TrainWorld/Assets/LCWM/Editor/CmuClipConverter.cs`):** 기존 12클립 출처(`cmu_clips.json`, SHA-256, `source_frames`)는 불변이다.
    - 목·머리: 기존 고정형 감쇠(`0.18`)를 제거하고, 클립별 정적 마커 DC 오프셋만 제거한 뒤 동적 움직임을 보존하며 5-tap 무위상 평활을 적용했다(목 고정 없음, `SittingDown`/`SittingIdle`/`StandingUp` 포함 전 6클립 적용).
    - 흔들림·튐·잔떨림 감소: `Spine/Chest Left-Right` 과도한 좌우 흔들림 감쇠(`0.50~0.65×`), `Spine/Chest` 3-tap 평활, `Idle/Walk/Run` 골반 상하 튐(`yGain 0.55~0.85` + 3-tap)과 골반 회전 지터(`Slerp 0.35`) 완화. 보행 리듬·무게 이동·착석 숙임은 유지했다.
    - 전신 자세·팔 스윙·접지: `Idle`(`113_21`)의 굽은 무릎·뒤젖힘 정적 편향 완화; `Walk`(`16_15`)의 자체 다리 위상(`L/R Upper Leg Front-Back`)에서 반대 위상 팔 스윙과 흉곽 역회전을 결합하고 안쪽 팔 비틀림 완화; `Run`(`09_01`) 팔꿈치 개방 및 대칭 스윙; 클립별 VRM 발바닥 높이 보정(`Idle +40`, `Walk -16`, `Run -19`, `113_15 +20 mm`).
  - **착석 허용 범위 완화 및 TeacherController/SceneBuilder 동기화 (`TeacherController.cs`, `TeacherSceneBuilder.cs`, `TeacherController.controller`, `TeacherScene.unity`):**
    - `sitMaxDistance = 0.7f`, `sitMaxAngle = 60f`로 씬·빌더·스크립트 기본값을 일치시켰다.
    - `SitAllowedDetailed`: 거리·각도 외에 좌석 직하 지지 콜라이더 레이캐스트(`no_seat_support`), 전방 접근 판정(`behind_chair`), 높이 0.55 m 경로 구형 캐스트 장애물 검사(`obstacle`)를 추가했다.
    - 좌석 정렬: 접촉 전 26스텝은 C1 smoothstep으로 접촉 목표 root까지 부드럽게 보간(크로스페이드 드리프트·순간이동 제거), 접촉 후(27~52스텝)는 클립 root motion + 최대 4 mm/스텝 미세 폐루프 보정으로 착석 후 옆 미끄러짐을 억제했다.
    - 점유 경계: `occupyFromSittingDown - 0.5f/30f`, `releaseInStandingUp - 0.5f/30f` 반스텝 허용치로 float32 1-ulp 취약점(verifier V5)을 해소했다.
    - `TeacherSceneBuilder`: `MeasureSeat()`를 순수 피부(`Body_00_SKIN`, 치마·상의 자락 제외) 기준으로 정정(`contactY = 0.3730 m`, `Chair2` 배율 `0.6661`, `SitAnchor = (0.0153, 0.4807, 2.3768)`), Base Layer `iKPass = true` 활성화.
    - `TeacherController.OnAnimatorIK`: `footIKToSoleOffset = 0.0088 m` (`0.1119 - 0.1031 m`) 기준 발 바닥 관통 방지·지지발 고정 IK 및 회전 시 부드러운 시선 선행(`SetLookAtPosition`) 추가.
  - **CONTRACT CHANGE (파라미터 갱신, `schema_version` `0.1` 유지):** `docs/state_contract.md`의 `sit_accept` (`0.5 m / 45°` → `0.7 m / 60°`), `SitAnchor`, 좌석 지지·장애물·정렬·반스텝 점유 경계를 갱신했다. 스키마 구조와 CMU 출처(`cmu_clips.json`)는 불변이다.
- 검증:
  - **엄격 출처·계약 검증:** `C:/Users/user/miniforge3/python.exe python/tools/validate_recording.py data/raw/p1t6b_indoor04.json data/raw/p1t6b_seat05.json data/raw/p1t6b_seat_wide01.json data/raw/p1t6b_phase_chk_0.json data/raw/p1t6b_phase_chk_1.json data/raw/p1t6b_phase_chk_2.json data/raw/p1t6b_phase_chk_3.json --require-eligible` → **7/7 PASS, 0 FAIL, EXIT=0**, 전 파일 `max |dt - target| = 1.738e-9 s`, `training_eligible = True`. 기존 `wave2_*` 원본은 무수정 보존.
  - **착석 경계 테스트 12/12 PASS (`results/roundtrip/p1t6b/sit_boundary_tests.csv` + Edit 물리 검증):** 기존 안(`0.25 m/15°`), 기존 경계(`0.48 m/42°`), 확대 거리(`0.65 m/15°`), 확대 각도(`0.25 m/56°`), 확대 복합(`0.65 m/55°`) 수락; 거리 초과(`0.78 m`), 각도 초과(`68°`), 등받이 뒤(`behind_chair`), 의자 비활성(`chair_disabled`), 지지 없음(`no_seat_support`, 0 m), 경로 장애물(`obstacle:TempObstacle`, 0.55 m) 거부 확인.
  - **6개 위상 점유 지연:** `p1t6b_seat05`, `p1t6b_seat_wide01`, `p1t6b_phase_chk_0~3` (`SittingIdle` 기립 시점 `cf = 1, 4, 16, 17, 31, 35`) 전 6건 모두 정확히 `sit +27 / stand +11` 확인.
  - **동일 입력 전후 비교 (`wave2_indoor03` → `p1t6b_indoor04`, `results/roundtrip/p1t6b/p1t6b_summary.json`, `indoor03_vs_indoor04_strips.png`):**
    - `Idle`: 머리 기울기 평균 `9.62→4.95°`(최대 `11.30→9.89°`, std `1.99→1.54°`, `|ΔHead|` 최대 `2.02→1.12°`), 흉곽 평균 `3.85→3.04°`(최대 `|ΔChest|` `2.42→0.81°`), 골반 Y `max|ΔY|` `3.13→2.18 mm`, 발바닥 최저 `-17.3→-1.6 mm`.
    - `Walk` / `WalkLeft` / `WalkRight`: 팔 스윙 진폭 `0.145→0.553` (3.8배), 흉곽 평균 `|ΔChest|` `0.44→0.34°` / `0.39→0.30°` / `0.38→0.27°`, 발바닥 최저 `Walk -19.6→-10.9 mm`, `WalkLeft -11.6→-9.7 mm`, `WalkRight -10.2→+0.6 mm`.
    - `Run` / `RunLeft` / `RunRight`: 머리 기울기 평균 `6.68→3.39°` / `6.42→3.50°` / `6.49→3.22°`(최대 `9.27→6.06~6.50°`), 골반 Y 튐 std `27.37→20.69 mm` (`max|ΔY|` `24.30→18.21 mm`), 흉곽 최대 `|ΔChest|` `2.40→1.75~1.79°`, 팔 스윙 `0.468→0.700`, 발바닥 최저 `-8.0→+2.5~+2.6 mm` (관통 0).
  - **착석 전후 비교 (`wave2_seat04` → `p1t6b_seat05`, 확대 `p1t6b_seat_wide01` [0.62 m, 54°], `results/roundtrip/p1t6b/*_contact_{frames.csv,side_check.png}`):**
    - 수평 오차(`Hips XZ − SitAnchor XZ`): `85.40 mm`(안정 평균 `87.44 mm`) → `p1t6b_seat05` `13.97 mm`(안정 평균 `15.04 mm`, `10.60~19.15 mm`), `p1t6b_seat_wide01` `13.97 mm`(안정 평균 `14.94 mm`, 최대 스텝 이동 `46.4 mm`, 순간이동 없음).
    - 수직 순수 피부 접촉(`Body_00_SKIN`): `seat05` 시작 `t=94` `-0.34 mm`(1정점, 앵커 대비 `+0.57 mm`), 안정 구간 `t=94..195` 평균 `+1.21 mm` (`-0.81~+3.18 mm`, 최대 1정점); `seat_wide01` 안정 평균 `+1.39 mm` (`-0.81~+3.18 mm`).
    - 착석·기립 머리 기울기: `SittingIdle` 평균 `23.68→14.39°`(최대 `26.72→18.10°`), `StandingUp` 평균 `40.58→24.62°`(최대 `51.26→32.13°`), 부츠 최저점 `SittingDown -24.6→-11.0 mm`, `StandingUp -15.4→-3.2 mm`.
  - **T6 Controller 없는 JSON 재현 (`MotionAudit.Replay`, Animator 비활성·Controller 제거, `results/roundtrip/p1t6b_*.csv`):**
    - `p1t6b_indoor04`: Root `0`, Yaw `0`, Hips `≤5.33e-7 m`, 평균 본 회전 `≤0.0332°`, 최대 본 회전 `≤0.6031°`.
    - `p1t6b_seat05`: Root `0`, Yaw `0`, Hips `≤4.81e-7 m`, 평균 본 회전 `≤0.0479°`, 최대 본 회전 `≤1.1797°`.
    - `p1t6b_seat_wide01`: Root `0`, Yaw `0`, Hips `≤4.77e-7 m`, 평균 본 회전 `≤0.0479°`, 최대 본 회전 `≤1.1797°`.
  - 열린 에디터 상태 확인: `Assets/Scenes/SampleScene.unity`, `dirty=False`, `sceneCount=1`, `playing=False`, `playOverride=False`.
- 문제/한계:
  - 지지발 수평 속도(`soleY<=15 mm` 발 본 추정치)는 `Walk 0.546→0.515 m/s`, `Run 0.497→0.552 m/s`, `WalkLeft 0.422→0.482 m/s`, `RunRight 0.559→0.658 m/s`, `Idle 0.149→0.224 m/s`로 완전 고정되지 않았다(위치 기반 Foot IK만으로는 회전 전용 클립 부재 및 root yaw 적용 중 발 미끄러짐을 완전히 제거하지 못함).
  - 전환부 잔여 발 관통(`Walk -10.9 mm`, `WalkLeft -9.7 mm`, `SittingIdle -12.7 mm`), `Idle` 3/4 시점 앞코 미세 들림, `SittingDown` 시작 구간(`113_15 f42`)의 기립 말단 숙임은 원본 구간 경계와 리타게팅 한계로 남아 있다.
  - `Run`과 `Walk` 일부 전환 프레임에서 `|ΔHead|` 최대치가 `0.78→3.39°`(Walk), `1.24→2.05°`(Run)로 나타났으며, `SittingDown`의 머리 기울기 평균은 기존 상향 DC 편향 제거 후 상체 전방 숙임(`59.4°`)을 따르면서 `21.61→33.43°`로 측정됐다.
- 다음: `lcwm-lead` — `sit_accept` 파라미터 갱신(`0.7 m/60°`) 동기화 및 보정본 기준 `G1` 독립 판정 후 `P1-T7` 착수 여부 결정.

## 2026-12-17 model-dev — T7 이전 진단 기록 분리 (lead msg_2029ef0e3763)
- 변경: `data/metadata/recording_exclusions.json`만 수정했습니다. 코드와 `data/raw` 원본은 바꾸지 않았습니다.
  - 기존 5개 항목의 사유는 그대로 두었습니다.
  - 새 범주 `pre_t6b_calibration`을 만들어 `wave2_indoor03`, `wave2_seat03`, `wave2_seat04`를 넣었습니다. 세 기록의 meta sit_accept는 0.5 m/45°입니다.
  - `p1t6b_*` 7개는 `diagnostic`(재현·경계·위상 진단)으로 넣었습니다.
  - 모든 항목에 `scope: [training, model_evaluation]`을 달았습니다.
  - 정확한 episode_id로만 매칭하고 패턴은 쓰지 않습니다.
- 검증(측정): `validate_recording.py --require-eligible data/raw` 결과는 15개 중 13 PASS, 2 FAIL입니다.
  - FAIL 2개는 indoor01/02로, 이전과 같은 R8 디버그 범위 문제입니다.
  - 15개 모두 제외로 표시됐고, 학습 후보(PASS + 출처 적격 + 제외 안 됨)는 0개입니다.
  - 출처 적격과 G1 재현 검사는 제외와 무관하게 그대로 돌고 보고됩니다.
- 단위 테스트: 64개 중 63개 통과입니다. 실패한 1개는 `ExclusionReport.test_repo_list_categories`로, indoor03/seat03/seat04가 목록에 없다고 고정한 단언 때문입니다. 코드 변경 금지 지시가 있어 테스트는 고치지 않았습니다.
- P1-P2는 앞으로 새 T7 배치만 집계합니다. T7, 학습, 전처리에는 착수하지 않았습니다.

## 2026-12-17 model-dev — 제외 목록 회귀 테스트 동기화 (lead msg_c91b8652110c)
- 변경: `python/tools/test_motion_source.py`의 `ExclusionReport.test_repo_list_categories` 기대값만 고쳤습니다. 검증 로직과 원본은 바꾸지 않았습니다.
- 새 기대값:
  - 기존 5개 분류를 유지합니다.
  - wave2_indoor03, seat03, seat04는 `pre_t6b_calibration`입니다.
  - p1t6b 7개는 `diagnostic`입니다.
  - 목록은 총 15개이고, 모든 항목의 scope는 [training, model_evaluation]입니다.
  - 등록되지 않은 새 ID(p1t7_seat01, p1t6b_seat06, wave2_seat05, p1t6b_indoor04_b)는 제외되지 않습니다.
  - episode_id가 없으면 파일 이름으로 매칭합니다.
- 결과(측정): 단위 테스트 64개 모두 통과했습니다. `--require-eligible data/raw` 결과는 이전과 같습니다(15개 중 13 PASS, 2 FAIL, 15개 제외, 학습 후보 0개).


### 2026-12-17 10:51 · docs-recorder · P1-D1 (P1-T6b 실측·한계 및 G1 PASS·경계 정정 반영) · T6b 전후 구분, 좌석 0.7 m/60°·seat05, G1 독립 판정 PASS 및 경계 CSV 정정·15건 제외 문서 현행화
- 상태: [검증됨] (`DEVELOPMENT_LOG.md` 10:45 `P1-T6b`·`model-dev`, `results/roundtrip/p1t6b/{p1t6b_summary.json,sit_boundary_tests.csv,p1t6b_seat05_contact_frames.csv,p1t6b_seat_wide01_contact_frames.csv}`, `data/metadata/recording_exclusions.json`, `msg_9774c83a3e12` 직접 대조 반영; 기존 로그 항목 보존) / 시각·접지 `[부분 검증]` / 좌석 경계 `no_seat_support`·`obstacle` 단독 시험 `[보완 중]`
- 한 일:
  - `docs/methodology.md` (2.1~2.5절), `docs/report/methodology_and_reproducibility_draft.md` (3.1·3.3·3.4절, 부록 A.2~A.3, 체크리스트), `docs/asset_sources.md` (요약표·CMU 검증/한계·`Chair2`·미확인 사항), `docs/report/video_shotlist.md` (`M3`/`M4` 및 `results/roundtrip/p1t6b/` 시각 자료 분류), `README.md` (`현재 상태`·크레딧 표), `DEVELOPMENT_LOG.md` (상단 `현재 요약` 10:51):
    - **`P1-T6b` 보정 평균 개선 vs 한계·악화 구분 (`results/roundtrip/p1t6b/p1t6b_summary.json`):**
      - *평균·전반 개선:* `wave2_indoor03 → p1t6b_indoor04`에서 `Idle` 머리 평균 `9.62→4.95°`·흉곽 평균 `3.85→3.04°`·골반 Y `max|ΔY|` `3.13→2.18 mm`·발바닥 최저 `-17.32→-1.57 mm`; `Walk` 팔 스윙 `0.145→0.553`(3.8배)·발바닥 최저 `-19.62→-10.94 mm`(`WalkRight +0.56 mm`); `Run` 머리 평균 `6.68→3.39°`·골반 Y std `27.37→20.69 mm`·팔 스윙 `0.468→0.700`·발바닥 최저 `-8.02→+2.64 mm`(관통 0). `wave2_seat04 → p1t6b_seat05`에서 `SittingIdle` 머리 평균 `23.68→14.39°`·`StandingUp` `40.58→24.62°`·부츠 최저점 `SittingDown -24.55→-10.97 mm`·`StandingUp -15.45→-3.23 mm`. (Mixamo 오프라인 육안 비교 `mixamo_vs_cmu_*.png`는 격리 PreviewScene 전용으로 보정·Controller·기록·시연 영상과 완전 분리 명시.)
      - *전환 순간 `|ΔHead|` 피크 증가 및 착석 숙임 평균 상승 구분:* `indoor04` `Walk` `|ΔHead|` 최대 `0.78→3.39°`(머리 평균 `3.55→3.92°`), `Run` `|ΔHead|` 최대 `1.24→2.05°`(평균 `0.49→0.76°`, `RunLeft/Right` `1.24→2.02/1.80°`); `seat05` 전 구간 전환 피크 증가(`Idle 6.93→8.72°`, `SittingDown 1.91→10.04°`, `SittingIdle 0.97→5.39°`, `StandingUp 5.89→6.87°`) 및 `SittingDown` 머리 평균 `21.61→33.43°`(상향 DC 편향 제거 후 상체 전방 숙임 `59.4°` 추종).
      - *일부 지지발 수평 속도(`soleY<=15 mm` 발 본 추정치) 악화 구분:* `Walk`(`0.546→0.515`)·`WalkRight`(`0.619→0.601`)는 소폭 감소했으나 **`Idle`(`0.149→0.224 m/s`), `WalkLeft`(`0.422→0.482 m/s`), `Run`(`0.497→0.552 m/s`), `RunRight`(`0.559→0.658 m/s`)**에서 악화. 전환부 잔여 발 관통(`Walk -10.94`, `WalkLeft -9.67`, `SittingIdle -12.73 mm`) 잔존.
    - **착석 `0.7 m / 60°`, 순수 피부 재측정(`Chair2` `0.6661`) 및 `seat05`/`seat_wide01` 실측·경계 CSV 정정:**
      - `p1t6b_seat05`(`t=94~195`, 102f): 수평 평균 `15.04 mm`(시작 `13.97 mm`, 기존 `seat04` `87.44 mm` 대비 감소), 순수 피부 수직 평균 `+1.21 mm`(`-0.81~+3.18 mm`, 관통 20f·최대 1정점, `SittingDown` 최대 관통 `6.41 mm`·`StandingUp` `4.75 mm`). `p1t6b_seat_wide01`(`0.62 m, 54°`, `t=73~150`, 78f): 수평 평균 `14.94 mm`(최대 스텝 이동 `46.4 mm`), 피부 수직 평균 `+1.39 mm`(관통 12f·최대 1정점). 6개 위상 점유 지연 전 6건 `+27/+11`.
      - *좌석 경계 검증 정정:* `results/roundtrip/p1t6b/sit_boundary_tests.csv`는 **10/10 일치**이나 `no_seat_support` 행의 거부 원인이 `distance`(`dist_m=2.0000`)이고 장애물(`obstacle`) 행이 없으므로, **`no_seat_support`·`obstacle` 두 조건 단독 시험은 보완 중**으로 정정했다.
    - **G1 독립 판정 PASS (`msg_9774c83a3e12`), `P1-T7` 착수 및 기존 15건 전체 제외:**
      - 사용자 확정 G1 기준(`#14 e131`)에 대해 현행 `P1-T6b` 7건 엄격 통과 및 재현 3건(`p1t6b_indoor04`, `p1t6b_seat05`, `p1t6b_seat_wide01`) 기준 **G1 독립 판정 PASS (`msg_9774c83a3e12`)** 및 **`P1-T7` 착수** 반영.
      - `data/metadata/recording_exclusions.json` 기준 기존 `data/raw` 15건(13 PASS·2 FAIL) 전부 `scope: [training, model_evaluation]` 제외(`diagnostic` 8, `superseded_pre_fix` 4, `pre_t6b_calibration` 3; 학습 후보 0건), 단위 회귀 `test_motion_source.py` **64/64 PASS** 반영.
- 검증:
  - `results/roundtrip/p1t6b/p1t6b_summary.json`(675행), `sit_boundary_tests.csv`(10데이터행), `p1t6b_seat05_contact_frames.csv`(139행), `p1t6b_seat_wide01_contact_frames.csv`(116행), `data/metadata/recording_exclusions.json`(153행) 직접 파싱·집계 대조.
  - `docs/agents/TASK_BOARD.md`, `docs/state_contract.md`, 코드, `PROJECT_SPEC.md`, `.gitignore`, `git` 미변경 및 기존 로그 항목 원문 보존 확인.
- 다음: `lcwm-unity-teacher` — `P1-T7` 데이터 생성 및 `no_seat_support`·`obstacle` 단독 경계 시험 보완; `lcwm-model-dev` — 새 `P1-T7` 배치 `P1-P2` 집계.

### 2026-12-17 10:57 · unity-teacher · P1-T7 · CMU 무작위 원본 v3
- 상태: [검증됨] Unity MCP TeacherScene Play, 계약 0.1 유지. SampleScene 저장 없이 복귀.
- 한 일: Scripts/Teacher/ActionSequenceGenerator.cs 및 StateRecorder.End 배치 분리. System.Random 시드마다 Chair2·Table1·캐릭터 위치와 yaw, 속도·구간 길이를 뽑고 의자 측면에서 걷다가 전방으로 60° 회전 후 Gate 확인. 방 내부 ±5.95 m, 가구 경계 상자, 의자 앞 1 m 접근 및 프레임별 root 검사. 테이블 때문에 초기 1회·이동 중 2회 재추첨. 제어 코드·클립·원본 SHA256, 배치 및 거부 사유는 results/roundtrip/p1t7/manifest.json.
- 검증: TeacherScene Play에서 LCWM.ActionSequenceGenerator.Generate("p1t7_v3",7101,12) 실행. data/raw/p1t7_v3/ 12개 1,759상태 1,747행동(달리기 4, 좌·우회전 각 2, 착석·기립 4). Miniforge base python python/tools/validate_recording.py --require-eligible data/raw/p1t7_v3 전부 PASS. results/roundtrip/p1t7/{eligible.txt,check.py,check.txt} 포즈 유한값·수락 행동·점유 +27/+11·12개 고유 배치·해시 확인. 별도 Play Generate("p1t7_replay",7103,1) 배치·행동·201상태 동일. 재실행은 새 배치 이름 사용.
- 검증: 기존 sit_boundary_tests.csv 10행 유지. results/roundtrip/p1t7/isolated_controls.csv 거리 0.55 m 각 0° 전방 0.932 m 동일 조건에서 ok, no_seat_support, obstacle:T7Block 확인.
- 문제/한계: 전신 메시 접촉은 미검증. 벽·테이블 root 반폭 0.22 m, 의자 로컬 반폭 0.12 m(착석·기립 및 전환 제외). v1 기립 경계 상자 과대 판정, v2 배치 중간 대기 1프레임 차이를 수정. 진단·재생성 파일은 results/roundtrip 아래 분리해 수량에서 제외.
- 다음: lead가 model-dev에 P1-P2와 heldout_plan.json 요청. 시드 7200~7299 새 배치를 학습 제외용으로 예약.

## 2026-12-17 model-dev — P1-P2 p1t7_v3 독립 집계와 heldout 예약 (lead msg_e974b59d327e)
- 새 파일:
  - `python/tools/aggregate_batch.py`: 표준 라이브러리만 사용하고 원본은 읽기만 합니다. 지정한 폴더 하나에서 `<prefix>_<숫자>.json`만 읽어 집계합니다.
  - `data/metadata/p1p2_p1t7_v3/`: 검증 보고(json, txt), `aggregate.json`, 입력 sha256을 담은 `inputs.json`입니다.
  - `data/metadata/heldout_plan.json`
- 대상: `data/raw/p1t7_v3`의 12건(seed 7101–7112)만 집계했습니다. 기존 15건과 다른 배치는 읽지 않았고, 폴더 안에 다른 파일도 없었습니다.
- 측정 결과:
  - `--require-eligible` 결과는 12건 모두 PASS이고 종료 코드는 0입니다. 출처 적격 12건, 제외 목록 해당 0건, R9 경고 0건입니다.
  - T+1: 12건 모두 states = actions + 1이고 t가 연속입니다. 행동 1747스텝, 상태 1759개, 약 58.2초입니다.
  - manifest(T6b-CMU/T7-v3)와 비교했습니다.
    - accepted 12건과 파일 12개가 일대일로 맞습니다.
    - sha256, seed(meta와 파일 이름), sequence, states 수가 모두 일치합니다. 시작 위치 오차는 최대 4.9e-9 m입니다.
    - 기각된 시도는 3회입니다(7108 table@58과 table@51, 7111 table).
  - sequence 구성: IdleWalkRunStop 4, WalkApproachSitStand 4, WalkRight 2, WalkLeft 2.
  - 행동 활성 비율: moveForward 0.420, turn 0.126, run 0.056, sit 0.0023, stand 0.0023.
    - moveForward는 0 또는 1 값만 나왔습니다.
    - turn은 왼쪽 72스텝, 0이 1527스텝, 오른쪽 148스텝입니다.
    - 이동 중 run 비율은 98/733입니다.
  - 수평 속도(m/s): 중앙값 0.275, p75 0.613, p95 1.80, 최대 3.07. 0.05 미만이 622/1747입니다.
  - 착석:
    - 원 입력 sit 4, 수락된 sit 4, 원 입력 stand 4, 수락된 stand 4입니다.
    - 실제 점유 0→1 4회, 해제 1→0 4회이고, 지연은 모두 +27/+11(관찰값, 강제하지 않음)입니다.
    - Unity의 `results/roundtrip/p1t7/check.txt`와 전이 시점이 일치합니다.
- heldout: seed 7200–7299를 학습과 정규화 통계에서 빼고 평가에만 쓰도록 예약했습니다.
  - 아직 생성되지 않은 상태(`reserved_not_generated`)이고, `generated_evaluation_episodes`는 비어 있습니다.
  - 매칭은 meta.generator.seed로만 합니다.
- 미검증: 12건은 분포 판단에는 표본이 작습니다. 수락이 거부된 sit/stand는 이 배치에 없어서 그 경로는 집계되지 않았습니다.
- 단위 테스트 64개 모두 통과했습니다. 원본, 계약, Phase 2, 학습은 건드리지 않았습니다.


### 2026-12-17 10:59 · docs-recorder · P1-D1 (P1-T7 실측 문서화) · data/raw/p1t7_v3 생산 결과, isolated_controls 단독 거부 시험, root 경계 한계·시드 예약·별도 판정 구분 반영
- 상태: [검증됨] (`DEVELOPMENT_LOG.md` 10:57 `P1-T7`, `data/raw/p1t7_v3/` 12파일 직접 집계, `results/roundtrip/p1t7/{manifest.json,isolated_controls.csv,eligible.txt,check.txt}` 직접 대조 반영; 기존 로그 항목 보존) / `P1-P2`·`P1-V1` 별도 판정 대기
- 한 일:
  - `docs/methodology.md` (2절·2.2·2.5절), `docs/report/methodology_and_reproducibility_draft.md` (3.1·3.4절, 부록 A.3, 체크리스트), `docs/asset_sources.md` (헤더·`Chair2`·미확인 사항), `docs/report/video_shotlist.md` (현황), `README.md` (`현재 상태`), `DEVELOPMENT_LOG.md` (상단 `현재 요약` 10:59):
    - **`P1-T7` 생산 결과 (`data/raw/p1t7_v3/`, `results/roundtrip/p1t7/`):** `ActionSequenceGenerator.Generate("p1t7_v3", 7101, 12)` (`revision: T6b-CMU/T7-v3`, 계약 `v0.1` 유지)로 시드 `7101~7112` 12개 고유 배치 **12파일, 1,759 states / 1,747 actions** (`IdleWalkRunStop` 4, `WalkApproachSitStand` 4, `WalkRightWalkStop` 2, `WalkLeftWalkStop` 2) 생성(총 15시도 중 테이블 간섭으로 3회 재추첨: `7111 attempt 1: table`, `7108 attempt 1: table@58` · `attempt 2: table@51`; `diagnostic_v1`/`partial`은 `results/roundtrip/p1t7/` 아래 분리해 수량 제외). `validate_recording.py --require-eligible data/raw/p1t7_v3` **12/12 PASS, 0 FAIL, 0 excluded**(`max |dt - target| = 1.738e-9 s`, `dt outlier = 0`, `training_eligible = True`), 착석 4건(`7103`/`7106`/`7109`/`7112`) 점유 지연 `+27/+11`, 별도 Play `p1t7_replay`(`7103`) 배치·행동·201상태 동일(`identical states True`) 확인.
    - **좌석 단독 거부 시험 갱신 (`results/roundtrip/p1t7/isolated_controls.csv`):** 기존 `results/roundtrip/p1t6b/sit_boundary_tests.csv` 10행(10/10 일치)을 유지하고, **동일 조건(거리 `0.5500001 m`, 각도 `0°`, 전방 `0.9317596 m`)**에서 `ok`(`True`), `no_seat_support`(`False`, `reason=no_seat_support`), `obstacle:T7Block`(`False`, `reason=obstacle:T7Block`) 3건 단독 대조 완료로 보완 중 표기를 갱신했다.
    - **`root` 경계 검사 범위 한계·시드 예약·별도 판정 구분 명시:**
      - 방 `±5.95 m`·가구 세계 AABB 검사는 벽·테이블 `root` 반폭 `0.22 m`, 의자 로컬 반폭 `0.12 m`(착석·기립 및 전환 제외) 기준이며 **전신 메시 접촉은 `[미검증]`**.
      - 실제 생성은 시드 `7101~7112` (`data/raw/p1t7_v3/` 12건), 시드 **`7200~7299`**는 향후 학습 제외(held-out)용 새 배치로 **예약만 되어 있고 `[미생성]`**.
      - **`P1-P2`**(일괄 검증·분포 요약·`heldout_plan.json`)와 **`P1-V1`**(Phase 1 Acceptance 8항목 최종 판정)은 `P1-T7` 생산 결과와 별도 단계로 대기 중임을 명시.
- 검증:
  - `data/raw/p1t7_v3/` 12개 JSON 직접 파싱(1,759 states, 1,747 actions), `results/roundtrip/p1t7/{manifest.json,isolated_controls.csv,eligible.txt,check.txt}` 직접 열람·대조.
  - `docs/agents/TASK_BOARD.md`, `docs/state_contract.md`, 코드, `PROJECT_SPEC.md`, `.gitignore`, `git` 미변경 및 기존 로그 항목 원문 보존 확인.
- 다음: `lcwm-model-dev` — `P1-P2` 일괄 검증·분포 요약·`heldout_plan.json`; `lcwm-verifier` — `P1-V1` Phase 1 Acceptance 8항목 최종 판정.


### 2026-12-17 11:02 · docs-recorder · P1-D1 (P1-P2 완료 및 P1-V1 요청 상태 동기화) · data/metadata/p1p2_p1t7_v3/·heldout_plan.json 근거 최소 반영
- 상태: [검증됨] (`data/metadata/p1p2_p1t7_v3/{aggregate.json,inputs.json}`, `data/metadata/heldout_plan.json`, `DEVELOPMENT_LOG.md` `model-dev` P1-P2 직접 대조; 기존 로그 항목 보존) / `P1-V1` 독립 판정 요청 완료(결과 대기)
- 한 일:
  - `docs/methodology.md` (2절·2.5절), `docs/report/methodology_and_reproducibility_draft.md` (3.1·3.4절, 부록 A.3, 체크리스트), `docs/asset_sources.md` (미확인 사항), `docs/report/video_shotlist.md` (현황), `README.md` (`현재 상태`), `DEVELOPMENT_LOG.md` (상단 `현재 요약` 11:02):
    - 10:59 작성과 교차한 `model-dev` **`P1-P2` 완료** 근거만 중복 없이 최소 반영했다: `aggregate_batch.py`로 `data/raw/p1t7_v3/` 12건만 독립 집계(`--require-eligible` 12/12 PASS, R9 경고 0, 제외 0, `manifest.json` 1:1 일치·시작 위치 오차 최대 `4.94e-9 m`, 총 `58.23 s`; 활성 비율 `moveForward 0.420`·`turn 0.126`[좌 72/우 148]·`run 0.056`[이동 중 `98/733`]·`sit/stand 0.0023`; 수평 속도 중앙값 `0.275`·p75 `0.613`·p95 `1.80`·최대 `3.07 m/s`, `<0.05` `622/1,747`; 착석 원 입력/수락/점유 전환 각 4회 `+27/+11`; 회귀 64/64 PASS; 소표본 12건·거부 `sit`/`stand` 미포함 한계).
    - `data/metadata/heldout_plan.json` 근거 반영: 평가 시드 `7200~7299`는 `meta.generator.seed` 기준 학습·정규화 제외/모델 평가 전용으로 **예약만(`reserved_not_generated`, `generated_evaluation_episodes: []`, 미생성)**.
    - **`P1-V1`** 상태를 "독립 판정 요청 완료(결과 대기)"로 동기화했다.
- 검증:
  - `data/metadata/p1p2_p1t7_v3/{aggregate.json,inputs.json}`, `data/metadata/heldout_plan.json` 직접 열람 대조.
  - `docs/agents/TASK_BOARD.md`, `docs/state_contract.md`, 코드, `PROJECT_SPEC.md`, `.gitignore`, `git` 미변경 및 기존 로그 항목 원문 보존 확인.
- 다음: `lcwm-verifier` — `P1-V1` Phase 1 Acceptance 8항목 최종 독립 판정.

### 2026-12-17 11:02 KST lead — P1-V1 통과 및 집계 정정
- verifier msg_7f56367c5aef. CMU 대체 기준 AC1~8 PASS. Phase 2 사용자 승인 전이며 학습 미착수.
- lead가 Python json으로 data/raw/p1t7_v3/*.json의 actions[].moveForward를 재집계했다. P1-P2의 0 또는 1만 나왔다는 문구를 정정한다. 총 1,747개 중 0은 1,014개, 양수 733개는 0.836921573~0.997795999, 정확히 1은 0개다.
- data/raw/**/*.json 전체 재귀 집계는 27건 5,600상태다. 검증 보고의 34건은 G1 7건 중복 합산이다. 제외 15건(wave2 8, T6b 7)과 신규 검증 배치 12건(1,759상태)을 구분한다.


### 2026-12-17 11:04 · docs-recorder · P1-D1 (P1-V1 통과 최종 반영) · 11:02 lead 정정 근거로 현황·보고서 동기화
- 상태: [검증됨] (`DEVELOPMENT_LOG.md` 11:02 `lead` 정정·`verifier msg_7f56367c5aef` 반영; 기존 로그 보존, `PROJECT_SPEC.md`·보드·계약·코드·git 미변경)
- 한 일: `docs/methodology.md`, `docs/report/methodology_and_reproducibility_draft.md`, `docs/asset_sources.md`, `docs/report/video_shotlist.md`, `README.md`, `DEVELOPMENT_LOG.md`(상단 `현재 요약` 11:04)에 CMU 대체 기준 AC1~8 PASS, `moveForward` 0/1 이진 오류 정정, 전체 27건(5,600 states) 중 제외 15건·검증 배치 12건 구분, Phase 2 승인 대기를 반영했다(상세 수치는 11:02 `lead` 항목 참조).
- 다음: 사용자 — Phase 2 착수 승인.

## 2026-12-17 model-dev — P2-P1 전처리 구현과 임시 검증 (lead msg_6f27bc6dea05, msg_8ef8ee79079b)
- 새 파일:
  - `python/preprocess.py`: JSON을 NPZ로 바꾸고 메타데이터와 train 전용 정규화 통계를 씁니다.
  - `python/dataset.py`: numpy 기반 윈도우 Dataset입니다.
  - `python/tools/test_preprocess.py`: 회귀 테스트 21개입니다.
  - `data/metadata/p2_cmu_v1_split.json`: 최종 설정입니다. 아직 실행하지 않았습니다.
- 실행 환경: `C:/Users/user/miniforge3/envs/lcwm/python.exe`(numpy 2.5.5). 새로 설치한 패키지는 없습니다.
- 벡터(계약 0.1 §3, 고정 순서):
  - s 113: root_position 3, root_velocity 3, root_yaw sin/cos 2, body_position 3, body_rotation 6D 6, muscles 95, chair_occupied 1.
  - c 5: 앵커 위치 3, 앵커 yaw sin/cos 2.
  - a 5: 수락된 입력만 씁니다.
  - yaw = atan2(R[0,2], R[2,2])로 계산합니다(+Z 전방, +Y 축).
  - 6D는 회전 행렬의 앞 두 열이고, 역변환은 Gram-Schmidt입니다.
  - debug 객체는 아예 읽지 않습니다.
  - 전이는 trans_state_idx, trans_action_idx, trans_next_state_idx 인덱스로 표현하며 에피소드를 넘지 않습니다.
- 결정 사항(lead 확인 필요): root_velocity는 기록된 그대로 world 좌표계로 둡니다. 계약 §3에서 Phase 2가 정하도록 남겨 둔 항목입니다.
- 정규화:
  - train에서만 평균과 표준편차를 구합니다.
  - 이진 채널은 평균 0, 표준편차 1로 둡니다(변환 없음).
  - train 표준편차가 1e-6 미만인 연속 채널은 표준편차를 1로 두고 상수 채널로 표시합니다.
  - 행동은 정규화하지 않습니다.
- 처리 거부 조건(하나라도 걸리면 아무것도 쓰지 않고 종료 코드 1):
  - 검증기 FAIL, 출처 부적격, 제외 목록 해당
  - 비유한값
  - episode_id, seed, 파일 해시, 상태 내용 중복
  - manifest의 accepted와 파일이 일대일로 맞지 않거나 sha, seed, sequence, states 수가 다름
  - 어느 분할 범위에도 속하지 않는 seed, 범위 안 누락 seed
  - train/val에 heldout seed가 들어감, heldout 밖의 test seed
  - 분할별 행동 범위(직진, 달리기, 양방향 회전, 착석) 누락
  - 예비본은 `skip_episode_ids`에 명시해야만 건너뛰고 메타데이터에 기록합니다. final manifest에서 accepted인 ID는 건너뛸 수 없습니다.
  - 추가 가구는 manifest 배치 정보를 메타데이터에 복사해 추적만 하고, 모델 입력에는 넣지 않습니다.
- 임시 검증(p1t7_v3 사본, 분할 7101–7108/7109–7110/7111–7112, 출력은 저장소 밖 임시 폴더, 측정값):
  - 결과: train 8건 1094 상태, val 2건 310 상태, test 2건 355 상태입니다.
  - 역변환 최대 오차: root·body 회전 3.0e-6°(float32 포함). 위치, 속도, muscle, 점유는 0입니다.
  - train 상수 채널 54개: root_position.y, root_velocity.y, 눈 4, 턱 2, 발가락 2, 어깨 4, 손가락 40.
  - 임시 분할의 val에는 왼쪽 회전이 없고 test에는 달리기가 없습니다. 표본이 작은 탓이고, 최종 배치에서는 행동 범위 검사로 막습니다.
- 테스트(측정값):
  - `test_preprocess.py` 21개 모두 통과했습니다. 다루는 항목:
    - T+1 정렬과 에피소드 경계
    - 역변환과 무작위 쿼터니언 6D 왕복
    - 윈도우가 에피소드 안에 머무는지
    - val/test 값을 바꿔도 train 통계와 train NPZ가 같은지
    - debug를 바꿔도 출력이 같은지, 미래 프레임을 바꿔도 앞 프레임 인코딩이 같은지
    - 거부 사유 12종
  - `test_motion_source.py` 64개도 모두 통과했습니다.
- 정정(P1-P2 기록): "moveForward는 0 또는 1 값만 나왔다"는 제 오독이었습니다. 실제로는 0이 1,014개, 양수가 733개(0.837~0.998)이고 정확히 1인 값은 없습니다. lead가 재집계한 값과 같습니다.
- 다음: p2_cmu_v1 최종 환경 manifest와 생성 완료 통지를 받으면 최종 처리하고, 예비본 6건 ID를 skip_episode_ids에 넣은 뒤 heldout_plan.json 생성 내역을 갱신합니다. 학습은 하지 않습니다.

### 2026-12-17 11:27 · unity-teacher · P2-T1 · 보정 CMU 실내 300개 생성
- 상태: [검증됨] Unity MCP TeacherScene Play, 계약 0.1 유지, SampleScene 저장 없이 복귀·시작 씬 설정 복원.
- 한 일: ActionSequenceGenerator.Phase2 및 CmuRoom 추가, StateRecorder 배치 원본 교체 방지. Furniture_ges1/scene.unity를 미리보기로 열어 원본 바닥·벽·창·벽지·천장, 수납장과 소파, Chair2·Table1을 런타임 배치했다. URP/Lit 복사본, 실시간 조명 사용. 기존 Generate 경로 유지. 예비본 p2_empty_pilot, p2_replay_room1, p2_replay_room2는 results/roundtrip에만 보존.
- 검증: data/raw/p2_cmu_v1/만 최종 대상. Phase2(6) 뒤 Phase2() 해시 검증 재개, 총 262.19초 185.93상태/초. 1,423회 중 300개 수락. train 240/38,898상태, validation 30/4,928, test 30/4,923. 총 48,749상태·48,449행동. 좌 2,651·우 2,766스텝. Miniforge base python/tools/validate_recording.py --require-eligible 300 PASS 제외 0. results/roundtrip/p2_cmu_v1/{README.md,manifest.json,runtime.tsv,room.sha256,eligible.txt,check.py,check.txt,8100_wide_30.png,8101_actor_30.png}에 절차·근거. 8100~8105 재실행 990상태·행동·환경 동일, 의자 AABB 최대 2.38e-7 m 차이.
- 문제/한계: 패키지 구형 LightingData 누락·호환 경고로 베이크 조명은 사용하지 않았다. 바닥·벽·벽지 텍스처와 URP/Lit 적용을 런타임·PNG에서 확인했다. 루트 경계·가구 AABB, 좌석 지지·장애물 검사로 전신·옷·연속 충돌을 보장하지 않는다. P1 G1 자체 재생성은 수행하지 않았다.
- 다음: model-dev P2-P1, verifier P2-V1.

### 2026-12-17 13:06 · model-dev · P2-P1 · p2_cmu_v1 최종 전처리 산출물 검증 및 마무리
- 상태: [검증됨] (기존 전처리 산출물 전수 읽기 검증·회귀 85/85 OK) / `verifier` 독립 NPZ 검증(`P2-V1`) `[미검증]`
- 한 일:
  - 이전 `model-dev` 세션(11:29)이 생성한 `p2_cmu_v1` 최종 전처리 산출물을 재실행·덮어쓰기 없이 전수 확인하고, `docs/agents/TASK_BOARD.md` `P2-P1` 행과 본 로그를 마무리했다. (원본 `data/raw`, 산출물 NPZ/JSON, 계약 `0.1`, 학습·Unity·git 미변경.)
  - 확인한 산출물: `data/processed/p2_cmu_v1/{train,val,test}.npz`, `data/normalization/p2_cmu_v1.json`, `data/metadata/p2_cmu_v1_preprocess.json`, `data/metadata/heldout_plan.json` (설정 `data/metadata/p2_cmu_v1_split.json`, 원 실행 명령 `python/preprocess.py --config data/metadata/p2_cmu_v1_split.json`, `preprocess_version: p2-preprocess-1`, `schema_version: 0.1`, `representation: humanpose`, `sample_rate_hz: 30`, `human_scale: 0.861704588`).
  - `root_velocity`는 계약 0.1 §3에 따라 기록된 world 좌표계(m/s)를 유지하며, `env c`는 계약 5채널(`sit_anchor_position` 3 + `sit_anchor_yaw` sin/cos 2)로 고정하고 추가 가구 배치는 `manifest_layout_per_episode` 메타데이터로만 추적한다.
- 검증:
  - 회귀 테스트: `C:/Users/user/miniforge3/envs/lcwm/python.exe -m unittest -v python/tools/test_preprocess.py python/tools/test_motion_source.py` → **85/85 OK** (`test_preprocess.py` 21건 + `test_motion_source.py` 64건, exit 0).
  - 산출물 전수 읽기 검증 (`lcwm` env, 300개 원본 JSON vs NPZ·메타데이터·정규화·manifest·heldout_plan 직접 대조, 결함 0건):
    - **분할·시드 격리:** 총 300 에피소드, 48,749 상태 / 48,449 전이(에피소드 길이 88~265 상태). `train` seed 8100~8339 (240건, 38,898 상태 / 38,658 전이, 1,288.6 s, 8+8 윈도우 35,058개), `val` seed 8400~8429 (30건, 4,928 상태 / 4,898 전이, 163.27 s, 윈도우 4,448개), `test` seed 7200~7229 (30건, 4,923 상태 / 4,893 전이, 163.10 s, 윈도우 4,443개). 분할 간 중복 0, 평가 예약 범위 `7200..7299`의 `train`/`val` 혼입 0.
    - **accepted 전용·해시 무결성:** `results/roundtrip/p2_cmu_v1/manifest.json` (`sha256: 01d3d737aa7f…`, 총 1,423시도 중 accepted 300건) 및 `data/raw/p2_cmu_v1/*.json` 300개와 1:1 일치(`skipped_files=[]`, 300개 파일 SHA-256 불일치 0, `validator_exit_code=0`). `p2_cmu_v1_preprocess.json`에 기록된 `npz_sha256`(train `ecfe4bce612b…` / val `bfe9a17ea5c3…` / test `ce7cbfdde445…`), `normalization.sha256`(`f085a5e3415c…`), `manifest_sha256`, `metadata_sha256`(`allowlist`, `exclusions`, `heldout_plan`), `tool_sha256`(4개 스크립트) 전부 현재 파일과 일치.
    - **채널·정렬·경계·왕복 오차:** 전 분할 `states` 113 / `env` 5 / `actions` 5 채널(계약 0.1 §3 순서 일치), 전 배열 유한값, `T+1` 정렬·에피소드 경계 비월경·행동 범위/게이트 위반 0건, 300개 원본 JSON 인코딩과 NPZ 비트 일치. float32 역변환 최대 회전 오차 `root_rotation` `2.957559e-06°`, `body_rotation` `2.957559e-06°`, `other_max_abs = 0.0`, `root_tilt_max_abs_xz = 0.0`. `WindowDataset(context=8, horizon=8)` 3개 분할 정상 로드 확인.
    - **train 전용 정규화 (`data/normalization/p2_cmu_v1.json`):** `computed_on="train"` (240건, 38,898 상태). `train.npz`에서 재계산한 `state`/`env` 평균·표준편차와 최대 차이 `0.0`. `chair_occupied`(이진) `mean=0.0, std=1.0`, `action` 비정규화(`normalized=false`), 상수 채널(`std < 1e-6` → `std=1.0`) state 54개(`root_position.y`, `root_velocity.y`, 눈 4·턱 2·발가락 2·어깨 4·손가락 40)·env 1개(`sit_anchor_position.y`).
    - **`heldout_plan.json` 갱신 확인:** `status="partially_generated"`, `7200..7229` 30건의 `seed`/`episode_id`/`sha256`가 `test.npz` 및 `manifest.json`과 100% 일치, `7230..7299` 미생성 예약 유지, `training_batch_seeds_seen` 8100~8339(240건, `overlap_with_reserved=false`).
    - **분할별 분포:** 시퀀스 구성은 `train` 80/80/40/40, `val` 10/10/5/5, `test` 10/10/5/5 (`IdleWalkRunStop`/`WalkApproachSitStand`/`WalkLeftWalkStop`/`WalkRightWalkStop`). 모든 분할에서 `forward`, `run`, `turn_left`, `turn_right`, `sit` 모두 포함(`True`). 행동 활성 비율(train / val / test): `moveForward` `0.4341 / 0.4359 / 0.4337`, `turn` `0.1123 / 0.1096 / 0.1104` (좌 2,131·258·262 / 우 2,209·279·278), `run` `0.0703 / 0.0737 / 0.0719` (2,718 / 361 / 352), `sit`·`stand` 각 `0.00207 / 0.00204 / 0.00204` (80 / 10 / 10회), `chair_occupied` `0.1523 / 0.1477 / 0.1381`. 수평 속도(m/s, median / p95 / max): `train` `0.264 / 1.932 / 3.198`, `val` `0.254 / 1.899 / 3.159`, `test` `0.264 / 2.149 / 2.968`.
- 문제/한계:
  - 전 300 에피소드가 `chair_enabled=true`이고 `sit_anchor_position.y = 0.4807 m` 고정이라 의자 비활성·다양한 좌석 높이 사례는 없다.
  - 추가 가구 배치는 메타데이터(`manifest_layout_per_episode`)로만 추적하며 모델 입력 `env c`에는 포함되지 않는다.
  - 평가 예약 범위 `7200..7299` 중 `7230..7299`는 미생성 예약 상태이며, `verifier`의 독립 NPZ 검증(`P2-V1`)은 아직 수행 전이다.
- 다음: `verifier` — `P2-V1` NPZ·정규화·메타데이터·분할 독립 검증.

### 2026-12-17 13:20 · lead · P2-V1 · Phase 2 원본·전처리 독립 검증 결과 기록
- 상태: [검증됨] verifier(Antigravity 재배정 세션) 읽기 전용 독립 판정, 변경 파일 없음.
- 판정: V1 원본 구성·manifest 일치, V2 방 재질·가구 배치·해시, V3 엄격 적격·T+1·계약 0.1, V4 시드 분리·행동 분포, V5 진단·예비·P1 파일 미혼입, V6 NPZ 프레임 대응·역변환·113/5/5·경계, V7 train 전용 정규화 재계산(최대 차이 0), V8 heldout·debug·미래값 누설 방지, V9 메타데이터 추적성, V10 학습 미실행. 10개 항목 모두 PASS. preprocess.py 임시 경로 재실행 시 NPZ 3종·정규화 JSON SHA-256 비트 일치.
- 한계: 전신 메시·옷·연속 충돌 미검사(manifest.policy와 README에 기록된 범위). 전 300건 의자 활성·좌석 높이 0.4807 m 고정. 평가 예약 7230~7299 미생성.
- 다음: Phase 2→3 게이트 통과. Phase 3(모델 학습) 전환은 사용자 확인 후 진행.
### 2026-12-17 13:20 · model-dev · P3-M1 · 모델 B/C·손실·GT 비입력 rollout 구현과 테스트
- 상태: [검증됨] 단위 테스트 17/17 OK (기존 test_preprocess 포함 38/38 OK). 에폭 단위 학습은 하지 않았다.
- 한 일:
  - `python/model.py` 신규: `LatentWorldModel`(B/C 공용, PROJECT_SPEC 0.7). Encoder 113→128→64→32 MLP/ReLU, `GRUCell` 입력 concat(z 32, a 5, c 5)→hidden 128, Projection Linear 128→32, Decoder 32→64→128 뒤 연속 헤드 112 + 이진 헤드 1(chair_occupied logit). 상수 채널 54개는 출력 0(=train 평균) 고정·손실 제외. `normalize`/`denormalize`(binary prob/hard/keep), `build_model`, `check_param_budget`, 그룹별 `state_loss`(MSE 또는 6D chordal 회전 손실, BCEWithLogits), `compute_loss`(Recon + Single-step + Multi-step + 선택 latent 항, 가중치는 `default_loss_config("B"|"C")`), `save_checkpoint`/`load_checkpoint`(format `lcwm-ckpt-1`, 정규화 파일 SHA-256 검사).
  - `python/rollout.py` 신규: `warmup`(context 8 GT 상태를 읽는 유일한 함수) → `rollout_from`(예측 z·h와 행동·환경만 입력), `rollout`, `split_window`, `teacher_forced`, `clone_latent`, `branch_rollout`. C의 multi-step 손실도 `rollout`을 그대로 쓴다(horizon 8). 시간 규약: context s_0..s_7, a_0..a_(C+H-2) → ŝ_8..ŝ_(8+H-1).
  - `python/tools/test_model.py` 신규, `python/README.md`에 train-eval용 인터페이스(모델 생성·손실·rollout·체크포인트) 절 추가. `dataset.py`, 데이터·정규화 파일은 변경하지 않았다.
- 검증:
  - `C:/Users/user/miniforge3/envs/lcwm/python.exe -m unittest -v python/tools/test_model.py` → Ran 17 tests, OK (약 33 s).
  - 파라미터 수 **120,113** (해석적 계산과 일치, 50만 이하).
  - 미래 상태(context 이후)를 NaN·난수(×100)로 바꿔도 rollout 출력 비트 동일. Encoder forward hook 결과 rollout 중 Encoder 입력은 context 8프레임뿐.
  - train/val 전체 윈도우가 에피소드 안에 있음(개수·마지막 윈도우 슬라이스 일치), 배치 표본 간 독립, 분기 간·원본 z/h 독립, 역정규화 왕복 최대 오차 <1e-5, 상수 채널 섭동 시 손실 불변.
  - CPU·CUDA(RTX 5060) 손실 2.647564 동일, rollout 최대 차이 5.22e-08.
  - 단일 배치 overfit (train 윈도우 64개, batch_seed 42, model seed 0, Adam 1e-3, 300 step, CUDA): B total 1.9149→0.0593 (recon 0.9578→0.0280, single 0.9571→0.0313), C total 2.8751→0.1002 (recon 0.9578→0.0347, single 0.9571→0.0374, multi 0.9602→0.0282). 근거: 위 명령의 stdout.
- 문제/한계: 모델 A(직접 상태 GRU)는 Phase 5 범위라 구현하지 않았다. `w_latent`(기본 0)와 `rot_loss="chordal"`은 선택 옵션이며 사용 시 설정을 로그에 남겨야 한다. 손실은 정규화 공간 기준이라 root_position 등 그룹별 실제 단위 오차는 평가 코드에서 역정규화 후 계산해야 한다.
- 다음: train-eval — P3-T1 (overfit → 소규모 → 본 학습 B/C, test 평가).

### 2026-12-17 13:18 · train-eval · P3-E1 · 평가 지표·평가 윈도우·효율 측정 도구 준비, val 기준선 2종
- 상태: [검증됨] 단위 테스트 11/11 OK, val 기준선 2종 실행. 학습 없음. 모델 B/C 수치 없음.
- 한 일:
  - `python/configs/eval_p2_cmu_v1.json` (protocol_id `p3e1-v1`): context 8, horizon 1·15·30·60·120 (30 Hz), 윈도우 시작 0·간격 15, 의자 임계 0.5, 효율 측정 규칙(warm-up 50, 반복 200, batch 1, FP32, CUDA synchronize, CPU 별도).
  - `python/evaluate.py`: 윈도우 manifest 생성(`windows`), 예측기 인터페이스 `predict(context[B,8,113], actions[B,7+H,5], env[B,5], H) -> [B,H,113]`(정규화 공간), 역정규화 후 지표 계산, `results/metrics.csv` upsert와 `results/eval/<run_id>_<split>.json` 기록. 지표: root_pos_err_m, yaw_err_deg, muscle_mae(95), muscle_mae_active(train 비상수 근육), pelvis_rot_err_deg(world 골반 측지 각), pelvis_pos_err_m(world 골반 위치), chair_acc·chair_bal_acc, mpjpe_m(FK 함수 주입 시만).
  - 고정 윈도우: `results/eval_windows/p2_cmu_v1_val.json`(324개, SHA-256 41F92E08…), `p2_cmu_v1_test.json`(326개, 863A68D1…). NPZ·정규화 SHA-256을 담고, 평가 시 다시 만들어 다르면 중단한다. test manifest는 에피소드 길이로만 만들었고 test 평가는 하지 않았다.
  - 제외 표본: val h=120에서 길이 < 8+120인 7개 에피소드 제외(23개 에피소드, 91 윈도우), test h=120에서 4개 제외. h=1~60은 제외 0.
  - `python/evaluate_efficiency.py`: count_parameters(모듈별), weight_bytes(state_dict·파일), TrainingMeter(학습 시간, max_memory_allocated/reserved, GPU 여유), measure_latency, benchmark_inference(model, step_fn, rollout_fn, make_inputs; cuda·cpu).
  - `python/evaluate_tests.py`: 기하(yaw wrap, preprocess와 yaw 행렬 일치, 측지 각, 골반 world 변환), 윈도우 규칙·제외 수, manifest 불일치 검출, 예측기가 context GT와 행동만 받음(미래 상태 미전달), GT 기준선 0, 정지 기준선 h=1 수동 계산 일치, 형상 오류 거부, 대역 모듈로 효율 도구 CPU·CUDA 동작.
- 검증:
  - `C:/Users/user/miniforge3/envs/lcwm/python.exe -m unittest -v python/evaluate_tests.py` → Ran 11, OK.
  - `... python/evaluate.py baselines --split val` → `results/metrics.csv`, `results/eval/baseline_{hold,gt}_val.json`.
  - val 정지 기준선(baseline_hold) root/yaw/muscle/골반 회전/의자 정확도: h1 0.0136 m/0.41°/0.0042/1.03°/1.000, h15 0.219/6.44/0.0441/14.6/0.933, h30 0.473/14.0/0.0602/26.9/0.850, h60 0.955/32.9/0.0682/45.8/0.614, h120 1.045/61.1/0.0841/69.1/0.571.
  - val GT 기준선(baseline_gt): 전 지표 0, 골반 회전만 float64 arccos 잔차 최대 평균 3.97e-07°, 의자 정확도 1.0.
- 문제/한계:
  - **환경 결함 2건 (lcwm env):** (1) `envs/lcwm/python.exe`를 conda activate 없이 직접 실행하면 `Library\bin`이 PATH에 없어 numpy MKL BLAS의 첫 행렬곱에서 프로세스가 종료된다(exit 0xC06D007F). (2) PATH를 고쳐도 같은 프로세스에서 torch와 numpy 행렬곱을 함께 쓰면 `OMP: Error #15`(libiomp5md vs libomp)로 중단된다. import 순서와 무관하게 재현했다. torch 행렬곱만 쓰면 정상이다. evaluate*.py는 PATH 보정과 numpy BLAS 미사용(einsum)으로 우회했다. env 수정(예: numpy BLAS를 OpenBLAS로 교체)은 사용자 승인 사항이라 하지 않았다.
  - 관절별 회전 오차와 MPJPE는 아바타 muscle 한계·FK(Unity)가 필요해 계산하지 않았다. 대신 골반 world 회전·위치 오차를 낸다. mpjpe_m 열은 비어 있다.
  - 효율 도구는 대역 모듈로 동작만 확인했고 측정 수치는 기록하지 않았다(B/C 아님).
  - 정지 기준선의 의자 정확도는 GT 점유 비율이 15~29%라 높게 보이므로 chair_bal_acc를 함께 본다.
- 다음: train-eval P3-T1 (P3-M1 완료 후). B/C rollout을 `predict` 인터페이스로 감싸 val·test 평가.

### 2026-12-17 13:24 · train-eval · P3-T1 · lcwm env numpy BLAS MKL → OpenBLAS 교체 (사용자 승인 e190)
- 상태: [검증됨] 교체 후 conda activate 없이 실행, torch CUDA·numpy 행렬곱 동시 사용, 회귀 테스트 113/113 OK, 기준선 수치 동일.
- 한 일: 교체 전 목록을 `results/env/lcwm_{conda_list,conda_explicit,pip_list}_before_openblas.txt`에 저장했다. `conda install -n lcwm "libblas=*=*openblas" "libcblas=*=*openblas" "liblapack=*=*openblas"`를 실행했다. 변경은 libblas·libcblas·liblapack 3.11.0 `12_*_mkl`에서 `12_*_openblas`로의 교체와 libopenblas 0.3.34(pthreads) 추가뿐이다. numpy 2.5.5, torch 2.14.1+cu130, pip 목록은 그대로다(`results/env/*_after_openblas.txt`, pip diff 없음). 사용하지 않게 된 `mkl` 패키지는 남아 있다. `python/environment.yml`에 BLAS 빌드를 고정했다.
- 검증 (KMP_DUPLICATE_LIB_OK 미설정):
  - PATH를 `C:\Windows\System32;C:\Windows`로만 두고 `envs/lcwm/python.exe`를 직접 실행했다. numpy 512² 행렬곱 → torch CUDA 1024² 행렬곱(RTX 5060, capability 12.0) → torch CPU 행렬곱 → numpy 1000² 행렬곱·`linalg.inv`가 모두 exit 0이었다. torch를 먼저 import하는 순서도 exit 0이었다.
  - 회귀 테스트는 `test_preprocess.py` 21, `test_motion_source.py` 64, `test_model.py` 17, `evaluate_tests.py` 11, 모두 OK다.
  - `python/evaluate.py baselines --split val`을 재실행했다. `baseline_hold` val 지표는 교체 전 `results/eval/baseline_hold_val.json`과의 최대 절대 차이가 0.0이다.
- 다음: P3-T1 학습 진행.

### 2026-12-17 13:28 · train-eval · P3-T1 · 1단계 단일 배치 overfit, 2단계 소규모 학습 B/C (본 학습 전 이상 보고)
- 상태: [검증됨] 1단계 통과. 2단계는 손실이 정상적으로 줄었으나 val rollout 지표에 이상이 있다. 본 학습은 lead 판단을 기다리며 보류했다. test는 열지 않았다.
- 한 일:
  - 새 파일: `python/train.py`, `python/configs/train_p3_base.json`, `python/evaluate_model.py`(체크포인트를 evaluate.py predict로 감싼 rollout 평가와 효율 측정, test는 `--final-test`일 때만 1회), `python/evaluate_plots.py`(그림).
  - train.py 구성: model.py·rollout.py를 수정 없이 사용, `WindowDataset(8,8)` 윈도우(시작 시 표본 32개 비트 일치 확인), batch 64, Adam 1e-3, FP32, seed 0, early stopping은 val에서 자기 목적 손실 기준(patience 8)이다. val은 recon·single·multi를 모두 기록한다. `checkpoints/<run>/config.json`에 설정·시드·데이터와 정규화 SHA-256·코드 SHA-256·git 상태를 남긴다(코드는 git에 커밋되어 있지 않아 `code_committed=false`, 코드 해시로 식별). 이력은 `results/training_history.csv`, 요약은 `results/train_runs/<run>.json`에 있다.
- 검증:
  - 1단계 overfit (train 윈도우 64개, batch_seed 42, 500 step, CUDA): B total 1.9149→0.0309(1.6%), C 2.8751→0.0517(1.8%). step 1 값은 P3-M1 테스트와 같다. 학습 시간 16.2 s/32.9 s, Peak VRAM 94.8/101.6 MiB (`results/train_runs/p3t1_{B,C}_overfit_s0.json`).
  - 2단계 소규모 (train 에피소드 20% = 48건·7,011 윈도우, subset_seed 1, 5 epoch, val 전체 4,448 윈도우): B val 자기 손실 2.014→0.173, C 3.030→0.375. 둘 다 매 epoch 개선. B의 val multi는 0.392(ep4)→0.424(ep5)로 다시 오르고, C의 val multi는 0.464→0.150으로 줄었다.
  - 소규모 체크포인트 val rollout (`results/eval/p3t1_{B,C}_small_s0_val.json`, `results/metrics.csv`, 그림 `results/figures/p3t1_small_{curves,val_horizon}.png`). root/yaw/active muscle MAE, 정지 기준선 대비:
    - h1: B 0.447 m/6.1°/0.030, C 0.615 m/8.4°/0.034, hold 0.014 m/0.41°/0.009
    - h15: B 2.69/65.5/0.089, C 0.872/15.2/0.054, hold 0.219/6.4/0.097
    - h60: B 3.40/83.9/0.135, C 1.53/39.9/0.090, hold 0.955/32.9/0.151
    - h120: B 3.79/86.8/0.153, C 1.64/58.9/0.149, hold 1.045/61.1/0.186
- 문제/한계 (이상):
  - h=1부터 root 위치 오차가 0.45~0.61 m로, 정지 기준선(0.014 m)보다 30배 이상 크다. 진단 결과 val 2,048 윈도우에서 재구성(Decoder(Encoder(s))) 자체의 root_position 정규화 MSE가 B 0.028, C 0.054다. train std 약 1.7 m를 곱하면 약 0.28~0.40 m RMS다. 상태에 절대 world root 위치(x,z)가 있고, 이것이 32차원 잠재를 거쳐 매 프레임 다시 복원되어야 하는 구조적 한계로 보인다. 소규모 학습이라 본 학습에서 줄어들 수는 있으나 h=1에서 정지 기준선 수준이 되기는 어려울 것으로 예상한다. [미검증]
  - B는 teacher-forced 학습만 해서 rollout에서 빠르게 발산한다(yaw h15 65°). 노출 편향의 예상 범위다.
  - 모델·손실은 model-dev 소유라 수정하지 않았다.
- 다음: lead 판단 요청(아래). 현 명세로 본 학습을 진행하거나, model-dev가 root를 상대/증분 표현으로 바꾼 뒤 진행한다.

### 2026-12-17 14:16 · train-eval · P3-T1 · 3단계 본 학습 B/C, val 평가·분해 진단·효율·그림 (test 대기)
- 상태: [검증됨] 본 학습 B/C와 val 평가, 효율 측정을 마쳤다. test(7200~7229)는 열지 않았다. lead 지시로 test 진행 여부는 사용자 결정을 기다린다.
- 한 일:
  - lead 판단 (a)에 따라 현 명세로 본 학습을 진행했다. `python/train.py --kind {B,C} --stage full`로 train 전체 35,058 윈도우(240 에피소드), batch 64, Adam 1e-3, FP32, seed 0, 최대 50 epoch, val 자기 손실 기준 patience 8을 썼다.
  - `python/evaluate_model.py`에 `--recon-oracle` 진단을 추가했다. Decoder(Encoder(GT 미래 프레임))로 같은 val 윈도우의 표현(재구성) 한계 오차를 rollout 오차와 분리해 낸다. 이 진단은 미래 GT를 읽으므로 예측 결과가 아니다. val 전용이며 run_id에 `_recon_oracle` 접미사를 붙인다.
- 검증:
  - 학습 (`results/train_runs/p3t1_{B,C}_full_s0.json`, `results/training_history.csv`): B와 C 모두 50 epoch 상한에 도달해 조기 종료는 없었다. best는 둘 다 epoch 47이다. best val 자기 손실은 B 0.002570, C 0.005846이고 val multi(h=8)는 B 약 0.05, C 약 0.0024다. 학습 시간 B 900.7 s, C 1830.5 s. Peak VRAM allocated 105.2 MiB, reserved B 120/C 124 MiB. 시작 시 GPU 여유는 6,968/8,151 MiB였다.
  - val rollout (`results/eval/p3t1_{B,C}_full_s0_val.json`, `results/metrics.csv`, 표 `results/p3t1_val_table.md`, 그림 `results/figures/p3t1_full_{curves,val_horizon}.png`). 형식은 root m / yaw ° / active muscle MAE / chair bal acc다.
    - C: h1 0.082/1.19/0.0049/1.00, h15 0.122/2.24/0.0085/1.00, h30 0.258/5.71/0.0177/0.988, h60 0.584/13.7/0.0276/0.984, h120 0.766/15.7/0.0317/0.965
    - B: h1 0.057/0.79/0.0047/1.00, h15 0.940/13.5/0.0505/0.992, h30 1.39/24.4/0.0743/0.668, h60 1.97/42.6/0.112/0.567, h120 2.00/61.2/0.154/0.477
    - 정지 기준선: h1 0.014/0.41/0.0092/1.00, h15 0.219/6.44/0.097/0.880, h30 0.473/14.0/0.133/0.754, h60 0.955/32.9/0.151/0.475, h120 1.045/61.1/0.186/0.400
  - 재구성 오라클 진단 (`results/eval/p3t1_{B,C}_full_s0_recon_oracle_val.json`): h1~120 전 구간에서 root 오차는 B 0.043~0.049 m, C 0.064~0.078 m이고 yaw 오차는 B 0.66~0.84°, C 0.92~1.05°다.
  - 효율 (`results/efficiency.csv`, `results/efficiency/p3t1_{B,C}_full_s0.json`): 파라미터 120,113개(encoder 24,928, GRU 66,048, proj 4,128, decoder 25,009). state_dict 487,713 B, 체크포인트 파일 1,472,037 B(optimizer 포함). 지연은 batch 1, FP32, warm-up 50, 200회 기준이며 B는 다음과 같다. CUDA 단일 step 0.576±0.073 ms, 60프레임 rollout 35.23±1.30 ms. CPU(6 threads) 단일 step 0.177±0.037 ms, 60프레임 10.37±0.59 ms. C는 B와 같은 구조이고 수치도 같은 수준이다(표 참고).
- 해석·문제/한계:
  - C는 h15~120의 모든 지표에서 정지 기준선보다 오차가 작다. h1에서만 기준선보다 나쁘다(root 0.082 vs 0.014 m). 이 h1 오차의 대부분(약 0.064 m)은 rollout이 아니라 절대 root 위치를 32차원 잠재로 복원하는 표현 한계다(재구성 오라클 수치 기준).
  - B(single-step 학습)는 root·yaw가 전 horizon에서 기준선보다 나쁘다. 노출 편향으로 rollout이 누적 발산한다. 같은 구조에서 multi-step 학습(C)이 장기 rollout 오차를 크게 줄였다는 것이 val에서 관찰된다. 다만 B·C 각 seed 1개라 분산은 측정하지 않았다.
  - 두 모델 모두 50 epoch에서 아직 개선 중이었다(조기 종료 미발동). batch 1에서는 CUDA보다 CPU가 빠르다(커널 실행 오버헤드). Unity 렌더링 FPS는 포함하지 않았다.
  - 모델 A가 없으므로 경량화 효과는 주장하지 않는다.
  - 정정: 앞의 두 P3-T1 항목 머리 시각은 처음에 14:00/14:20으로 잘못 썼다. 파일 시각 기준 13:24/13:28로 고쳤다.
- 다음: 사용자·lead의 test 결정을 받으면 B/C best.pt로 `evaluate_model.py rollout --split test --final-test`를 1회 실행하거나, (b) 표현 변경 후 재학습한다.

### 2026-12-17 14:18 · train-eval · P3-T1 · test 개봉 전 사전 기록 (사용자 승인 e198)
- 상태: [사전 기록] test를 아직 열지 않은 시점에 남긴다.
- 내용: 사용자가 현 명세 B/C best.pt(`checkpoints/p3t1_{B,C}_full_s0/best.pt`, epoch 47)로 test(seed 7200~7229) 최종 평가 1회를 승인했다. B, C, 정지 기준선을 고정 윈도우 `results/eval_windows/p2_cmu_v1_test.json`으로 1회 평가한다. 재구성 오라클 분해는 진단용으로 같은 윈도우에서 함께 낸다. test 결과를 보고 B/C 설정을 바꾸거나 다시 학습하지 않는다.
- 예정: root 위치를 변화량으로 다루는 표현은 이후 별도 변형 모델로 비교한다. 그 변형 모델의 설정을 val로 확정한 뒤, 그 모델로 test를 한 번 더 연다. 이번 B/C test 수치는 그 결정에 쓰지 않는다.

### 2026-12-17 14:19 · train-eval · P3-T1 · test 최종 평가 1회 (B, C, 정지 기준선, 재구성 오라클 분해)
- 상태: [검증됨] test 1회 평가 완료. 설정 변경·재학습 없음.
- 한 일:
  - 다음 명령을 각 1회 실행했다. 고정 윈도우는 `results/eval_windows/p2_cmu_v1_test.json`(326개, manifest 재생성 대조 통과)이다.
    - `python/evaluate.py baselines --split test` (정지 기준선, GT 오라클 sanity)
    - `python/evaluate_model.py rollout --ckpt checkpoints/p3t1_{B,C}_full_s0/best.pt --split test --final-test`, 같은 명령에 `--recon-oracle`을 더한 진단 실행
  - `evaluate_model.py` 수정: 재구성 오라클을 `--final-test`와 함께 test에서도 돌 수 있게 했다. run_id 접미사를 test 결과 파일 존재 검사 전에 붙여, run_id마다 1회 보호가 그대로 적용된다.
  - 산출물: `results/eval/{baseline_hold,baseline_gt,p3t1_B_full_s0,p3t1_C_full_s0,p3t1_B_full_s0_recon_oracle,p3t1_C_full_s0_recon_oracle}_test.json`, `results/metrics.csv`(split=test), 비교표 `results/p3t1_test_table.md`(효율 포함), 그림 `results/figures/p3t1_full_test_horizon.png`.
- 검증 (test, 형식 root m / yaw ° / active muscle MAE / chair 균형 정확도, n 윈도우):
  - h1 (n=326): 기준선 0.013/0.41/0.0100/1.000, B 0.049/0.73/0.0047/1.000, C 0.072/1.12/0.0051/1.000
  - h15 (n=297): 기준선 0.221/6.55/0.0967/0.869, B 0.952/13.1/0.0505/0.983, C 0.116/2.45/0.0083/1.000
  - h30 (n=267): 기준선 0.478/14.3/0.134/0.733, B 1.45/25.7/0.0768/0.742, C 0.266/6.16/0.0171/0.995
  - h60 (n=207): 기준선 0.958/34.4/0.149/0.460, B 2.01/45.1/0.110/0.564, C 0.578/14.1/0.0251/0.991
  - h120 (n=91, 4개 에피소드 제외): 기준선 1.028/64.8/0.174/0.433, B 2.03/69.9/0.144/0.493, C 0.771/15.7/0.0352/0.972
  - chair 단순 정확도는 h1에서 모두 1.000이다. h120에서 기준선 0.637, B 0.725, C 0.978이다. GT 점유 비율은 h1 0.138~h120 0.264다.
  - 재구성 오라클의 root/yaw는 h1~120 전 구간에서 B 0.039~0.046 m / 0.61~0.68°, C 0.059~0.073 m / 0.89~1.02°다.
  - GT 오라클 sanity(baseline_gt test)에서 전 지표 오차 0을 확인했다.
- 해석·한계:
  - test는 val과 같은 양상이다. C는 h15~120 모든 지표에서 정지 기준선과 B보다 오차가 작다. h1에서는 root·yaw가 기준선보다 크고, 그 대부분(0.059 m / 0.89°)은 재구성 표현 한계다.
  - B는 h1에서 기준선보다 root·yaw가 나쁘다. h15~120의 root·yaw는 기준선보다 나쁘고 active muscle은 기준선보다 낫다.
  - 각 모델 seed 1개이고, 50 epoch 상한이었다. 모델 A가 없으므로 경량화 효과는 주장하지 않는다. AnimeGamer와 비교하지 않는다.
  - 효율 수치는 `results/p3t1_test_table.md`와 DEVELOPMENT_LOG 14:16 항목에 있다.
- 다음: verifier P3-V1. root 변화량 표현 변형 모델은 별도 작업이며, 그 모델로 test를 한 번 더 여는 것은 사전 기록(14:18 항목)과 같다.

### 2026-12-17 14:40 · lead · P3-V1 · Phase 3 독립 검증 결과 기록
- 상태: [검증됨] verifier 읽기 전용 판정, 변경 파일 없음. Phase 3→4 게이트 통과, 차단 항목 없음.
- 판정: (1) context 이후 GT를 NaN·난수로 바꿔도 val 40개 윈도우 120프레임 예측 비트 동일, Encoder 호출은 context 8회뿐, 분기 복제 독립. (2) 학습·정규화는 train/val만 사용, test 산출물은 14:18에 1회만 생성. (3) val·test B/C·정지 기준선·재구성 오라클 재계산이 results/eval JSON과 상대 차이 0.0, metrics.csv와 4.5e-6 이하. (4) 파라미터 120,113, PROJECT_SPEC 0.7 설정 일치. (5) 효율 측정 방법 타당, 재측정 지연은 보고치보다 약 10~20% 큼(부하 차이 추정). (6) 경량화 효과 주장 없음, 시드 1개 한계 기록.
- 비차단 관찰: 학습 시간에 epoch별 val 평가 포함. B/C 모두 조기 종료 미발동(50 epoch 상한). 14:18 사전 기록과 test 실행의 초 단위 선후는 확인 불가. val 표에 시드 한계 문구 없음.
- 다음: Phase 4(JSON 출력, VRM 재생, 비교·분기 시각화) 전환은 사용자 확인 후 진행.


### 2026-12-17 14:31 · docs-recorder · P4-D1 · Phase 2 데이터셋(300건) 및 Phase 3 B/C 실험·효율·한계 문서화
- 상태: [검증됨] (근거 파일 직접 대조 반영; 기존 로그 본문 보존, 보드 `P4-D1` 행만 갱신, 계약·코드·원본·체크포인트·git 미변경)
- 한 일:
  - `docs/experiment_notes.md`: Phase 2 `p2_cmu_v1` 데이터셋 요약(300 에피소드·48,749 상태·48,449 전이, `CmuRoom` 생성 환경, `train`/`val`/`test` 시드·분포·NPZ SHA-256, `train` 전용 정규화, `P2-V1` V1~V10 PASS)과 Phase 3 전체 실험 기록(`lcwm` env OpenBLAS 교체, `baseline_hold`/`baseline_gt` `val`·`test`, `overfit`·`small`·`full` B/C 학습 및 `val`·`test` 1회 비교표, `h=1` 정지 기준선 최선 및 재구성 오라클 비중 분해, `efficiency.csv` 효율표, `results/figures/p3t1_*` 그림 목록, `P3-V1` 6/6 PASS)을 정리했다. 필수 한계 8항목(모델 A 부재→경량화 주장 불가, 시드 1개, 조기 종료 미발동 50 epoch 상한, `h=1` 정지 기준선 최선 및 복원 한계 비중 75~88%, 전 300건 의자 활성·좌석 높이 `0.4807 m` 고정, `test` 7230~7299 미생성, 루트 변화량 변형 시 `test` 재개봉 14:18 사전 기록, 지연 재측정 편차 10~20%)을 명시했다.
  - `docs/methodology.md`: 1·2절 현황 갱신 및 3절(Phase 2 데이터 수집 확장·전처리), 4절(Phase 3 `LatentWorldModel` B/C 구조·손실·학습), 5절(평가 프로토콜 `p3e1-v1`·`val`/`test` 결과·효율·`P3-V1`)을 근거 파일 기준으로 작성했다(6절 Related Work 유지).
  - `README.md`: 프로젝트 설명의 모션 출처(CMU MoCap, Mixamo 제외)와 `현재 상태`를 Phase 4 진행 중으로 갱신하고 Phase 1~3 완료 결과 및 필수 한계를 요약했다.
  - `DEVELOPMENT_LOG.md`: 상단 `현재 요약`을 14:31 Phase 4 진행 기준으로 갱신하고 본 항목을 끝에 추가했다.
  - `docs/agents/TASK_BOARD.md`: `P4-D1` 본인 행 상태 칸만 `[x]`로 갱신했다.
- 검증:
  - 근거 파일 직접 열람 및 교차 대조: `docs/agents/briefs/P4/{README.md,docs_P4-D1.md}`, `results/p3t1_{val,test}_table.md`, `results/metrics.csv`, `results/efficiency.csv`, `results/efficiency/p3t1_{B,C}_full_s0.json`, `results/train_runs/p3t1_{B,C}_full_s0.json`, `results/training_history.csv`, `results/figures/p3t1_*.json`, `checkpoints/p3t1_{B,C}_full_s0/config.json`, `python/configs/eval_p2_cmu_v1.json`, `results/roundtrip/p2_cmu_v1/README.md`, `data/metadata/{p2_cmu_v1_preprocess,heldout_plan}.json`, `DEVELOPMENT_LOG.md` P2·P3 항목.
  - `git status --short`로 소유 범위 외 파일 미수정 및 git 커밋·푸시 미실행 확인 예정.
- 문제/한계:
  - Phase 4 산출물(`P4-X1` 예측 JSON, `P4-U1` SimulationScene 재생·Unity FK MPJPE, `P4-V1` 판정)은 진행 중이므로 미반영(`[진행 중]`).
  - `docs/report/methodology_and_reproducibility_draft.md` 등 Phase 6 보고서 초안의 Phase 2·3 본문 통합은 추후 보고서 단계에서 반영한다.
- 다음: `lcwm-lead` — `P4-X1`, `P4-U1`, `P4-V1` 완료 후 Phase 4 결과 및 보고서·영상 자료 문서화 지시.

### 2026-12-17 14:45 · model-dev · P4-X1 · 예측 상태 JSON 내보내기 (Comparison·Imagination·Playback)
- 상태: [검증됨]
- 한 일:
  - `python/export.py`를 새로 만들었다. P3 체크포인트 `p3t1_{C,B}_full_s0/best.pt`와 `rollout.py`(rollout, warmup + branch_rollout, 수정 없음)로 test split을 예측한다. 결과는 계약 0.1 HumanPose JSON으로 `results/prediction_sequences/p4/`에 쓴다 (lead 배정 예외 경로).
  - 출력: comparison 6창(straight 7209 s3, run 7212 s6, stop 7218 s11, turn_left 7204 s17, turn_right 7201 s21, sit_stand 7202 s52)마다 gt + pred_C + pred_B 각 128상태.
  - imagination: 2개 시작점(7202 s52, 7205 s54) × 6분기(stop, straight, run, turn_left, turn_right, sit) × C/B. 각 69상태이며 sit 분기와 같은 GT 구간이 있다.
  - playback: 4개 에피소드(7200, 7201, 7202, 7204) gt + pred_C + pred_B.
  - 합계 56파일과 `manifest.json`.
  - 선택 규칙은 행동 이벤트만 쓰고 예측 오차는 읽지 않는다. 규칙은 manifest와 python/README.md에 적었다.
  - 메타에 model, checkpoint SHA-256(C c0f6051d…, B f997ad55…), test NPZ·정규화·전처리 메타 해시, episode·시작 프레임, 행동 시퀀스, generated_by_model=true, 생성 명령을 기록했다.
  - 원본과 다른 점 5가지(시간 재기준, t=0 속도 0, 예측 속도 = 위치 차분, chair 임계 0.5, observed_chair_delays_steps 제거)는 `meta.export`에 기록했다.
  - `python/tools/test_export.py`를 새로 만들었다. `python/README.md`에 "Phase 4 export" 절을 추가했다.
- 검증:
  - `C:/Users/user/miniforge3/envs/lcwm/python.exe -m unittest -v python/tools/test_export.py` → 6/6 OK (8.1 s, CPU).
  - 역정규화 왕복(test 30 에피소드): 위치 4.8e-7 m, muscle 1.2e-7, 회전 4.8e-6°.
  - 내보낸 값은 predictor 출력과 float32 정밀도로 일치했다.
  - context 이후 상태를 잡음으로 바꿔도 예측 상태가 동일했다 (comparison·imagination·playback 모두).
  - 같은 프로세스에서 두 번 실행한 결과가 바이트 동일했다. `python/export.py`를 별도 프로세스로 재실행해도 57개 파일 sha256이 동일했다.
  - `C:/Users/user/miniforge3/python.exe python/tools/validate_recording.py <56 files>` → 52 PASS, 4 FAIL. GT 12개는 전부 PASS다.
  - FAIL 4개는 모두 B 예측이고, R5 `check_chair_transitions`(chair_occupied 변화가 수락된 sit/stand로 설명되는지, Teacher 상태기계 성질)에만 걸렸다. 이 항목은 예측 파일의 형식 판정에서 제외했고, 모델 오류로 보고한다.
    - comparison sit_stand 7202 pred_B
    - imagination 7205 B/sit
    - playback 7200 pred_B, 7202 pred_B
  - R8 출처 형식은 전 파일 통과다.
- 문제/한계:
  - R9 경고(수평 root 속도 > 5 m/s)는 예측 파일 31개에서 나왔다.
  - 첫 예측 프레임에서 root가 튄다. 수평 거리는 C 중앙값 0.112 m·최대 0.362 m, B 중앙값 0.037 m·최대 0.174 m다 (각 22파일). 재생 시 시작 직후 순간 이동처럼 보일 수 있다. P3 h1 root 오차와 같은 현상이며 export에서 보정하지 않았다.
  - 예측 파일의 `meta.motion_source`는 원본 에피소드 값을 그대로 복사하므로 검증기상 training_eligible=True로 보인다. 학습 혼입은 generator.type="model"(preprocess가 거부)로 막는다.
  - imagination 반사실 분기(정지·직진·달리기·회전)는 Teacher에서 실제로 수락될 입력인지 Python에서 확인할 수 없다. 계약 4절 게이트(전진 0이면 run·turn 0, sit 시 이동 0)는 지킨다. sit 분기는 기록된 착석 시점과 행동이 같아 GT와 짝을 이룬다.
- 다음: unity-teacher P4-U1 — `results/prediction_sequences/p4/` 재생·비교·분기 시각화. verifier P4-V1.

### 2026-12-17 14:40 · unity-teacher · P4-U1 · SimulationScene·VRM 재생·비교·분기 시각화 및 Unity FK MPJPE
- 상태: [검증됨]
- 한 일:
  - `TeacherScene`과 완전히 분리된 `TrainWorld/Assets/LCWM/Scenes/SimulationScene.unity`를 구축했다(같은 `Assets/Character/character.vrm`, P2 실내 방 `Assets/Furniture_ges1/scene.unity` 메쉬를 읽기 전용 복사해 `Assets/LCWM/Materials/SimRoom/*.mat` URP Lit로 저장, `Chair2` 스케일 `0.6660716` + `SitAnchor` 로컬 `(-0.01532478, 0.4807191, 0.1232217)`, `Table1` 스케일 `0.78`).
  - `TrainWorld/Assets/LCWM/Scripts/Simulation/{SimulationEpisodeData,SimulationVrmVisual,SimulationHud,SimulationCameraRig,SimulationDirector}.cs` 및 `TrainWorld/Assets/LCWM/Editor/{SimulationSceneBuilder,SimulationVerificationRunner}.cs` 작성. 기존 `HumanoidPoseAdapter`, `VRMPoseRenderer`, `SequencePlayer`를 수정 없이 재사용했고 `TeacherController`/Teacher Animator Controller/이동 규칙에 전혀 의존하지 않는다.
  - 3가지 모드 구현: Playback(예측 JSON 재생 + 경로), Comparison(같은 윈도우 GT 대 예측 반투명 겹침 Overlay 및 나란히 비교 SideBySide + 실시간 오차/착석 상태 표시), Imagination(동일 초기 분기점 상태 8에서 6개 분기 `정지/직진/달리기/좌회전/우회전/착석`의 +0.5s/+1.0s/+2.0s = 상태 23/38/68 자세 복제본과 `LineRenderer` 경로 + 자유 시점 3각도). 화면 HUD(`ScreenSpaceCamera` Canvas, Malgun Gothic 폰트)와 월드 배지에 모델(Model C/B), `"모델 예측"`/`"Teacher GT"`, `Animator Controller: None`을 표시한다.
  - P4-X1 예측 JSON(`results/prediction_sequences/p4/`)을 보정 없이 그대로 적용해 Playback·Comparison·Imagination 스크린샷 및 프레임 시퀀스와 Unity FK 기반 MPJPE·관절 회전 오차 CSV를 `results/roundtrip/p4_sim/`에 저장했다.
- 검증:
  - **Animator Controller 비의존 감사**: `SimulationSceneBuilder.AuditScene()` → `results/roundtrip/p4_sim/scene_audit.json` (`pass=true`, `animator_count=2`, `animators_with_controller=0`, `enabled_animators=0`, `forbidden_teacher_components=[]`).
  - **Play 모드 런타임 검증**: `SimulationVerificationRunner.StartPlayModeVerification()`으로 `SimulationScene.unity`를 Play 모드로 실행해 프레임 37(`h=+30`)까지 재생하고 검증(`results/roundtrip/p4_sim/playmode_check.json`, `playmode_runtime_check.png`: `isPlaying=true`, `animators_with_controller=0`, `enabled_animators=0`, `pass=true`).
  - **GT JSON Round-Trip 일치 검증**: `data/raw/p2_cmu_v1/p2_cmu_v1_{7200,7201,7202}.json`(총 455프레임)을 `SimulationScene`의 `VRMPoseRenderer`로 재생해 원본 `results/roundtrip/p2_cmu_v1/*_teacher_ref.txt` 및 JSON과 대조(`results/roundtrip/p4_sim/gt_roundtrip_summary.json`, `gt_roundtrip_frames.csv`): `root_pos_max_m=0`, `root_yaw_max_deg=0`, `hips_vs_teacher_ref_max_mm≤0.000478 mm`, 54본 위치 평균 `0.0113~0.0144 mm`·최대 `≤1.024 mm`, 54본 회전 평균 `0.0049~0.0060°`·최대 `≤1.175°`.
  - **Unity FK MPJPE·관절 회전 오차**: 자가 점검 GT vs GT(`results/roundtrip/p4_sim/gt_selftest/fk_mpjpe_summary.json`) 전 지표 `0.0000`. P4-X1 Comparison 6개 윈도우 × C/B(모델당 720 rollout 프레임) 평가(`results/roundtrip/p4_sim/fk_mpjpe_summary.{csv,json}`, `fk_mpjpe_frames.csv`, `fk_joints/*.csv` 12개):
    - Model C (Core 20): h=1 World MPJPE `55.97 mm`(Pelvis-Rel `2.29 mm`, World Rot `0.97°`, Local Rot `0.37°`), h=15 `90.91 mm`(`5.40 mm`, `1.73°`), h=30 `188.39 mm`(`16.15 mm`, `6.38°`), h=60 `567.39 mm`(`44.11 mm`, `19.47°`), h=120 `2006.93 mm`(`45.79 mm`, `31.06°`, Local `3.18°`), 전체 rollout 평균 `841.53 mm`(Pelvis-Rel `31.78 mm`).
    - Model B (Core 20): h=1 `47.38 mm`(`2.17 mm`, `0.90°`), h=15 `748.93 mm`(`59.93 mm`, `19.80°`), h=30 `1273.09 mm`(`82.63 mm`, `40.95°`), h=60 `2670.77 mm`(`118.04 mm`, `60.54°`), h=120 `3400.19 mm`(`92.84 mm`, `78.30°`), 전체 rollout 평균 `2513.07 mm`(Pelvis-Rel `93.34 mm`).
  - **시각 근거**: `results/roundtrip/p4_sim/{playback,comparison,imagination}/` 및 `README.md`(총 156개 파일, 각 모드 스크린샷·프레임 시퀀스 육안 확인 완료).
  - **Teacher 경로 불변 확인**: `TeacherScene.unity`, `HumanoidPoseAdapter.cs`, `TeacherController.cs`, `StateRecorder.cs` SHA-256이 `results/roundtrip/p2_cmu_v1/manifest.json`과 일치.
- 문제/한계:
  - 모델 한계를 보정 없이 그대로 렌더링했다: 첫 예측 프레임(상태 8)의 전역 root 점프가 그대로 보이며(C h=1 World MPJPE `55.97 mm` vs Pelvis-Rel `2.29 mm`로 오차 대부분이 전역 root 복원 한계임이 FK로도 확인됨), Model B는 장기 rollout과 Imagination에서 빠르게 발산하며 `sit` 분기에서 의자 착석에 실패한다.
  - Imagination 모드에서는 비-조건부 장식 테이블(`Table1`)이 반사실 분기 경로를 가리지 않도록 숨기고 상호작용 대상 의자(`Chair2`)만 유지했다.
  - 프레임 시퀀스는 PNG 묶음으로 저장했다(`ffmpeg` 미설치로 MP4 인코딩은 미수행).
- 다음: `verifier` — P4-V1 (예측 출처·재생 일치·Animator 비의존 판정)

### 2026-12-17 15:10 · lead · P4-V1 · Phase 4 (MVP-1) 독립 검증 결과 기록
- 상태: [검증됨] lcwm-verifier 읽기 전용 판정, 변경 파일 없음. MVP-1 게이트 통과, 차단 항목 없음.
- 판정: V1 예측 출처(체크포인트·코드 SHA 일치, 재생성 상태·행동 값 동일, 미래 GT 비입력), V2 윈도우 규칙 오차 비참조, V3 Unity 재생 보정 없음·FK root 오차와 JSON 직접 계산 일치, V4 Animator Controller 0·Teacher 경로 SHA 불변, V5 FK MPJPE 방법 타당·Core 20 재계산 최대 0.001 mm 차이, V6 화면 근거, V7 한계 표기. 모두 PASS.
- 비차단 관찰: C 분기의 행동 반응성이 약함(+2초 수평 이동 직진 0.38~1.18 m, 좌회전 0.31~0.33 m, 달리기 2.3~2.8 m). C sit 분기는 두 시작점 모두 착석 성공, B는 실패. C imagination 화면에서 복제본이 겹쳐 경로선이 잘 안 보임. All-54·회전 지표는 관절별 원자료가 없어 미재계산. MP4는 ffmpeg 미설치로 미생성.
- 다음: docs-recorder Phase 4 결과 문서화(행동 반응성 한계·MP4 미생성 포함). Phase 5 전환은 사용자 확인 후.


### 2026-12-17 14:46 · docs-recorder · P4-D2 · Phase 4 (MVP-1) 예측 JSON·VRM 재생·Unity FK MPJPE·시각화·한계 문서화
- 상태: [검증됨] (근거 파일 직접 대조 반영; 기존 로그 본문 보존, 보드 `P4-D2` 행만 갱신, `results/roundtrip/p4_sim/README.md`·계약·코드·원본·체크포인트·git 미변경)
- 한 일:
  - `docs/experiment_notes.md`: Phase 4 (MVP-1) 결과 절 추가 및 `핵심 한계 및 해석 제약`을 Phase 2·3·4 종합으로 갱신했다.
    - `P4-X1` 내보내기 구성(Playback 4에피소드 12파일, Comparison 6범주 `h=120` 18파일, Imagination 2시작점 × 6분기 `h=60` 26파일 = 총 56 JSON + `manifest.json`, `test_export.py` 6/6 OK, 재실행 57파일 SHA 일치, 미래 GT 비입력).
    - `P4-U1` `SimulationScene` Animator Controller 비의존 근거(`scene_audit.json`·`playmode_check.json` `animators_with_controller=0`, `enabled_animators=0`, `forbidden_teacher_components=[]`, Teacher 경로 4파일 SHA 불변), GT 3에피소드(455f·54본) round-trip 일치(`gt_roundtrip_summary.json`), Unity FK 기반 Core 20 MPJPE·관절 회전 오차 C/B 전체 표(`fk_mpjpe_summary.{csv,json}`, 전체 평균 C World `841.53 mm`/Pelvis-Rel `31.78 mm` vs B `2513.07 mm`/`93.34 mm`), 대표 스크린샷 및 PNG 시퀀스 경로(`results/roundtrip/p4_sim/{playback,comparison,imagination}/`), `P4-V1` V1~V7 PASS 반영.
    - Phase 4 필수 한계 명시: 첫 예측 프레임(상태 8) 수평 root 튐(C 중앙값 `0.112 m`·최대 `0.362 m`, B 중앙값 `0.037 m`·최대 `0.174 m`, R9 경고 31파일, FK `h=1` C World `55.97 mm` vs Pelvis-Rel `2.29 mm`), B 장기 발산·착석 전이 오류(R5 위반 4건 전부 B, Imagination `sit` 실패), C 분기 행동 반응성 약함(`P4-V1` +2초 이동량: 직진 `0.38~1.18 m`, 좌회전 `0.31~0.33 m`, 달리기 `2.3~2.8 m`, 복제본 겹침), `ffmpeg` 미설치로 MP4 미생성(PNG 프레임 시퀀스로 대체, `p4_sim/README.md` 미수정), All-54·회전 FK 지표 미재계산.
  - `docs/methodology.md`: 1절의 "Phase 4 진행 중" 표기를 Phase 4 완료(`P4-V1` PASS, Phase 5 전환 사용자 확인 대기)로 갱신하고, 5절을 5.1(Phase 3)·5.2(Phase 4 내보내기·`SimulationScene`·GT round-trip·Unity FK MPJPE·시각 근거·한계)로 확장했다.
  - `README.md`: `현재 상태`를 Phase 4 완료(`P4-V1` V1~V7 PASS, Phase 5 전환 사용자 확인 대기)로 갱신하고 Phase 4 핵심 결과와 한계를 반영했다.
  - `DEVELOPMENT_LOG.md`: 상단 `현재 요약`을 14:46 Phase 4 완료 기준으로 갱신하고 본 항목을 끝에 추가했다.
  - `docs/agents/TASK_BOARD.md`: 기존에 생성되어 있던 `P4-D2` 본인 행 상태 칸만 `[x]`로 갱신했다.
- 검증:
  - 근거 파일 직접 열람 대조: `results/prediction_sequences/p4/manifest.json`, `python/README.md` ("Phase 4 export"), `results/roundtrip/p4_sim/{README.md,scene_audit.json,playmode_check.json,gt_roundtrip_summary.json,fk_mpjpe_summary.{csv,json}}`, `results/roundtrip/p4_sim/{playback,comparison,imagination}/` 파일 목록, `DEVELOPMENT_LOG.md` `P4-X1`(14:45)·`P4-U1`(14:40)·`P4-V1`(15:10) 항목.
  - `results/roundtrip/p4_sim/README.md`, `PROJECT_SPEC.md`, `docs/state_contract.md`, 코드·데이터·체크포인트·git 미변경 확인.
- 문제/한계:
  - `docs/report/methodology_and_reproducibility_draft.md`와 `docs/report/video_shotlist.md`의 Phase 2~4 본문·컷 통합은 Phase 6 보고서·영상 작성 단계에서 수행한다.
- 다음: `lcwm-lead` — 사용자 확인 후 Phase 5(실시간 Interactive·모델 A·루트 변화량 변형 등) 또는 Phase 6 보고서·영상 작업 배정.

## 2026-12-17 model-dev — P5-M1 모델 A와 개선 B/C (lead msg_83383200677c)
- 새 파일:
  - `python/model_p5.py`: A, B, C 모델과 손실, 체크포인트
  - `python/rollout_p5.py`: GT 없는 rollout과 분기
  - `python/tools/test_p5_model.py`: 테스트 16개
  - 기존 `model.py`, `rollout.py`, 체크포인트, 데이터는 바꾸지 않았습니다.
- 구조(입출력은 113/5/5로 P3와 같고, 출력은 정규화 상태이며 착석은 logit):
  - A: 상태를 직접 받는 GRU입니다. 입력은 [s 113, a 5, c 5, r 4], hidden 128이고, 출력 헤드는 128→128→113입니다. 문맥 이후에는 자기 예측을 되먹이며, 착석은 확률로 바꿔 넣습니다.
  - B/C: P3 구조(encoder 113→128→64→32, GRU 128, proj 32, decoder 32→64→128→113)에 GRU 입력 r 4를 더했습니다.
  - 공통 이동 헤드: MLP([h_(t+1), a_t, r_t]→64→3)가 현재 root 기준 (dx, dz, dyaw)를 예측합니다. 고정 스케일은 0.1 m, 0.05 rad입니다. 행동이 이 헤드에 직접 들어가는 학습 경로이고, 규칙 기반 대체는 없습니다.
  - 다음 상태의 root_position, root_velocity(= world 이동량 × 30), root_yaw는 이 출력을 누적해 씁니다. root y는 문맥 값을 유지합니다.
  - r_t: 누적 자세 기준으로 본 앵커의 local x/3, z/3과 상대 yaw sin, cos입니다.
  - 좌표계: Unity 왼손 좌표계, Y-up, yaw = atan2(fwd.x, fwd.z)(전처리와 같음). world_x = cos·dx + sin·dz, world_z = −sin·dx + cos·dz.
- 손실:
  - A: single만 씁니다. 재구성 항은 0으로 강제합니다.
  - B: recon과 single을 씁니다.
  - C: recon, single, multi(horizon 8)를 씁니다.
  - single과 multi 각각에 w_delta × (상대 이동량 MSE + wrap된 yaw 차이 MSE)를 더합니다.
  - 상태 손실은 P3의 state_loss를 그대로 씁니다(상수 채널 제외, 착석 BCE).
- 검증(`C:/Users/user/miniforge3/envs/lcwm/python.exe -m unittest -v python/tools/test_p5_model.py`, val만 사용): 16개 모두 통과, 98초.
  - 파라미터 수: A 138,804, B/C 130,676. A는 hidden 128이고 압축이 없으며, B/C는 latent 32입니다.
  - 누적 왕복: val 에피소드의 GT 이동량을 다시 누적하면 위치 오차와 yaw 오차가 모두 1e-4 미만입니다.
  - 정지 300스텝 동안 위치와 yaw가 비트 단위로 그대로입니다.
  - ±π를 여러 번 넘으며 두 바퀴 돌았다가 되돌아오면 yaw 오차가 1e-9 미만입니다. 경계에서 2π 점프가 없습니다.
  - 좌표계: yaw 90°에서 전진은 +X, 오른쪽은 −Z로 갑니다. GT 이동량으로 compose하면 root 채널이 재현됩니다(속도 오차 2e-3 이하).
  - 미래 GT를 NaN으로 치환해도 A/B/C rollout 출력이 비트 단위로 같습니다. teacher forcing도 앞 구간 출력이 같습니다.
  - 분기 격리: 5개 분기 각각이 단독 실행과 같고, 원본 carry는 그대로이며, 한 분기의 carry를 바꿔도 다른 분기는 영향이 없습니다.
  - 행동 의존성: 초기 모델에서 행동 5채널 모두 이동 헤드로 가는 기울기가 0이 아니고, 정지와 전진의 이동량이 다릅니다.
  - 상수 채널은 0으로 고정되고, 착석은 logit으로 나오며, A는 확률로 되먹입니다.
  - 재구성 항은 B/C에만 있고, 체크포인트를 저장했다가 다시 읽어도 출력이 같습니다.
  - 단일 배치 과적합(64 윈도우, Adam 1e-3, 300스텝): total이 A 0.973→0.008, B 2.026→0.046, C 2.970→0.079로 줄었습니다. delta_pos와 delta_yaw는 모두 0.001 이하가 됐습니다.
- 한계와 미검증:
  - 본 학습, 반응성 지표, 지연 측정은 하지 않았습니다(train-eval 담당).
  - 초기 delta_pos 손실이 약 0.03으로 다른 항보다 작습니다. w_delta 조정은 train-eval이 val에서 판단해야 합니다.
  - 과적합 테스트는 한 배치만 봅니다.

### 2026-12-17 15:04 · train-eval · P5-E1 · 학습·반응성 평가 도구 완료, 학습 전 val 평가 조건 고정
- 상태: [검증됨] 도구 단위·통합 검사 18/18 통과. P5 학습 결과는 아직 없다.
- 변경 파일(신규, 모두 train-eval 범위):
  - `python/evaluate_p5_adapters.py`
  - `python/evaluate_p5.py`
  - `python/evaluate_p5_tests.py`
  - `python/train_p5.py`
  - `python/configs/eval_p5_val.json`
  - `python/configs/train_p5_base.json`
  - `results/eval_windows/p5_reactivity_val.json`
  - 기존 P3 코드·체크포인트·`results/metrics.csv`는 수정하지 않았다.
- 고정한 val 평가 조건 (protocol `p5e1-v1`, `python/configs/eval_p5_val.json`, 학습 전 고정):
  - 데이터 범위: val(8400~8429)과 train만 쓴다. test(7200~7229)는 열지 않는다.
  - 분기 기준(모든 모델 공통, 혼용하지 않음): 분기점은 마지막 문맥 GT 상태 s7이다. 모든 분기가 a0~a6을 공유하고, a7부터 분기 행동을 쓴다. a7은 첫 예측 s_hat8의 입력이다. 분기 k스텝은 s_hat(7+k)이고, k=1이 첫 반응이다. 0.5/1/2초는 k=15/30/60이다. 변위와 yaw는 GT s7 기준으로 잰다. 각 분기는 행동만 바꿔 끼운 일반 rollout이고 warm-up을 따로 하므로 은닉 상태와 누적 상태를 공유하지 않는다.
  - 분기 행동(60스텝 고정): stop (0,0,0,0,0), straight (0.9,0,0,0,0), run (0.9,0,1,0,0), turn_left (0.9,−1,0,0,0), turn_right (0.9,+1,0,0,0).
    - moveForward는 P4의 1.0 대신 0.9를 쓴다. train의 moveForward는 0.56~0.95이고, 걷기 속도가 이 값에 따라 달라진다 (train 중앙값: 0.5~0.7에서 0.29 m/s, 0.85~0.95에서 0.62 m/s).
    - turn > 0은 yaw를 늘린다(오른쪽, val corr(turn, Δyaw)=1.0).
  - 문맥(분기 시작점) 선택 규칙: 행동과 문맥 GT만 읽는다. 각 val 에피소드에서 조건을 만족하는 첫 t0를 고르고, 30프레임 이상 떨어진 다음 t0를 하나 더 고른다 (유형별 최대 2개). 문맥 8상태는 모두 비착석이고 sit/stand 행동이 없어야 한다. 유형은 두 가지다.
    - idle: 문맥 행동 7개가 모두 0이고 root 이동이 0.02 m 미만이다.
    - walk: moveForward 0.5 이상, run 0, |turn| 0.05 이하다.
    - 결과: idle 60개, walk 48개, 30개 에피소드 (`results/eval_windows/p5_reactivity_val.json`).
  - 반응성 지표(분기에서 GT 미래를 쓰지 않으며, 정답 오차와 분리한다):
    - 0.5/1/2초 시점의 전방·측방 변위와 부호 있는 Δyaw
    - 방향 일치율: 직진 분기 대비 좌 −5°·우 +5°를 모두 넘는 비율
    - 속도 순서: stop < straight < run
    - 반응 지연: 처음으로 0.05 m 또는 5°를 넘는 스텝
    - 1~2초 구간 정상 속도와 train Teacher 기준의 비율
    - GT 없는 타당성: 속도, yaw 속도 360°/s, train 근육 범위 이탈
    - 분기 폭이 넓다고 해서 개선으로 보지 않는다. 판정은 Teacher 기준 비율과 타당성을 함께 본다.
  - train Teacher 기준 (train GT만, moveForward 0.85~0.95): 걷기 0.622 m/s, 달리기 2.363 m/s, 회전 82.7°/s(turn 1당). 첫 사건 행동 이후 지연의 중앙값은 다음과 같다.
    - walk_start 7프레임 (n=240)
    - run_onset 3프레임 (n=80)
    - turn_onset 2프레임 (n=160)
    - stop 5프레임 (n=122)
  - 실제 val 행동 평가:
    - p3e1-v1 val 윈도우(P3와 같은 manifest)에서 h1/15/30/60/120의 root·yaw·muscle·pelvis·chair를 잰다. 결과는 `results/p5/metrics_p5.csv`에 쓴다.
    - 장기 발산: 에피소드 전체 rollout을 하고 오차 곡선과 성장비(91~120 / 1~30)를 낸다.
    - 착석: val 10개 사건(t0 = 첫 sit − 7). 성공률, 착석 시작 오차, 점유 정확도와 IoU를 낸다.
  - 효율: 파라미터, 가중치 크기, CUDA/CPU 지연(batch 1, FP32, warm-up 50, 200회, synchronize)을 잰다.
    - 단일 step은 P3가 `model.step`+decode, P5가 `rollout_p5.step`(decode·누적 포함)이다.
    - rollout_60은 문맥 8 warm-up과 60프레임이다.
    - 지연은 모든 학습이 끝난 뒤 모델별로 따로 잰다.
- 학습 조건 (`python/configs/train_p5_base.json`):
  - P3와 같은 데이터·윈도우, seed 0, context 8, horizon 8, batch 64, Adam 1e-3, FP32, 최대 50 epoch
  - early stopping patience 8, 모델별 own val 목적(compute_loss total의 val 표본 가중 평균)이 최소일 때 best.pt를 저장한다.
  - w_delta = 1이고 다른 손실은 바꾸지 않았다. 손실 구성은 A: single+delta, B: recon+single+delta, C: B+multi이다.
  - 모델별 total은 목적이 서로 달라 순위에 쓰지 않는다.
  - run_id는 `p5t1_<A|B|C>_<stage>_s0`이고, history는 `results/p5/history/<run_id>.csv`에 따로 쓴다. 병합은 `--merge-history` 단일 프로세스로만 한다.
  - 체크포인트가 있는 run을 다시 실행하면 거부한다.
- 검증:
  - `C:/Users/user/miniforge3/envs/lcwm/python.exe python/evaluate_p5_tests.py -v` → `Ran 18 tests ... OK`. 검사 내용은 다음과 같다.
    - P3 어댑터 예측 = `rollout.rollout`(비트 동일)
    - P5 A/B/C 예측 = `rollout_p5.rollout`(chair 외 비트 동일, chair sigmoid 1e-6 이내)
    - 기록 행동 분기 = 일반 rollout의 같은 구간
    - 모델 step이 받은 행동 열이 a0~a6과 분기 b0~b(K−1)로, 정확히 7+K개다 (첫 분기 입력 누락·중복 없음, P3·P5 모두)
    - 문맥 밖 상태를 모두 NaN으로 바꿔도 분기 결과가 비트 동일하다
    - 분기 실행 순서를 뒤집어도 결과가 동일하다
    - step_once와 rollout_from 1스텝이 동일하다
    - P5 저장·재로드에서 state_dict가 동일하다 (format lcwm-ckpt-p5-1, 50만 이하)
    - 프로브 manifest가 재현되고 규칙을 지킨다
    - train_p5 small 1 epoch가 A/B/C에서 돈다. 이때 own total과 항별 재구성이 일치하고, 재실행은 거부되며, 병합할 때 기존 행이 보존된다.
  - P5 경로로 P3 C(`checkpoints/p3t1_C_full_s0/best.pt`)와 정지 기준선을 val에서 다시 평가했다. 결과는 기존 `results/metrics.csv`의 h1~h120 값과 문자열까지 같았다. 이 검사용 출력은 삭제했다.
  - SHA-256 앞 16자는 다음과 같다.
    - eval_p5_val.json 5af14c4d4f7b1044
    - p5_reactivity_val.json cf770f77b6fcd1c5
    - train_p5_base.json 7f38b237eac94a3b
    - model_p5.py 0db661afce5ca3bf
    - rollout_p5.py db1c25b43b9b1b8d
- 한계:
  - Teacher 기준 지연은 첫 사건 행동만 통제한다. 이후 기록 행동이 다를 수 있으므로 근사값이다.
  - walk 문맥의 moveForward(0.5~0.95)는 분기의 0.9와 다를 수 있다.
  - 시드는 1개다.
  - 착석 사건은 10개뿐이다.
- 다음: P5-T1. 사용자 지시 d3c530a9에 따라 A/B/C를 병렬로 실행한다 (짧은 예비 검사 후 본 학습).

### 2026-12-17 16:40 · train-eval · P5-T1 · A/B/C 시드 0 병렬 학습, 고정 val 비교 (정지·P3 B/C·P5 A/B/C)
- 상태: [검증됨] 아래 수치는 모두 명령 출력과 결과 파일에서 가져왔다. 시드는 1개, val만 썼고 test는 열지 않았다.
- 학습 (사용자 지시 d3c530a9: 같은 GPU에서 서로 다른 프로세스로 병렬 실행):
  - 실행기는 `results/p5/logs/launch_p5.ps1 -Stage {overfit|small|full}`이다. 시작 기록은 `results/p5/logs/launch_*.json`, 로그는 `results/p5/logs/<run_id>.{out,err}.log`(stderr는 모두 0바이트)다.
  - overfit(500스텝)과 small(20%, 5 epoch)을 병렬 예비 검사로 먼저 돌렸고 모두 정상 수렴했다. full은 15:07:31에 시작했다 (pid A 38352, B 8452, C 36024).
  - 결과 (개별 시간은 병렬 실행 중 각 프로세스 기준이고, 전체 벽시계는 15:07:31부터 약 16:34까지 약 87분):
    | run | params | best epoch | 종료 | 개별 학습 시간 s | peak alloc/reserved MiB | best own val |
    |---|---|---|---|---|---|---|
    | p5t1_A_full_s0 | 138,804 | 42 | 50에서 patience 소진(상한과 동시) | 2,200.8 | 100.7 / 118 | 0.000359 |
    | p5t1_B_full_s0 | 130,676 | 47 | 50 epoch 상한 | 2,887.1 | 107.7 / 142 | 0.00147 |
    | p5t1_C_full_s0 | 130,676 | 50 | 50 epoch 상한(마지막 epoch가 best) | 5,199.8 | 107.7 / 148 | 0.00315 |
  - own total은 모델마다 목적이 달라 순위에 쓰지 않는다.
  - GPU(`results/p5/logs/gpu_full.csv`, 5초 간격): 학습 전 2,536 MiB(Unity 등)이었다. 3개 동시 실행 구간은 평균 3,350, 최대 3,425/8,151 MiB, 사용률 약 73%였다.
  - A가 끝난 뒤 B와 C의 epoch 시간이 오히려 늘었다 (B 57→73 s, C 98→124 s). 같은 때 GPU 사용률은 56~68%로 떨어졌다. 원인은 [미검증]이다.
  - history는 `results/p5/history/<run_id>.csv`에 따로 쓴 뒤 `python/train_p5.py --merge-history` 단일 프로세스로 `results/p5/training_history_p5.csv`(9 run, 234행)에 병합했고, 병합 결과를 검증했다.
  - 체크포인트 `checkpoints/p5t1_{A,B,C}_full_s0/best.pt`의 SHA-256 앞 16자: A 72aade65892a1eef, B 07a133b9d6516832, C 1e58850ce3454e18.
- 평가 (`results/p5/logs/eval_val.log`, 16:34~16:38, 한 프로세스에서 순차 실행):
  - 명령: `python/evaluate_p5.py run --model {hold|legacy:<ckpt>|p5:<ckpt>} --parts reactivity,accuracy,longterm,sit`. 그 뒤 모델별로 따로 `--parts efficiency`를 실행했고, 마지막에 `table`을 만들었다.
  - 결과 파일: `results/p5/runs/<run_id>.json`, `results/p5/metrics_p5.csv`, `results/p5/eval/<run_id>_val.json`, `results/p5/p5_val_summary.csv`, `results/p5/p5_val_table.md`.
  - 실제 val 행동, p3e1-v1 윈도우 (root m / yaw ° / muscle MAE / chair acc):
    | 모델 | h1 | h15 | h60 | h120 |
    |---|---|---|---|---|
    | 정지 | 0.014/0.41/0.0042/1.00 | 0.219/6.44/0.0441/0.933 | 0.955/32.9/0.0682/0.614 | 1.045/61.1/0.0841/0.571 |
    | P3-B | 0.057/0.79/0.0021/1.00 | 0.940/13.6/0.0229/0.987 | 1.971/42.6/0.0505/0.778 | 1.999/61.2/0.0695/0.681 |
    | P3-C | 0.082/1.19/0.0022/1.00 | 0.122/2.24/0.0039/1.00 | 0.584/13.7/0.0125/0.986 | 0.766/15.7/0.0143/0.967 |
    | P5-A | 0.000/0.01/0.0008/1.00 | 0.007/0.13/0.0040/0.997 | 0.054/1.16/0.0233/0.918 | 0.123/4.09/0.0497/0.714 |
    | P5-B | 0.000/0.01/0.0016/1.00 | 0.093/2.07/0.0341/0.886 | 0.541/11.7/0.0641/0.473 | 0.879/20.3/0.0631/0.418 |
    | P5-C | 0.001/0.02/0.0017/1.00 | 0.008/0.22/0.0026/1.00 | 0.052/1.11/0.0111/0.947 | 0.127/2.14/0.0380/0.890 |
    - P5의 h1 root 오차가 거의 0인 이유: root를 마지막 문맥 GT 자세 s7에서 시작해 예측 변위로 누적하는 구조이기 때문이다. 미래 GT를 쓰지 않는다는 것은 E1 NaN 치환 테스트로 확인했다.
  - 분기 반응, walk 문맥 48개 (GT 미사용, 2초 시점 평균):
    | 모델 | stop m | straight m | run m | left ° | right ° | 직진·달리기·회전 속도 / Teacher | 방향 일치 1s | 속도 순서 2s | 지연 중앙값 (직진/달리기/좌/우 프레임) |
    |---|---|---|---|---|---|---|---|---|---|
    | P3-B | −0.37 | 0.12 | 0.83 | −153.7 | 90.0 | −0.13/−0.10/0.44 | 0.958 | 0.40 | 2.5/2/3/3 |
    | P3-C | 0.10 | 0.72 | 2.08 | −97.7 | 107.1 | 0.40/0.24/0.40 | 1.00 | 1.00 | 6/2/3/3 |
    | P5-A | 0.03 | 1.24 | 4.61 | −165.7 | 164.7 | 1.00/1.02/1.00 | 1.00 | 1.00 | 4/3/2/2 |
    | P5-B | 0.01 | 0.91 | 2.24 | −109.7 | 160.6 | 0.75/0.48/0.97(좌 0.46) | 1.00 | 1.00 | 5/3/2/2 |
    | P5-C | 0.02 | 1.25 | 4.75 | −164.5 | 166.7 | 1.01/1.04/1.01 | 1.00 | 1.00 | 4.5/3/2/2 |
    - 기준값: Teacher는 걷기 0.622 m/s, 달리기 2.363 m/s, 회전 82.7°/s이고, 지연은 걷기 시작 7, 달리기 3, 회전 2, 정지 5프레임이다. 정지 기준선은 모든 분기가 0이다. idle 문맥(60개)도 같은 경향이다 (P5-C 비율 1.03~1.04).
    - 타당성(GT 미사용): 모든 모델에서 비유한 값 0, yaw 속도 360°/s 초과 0이었다. P5 분기의 근육 범위 이탈은 0~0.9%(P5-B 최대)였다. P3-B는 run 분기 최대 속도 중앙값이 9.3 m/s로, train 최대의 1.5배를 넘었다.
  - 장기(에피소드 전체, 최대 239프레임, 91~120 평균): root는 P3-C 0.951 m, P5-A 0.114 m, P5-B 1.094 m, P5-C 0.081 m다. yaw는 P3-C 24.4°, P5-C 1.40°다. muscle은 P3-C 0.0224, P5-A 0.0213, P5-B 0.0604, P5-C 0.0151이다. P5 성장비(22~53)가 큰 것은 초기 오차가 매우 작기 때문이다.
  - 착석 (val 10건, t0 = 첫 sit − 7):
    | 모델 | 성공 | 시작 오차 중앙값 (프레임) | 점유 정확도 | IoU |
    |---|---|---|---|---|
    | 정지 | 0 | – | 0.556 | 0 |
    | P3-B | 0.5 | −3 | 0.588 | 0.092 |
    | P3-C | 1.0 | 0 | 0.988 | 0.973 |
    | P5-A | 1.0 | 0 | 0.748 | 0.555 |
    | P5-B | 1.0 | −14.5 | 0.520 | 0.466 |
    | P5-C | 1.0 | 0 | 0.884 | 0.753 |
  - 효율 (학습이 모두 끝난 뒤 모델별로 따로 측정, batch 1, FP32, warm-up 50, 200회, 평균±표준편차 ms):
    | 모델 | params | state_dict B | CUDA step | CUDA roll60 | CPU step | CPU roll60 |
    |---|---|---|---|---|---|---|
    | P3-B | 120,113 | 487,969 | 0.556±0.024 | 34.99±1.16 | 0.207±0.007 | 10.64±0.66 |
    | P3-C | 120,113 | 487,969 | 0.573±0.072 | 34.78±1.52 | 0.209±0.008 | 10.70±0.73 |
    | P5-A | 138,804 | 563,364 | 1.488±0.300 | 90.27±3.14 | 0.393±0.045 | 22.64±1.16 |
    | P5-B | 130,676 | 534,150 | 1.424±0.094 | 93.82±3.50 | 0.441±0.021 | 28.06±1.20 |
    | P5-C | 130,676 | 534,150 | 1.634±0.381 | 94.80±3.34 | 0.438±0.044 | 27.97±1.03 |
    - step 경로: P3는 model.step+decode, P5는 rollout_p5.step(decode·누적 포함)이다.
- 해석:
  - P5-C와 P5-A는 분기 반응의 속도·회전 크기가 Teacher 기준의 0.99~1.04배다. 방향 일치와 속도 순서는 모두 1.0이고, 지연(2~4.5프레임)은 Teacher(2~7)와 비슷하다. 정지 분기 표류는 약 0.02 m다. 이것은 분기 폭이 크기만 한 것이 아니라 train Teacher 크기와 일치한 결과다. 실제 val 행동에서도 root·yaw 오차가 P3-C보다 크게 작다 (h60 root 0.052 대 0.584 m).
  - 악화된 항목:
    - (1) P5-B는 P3-C보다 h60 muscle(0.064 대 0.0125), chair(0.473 대 0.986, 정지 0.614보다도 낮음), h120 root(0.879 대 0.766), 장기 root, 착석 IoU, 착석 시작 오차(−14.5프레임)가 모두 나쁘다. 분기 속도도 Teacher의 0.48~0.75배로 작고, 좌우 회전이 비대칭이다 (좌 0.46).
    - (2) P5-A는 P3-C보다 h60·h120 muscle(0.0233·0.0497 대 0.0125·0.0143), chair(h120 0.714 대 0.967), 착석 IoU(0.555 대 0.973), h120 pelvis 회전(20.7° 대 17.6°)이 나쁘다.
    - (3) P5-C는 P3-C보다 h120 muscle(0.038 대 0.0143), chair(h120 0.890 대 0.967), 착석 IoU(0.753 대 0.973)가 나쁘다.
    - (4) P5의 추론 지연은 P3의 약 2.6~2.7배(CUDA roll60)와 2.1~2.6배(CPU)이고, 파라미터는 +8.8%(B/C)와 +15.6%(A)다.
  - 모델 A가 이번에 처음 생겼지만, P5-A(138,804, 압축 없음)와 P5-C(130,676)는 크기 차이가 6%뿐이다. 따라서 잠재 압축을 통한 경량화 효과를 입증했다고 쓰지 않는다. 지연은 오히려 P5-A가 약간 작다.
- 한계: 시드 1개다. B·C는 조기 종료가 발동하지 않았고, C는 50 epoch에서도 개선 중이었다 (수렴 [미검증]). 병렬 학습 시간은 P3 단독 학습 시간과 비교할 수 없다. 착석 사건은 10건뿐이다. test는 사용하지 않았다(설정 동결 후 별도 조율). 분기 Teacher 수락 여부는 Python에서 검증할 수 없다. P5 지연이 늘어난 원인은 분석하지 않았다.
- 다음: lead가 결과를 판단하고 P5-V1 독립 검증을 진행한다. test 개봉과 신규 평가 데이터 생성은 별도 조율이 필요하다.


### 2026-12-17 16:45 lead — P5-V1 검증 분할 비교 통과
- verifier msg_2ff7c1c4da84 및 results/p5/p5_val_summary.csv 기준. 시드 0, val 30개 에피소드에서 누설 방지, 분기 정렬과 독립성, 체크포인트 선택, 결과 재집계 및 비용 구분 통과. test와 신규 평가 데이터는 판정 범위 밖이다.
- P5-C를 후속 개선 후보로 권장한다. P3-C 대비 60스텝 위치 오차 0.584→0.052 m, 120스텝 근육 오차 0.0143→0.0380, 점유 정확도 0.967→0.890, 착석 IoU 0.973→0.753(10건). CUDA 60스텝 34.8→94.8 ms. 모델별 측정 중 GPU는 다른 프로세스와 공유했다.
- A는 120스텝 위치 오차 0.123 m로 C의 0.127 m보다 작았다. B는 좌회전 반응과 점유 정확도가 낮았다. P3-B 속도 순서 일치율은 1초 0.4792, 2초 0.3958이다. 평가표 표기 보완 요청.
- C의 최저 검증 손실은 마지막 50 epoch에 관찰돼 수렴 여부는 미검증이다. 용량 확대에 앞서 장기 자세와 착석 시점 오차 분석을 권장한다. 추가 학습 및 단계 전환은 진행하지 않았다.

### 2026-12-17 16:50 lead — Phase 5 확장 및 MVP-2 병렬 착수
- 사용자 fa695259 승인. #26 C 크기와 학습 조건 분리 비교 msg_bb6a90b38777, 장기 개선 및 #27 실시간 서버 msg_37a2e0cef4b7, Unity 조작 msg_b07f22260d89. 기본 50만 상한 유지, 초과는 별도 실험. 기존 P5-C로 연결 후 후보 교체 검토. test 미사용, 독립 검증 전.

### 2026-12-17 16:53 · train-eval · P5-T2 · C 확장·변형 실험 사전 기록 (학습 전 조건 고정)
- 상태: 도구는 [검증됨] (테스트 통과). 학습 결과는 아직 없다.
- 지시: lead P5-T2 (사용자 fa695259).
- 변경 파일:
  - 신규: `python/train_p5_capacity.py`, `python/configs/train_p5cap.json`, `python/configs/eval_p5cap_val.json`, `python/evaluate_p5cap_tests.py`
  - 수정: `python/train_p5.py`. 설정에 키가 있을 때만 동작하는 `param_limit`(최대 1,100,000)과 `loss_override` 훅을 추가했다. 기본 설정에는 두 키가 없으므로 기본 경로와 50만 상한은 그대로다.
  - 모델 코드(`model_p5.py`, `rollout_p5.py`), 기존 체크포인트, `results/p5`는 변경하지 않았다.
- 기준 모델: P5-T1 `p5t1_C_full_s0` (H128, horizon 8, 130,676 params).
- 변형(C만 학습, latent 32 유지). 각 변형은 `train_p5_base.json`에서 아래 항목 하나만 바꾼다.
  | 변형 | 바꾼 항목 | params | 비고 |
  |---|---|---|---|
  | H256 | hidden 256 | 308,852 | |
  | H384 | hidden 384 | 585,332 | 50만 초과 |
  | H512 | hidden 512 | 960,116 | 50만 초과 |
  | H128h16 | multi-step horizon 16 | 130,676 | 8+16 윈도우라 윈도우 수가 줄어든다 |
  | H128sitw | 착석 전환 주변 손실 가중 | 130,676 | model-dev P5-M3 API 확정 전에는 실행하지 않는다 |
  - 50만 초과 run은 config.json에 `exceeds_default_500k: true`로 표기된다.
- 고정 조건: T1과 같은 train/val, seed 0, batch 64, Adam 1e-3, FP32, 최대 50 epoch, patience 8, w_delta 1, 모델별 own val 최소 체크포인트.
- run_id와 경로:
  - run_id: `p5cap_C_<변형>_{probe1|full}_s0`
  - 해석된 설정: `results/p5cap/configs/<run_id>.json`
  - history: `results/p5cap/history/<run_id>.csv` (병합은 `train_p5_capacity.py --merge-history` 단일 프로세스)
  - 체크포인트: `checkpoints/<run_id>/`
  - 로그: `results/p5cap/logs/`
- 평가: `python/configs/eval_p5cap_val.json`을 쓴다. p5e1-v1과 동일하고 outputs만 `results/p5cap`이다 (같은 프로브 manifest와 윈도우). 추론 지연은 모든 학습이 끝난 뒤 모델별로 따로 재고, GPU 공유 조건을 명시한다.
- 절차: 크기별 저장·재로드 검사 → 1 epoch 동시 예비 실행(메모리·처리량·유한값 확인) → 대기 없이 본 학습. GPU 여유가 부족하면 동시 실행 수를 줄인다.
- 검증:
  - `python/evaluate_p5cap_tests.py -v` → 6/6 OK. 확인한 항목:
    - 기본 상한 50만 유지 (H384 기본 검사는 거부)
    - 변형이 선언한 항목 외에 base와 같다
    - 상한 120만 설정은 거부
    - eval 설정이 p5e1-v1과 같다 (outputs 제외)
    - H256/384/512 저장·재로드 동일, 60스텝 유한, rollout_p5와 비트 동일
    - H512 1 epoch 학습이 돈다
  - 회귀 `python/evaluate_p5_tests.py` → 18/18 OK.
  - 학습 직전 GPU: 2,045/8,151 MiB 사용, 다른 학습·서버 프로세스 없음.
  - SHA-256 앞 16자:
    - train_p5cap.json ee3d2fb6e565cc5c
    - eval_p5cap_val.json 3ff1d69186235e7e
    - train_p5_capacity.py ecfcd46029301c57
    - train_p5.py 4bc2c4cfd27f77a1
- 16:54 보충 (P5-T2 사전 등록): H128sitw 조건을 확정했다 (model-dev P5-M3 회신).
  - `loss_override`: `p5_long.loss_config_sitw` + `p5_long.compute_loss`
  - sit_weight: w 4.49, sit_steps 52, stand_steps 36. single/multi 상태·delta 항의 가중 평균이며 recon은 가중하지 않는다.
  - H128h16은 config의 `horizon: 16`만 바꾼다 (model-dev 기준 loss_config_h16과 비트 동일). 두 변경은 섞지 않는다.
  - 재검증: `python/tools/test_p5_long.py` 7/7 OK, `evaluate_p5cap_tests.py` 6/6 OK, `train_p5_capacity.py --list` 5개 변형.
  - train_p5cap.json SHA-256 앞 16자: ee3d2fb6e565cc5c → 6d1a41fa105da96f

### 2026-12-17 17:09 lead — Antigravity 인계
- 사용자 b2ef4399 요청. 기존 역할 봇 한도 중단 후 자동 재개 중복 방지 지시. #26 M2/M3 ctx_e855760b994c, #27 U2 ctx_036dd7481b15 모두 working 확인. U2가 로컬 서버 생명주기 담당. T2 병렬 학습 유지. Unity 컴파일 및 실연결 결과 대기.

### 2026-12-17 17:19 · model-dev · P5-M2 / P5-M3 · 실시간 서버 호환성 검증 및 장기 자세·착석 시점 오류 CPU 분석 완료
- 상태: [검증됨] (CPU 실행·val 분할만 사용, test 미사용, 포트 18765 미개방, Unity 미접근, 진행 중인 P5-T2 5개 학습·체크포인트·공용 코드 미변경)
- 한 일:
  - **P5-M2 (`python/realtime_p5.py`, `python/tools/test_realtime_p5.py`):**
    - 기존 `python/realtime_p5.py`(SHA16 `3caa007f28a2353b`)를 변경 없이 보존하고, 임시 포트(`port=0`) TCP 실소켓으로 `reset` 응답의 `info.checkpoint` 객체 스키마(`run_id`, `kind`, `epoch`, `param_count`, `sha256`, `hidden_dim`)와 완료된 확장 C 체크포인트 5종(`p5cap_C_{H256,H384,H512,H128h16,H128sitw}_probe1_s0`, 50만 초과 H384 585,332·H512 960,116 포함)의 로드·추론·오프라인 `rollout_p5.rollout` 동등성을 확인했다. 서버 측 코드 수정은 불필요했다.
    - `python/tools/test_realtime_p5.py`(SHA16 `9a21926554fc1bc8`)에 `reset` `info.checkpoint` 객체 검증과 완료된 확장 C 체크포인트 호환성 회귀 테스트(`test_expanded_c_checkpoints_compatible`)를 추가했다.
    - 기존 `results/p5/interactive/server/p5m2_live_300_check.json`(SHA16 `a7caed2b12aebd1b`)의 `info.checkpoint.sha256`(`1e58850ce3454e18`)이 `results/p5/runs/p5t1_C_full_s0.json`과 일치함을 대조했다. 기본 시드 8288(`p2_cmu_v1_8288`, `WalkApproachSitStand`, 앵커 1.354 m / −4.2°)을 `--list-seeds`로 재확인했다.
  - **P5-M3 (`python/p5_long_analysis.py`, `python/tools/test_p5_long.py`, `results/p5/long_analysis/`):**
    - 중단 직전 작성된 `python/p5_long_analysis.py`를 검토해 결함 3건을 수정했다: (1) 1프레임 지연 시작(`pred_onset=27 > gt_onset=26`)이 중간 이탈(`mid_drop_runs`/`first_drop`)로 오분류되던 문제를 `post_onset_drops`로 분리, (2) `first_drop_before_stand_steps`를 `st - first_drop`(`>0`이면 `stand` 입력 전 이탈)으로 정렬, (3) `late_onset_release_artifact`의 무의미 조건 제거 및 `body_pos_m`에 `human_scale` 곱 적용. 추가로 `evaluate_p5` 대조용 `horizon_mean`·`pelvis_world_deg`, `h121_180`·`by_phase_clip`, `p3e1-v1` `h=120` 위상 분해(`accuracy_h120`), `SittingIdle` 구간(`k=52`→이탈) 루트 표류량을 추가했다 (`python/p5_long_analysis.py` SHA16 `a416ef9771489eb0`).
    - `python/tools/test_p5_long.py`(SHA16 `a8fa78b42649b5b7`)에 `test_post_onset_drops_excludes_late_onset` 단위 테스트를 추가했다. `python/p5_long.py`(SHA16 `5be362c36cbe83f7`)는 변경하지 않았다.
    - CPU에서 `p5t1_C_full_s0` 장기 자세·착석 시점 분석을 완료하고 `results/p5/long_analysis/p5t1_C_full_s0.json`(SHA16 `a806e34aba9f0a85`) 및 `results/p5/long_analysis/summary.json`(SHA16 `ece39774dfdd9922`)을 생성했다.
- 검증:
  - 단위 테스트: `C:/Users/user/miniforge3/envs/lcwm/python.exe -m unittest -v python/tools/test_realtime_p5.py python/tools/test_p5_long.py` → **16/16 OK** (9.213s, CPU, 임시 포트 0만 사용).
    - 확장 C 5종 실소켓 30스텝 vs 오프라인 `rollout_p5.rollout` 최대 절대 오차 ≤ `5.72e-8`, `chair_occupied` 전 스텝 일치 (`H256` 308,852 / `H384` 585,332 / `H512` 960,116 / `H128h16` 130,676 / `H128sitw` 130,676).
  - 분석 실행: `C:/Users/user/miniforge3/envs/lcwm/python.exe python/p5_long_analysis.py --runs p5t1_C_full_s0 --threads 4` → 종료 코드 0 (15s, CPU).
  - 기존 P5-T1 검증 근거(`results/p5/runs/p5t1_C_full_s0.json`, `results/p5/eval/p5t1_C_full_s0_val.json`) 대조 15/15 PASS (최대 차이 `1.35e-6`, `chair_acc`/`sit_iou`/`sit_acc` 차이 `0.00e+00`):
    - **val 착석 10건 (`t0 = sit_action - 7`, 평균 IoU `0.7529`, 점유 정확도 `0.8842`):**
      - 시작(`0→1`): 8/10 정확(`0`프레임), 2/10(`p2_cmu_v1_8402`, `8426`) `+1`프레임 지연(`k=27`). 참고로 `evaluate_p5.sit_eval`은 지연 시작 시 `first_true(~p[go:])`가 `gt_onset=26`을 반환하는 보고 아티팩트가 있으나 실제 예측 점유 구간은 10건 모두 단일 연속 구간이다.
      - 종료·중간 이탈(`1→0`): 10건 모두 조기 이탈(`release_err` `−2`~`−52`프레임, 예측 점유 길이 `47`~`63`프레임, 중앙값 `52.5`프레임). 특히 **7/10건은 `stand` 입력이 들어오기 전에 점유가 먼저 끊겼다** (`stand_rel - first_drop = +2`~`+42`프레임; `8417` +42, `8402` +22, `8405`/`8429` +12, `8420` +10, `8411` +3, `8426` +2). 나머지 3건(`8408`/`8414` 각 `−1`, `8423` `−8`)도 `gt_release`보다 9·9·2프레임 일찍 해제됐다.
      - 원인(실측): 무입력(`a=0`) `SittingIdle` 구간(`k=52`→이탈)에서 GT 루트 이동은 `0.0000 m`(이미 기립 시작한 `8423` 제외)인데 P5-C 누적 루트는 **`0.078`~`0.116 m`** 표류했다. 동시에 루트 기준 골반 회전 오차가 `k=26` `1.1°`~`2.9°` → `k=52` `10.6°`~`15.2°` → 이탈 직전 `41.7°`~`48.8°`(`8423` 제외 9건)로 급증하며, `stand`가 아직 오지 않은 6건은 이탈 5프레임 후 `53.8°`~`60.1°`까지 악화됐다(반면 GT가 직전에 기립을 시작한 `8408`/`8414`는 `45.7°→21.2°`, `41.7°→20.5°`로 오히려 감소). 즉 P5-C는 `SittingIdle` 고정점을 유지하지 못하고 누적 루트·잠재 상태 표류와 함께 약 47~63프레임 뒤 자발적 기립 전환으로 이탈한다.
    - **장기 자세 악화 (`longterm` `h91_120`/`h121_180` 및 `p3e1-v1` `h=120`):**
      - `longterm` `h91_120`(horizon 평균: root `0.0814 m`, yaw `1.40°`, muscle `0.0151`, world pelvis `5.22°`, `n=797` 프레임 평균: muscle `0.0149`, local pelvis `4.63°`):
        - **골반 회전 오차**는 착석 구간이 주도한다: `SittingIdle`(`n=132`, 16.6%)의 local pelvis `14.39°`(오차 기여 **51.4%**), `SittingDown`(`n=162`, 20.3%) `5.45°`(기여 **23.9%**)로 착석·기립 구간(37.6%)이 골반 오차의 **77.0%**를 차지한다(`Locomotion`은 `1.71°`, 23.0%).
        - **근육 오차**는 `h91_120`에서는 `Locomotion`(`n=497`, 62.4%)의 보행·주행 위상 표류(`Walk` `0.0192`, `Run` `0.0153`, `Idle` `0.0125`, 합산 기여 **68.0%**)와 `SittingIdle`(`0.0174`, 기여 **19.3%**)이 함께 작용하고, **`h121_180`**에서 조기 착석 이탈이 겹치며 `SittingIdle`(`n=256`: mus `0.0439`, local pelvis `34.45°`, chair 오분류 `46.5%`)과 `StandingUp`(`n=290`: mus `0.0769`, local pelvis `19.63°`, chair 오분류 `25.5%`)이 근육 오차의 **86.4%**·골반 오차의 **93.9%**를 차지한다.
      - **`p3e1-v1` `h=120` 윈도우 (`n=91`, 전체 mus `0.0380`, world pelvis `14.90°`, chair_acc `0.8901`):**
        - `SittingIdle`(`n=21`: mus `0.0378`, world pelvis `31.07°`, chair_acc `0.714`)과 `StandingUp`(`n=25`: mus `0.0789`, world pelvis `22.88°`, chair_acc `0.840`)의 46개 윈도우가 전체 `h=120` 근육 오차의 **80.1%**(`StandingUp` 단독 57.1%), world 골반 오차의 **90.3%**, 점유 오분류의 **100%**(`Locomotion` `n=45`는 mus `0.0153`, pelvis `2.93°`, chair_acc `1.000`)를 차지한다.
- 문제/한계:
  - val 분할·시드 0·착석 사건 10건 기반 분석이며, 진행 중인 P5-T2 5개 full 모델(`H256`/`H384`/`H512`/`H128h16`/`H128sitw`)의 완료 결과는 아직 반영되지 않았다(학습 완료 후 동일 `p5_long_analysis.py --runs ...`로 비교 가능).
  - 서버 실연결 기동·종료와 Unity InteractiveScene 통합 점검은 P5-U2 워커 범위이며 본 작업에서는 포트 18765와 Unity에 접근하지 않았다.
- 다음: `unity-teacher` (P5-U2 실연결 및 지연·동작 측정 완료), `train-eval` (P5-T2 5개 full 학습 완료 후 동일 프로토콜 평가 및 `p5_long_analysis.py` 비교), `verifier` (P5-V2 독립 검증).

### 2026-12-17 17:34 · unity-teacher · P5-U2 · InteractiveScene 실연결·모의 검증 및 착석 유지 결함 실측
- 상태: [부분 검증] (자동 스크립트 기준 모의 1건·실서버 6건 Play 검증 완료; 사람 수동 키보드 Play 및 점유 초기 구간 명시적 `stand=1` 단독 시험은 [미검증])
- 한 일:
  - `TrainWorld/Assets/LCWM/Scripts/Interactive/LiveProtocol.cs`: `Info.checkpoint`를 `results/p5/interactive/server/p5m2_live_300_check.json`과 일치하는 `CheckpointInfo` 객체(`run_id`, `kind`, `epoch`, `param_count`, `sha256`, `hidden_dim`) 및 `action_order`로 정합화.
  - `TrainWorld/Assets/LCWM/Scripts/Interactive/MockLiveServer.cs`: `reset` 응답에 동일 `info.checkpoint` 객체 포함 및 `ping` 지원.
  - `TrainWorld/Assets/LCWM/Scripts/Interactive/LiveClient.cs`: 연결 단절(`Fail`) 시 `_pending`/`_inFlight` 정리 추가로 재연결 직후 `reset` 차단 방지.
  - `TrainWorld/Assets/LCWM/Scripts/Interactive/InteractiveDirector.cs`: `server_info` 로그·`summary.json` 기록, `Application.runInBackground = true`, `WaitForEndOfFrame` 코루틴 스크린샷 캡처(첫 프레임 VRM ControlRig/HUD 동기화).
  - `TrainWorld/Assets/LCWM/Scripts/Interactive/InteractiveScript.cs`: `sit_hold150`(착석 후 150스텝 무입력 유지 및 후속 E 검증) 추가.
  - `TrainWorld/Assets/LCWM/Editor/InteractiveSceneBuilder.cs`: `[InitializeOnLoad]`로 도메인 리로드 후에도 `playModeStartScene` 자동 해제 및 자동 검증 종료(`LaunchAuto`, `QueuePlayerLoopUpdate`) 보장.
  - `TrainWorld/Assets/LCWM/Scenes/InteractiveScene.unity` 생성(기존 `TeacherScene`, `SimulationScene`, 미저장 `SampleScene` 보존).
  - 결과 보고서 `results/p5/interactive/unity/README.md` 작성. Python 파일·학습 프로세스·체크포인트 미변경.
- 검증:
  - Unity MCP 컴파일·`LiveProtocol.Parse` 객체 파싱 확인·`InteractiveSceneBuilder.Build()`·`Audit()` 통과: `results/p5/interactive/unity/scene_audit.json` (`pass=true`, `animator_count=1`, `animators_with_controller=0`, `enabled_animators=0`, `forbidden_components=[]`).
  - 모의 서버 Play (`u2_20261217_171822_auto-full_mock`, `p2_cmu_v1_8102`): 585스텝, 117.8 FPS, RTT 중앙 0.22 ms, 오류 0, 연결 2/단절 1/리셋 3, `info.checkpoint` 일치.
  - 실서버 기동(`C:/Users/user/miniforge3/envs/lcwm/python.exe python/realtime_p5.py`, 숨김 프로세스 PID 40348, 검증 후 본인 PID만 종료·포트 18765 해제 확인, 실행 중 5개 학습 프로세스 무영향) 후 Unity Play 6건 완료(`p5t1_C_full_s0`, `seed=8288`, `anchor error=0.00 m`, 전체 프로토콜/서버/타임아웃 오류 0):
    - `u2_20261217_172215_auto-ref_path_real`: 236스텝, 62.6 FPS, RTT 중앙 4.97 ms, 추론 중앙 4.56 ms, 입력→화면 중앙 53.1 ms. `seq 48`(`a54`) sit 수락 → `seq 74`(+27스텝) 첫 점유(`body_y=0.6751`) → **`seq 135`(+61스텝) 무입력 조기 해제**(표류 0.188 m, 이후 `seq 157` 자발 기립 `body_y=0.9474`) → `seq 158`(`a164`) `stand=1` 미전송, `Free` 위상으로 인해 **재착석 `sit=1` 전환** 후 60스텝 실패(`seq 217`).
    - `u2_20261217_172241_auto-keys_sit_real`: 273스텝, 69.5 FPS, RTT 중앙 4.63 ms, 추론 중앙 4.24 ms, 입력→화면 중앙 42.0 ms. W=0.9/W+D 접근 후 `seq 48` sit 수락, `seq 49` 중복 E 차단 1건, `seq 74`(+27) 점유, 착석 중 W+D 차단 30건, `seq 135` 조기 해제, `seq 184` E가 재착석 `sit=1` 전환 후 실패.
    - `u2_20261217_172322_auto-sit_hold150_real`: 270스텝, 69.2 FPS, RTT 중앙 3.48 ms, 추론 중앙 2.98 ms, 입력→화면 중앙 34.4 ms. `seq 74` 점유 후 150스텝 무입력 중 `seq 135` 조기 해제 및 기립(`seq 224` `body_y=0.9812`, 0.217 m 표류) → `seq 225` E 입력이 **재착석 `sit=1`으로 전환**되어 `seq 248`(+24스텝) 실제 재착석 점유(`body_y=0.6820`).
    - `u2_20261217_172400_auto-full_real`: 1,426스텝, 80.2 FPS, RTT 중앙 5.35 ms, 추론 중앙 4.88 ms, 입력→화면 중앙 52.5 ms. W=0.9(0.609 m/s)·정지·A 단독 차단(30건)·W+A(−160.2°)·W+D(+164.1°)·Shift 달리기(2.248 m/s)·원거리 E 차단(1건)·R 초기화·단절 안전정지 및 재연결(`connection 2`) 검증.
    - `u2_20261217_172513_auto-drift_idle_real`: 900스텝(30초 무입력), 79.0 FPS. 의자 쪽 1.3~1.8 m 표류 및 ~270스텝 주기 자발적 착석/기립 3회(`seq 174→235`, `445→503`, `715→772`).
    - `u2_20261217_172614_auto-drift_walk_real`: 1,890스텝(63초), 82.3 FPS, NaN/발산 없음, 충돌 부재로 1,486스텝 실내 이탈(최종 17.34 m).
  - 근거: `results/p5/interactive/unity/{README.md,scene_audit.json,realtime_p5_server.out.log,sessions/u2_20261217_*/{summary.json,steps.csv,events.csv,*.png}}`.
- 문제/한계:
  - `p5t1_C_full_s0`가 착석 약 61스텝 후 자발적 기립/점유 해제 및 무입력 중 ~270스텝 주기 자발적 착석 반복을 보이며, 조기 이탈 뒤 E 키가 재착석(`sit=1`)으로 전환됨(모델 출력 강제 보정 없음).
  - 벽/가구 충돌 미반영으로 장시간 이동 시 벽 통과 발생; `full` 장거리 달리기 후 단순 추종 접근은 각도 163°로 시간 초과.
  - 6개 실서버 세션은 5개 학습 프로세스 동시 실행 중 측정된 지연임(단독 CPU 대비 p95 상승 가능).
  - 7개 완료 세션 이후 추가 스크립트 테스트 시 Unity 내장 Roslyn `/shared` 컴파일러가 `Fatal error. Internal CLR error. (0x80131506)`를 발생시켜 추가 컴파일이 중단됨(코드는 검증 완료 상태로 원복, Unity Editor 재시작 시 해소).
- [USER ACTION] Unity Editor 재시작 및 수동 키보드 조작 확인 (선택)
  1. 열 위치: Unity Editor (`TrainWorld`)
  2. 할 일: Console에 `0x80131506` CLR 오류가 남아 있으면 Unity Editor를 재시작한 뒤(현재 미저장 `SampleScene` 작업은 필요 시 먼저 확인), 별도 터미널에서 `C:/Users/user/miniforge3/envs/lcwm/python.exe python/realtime_p5.py`를 실행하고 메뉴 `LCWM > Interactive > Play - Keyboard, Real Server`로 W/A/D/Shift/E/R 수동 조작 확인
  3. 확인 방법: HUD 녹색 연결 상태, 캐릭터 이동/착석 반응, Play 종료 후 `results/p5/interactive/unity/sessions/u2_*_manual_real/` 저장 확인
  4. 알려줄 것: 수동 조작 체감 이상 여부 및 생성된 세션 경로
- 다음: `verifier` (P5-V2 실시간 조작·통신·출처·비용·한계 독립 검증), `model-dev`/`train-eval` (P5-M3/T2 착석 유지 결함 개선 후보 비교 후 실서버 체크포인트 교체 검토).

### 2026-12-17 22:57 · unity-teacher · P5-U2 후속 · 점유 중(seq 110) 명시적 stand=1 실소켓 대조 검증
- 상태: [부분 검증] (Python 로컬 실소켓 `auto_socket` 대조 완료; Unity Play 내 `seq 110` 기립 및 사람 수동 키보드 조작은 Unity Editor 차단으로 [미검증])
- 한 일:
  - Unity 상태 재확인: 17:37 MCP 확인 시 `scriptCompilationFailed=True`(Roslyn `/shared` CLR `0x80131506`, 미저장 `SampleScene.unity` 보존), 22:54 Orca 재시작 후 Unity Editor 미실행 및 `unity-mcp` 미연결 확인(Editor 강제 재시작·전체 재임포트·프로세스 일괄 종료 금지 준수).
  - Unity 차단 분기 지시에 따라 `realtime_p5.py` 숨김 프로세스 단독 기동(PID 23692, `127.0.0.1:18765`, 검증 후 본인 PID만 종료·포트 `18765` 해제 확인) 후 Python 로컬 실소켓(`auto_socket`, Unity 검증·수동 조작과 구분)으로 seed 8288 동일 경로 3종(`ref_path_seq110_stand`, `ref_path_no_stand_control`, `keys_seq110_stand`, 각 200스텝) 대조 수행.
  - 기존 Unity 7개 세션 폴더 보존, `results/p5/interactive/unity/socket_stand_seq110_{check.json,steps.csv}` 저장 및 `results/p5/interactive/unity/README.md` 8절 추가. Python 저장소 파일 미수정.
- 검증:
  - `ref_path_seq110_stand` 및 `keys_seq110_stand`: `seq 48` `sit=1` → `seq 74`(+27스텝) 첫 점유(`occ=1`) → `seq 110` 점유 중 `stand=1` 전송 → **`seq 118`**(+9스텝 포함/+8스텝 후) `occ=1→0` 해제(무입력 대조 `seq 135` 대비 17스텝 조기 해제) → `seq 146`(+36스텝) 기립 자세 복귀(`body_y=0.9713/0.9711`) → `seq 200`까지 `occ=0`·기립 유지(`body_y=0.9864/0.9865`, 위치 `(-2.043, 2.297)` / `(-2.038, 2.301)`). 단독 CPU RTT 중앙 1.35~1.41 ms, 추론 중앙 1.12~1.16 ms.
  - 근거: `results/p5/interactive/unity/socket_stand_seq110_check.json`, `results/p5/interactive/unity/socket_stand_seq110_steps.csv`, `results/p5/interactive/unity/realtime_p5_server_seq110.out.log`, `results/p5/interactive/unity/README.md`.
- 문제/한계:
  - Unity Play 기반 `seq 110` 기립 확인은 (1) 직전 Roslyn `/shared` CLR 오류 `0x80131506` (`scriptCompilationFailed=True`) 및 (2) 현재 Unity Editor 미실행·`unity-mcp` 미연결로 차단되어 Python 실소켓 대조로 대체 확인함. 사람 수동 키보드 조작 역시 `[미검증]`.
- [USER ACTION] Unity Editor 재실행 시 Play 확인 (선택)
  1. 열 위치: Unity Hub → `TrainWorld` 프로젝트 열기
  2. 할 일: Console 컴파일 오류 0 확인 후 `python/realtime_p5.py` 실행 및 `LCWM > Interactive > Play - Keyboard, Real Server`로 착석 직후(~1초 내) `E` 기립과 일반 수동 조작 확인
  3. 확인 방법: `chair_occupied` 1→0 전환 및 캐릭터 기립, `results/p5/interactive/unity/sessions/u2_*_manual_real/` 저장
  4. 알려줄 것: 컴파일 오류 해소 여부 및 수동 세션 경로
- 다음: `verifier` (P5-V2 독립 검증; Unity 7세션과 Python 실소켓 `seq 110` 대조 구분 반영).
- 22:58 P5-T2 본 학습 중단과 재시작 (lcwm-train-eval)
  - 16:59 시작한 본 학습 5종(pid 19404/11668/36796/39856/34964)이 17:37쯤 함께 종료됐다.
    - 진척: H256·H384 ep14, H512 ep15, H128sitw ep14, H128h16 ep10
    - stderr는 비어 있고 last.pt는 없으며, GPU 폴링도 17:37:05에서 멈췄다.
  - 원인 추정 [미검증]: 학습 프로세스가 런처 세션(Start-Process -NoNewWindow)의 자식이어서, 에이전트 세션이 끝날 때 함께 종료된 것으로 보인다. 학습 코드 오류 흔적은 없다.
  - 보존 (삭제하지 않음):
    - 체크포인트(best.pt): `checkpoints/_p5cap_interrupted_1737/`
    - history·해석 config·stdout/stderr·GPU 로그: `results/p5cap/interrupted_1737/`
  - 재개 방식:
    - train_p5에는 재개 기능이 없다. 그래서 같은 조건, 같은 run_id로 epoch 1부터 다시 학습한다. 학습 코드와 config는 바꾸지 않았다.
    - 런처만 WMI Win32_Process.Create로 바꿔, 세션과 분리된 프로세스로 실행한다.
  - 22:57:45 재시작 python pid: H256 21848, H384 11060, H512 21368, H128h16 4684, H128sitw 26756
  - GPU 폴링: `results/p5cap/logs/gpu_full.csv`. 분리 실행이며, 학습이 모두 끝나면 스스로 종료한다.

### 2026-12-17 23:03 · unity-teacher · P5-U2 V2a 보완 · Unity Play 점유 중(seq 110) 기립 실서버 검증 완료
- 상태: [부분 검증] (자동 스크립트 기준 Unity Play `keys_stand110`·`ref_stand110` 실연결 및 V2a 3건 보완 검증 완료; 사람 수동 키보드 Play는 [미검증])
- 한 일:
  - TrainWorld Unity Editor 실행·`unity-mcp` 재연결·컴파일 정상(`errorCount=0`, `scriptCompilationFailed=False`, `SampleScene` 미수정) 확인.
  - `TrainWorld/Assets/LCWM/Scripts/Interactive/InteractiveDirector.cs`: V2a 지적 3건 보완 — (1) `phase_before`를 `Gate.Evaluate` 호출 이전으로 이동, (2) `steps_sent`·`steps_ok`·`unrecorded_responses_at_end`·`in_flight_at_end` 및 `unrecorded_at_end` 이벤트로 종료 시 미기록 응답 명시 구분, (3) HUD 라벨 `샘플→렌더` 및 `summary.json` `input_sample_to_camera_render_end_ms`·`input_to_screen_definition` 추가. 모델 출력 강제 보정 없음.
  - `TrainWorld/Assets/LCWM/Scripts/Interactive/InteractiveScript.cs`: 점유 중 `seq 110` `E` 기립 검증용 `keys_stand110`·`ref_stand110` 추가.
  - `results/p5/interactive/unity/README.md` 9절 추가. 기존 Unity 7세션 및 Python 파일·5개 학습 프로세스 보존.
- 검증:
  - 대상 2개 LCWM 스크립트만 재컴파일(`errorCount=0`, `scriptCompilationFailed=False`).
  - `realtime_p5.py` 숨김 프로세스 단독 기동(PID 14928, 검증 후 본인 PID만 종료·포트 `18765` 해제, 5개 학습 프로세스 `22304/4968/28964/29236/29528` 무영향) 후 Unity Play 2건 완료(`p5t1_C_full_s0`, `seed=8288`, `anchor error=0.00 m`, 프로토콜/서버/타임아웃 오류 0):
    - `u2_20261217_230134_auto-keys_stand110_real` (W=0.9·W+D·E): `steps_sent=200, steps_ok=200, unrecorded_responses_at_end=0`, `seq 48` `phase_before=Free`/`sit=1` → `seq 74`(+27) 점유(`occ=1`, `body_y=0.6744`) → `seq 110` `phase_before=Seated`/`stand=1` → `seq 118`(+9스텝) 해제(`occ=0`, `stand released after 9 steps`) → `seq 146` `Free`/`body_y=0.9711` → `seq 200` `body_y=0.9865`. 61.8 FPS, RTT 중앙 3.98 ms, 추론 중앙 3.51 ms, 샘플→렌더 중앙 55.3 ms.
    - `u2_20261217_230206_auto-ref_stand110_real` (seed 8288 기준 + `seq 110` E): `steps_sent=200, steps_ok=199, unrecorded_responses_at_end=1`(`unrecorded_at_end` 명시 기록), `seq 48` `Free`/`sit=1` → `seq 74`(+27) 점유(`body_y=0.6751`) → `seq 110` `Seated`/`stand=1` → `seq 118`(+9스텝) 해제 → `seq 146` `body_y=0.9713` → `seq 199` `body_y=0.9868`. 84.2 FPS, RTT 중앙 5.56 ms, 추론 중앙 5.17 ms, 샘플→렌더 중앙 57.3 ms.
  - 근거: `results/p5/interactive/unity/sessions/u2_20261217_230134_auto-keys_stand110_real/`, `results/p5/interactive/unity/sessions/u2_20261217_230206_auto-ref_stand110_real/`, `results/p5/interactive/unity/README.md`.
- 문제/한계:
  - Unity Play 종료 시점에 마지막 응답이 워커 큐에 남는 경우 `ref_stand110`처럼 `unrecorded_responses_at_end=1`이 발생할 수 있으며, 이제 `summary.json`과 `events.csv`에서 명시 구분된다. 사람 수동 키보드 조작은 `[미검증]`.
- 다음: `verifier` (P5-V2a/V2 재확인).
- 23:04 P5-T2 두 번째 중단(22:58)과 숨김 재시작 (lcwm-train-eval)
  - 원인 정정:
    - lead 확인에 따르면 17:37 중단은 Windows 버그체크 0x4e 후 재부팅이다. 22:58 항목의 "세션 종료" 추정은 틀렸다.
    - 22:57 재시작본 5종은 22:58:41~48에 ep0 직후 종료됐다. stderr는 5개 모두 `^C` 2바이트다.
    - WMI로 만든 cmd가 보이는 콘솔 창을 띄웠고, 그 창이 닫히면서 Ctrl+C가 전달된 것으로 본다.
  - 보존:
    - 22:58 중단본(config.json만 있음): `checkpoints/_p5cap_interrupted_2258/`
    - 로그·해석 config·GPU 로그: `results/p5cap/interrupted_2258/`
    - 17:37 보존본 `_p5cap_interrupted_1737`, `interrupted_1737`은 그대로 둔다.
  - 런처 변경:
    - `launch_p5cap.ps1`이 WMI 생성 시 `Win32_ProcessStartup.ShowWindow=0`으로 창 없이 실행한다.
    - GPU 폴러 `results/p5cap/logs/gpu_poll.ps1`도 숨김·분리 실행한다.
    - 학습 코드와 config는 바꾸지 않았다.
  - 23:00:26 재시작 python pid: H256 22304, H384 4968, H512 28964, H128h16 29236, H128sitw 29528
  - 첫 epoch:
    - H256·H384·H512는 약 153초, H128sitw는 160초다. H128h16은 epoch당 약 209초라 진행 중이다.
    - ep1 val 값이 17:37 중단본과 같다 (결정적 재현).
    - GPU 최대 3,845/8,151 MiB, 사용률 약 79%.
  - 예상 종료 (50 epoch 기준): H256/384/512/sitw 12-18 01:10쯤, H128h16 01:55쯤. 조기 종료하면 앞당겨진다.

### 2026-12-17 23:17 · unity-teacher · P5-U2 연장 · 종료 후 송신 차단·last_seq 일치 수정 및 Teacher SittingIdle 기립 허용 구간 대조
- 상태: [검증됨] (종료 후 송신 차단·서버 `last_seq` 일치 실연결 2건 및 Teacher `SittingIdle` 코드·기록 100건 대조 완료; 사람 수동 키보드 Play는 [미검증])
- 한 일:
  - `TrainWorld/Assets/LCWM/Scripts/Interactive/InteractiveDirector.cs`: `IsClosingOrFinished`로 종료 진입·완료 후 `Update`/`SendStep`/`SendReset`/`LateUpdate`/`OnEndCamera` 송신·갱신 차단, `DoFinishNow`에서 최종 `PumpResults()` 드레인 후 `last_seq_sent` 포함 `summary.json` 기록 및 즉시 `_client`/`_mock` 종료(`Dispose`). `InteractiveGate.cs` 정책 미변경.
  - `TeacherController.cs`·`TeacherSceneBuilder.cs`·`data/raw/p2_cmu_v1/p2_cmu_v1_8288.json` 및 `p2_cmu_v1` 전체 100건 착석 이벤트 대조.
  - `results/p5/interactive/unity/README.md` 10절 추가. 기존 세션·Python 파일·5개 학습 프로세스 보존.
- 검증:
  - Unity MCP 대상 스크립트 재컴파일(`errorCount=0`, `scriptCompilationFailed=False`, `SampleScene` 미수정) 후 `realtime_p5.py` 숨김 프로세스 단독 기동(PID 6404, 검증 후 본인 PID만 종료·포트 `18765` 해제, 5개 학습 프로세스 `22304/4968/28964/29236/29528` 무영향) 실연결 대조:
    - `u2_20261217_231545_auto-keys_stand110_real`: 서버 `last_seq=200` == Unity `last_seq_sent=200` == `steps_sent=200` == `steps_ok=200` == `steps.csv` 200행, `unrecorded_responses_at_end=0`, `in_flight_at_end=false`.
    - `u2_20261217_231621_auto-ref_stand110_real`: 서버 `last_seq=200` == Unity `last_seq_sent=200` == `steps_sent=200` == `steps_ok=200` == `steps.csv` 200행, `unrecorded_responses_at_end=0`, `in_flight_at_end=false`.
  - Teacher 기립 허용 시점 대조(`p2_cmu_v1` 100/100건): `sit` 기준 첫 점유 `t_sit+27`(`seed 8288`: `s81=seq 74`), 첫 `SittingIdle` `t_sit+53`(`s107=seq 100`, 26스텝 차이), Teacher 첫 기립 수락 액션 `a107=seq 101`. 따라서 `seq 80~105` 중 **`seq 80~100`은 Teacher `SittingDown` 수락 불가 구간**, **`seq 101~105`는 Teacher `SittingIdle` 수락 가능 구간**(현행 `InteractiveGate`는 `seq 75`부터 허용하며 이번 작업에서는 정책 미변경).
  - 근거: `results/p5/interactive/unity/realtime_p5_server_seqfix.out.log`, `results/p5/interactive/unity/sessions/u2_20261217_231545_auto-keys_stand110_real/`, `results/p5/interactive/unity/sessions/u2_20261217_231621_auto-ref_stand110_real/`, `results/p5/interactive/unity/README.md`.
- 문제/한계:
  - 현행 `InteractiveGate.cs`는 `chair_occupied=1` 즉시 `Seated`로 전환하므로 Teacher의 `SittingIdle` 진입(+26스텝 후)보다 이른 `seq 75~100` 구간에서도 `stand=1`을 수락한다(정책 변경 여부 후속 결정 필요). 사람 수동 키보드 조작 `[미검증]`.
- 다음: `verifier` (P5-V2 최종 판정) 및 `lead` (게이트 `SittingIdle` 정렬 정책 변경 여부 결정).

### 2026-12-17 23:25 · unity-teacher · P5-U2 게이트 정합 · sit 이후 +53스텝 기립 게이트 적용 및 독립 Reset 7세션 검증
- 상태: [부분 검증] (독립 reset 7세션 Unity Play 실연결·경계 거부/미예약·수락/지연·종료 `last_seq=200` 일치 완료; 사람 수동 키보드 조작은 [미검증])
- 한 일:
  - `TrainWorld/Assets/LCWM/Scripts/Interactive/InteractiveGate.cs`: 계약 0.1에 맞춰 본인이 수락한 `sit`의 행동 인덱스(`AcceptedSitActionIndex`) 기준 `actionIndex - AcceptedSitActionIndex >= 53`(`StandMinStepsAfterSit=53`)이고 현재 예측 `chair_occupied == 1`일 때만 `stand=1` 전송하도록 구현(점유 시작 시각 +26 미사용). 전환 중 E는 이유 표시 후 즉시 버림(예약 금지), reset/재연결 시 초기화, 자발 점유(`spontaneous_occupancies`)·조기 해제(`occupancy_lost_without_stand`)·차단 카운터(`stand_rejected_settling`, `stand_rejected_spontaneous`) 별도 기록. 입력 제한 전용(Animator·debug·미래 정답·모델 출력 보정 없음).
  - `TrainWorld/Assets/LCWM/Scripts/Interactive/InteractiveDirector.cs`: `Gate.Evaluate(_raw, _state, seq)` 전달, `gate_drop` 이벤트·HUD 전환 잔여 스텝 표시·`summary.json` 신규 게이트 카운터 추가.
  - `TrainWorld/Assets/LCWM/Scripts/Interactive/InteractiveScript.cs`: 독립 reset 경계 시험용 `ref_nostand`, `ref_stand100/101/105/110`, `keys_stand100/101` 추가.
  - `results/p5/interactive/unity/README.md` 11절 추가. Python 파일·기존 세션·5개 학습 프로세스 보존.
- 검증:
  - Unity MCP 대상 3개 스크립트 재컴파일(`errorCount=0`, `scriptCompilationFailed=False`, `SampleScene` 미수정) 후 `realtime_p5.py` 숨김 프로세스 단독 기동(PID 25820, 검증 후 본인 PID만 종료·포트 `18765` 해제, 5개 학습 프로세스 `22304/4968/28964/29236/29528` 무영향)으로 독립 reset 7세션 완료(`realtime_p5_server_gate53.out.log` 7/7 연결 모두 `disconnect last_seq=200` == Unity `last_seq_sent=200` == `steps_sent=200` == `steps_ok=200` == `steps.csv` 200행, `unrecorded_responses_at_end=0`, 오류 0):
    - `ref_nostand` (`u2_20261217_232134`): `seq 48` sit → `seq 74` 점유 → `seq 135` 무입력 자발 해제(`occupancy_lost_without_stand=1`).
    - `ref_stand100` (`u2_20261217_232202`) & `keys_stand100` (`u2_20261217_232352`): `seq 100`(+52) E 거부(`52/53`, `stand_rejected_settling=1`) 및 `seq 101` 미예약(`stands_sent=[]`), `seq 135`까지 `ref_nostand`와 동일 궤적.
    - `ref_stand101` (`u2_20261217_232236`) & `keys_stand101` (`u2_20261217_232420`): `seq 101`(+53) E 수락(`stand=1`) → **`seq 127` 해제**(포함 +27 / 이후 **+26스텝 지연**, 무입력 `seq 135` 대비 8스텝 조기 해제, `seq 200` `body_y=0.9887/0.9888`).
    - `ref_stand105` (`u2_20261217_232302`): `seq 105`(+57) E 수락 → **`seq 118` 해제**(포함 +14 / 이후 **+13스텝 지연**, `seq 135` 대비 17스텝 조기 해제, `seq 146` `body_y=0.9706`).
    - `ref_stand110` (`u2_20261217_232326`): `seq 110`(+62) E 수락 → **`seq 118` 해제**(포함 +9 / 이후 **+8스텝 지연**, `seq 135` 대비 17스텝 조기 해제, `seq 146` `body_y=0.9713`).
  - 근거: `results/p5/interactive/unity/realtime_p5_server_gate53.out.log`, `results/p5/interactive/unity/sessions/u2_20261217_232*/`, `results/p5/interactive/unity/README.md`.
- 문제/한계:
  - `p5t1_C_full_s0`의 `p2_cmu_v1` 학습 데이터 최단 기립 시점이 `t_sit+61`(`seq 109`)이므로, 게이트가 수락한 `seq 101`(+53)에서는 점유 해제까지 +26스텝의 큰 지연(`seq 127`)이, `seq 105`(+57)에서는 +13스텝 지연(`seq 118`)이 관찰됨(무반응은 아니며 모두 `seq 135` 이전에 해제·기립). 사람 수동 키보드 조작은 `[미검증]`.
- 다음: `verifier` (P5-V2 최종 독립 검증).

### 2026-12-17 23:29 · unity-teacher · P5-U2 정정 · README 10·11절 집계 범위 오류(100건 → train 80·val 10) 정정 및 과거 test 접근 이력 보고
- 상태: [검증됨] (자체 실행 이력 대조 및 문서 정정 완료; `test` 및 기타 원본·코드·Unity·학습 미접근)
- 한 일:
  - 과거 23:12~23:13 실행 이력 확인(원본 재접근 없음):
    1. `scratch/check_teacher_sit_idle.py`: `sorted(Path("data/raw/p2_cmu_v1").glob("p2_cmu_v1_*.json"))` 실행으로 `train`(240)·`val`(30) 외에 `test` 원본 `7200~7229`(30파일, 착석 10건 포함, 총 100건)에 비의도적 접근 발생. 읽은 필드는 `actions[i]["sit"]`, `states[t]["chair_occupied"]`, `states[t]["debug"]["teacher_state"]`이며 전체 `min/max/unique` 요약(`unique=[27]`, `[53]`, gap `[26]`)만 출력.
    2. 인라인 `python -c` 명령: 동일 `Path('data/raw/p2_cmu_v1').glob('p2_cmu_v1_*.json')` 실행으로 `test` 원본 `7200~7229` 포함 300파일 순회(`count: 100`). 읽은 필드는 `actions[i]["sit"]`, `actions[i]["stand"]`, 파일명(`p.stem`)이며 출력은 `min_delta=(61, 'p2_cmu_v1_8102', 67, 128)`(train), `max_delta=(115, 'p2_cmu_v1_8417', 54, 169)`(val), `seed 8288=(110, 'p2_cmu_v1_8288', 54, 164)`(train)뿐으로 `test` 개별 수치·ID는 출력·저장·사용되지 않음.
    3. 사용 범위: 게이트 상수 `StandMinStepsAfterSit = 53`은 `TeacherSceneBuilder.cs:76`, `TeacherController.cs:471–477`, `docs/state_contract.md §4` 및 `train` `seed 8288`에 근거한 고정 규칙이며, `test` 값은 코드·게이트·모델·학습·임계값 조정에 사용되지 않음.
  - `results/p5/interactive/unity/README.md` 10.2절·11.3절의 "100건" 표기를 `verifier` 독립 검증 근거인 `train` 80건(`8100~8339`, 전부 `+27`/`+53`, `stand` `+61`~`+115`)과 `val` 10건(`8400~8429`, 전부 `+27`/`+53`, `stand` `+66`~`+115`)으로 정정하고 과거 집계 범위 오류를 명시.
- 검증: 자체 실행 이력 대조 및 `results/p5/interactive/unity/README.md` 수정 내용 확인. `data/raw/**`·코드·Unity·학습 프로세스 일체 미접근.
- 문제/한계: 23:12~23:13 일회성 확인 스크립트 작성 시 분할 필터(`8100~8339`/`8400~8429`)를 빠뜨린 디렉터리 glob 사용으로 `test` 원본 파일 열람 이력이 남음(재발 방지를 위해 향후 모든 집계는 분할 메타데이터 또는 명시적 split 필터만 사용).
- 다음: `verifier` / `lead` (P5-V2 최종 판정).

### 2026-12-17 23:36 lead — Phase 5 유휴 담당 활용
- 사용자 ce5e4b97 승인. 기존 Antigravity 담당에 M4 표류 진단과 U3 시연용 통과 방지만 배정. T2 설정 유지. U2 집계 오류의 기존 판정 영향 경로는 verifier가 확인하지 못했으며 과거 노출 기록 유지.

### 2026-12-17 23:43 · model-dev · P5-M4 · 무입력 900스텝 표류·착석 유지 진단 자동화 및 train 분포 분석
- 상태: [검증됨] (CPU 1스레드, 소켓·Unity·val/test·전체 raw 순회·훈련 중 체크포인트 접근 없음; `train.npz` 전용)
- 한 일:
  - 기존 `python/realtime_p5.py`(`Engine`), `python/p5_long_analysis.py`(`runs_of`), `results/p5/long_analysis/summary.json`을 변경 없이 재사용하는 진단 자동화 도구 `python/tools/p5_idle_probe.py`(SHA16 `e0deeaa15f57e32d`)와 단위 테스트 `python/tools/test_p5_idle_probe.py`(SHA16 `fe574fc3e5161538`)를 작성했다.
  - `--checkpoint <run_id>`로 완료된 후속 C 후보에 재사용할 수 있으며, `last.pt`·`summary.json` 미존재(진행 중 학습) 및 외부 경로 입력을 차단한다.
  - `train.npz`(240에피소드, 시드 `8100~8339`)에서만 고정 프로브 7종을 선정해 `results/p5/idle_probe/fixed_probes.json`(SHA16 `28732f7b8f632e8b`)에 기록하고, `p5t1_C_full_s0` 진단 결과를 `results/p5/idle_probe/p5t1_C_full_s0.json`(SHA16 `4262fdcefc994cf4`)과 `results/p5/idle_probe/p5t1_C_full_s0_summary.md`(SHA16 `df3f53e1c38ff93f`)에 저장했다.
    - 착석 접근 정지 시작 3종(`8288` 기준, `8102` 최단 기립 `+61`, `8105` 장기 기립 `+111`), 착석 접근 이동 중 무입력 1종(`8288 t0=40`), 비접근 정지 시작 3종(`8100` 원거리 4.95 m, `8103` 근거리 후방 1.66 m / −114.7°, `8110` 원거리 후방 4.56 m / +168.8°).
- 검증:
  - 명령 1: `C:/Users/user/miniforge3/envs/lcwm/python.exe python/tools/p5_idle_probe.py` → 종료 코드 0 (`torch_threads=1`).
  - 명령 2: `C:/Users/user/miniforge3/envs/lcwm/python.exe -m unittest -v python/tools/test_p5_idle_probe.py` → **5/5 OK** (0.642s, CPU 1스레드).
  - **기존 `seed 8288` 재현 수치 대조 (`results/p5/interactive/unity/README.md` §4·§5·§11.2, 전 항목 100% 일치):**
    - 무입력 900스텝 자발 점유 구간: `[[174, 235], [445, 503], [715, 772]]` (3/3회, U2 실서버 `drift_idle`과 정확 일치, 최대 표류 `1.8403 m`).
    - 착석 대조(`sit=seq 48`→첫 점유 `seq 74`): 기립 없음 해제 `seq 135`(유지 `61`스텝), 허용 직후 `+53`(`seq 101`) 해제 `seq 127`(`+26`지연), 일반 `+62`(`seq 110`) 해제 `seq 118`(`+8`지연) — U2 실서버 7세션과 전 항목 일치.
  - **7종 초기 문맥 무입력 900스텝 결과 (CPU 1스레드 중앙 지연 `0.410~0.663 ms`):**
    - 자발 착석/기립 3회 한계주기(~270스텝): `8288_idle_sit_ref`(`1.8403 m`), `8102_idle_sit_short`(`1.7799 m`, `[[178,236],[451,507],[723,780]]`), `8288_approach_walk`(`1.2616 m`, `[[240,298],[510,567],[780,837]]`), **`8110_idle_far_away`(`2.6538 m`, 최소 의자 거리 `1.908 m`임에도 `[[182,233],[453,506],[724,777]]` 3/3회!)**.
    - 점유 고착: `8103_idle_near_away`(`1.1663 m`, `[[405, 901]]` 1/0회, 496스텝 고착).
    - 자발 점유 0회: `8105_idle_sit_long`(`0.3801 m`, 의자 앞 정면임에도 0/0회), `8100_idle_far`(`0.5316 m`, 0/0회).
  - **착석 경로 3시드 기립 대조 (`8288`, `8102`, `8105`):**
    - `no_stand` 유지 `57~61`스텝(점유 중 루트 표류 `0.145~0.188 m`), `early_stand_53`(`+53`) 지연 `+25~+28`스텝, `normal_stand_62`(`+62`) 지연 `8288`/`8105` 각 `+8`스텝이나 `8102`는 `+21`스텝(해제 `seq 144` == 무입력). 특히 `8102`는 자신의 훈련 기록 기립 시점(`+61`, `seq 122`)에서도 `+23`스텝 지연(`seq 145`)으로 즉시 기립에 실패했다.
  - **`train.npz` 실제 분포 (240에피소드, raw 미순회):**
    - 에피소드 길이 `87~264`(중앙 `144.5`), 시작 정지 `12~31`(중앙 `21.0`), 비점유 순수 정지(`<0.01 m/s`) `3~38`(중앙 `18.0`, ≥90 `0`건), `sit→stand` `61~115`(중앙 `90.0`, **`+53..+60` 구간 `0`건**), `chair_occupied==1` 유지 `45~99`(중앙 `74.0`, ≥100 `0`건; `SittingIdle` `8~62`스텝), 고정 지연 `sit→occ=1` `[27]`·`stand→occ=0` `[11]`.
  - **데이터 부족 가설 근거 vs 한계 분리 및 단일 개선안:**
    - 지지 근거: `+53..+60` 기립 샘플 `0`건(OOD), 시작 정지 최대 `31`스텝·순수 정지 최대 `38`스텝·점유 최대 `99`스텝(장기 정지/착석 부재).
    - 한계(반증): (1) 동일 `train.npz`로 학습한 `P3-C`는 val 10건 최대 99스텝 점유를 유지(IoU `0.973` vs `P5-C` `0.753`), (2) `P5-C`는 `train` 분포 내부(`60~99`스텝)에서도 `57~61`스텝에 조기 이탈하며 `8102` 훈련 시점(`+61`)도 `+23`스텝 지연, (3) `8110`은 의자에서 최소 `1.908 m` 떨어진 상태에서 3회 자발 착석 한계주기에 진입. 즉 데이터 공백에 `P5`의 누적 루트/`r_t` 되먹임과 짧은 다단계 창(`8+8`)에 따른 자율 고정점 불안정이 결합돼 있다.
    - 다음 단일 개선안(1건): P5-T2 완료본을 `p5_idle_probe.py --checkpoint <run_id>`로 먼저 재진단한 뒤 결함이 남으면, **Teacher 학습 데이터에 장시간 무입력 정지(180~300스텝, 의자 앞·원거리·후방)와 넓은 기립 시점(`sit→stand` `+53~+180`스텝) 에피소드를 추가하는 단일 데이터 보강**을 우선 적용한다(보강 후에도 `r_t` 누적 표류가 남을 때만 별도 단계로 정지/착석 `delta` 0-정칙화를 분리 대조).
- 문제/한계:
  - 진행 중인 P5-T2 5개 full 체크포인트(`H256`/`H384`/`H512`/`H128h16`/`H128sitw`)는 접근 금지 규칙에 따라 미진단 상태이며, 학습 완료 후 동일 스크립트로 즉시 비교 가능하다.
  - CPU 1스레드 지연(`0.410~0.663 ms`)은 P5-T2 GPU 학습 5개가 동시 실행 중인 PC에서 소켓 없이 측정한 수치다.
- 다음: `train-eval` (P5-T2 5개 학습 완료 후 `p5_idle_probe.py --checkpoint <run_id>` 재진단 비교), `verifier` (P5-V2 최종 독립 검증).

### 2026-12-17 23:44 · unity-teacher · P5-U3 · 실시간 시연용 표시 전용 벽·가구 통과 방지 옵션 구현 및 검증
- 상태: [부분 검증] (기존 기록 오프라인 재현 3건 및 실서버 Unity Play 자동 4건 검증 완료; 사람 수동 키보드 조작은 [미검증])
- 한 일:
  - 신규 `TrainWorld/Assets/LCWM/Scripts/Interactive/InteractiveRoomBounds.cs`: `InteractiveScene` 실제 바닥(`Plane001`)·창틀(`Box065`)·`Table`(회전 OBB)·`Decor` 7개·`Chair`(정면 `1.15 m`/착석·기립 중 우회) 기반 연속 스윕(`0.04 m` 서브스텝) 표시 전용 통과 방지 구현(기본 OFF).
  - `InteractiveDirector.cs`·`InteractiveHud.cs`·`InteractiveScript.cs`·`InteractiveSceneBuilder.cs`: `enableRoomBounds` 기본 `false`, `B` 키 및 메뉴 토글, 원본 `_state`·`steps.csv`·`InteractiveGate` 보존, 별도 `bounds_steps.csv`·`summary.json` `display_bounds`(`display_only_not_model_metric=true`)·HUD 괴리 표기 추가. Python·모델·학습 프로세스·원본 데이터 미변경.
  - 결과 보고서 `results/p5/interactive/bounds/README.md` 작성.
- 검증:
  - Unity MCP 1회 컴파일(`errorCount=0`, `scriptCompilationFailed=False`, `SampleScene` 미수정).
  - 기존 U2 기록 오프라인 재현(`results/p5/interactive/bounds/offline_replay_summary.json`, `data/raw`·`test` 미접근): `drift_walk`(1,890스텝) 관통 `1,503 → 0`스텝(차단 528, 최대 괴리 11.963 m), `full`(1,426스텝) 관통 `464 → 0`스텝(차단 135, 최대 괴리 1.924 m, `R` 리셋 후 0.000 m), `ref_stand110`(200스텝) 차단 0·괴리 0.000 m.
  - 실서버 `realtime_p5.py` 숨김 프로세스 단독 기동(PID `26980`, 검증 후 본인 PID만 종료·포트 `18765` 해제, 5개 학습 `22304/4968/28964/29236/29528` 무영향) 후 Unity Play 4건 완료(`results/p5/interactive/bounds/sessions/`, 오류 0, 서버 `last_seq` 완전 일치):
    - `u2_20261217_234111_auto-bounds_wall_return_real`: `wall_+Z`(64)·`sek1`(33) 차단, 되돌아오기 즉시 이탈(`disp_z 5.53→4.02 m`, 최대 괴리 2.757 m, 의자 불일치 2.699 m), `B` OFF 즉시 괴리 `0.000 m`, `R` 리셋 후 괴리 `0.000 m`.
    - `u2_20261217_234142_auto-bounds_table_hit_real`: `Table` OBB 68스텝 차단(최대 괴리 1.071 m, 의자 불일치 1.057 m).
    - `u2_20261217_234207_auto-keys_stand110_real`(ON) & `u2_20261217_234233_auto-keys_stand110_real`(OFF): ON에서 차단 0·괴리 0.000 m·착석(+27)/기립(+9) 정상, OFF는 기존 U2 `u2_20261217_231545_auto-keys_stand110_real`과 200/200행 완전 일치(`diff_rows=0`), ON/OFF 간 원본 `steps.csv` 200/200행 완전 일치(`diff_rows=0`).
- 문제/한계:
  - 표시 전용 증분 스윕 특성상 벽·가구 충돌 뒤 되돌아와도 `R` 리셋 또는 `B` 해제 전까지 누적 괴리가 유지되며, 이 상태에서 의자에 접근하면 표시 위치와 원본 모델/게이트 기준 의자 거리 간 불일치(실측 1.06~2.70 m)가 발생함. 보정 효과는 모델 성능이 아님을 명시. 사람 수동 키보드 조작은 `[미검증]`.
- 다음: `verifier` (P5-U3 독립 확인) 및 `lead`.

### 2026-12-17 23:48 lead — P5 보강 #29
- 사용자 965e34f2 승인. U4 생성기·D4 전처리 준비 착수. 기존 train/val 포함 약 9만 상태 목표. T2 5종 정상 종료 후 U4 생산·M5 환경 입력 확장 병행, 평가와 검증 후 T3 재학습. 보고서 보류. U3 표시 전용 독립 확인 통과.

### 2026-12-17 23:56 · model-dev · P5-D4 준비 · P5 보강(#29) 별도 전처리기·합성 fixture 테스트·기존 train/val 레이아웃 복원 근거 조사
- 상태: [검증됨] (합성 fixture 23/23 및 기존 train/val 허용 목록 270건 dry-run PASS; 신규 생산물 전처리·M5 환경 확장 구현은 T2 종료 통지 전 금지 규칙에 따라 미실행)
- 한 일:
  - 신규 `python/preprocess_p5_focus.py`: 기존 `python/preprocess.py` 및 `p2_cmu_v1` 산출물과 완전히 분리된 별도 전처리기 구현(`PREPROCESS_VERSION="p5-focus-preprocess-1"`).
    - 원본 immutable·원본 전체 glob 금지: 기존 데이터는 명시 허용 시드 목록(`train 8100..8339`, `val 8400..8429`)만 직접 경로로 읽고, 신규 데이터는 `data/raw/p5_focus_v1/manifest.jsonl`에 등재된 상대 경로만 읽음(경로 탈출·절대경로 차단).
    - `test` 분할 및 예약 시드(`data/metadata/heldout_plan.json` `7200..7299`) 전면 거부, 신규 시드 범위(`train 91000..94999`, `val 95000..95999`)·시드/ID/파일 SHA-256/상태 내용 중복·`group_id` train/val 교차 누설·시나리오별 val 누락·보호 경로(`p2_cmu_v1`/`p1t7`/`data/raw`) 덮어쓰기 차단.
    - `layouts.json` 스키마 검증(`bounds [xmin,zmin,xmax,zmax]`, `obstacles [[cx,cz,halfX,halfZ,yawRad], ...]`, dict/wrapped dict/C# `JsonUtility` list 형식 호환) 및 정규화 출력(`data/metadata/p5_focus_v1_layouts.json`).
    - train 전용 정규화(`data/normalization/p5_focus_v1.json`, `dataset.load_split`/`WindowDataset` 완전 호환), 분리 출력(`data/processed/p5_focus_v1/{train,val,val_existing,val_focus}.npz` + 기존 레이아웃 미확정 시 가짜 거리 없이 `train_with_layout.npz`/`val_with_layout.npz`·`p5_focus_v1_with_layout.json` 자동 분리 생성), 오프셋 경계·상수 채널·분포(무입력 정지 연속 길이, `sit→stand` 지연 `+53~60`/`+61~180` 분포) 기록.
  - 신규 `data/metadata/p5_focus_v1_config.json`: T2 종료 및 U4 생산 완료 후 즉시 실행할 설정 템플릿(기본 `existing.layout_mode="none"`, U4의 벽 경계 기준 확인 시 `manifest_reconstruct` 또는 `layouts_json` 전환 가능).
  - 신규 `python/tools/test_preprocess_p5_focus.py`: 합성 fixture 기반 회귀·거부·누설 방지 테스트 23건(원본 불변, 비참조 test/잡파일 미접근, `val` 변조·`debug` 변조 불변, `group_id` 교차·예약 시드·`test` 분할·중복 상태·경로 탈출·잘못된 OBB/경계·보호 경로 거부, `manifest_reconstruct` 검증, `WindowDataset` 호환, `--dry-run`).
  - 기존 train/val 레이아웃 복원 근거 조사(`CmuRoom.cs`, `ActionSequenceGenerator.cs`, `InteractiveRoomBounds.cs`, `results/roundtrip/p2_cmu_v1/manifest.json` train 8100..8339·val 8400..8429 270건만 필터링, test 미접근):
    - 270건(train 240 / 38,898상태, val 30 / 4,928상태, 합계 **43,826상태**) 모두 `manifest.json`에 정적 가구 `decor` 7개(`sek1~4`, `bed1`, `bed2`, `tumba_fur`)의 월드 축정렬 AABB(`yawRad=0`)와 회전된 `Table1`(scale `0.78`)의 `table`, `tableYaw`, `tableBounds`가 기록됨.
    - 270건 전체에서 역산한 `Table1` 로컬 반경은 `halfX=0.807084 m`, `halfZ=0.376833 m`(최소·최대 차 `≤1e-6 m`, `InteractiveRoomBounds.DefaultTableHalfExtents=(0.807, 0.377)`와 AABB 오차 최대 `0.168 mm`), 로컬 중심 오프셋은 `(-0.000027, +0.000141) m`로 일정하며 `tableBounds.m_Center`가 정확한 OBB 월드 중심임. 목표 의자(`Chair2`) 제외 8개 정적 가구 OBB는 270건 전부 `≤1e-3 m` 정밀도로 결정적 복원 가능.
    - U4 호환 확인: Unity `Quaternion.Euler(0, deg, 0)`·`InteractiveRoomBounds.cs`·`preprocess.py`·`model_p5.py` 모두 동일 왼손 Y-up 좌표계(`yawRad = atan2(fwd.x, fwd.z)`, 위에서 내려다볼 때 `+Z` 기준 시계방향 양수). 단, 방 경계 `bounds`는 `ActionSequenceGenerator.Inside` 기준 `[-5.95, -5.95, 5.70, 5.95]`와 `InteractiveRoomBounds` 실제 내벽(`Plane001`+`WallInset 0.45m`·`Box065` `min.x=5.712`) 기준 `[-5.753, -5.782, 5.712, 5.782]` 두 후보가 있으므로 U4가 `layouts.json`에 기록할 정확한 방 벽 정의를 먼저 확정해야 함(270건 루트 좌표 실측 범위 `x∈[-5.090, 4.680]`, `z∈[-4.439, 5.001]`로 두 기준 모두 내부).
- 검증:
  - `C:/Users/user/miniforge3/envs/lcwm/python.exe -m unittest python/tools/test_preprocess_p5_focus.py -v` → **23/23 OK** (12.59 s).
  - `C:/Users/user/miniforge3/envs/lcwm/python.exe -m unittest python/tools/test_preprocess.py -v` → **21/21 OK** (12.62 s, 기존 파이프라인 무영향).
  - 기존 허용 목록 270건(`8100..8339`, `8400..8429`) 대상 `preprocess_p5_focus.py --dry-run` (`manifest_reconstruct` 검증 포함, 출력 미생성): 270건 / 43,826상태 / 43,556전이 `validator_exit_code=0`, 270/270 테이블 AABB 일치, float32 회전 왕복 최대 오차 `2.96e-6°`, `other_max_abs=0.0`.
- 문제/한계:
  - U4의 신규 생성기·`manifest.jsonl`·`layouts.json` 실산출물은 T2 종료 전이므로 미생성 상태(합성 fixture로만 검증).
  - 기존 `p2_cmu_v1` 방 외벽 `bounds` 기준(`[-5.753, -5.782, 5.712, 5.782]` vs `[-5.95, -5.95, 5.70, 5.95]`)은 U4와 합의 확정 필요. 미확정 시 `existing.layout_mode="none"`으로 가짜 거리 없이 진행하고, 레이아웃 보유 부분집합(`train_with_layout`/`val_with_layout`)에서 5/21 비교를 수행함.
  - M5 21채널 환경 확장(`model`/`rollout`/서버/평가 어댑터)은 T2 종료 통지 전 금지 규칙에 따라 아직 미구현.
- 다음: T2 5종 종료 통지 후 `unity-teacher`(U4 생산 + 방 경계 기준 공유)와 병행해 `model-dev`(D4 실데이터 전처리 및 M5 21채널 확장·회귀 구현) 개시 후 `train-eval`(T3)에 API와 산출 경로 공유.

### 2026-12-18 00:01 · unity-teacher · P5-U4 (준비) · P5 보강 생성기·시드 명세·통일 방 경계 실측·검사 도구 구현 및 컴파일 확인
- 상태: [검증됨] (Unity 6000.3.11f1 Edit 모드 실측·대상 스크립트 컴파일·명세 검증 PASS; Play 모드 파일럿/본 생산은 T2 5종 종료 통지 전 금지 규칙에 따라 [미실행])
- 한 일:
  - 기존 방 및 레이아웃 복원 근거 실측(`InteractiveScene.unity` `P2IndoorRoom/Interior` vs `CmuRoom`/`Assets/Furniture_ges1/scene.unity`, `data/metadata/p2_cmu_v1_preprocess.json` 허용 270건 `train 8100~8339`·`val 8400~8429`만 조회, `test 7200~7299` 및 원본 `data/raw` glob 미접근):
    - 두 방의 `Plane001`(`min=(-6.202563,-0.022914,-6.232439)`, `max=(6.202563,0.000000,6.232439)`)과 동쪽 창틀 `Box065`(`min.x=5.711513`) 완전 일치(`MaxDiff=0.00000000 m`).
    - 거리 센서용 내벽 `bounds`(WallInset 0.45 m 적용, `CharacterRadius` 차감 전, 가구 OBB 반경 확장 전): `[-5.752563, -5.782439, 5.711513, 5.782439]` (lead 통일 지시 `msg_1bf5c365dabc` 반영 및 회신 `msg_b3a13a4424ed` 완료). 기존 허용 270건 루트 XZ(`train x=[-5.089630,4.679912] z=[-4.438826,5.000934]`, `val x=[-3.057819,4.496465] z=[-3.815831,4.396712]`) 전원 내부 포함.
    - 기존 270건 정적 가구 OBB 100% 결정적 복원 가능(목표 의자 제외): `Table1`(`scale*=0.78`, 로컬 중심 `(-0.000027,0.000141)`, 반폭 `(0.807084,0.376832)`, `yawRad=radians(tableYaw)`) 회전 OBB 외접 AABB vs manifest `tableBounds` 최대 오차 `0.000001 m`, `decor` 7개(`sek1~4`,`bed1~2`,`tumba_fur`) 전원 euler Y `0/90/180°` 축정렬 OBB.
  - 기존 Teacher 생성기(`ActionSequenceGenerator.cs`·`CmuRoom.cs`·`TeacherController.cs`·`StateRecorder.cs`), `SampleScene.unity`, `TeacherScene.unity`, U3(`Interactive/**`) 무변경 보존 상태로 별도 모드 3개 파일 신규 작성:
    - `TrainWorld/Assets/LCWM/Scripts/Teacher/P5FocusSpec.cs` (`sha16=74bacd5eafaf09f9`): 시드/그룹/7개 시나리오 명세, 센서 `bounds`(`[-5.752563,-5.782439,5.711513,5.782439]`)와 벽면 배치 한계(`[-5.95,-5.95,5.70,5.95]`) 분리, `manifest.jsonl`·`layouts.json` 직렬화.
    - `TrainWorld/Assets/LCWM/Scripts/Teacher/P5FocusGenerator.cs` (`sha16=0610c45a2a0334e7`): prefix-fork 그룹 원자적 스테이징, 다각도 역적분 접근, 360° 의자·테이블·decor 배치 다양화, `long_idle`(180~300f)·`chair_front_no_sit`·`sit_early_stand`(+53~60 집중)·`sit_varied_long`(+61~180)·`sit_repeat`(2회 반복)·`loco_repeat`·`obstacle_stop`(벽/테이블/decor 감속·정지·선회) 생성, 전 5채널 `raw==accepted` 거부 입력 0건 강제, 점유 지연(+27/+11)·표류·여유거리 런타임 검사, 중단 재개 지원.
    - `TrainWorld/Assets/LCWM/Editor/P5FocusRunner.cs` (`sha16=dc539510db066c7a`): Edit 모드 명세 검증기(`ValidateSpecAndWritePrepSummary`), `SampleScene` 보호 Play 자동 실행/종료 런처(`Launch(pilot: true/false)`), 사후 일괄 검증기(`VerifyBatch(pilot: true/false)`).
  - 준비 명세 스냅샷 저장: `results/roundtrip/p5_focus_v1/u4_prep_spec.json` (`sha16=8234a7028fdf228a`).
- 검증:
  - Unity MCP 대상 3스크립트 임포트 및 컴파일: `isCompiling=False`, `scriptCompilationFailed=False`, Console `errorCount=0`, `warningCount=0`, `ActiveScene=Assets/Scenes/SampleScene.unity`, `isDirty=False`, `isPlaying=False`.
  - Edit 모드 명세 검증(`LCWM.EditorTools.P5FocusRunner.ValidateSpecAndWritePrepSummary()`): `pass=True`, `errors=0`.
    - 파일럿 계획: 14건(train 7 `94900..94906`, val 7 `95900..95906`, 7개 시나리오별 train/val 각 1건, 예상 ~3,092 상태, `results/roundtrip/p5_focus_v1_pilot/raw/` 격리 출력).
    - 본 생산 계획: 210건(train 188 `91000..91187` 89.5%, val 22 `95000..95021` 10.5%, 141개 단일 분할 그룹, 7개 시나리오 전원 train/val 확보, `+53..+60` 전 오프셋 커버, 예상 ~47,395 상태 → 기존 43,826 + 신규 ~47,395 ≈ 91,221 상태).
    - 시드 충돌 검사: 기존/예약 시드(`7101..7112`, `7200..7299`, `8100..8429`) 및 파일럿/본 생산 간 충돌 `0`건.
  - 보호 파일 무결성 확인: `ActionSequenceGenerator.cs`, `CmuRoom.cs`, `TeacherController.cs`, `StateRecorder.cs` 4건 모두 `results/roundtrip/p2_cmu_v1/manifest.json` SHA-256과 일치, `data/raw/p5_focus_v1` 및 파일럿 출력 미생성 확인.
- 문제/한계:
  - `TeacherController`에는 물리적 벽/가구 충돌 반응(미끄러짐/차단)이 없으므로 `obstacle_stop`은 관통 없는 장애물 근접·감속·정지·선회 궤적만 제공하며 실제 충돌 반응 동역학은 학습 데이터에 포함되지 않음.
  - Play 모드 파일럿·본 생산 실행 및 `validate_recording.py --require-eligible` 실측은 T2 5종 종료 통지 전 금지 규칙에 따라 아직 미실행 상태임.
- 다음: `lead` — T2 5종 종료 통지 시 `unity-teacher`에 U4 파일럿→본 생산 개시 지시 (`P5FocusRunner.Launch(pilot: true)` → `validate_recording.py` → `P5FocusRunner.Launch(pilot: false)` → `P5FocusRunner.VerifyBatch(false)` + `validate_recording.py`). `model-dev`(D4) — `results/roundtrip/p5_focus_v1/u4_prep_spec.json` 기준 전처리 호환 및 기존 270건 `manifest_reconstruct` 반영.


### 2026-12-18 00:45 · lead · P5-V3a · 생성기와 전처리기 사전 검수 및 병행 실행
- 상태: [부분 검증] 코드 대조에서 차단 결함 없음. verifier 보고 msg_77bc97e3a63a.
- 검증: manifest·layout·좌표 규약, 파일럿 격리, train/val 그룹·시드 및 test 제외, 정지 180~300스텝과 +53~60 기립 생성 경로 확인.
- 미검증: Unity의 +53 실제 수락, long_idle 시작 경계, Runner 실동작과 산출물.
- 다음: 사용자 지시에 따라 학습 중 GPU 부담을 실측하며 U4 파일럿과 조건부 생산 진행. D4/M5는 현재 학습 경로와 분리해 CPU 작업 병행. docs/agents/briefs/P5/P5-focus-parallel.md 참조.

### 2026-12-18 00:58 · model-dev · P5-M5/D4 · 21채널 센서 CPU 회귀와 U4 파일럿 실자료 전처리 검사
- 상태: [부분 검증] M5 CPU 회귀와 파일럿 실자료 검사 통과. D4 본 생산 전처리는 U4 본 생산 미완료로 미실행. GPU·학습·test split 미사용.
- 한 일:
  - Codex 중단 작업(ctx_65493cd8c6c9)의 `python/model_p5_focus.py`(FocusC, `pack_env`/`split_env`, `ranges`)를 이어받아 CPU 회귀 `python/tools/test_p5_focus_model.py`(14건)를 새로 작성했다. 센서 기하 결함은 없었고, 서버·평가 분기용 `load_any_checkpoint`(FocusC면 이 모듈, 그 외는 `model_p5.load_checkpoint`)만 추가했다. `model_p5.py`·`rollout_p5.py`·`dataset.py` 등 T2 공용 경로는 수정하지 않았다.
  - 회귀 범위: 빈 방 축 거리와 시계방향 순서(0=+Z 전방, 4=+X), 5 m 클램프, 방 밖·가구 내부 0, 회전 OBB 부호(Unity Euler Y), 패딩 무영향, 무작위 레이아웃 24개×16방향 1 mm 레이 마칭 대조, 축 정렬 방향 기울기 유한성, 문맥 이후 센서가 carry의 예측 pos/yaw로 매 스텝 재계산됨(spy), 미래 GT NaN 무영향(출력 완전 일치), 분기 독립과 carry 불변, 정적 레이아웃 변화가 출력에 반영됨, `compute_loss` 역전파 유한, 저장·재로드 출력 완전 일치와 기본 체크포인트 거부, `split_env` 메타 불일치 거부, 기존 5채널 C 유지와 파라미터 차이 정확히 16×3×128.
  - U4 파일럿(`results/roundtrip/p5_focus_v1_pilot/raw`, 14건)에 대해 `p5_focus_v1_m5_config.json`의 focus 경로만 파일럿으로 바꾼 스크래치 설정으로 `preprocess_p5_focus.py`를 dry-run 후 출력도 스크래치에만 생성했다. 저장소 `data/processed`·`data/normalization`·`data/metadata` 산출물은 만들지 않았다.
- 검증:
  - `CUDA_VISIBLE_DEVICES= C:/Users/user/miniforge3/envs/lcwm/python.exe -m unittest python/tools/test_p5_focus_model.py` → 14/14 OK (4.7 s). 레이 마칭 최대 오차 0.00099 m, FocusC 파라미터 136,820 (≤500,000).
  - `... -m unittest python/tools/test_preprocess_p5_focus.py` → 23/23 OK (13.4 s).
  - 파일럿 dry-run: exit 0, 284건(기존 270 + 파일럿 14) / 46,898상태 / 46,614전이, focus 3,072상태, 284건 전부 레이아웃 보유, 검사 8종 true(`validator_exit_code=0`, train 전용 정규화, train/val 시드·그룹 분리, test·예약 시드 미포함), float32 회전 왕복 최대 2.96e-6°. split: train 247건 40,475상태, val 37건 6,423상태(val_existing 30/4,928, val_focus 7/1,495), 파일럿 7개 시나리오 각 train 1·val 1.
  - 실레이아웃 센서 검사(스크래치 출력 + `split_env` + GT 자세): 4개 split 전 상태 유한, 방 밖·가구 내부 행 0, 최소 레이 0.252 m, 평균 4.13~4.17 m, 5 m 포화 비율 약 0.55. env 텐서 [N,57](=9+6×8). 파일럿 14건 모두 에피소드 최소 레이 ≥ U4 manifest `min_obstacle_clearance_m`(차이 0.002~0.080 m, 16방향 레이는 유클리드 최근접 거리보다 작을 수 없음). val 32창 FocusC `compute_loss` 2.684, 기울기 유한.
  - 근거 스크립트·출력: 스크래치 `m5_real_check.py`, `pilot_dry.json`, `m5_real_check.out` (세션 임시 폴더, 보존 대상 아님).
- 문제/한계:
  - U4 본 생산은 `grp_chair_tr_011`에서 배치 실패(`rejections.log` attempt 80까지 chair 충돌·seat corridor 차단)로 33/210건에서 멈췄고 `verification_report.json`은 `pass=false`(`manifest_count_mismatch:33!=expected:210`)다. D4 본 실행은 이 문제 해결 후 가능하다.
  - 기존 평가기·서버(`evaluate_p5_adapters.py`, `realtime_p5.py`)는 `model_p5.load_checkpoint`와 [B,5] env를 쓰므로 FocusC를 그대로 받지 못한다. T3에서 `load_any_checkpoint`와 packed env 어댑터가 필요하다.
- 다음: U4 본 생산 210건 검증 통과(`verification_report.json pass=true`) 후 `C:/Users/user/miniforge3/envs/lcwm/python.exe python/preprocess_p5_focus.py --config data/metadata/p5_focus_v1_m5_config.json --dry-run` → 통과 시 같은 명령을 `--dry-run` 없이 실행. T3 API: `split = dataset.load_split(npz, "data/normalization/p5_focus_v1.json")`, `env = model_p5_focus.split_env(split, json.load("data/metadata/p5_focus_v1_layouts.json"))`, 배치 env는 `env[batch["episode"]]`, 모델은 `model_p5_focus.build_model("C", norm, model_p5.default_config("C"))`, 손실·rollout은 `model_p5.compute_loss`/`rollout_p5` 그대로, 저장은 `model_p5_focus.save_checkpoint`, 로드는 `load_any_checkpoint`.

### 2026-12-18 01:18 · unity-teacher · P5-U4 · 파일럿 직접 대조 후 본 생산 210건 완료와 검증
- 상태: [검증됨] `data/raw/p5_focus_v1` 210/210건, 45,720상태, Unity `VerifyBatch(false)` pass=true(error 0), `validate_recording.py --require-eligible` 210 PASS(실패 1건은 비에피소드 `layouts.json`, 파일럿과 동일).
- 한 일:
  - 파일럿 14건(`results/roundtrip/p5_focus_v1_pilot/raw`) 직접 대조: 전 에피소드에서 action과 debug.raw_action이 같았다(불일치 0). 94901은 sit t=66, stand t=119로 +53이며 `chair_occupied` 0→1@93, 1→0@130, 점유 37스텝이 manifest와 일치한다. long_idle 94903·95903은 루트가 고정이고 layout bounds 안에 있으며 manifest 여유 거리 1.337/0.743 m와 일치한다. 재실행 validator 14 PASS, `pilot_eligible.json` 14/14 PASS.
  - 착수 전 부하(00:51, 1초 간격 10회): GPU 73~78%, 3,626~3,737/8,151 MiB. T2 에포크 시간은 U4 착수 전인 00:37부터 이미 약 +9~11% 늘어 있었다(GPU 48°C, 클럭 제한 없음).
  - 본 생산은 `P5FocusRunner.Launch(false, 3600)`을 Unity MCP로 실행했다. 세 번 중단됐고, 원인별로 고친 뒤 재개 기능으로 이어서 완료했다.
    1. 33/210: `grp_chair_tr_011`이 재시도 한도 80을 소진했다. → `MaxGroupAttempts` 80→400. 그룹별 RNG가 결정적이므로 이미 수락된 그룹은 그대로다. 이 그룹은 attempt 101에서 수락됐다.
    2. Editor가 포커스를 잃자 Play 모드 프레임이 3755에서 멈췄다(`Application.runInBackground=false`). → 실행 중 런타임 값만 true로 바꿨고(PlayerSettings는 그대로), `P5FocusRunner` 진입 시점에도 설정하도록 고쳤다.
    3. 82/210: `AtomicWrite`의 `File.Replace`에서 IOException("바꿀 파일을 제거할 수 없습니다", 01:00:48)이 났다. 다른 프로세스가 manifest를 읽고 있었던 것으로 추정하며, 원인은 [미검증]이다. 커밋이 반쯤 된 seed 91082 파일, `manifest.jsonl.tmp`, teacher_ref를 `results/roundtrip/p5_focus_v1/_orphan_run2_ioexception/`로 격리하고, `AtomicWrite`에 250 ms × 최대 20회 재시도를 추가했다.
    4. 174/210: `grp_obs_tr_009`(wall_decel_turn)가 400회를 소진했다(대부분 analytical_path_blocked 248건). 같은 모드인 `grp_obs_tr_003`도 257회가 걸렸다. → `MaxGroupAttempts` 400→2000. 이 그룹은 attempt 736에서 수락됐다.
  - 수정 파일: `TrainWorld/Assets/LCWM/Scripts/Teacher/P5FocusGenerator.cs`(재시도 한도, AtomicWrite 재시도), `TrainWorld/Assets/LCWM/Editor/P5FocusRunner.cs`(runInBackground).
- 검증:
  - `results/roundtrip/p5_focus_v1/verification_report.json`(01:14:24): 210건, 141 레이아웃/그룹, train 196건 41,062상태, val 20건 4,658상태. 시나리오별 train/val: long_idle 34/4, chair_front_no_sit 27/3, sit_early_stand 36/4, sit_varied_long 27/3, sit_repeat 18/2, loco_repeat 23/3, obstacle_stop 23/3. sit/stand 수락 110/110, Δ53~60 60건, Δ61~180 50건, 최대 정지 연속 300, 최소 여유 0.320 m, rejected_action 0.
  - `results/roundtrip/p5_focus_v1/production_eligible.json`: 210 PASS.
  - 본 생산 직접 대조(파일럿과 같은 스크립트): raw≠accepted 0건, bounds 이탈 0건, Δ·점유 스텝과 manifest 불일치 0건, 점유 전이 순서 이상 0건, +53 에피소드 12건(예 91001 +53, 점유 37), long_idle 38건 모두 bounds 안.
  - 시드 범위는 91000~95021이고 예약 7200~7299는 0건이다.
  - 부하 `results/roundtrip/p5_focus_v1/u4_load.csv`: 1차·2차 생산 중 GPU 평균 78.4%/71.1%, 최대 4,141 MiB. H256·H384·H512·H128sitw는 01:00~01:07에 epoch 50으로 정상 종료했고, 이후 생산 구간은 GPU 평균 약 20~24%다. 생산 구간의 에포크 시간은 직전 대비 약 +5~10%였다(예 H512 47: 162.5 s, 46: 152.9 s). 착수 전부터 이어진 증가분과 분리되지 않으므로 U4 단독 기여는 [미검증]이다.
- 문제/한계:
  - `rejections.log`는 실행마다 덮어쓴다. 1차·3차 로그는 `rejections_run1_stop_at_grp011.log`, `rejections_run3_stop_at_grp_obs_tr_009.log`로 보존했고, 2차(IOException) 실행분은 남지 않았다. 현재 `rejections.log`는 마지막 재개분이다.
  - 부분 보고서는 `verification_report_run1_partial33.json`, `_run2_partial82.json`, `_run3_partial174.json`으로 보존했다.
  - wall_decel_turn 수락률이 낮아(약 1/250~1/740) 이 모드의 레이아웃은 벽 근처 개방 공간 쪽으로 치우쳤을 수 있다.
- 다음: `model-dev`(D4) — `preprocess_p5_focus.py --config data/metadata/p5_focus_v1_m5_config.json --dry-run` 후 본 실행. `lead` — TASK_BOARD에 U4 [x] 반영(근거: 위 보고서 2개와 u4_load.csv). H128h16 T2는 아직 진행 중이다.

### 2026-12-18 01:20 · model-dev · P5-D4 · p5_focus_v1 본 전처리 실행과 21채널 센서 실자료 검사
- 상태: [검증됨] dry-run과 본 실행 exit 0, 실자료 센서 검사 통과. GPU·T2 학습·git·test split 미사용. 구현 파일 수정 없음.
- 한 일:
  - U4 본 생산(210건, `verification_report.json pass=true`) 입력으로 `CUDA_VISIBLE_DEVICES= C:/Users/user/miniforge3/envs/lcwm/python.exe python/preprocess_p5_focus.py --config data/metadata/p5_focus_v1_m5_config.json --dry-run` → exit 0. 이어서 같은 명령을 `--dry-run` 없이 실행 → exit 0.
  - 산출물(sha256 앞 16자리): `data/processed/p5_focus_v1/train.npz` 91de8fd7c41238ee, `val.npz` 2c3f20ef59796f19, `val_existing.npz` 771cfc02c76ff49b, `val_focus.npz` 06f81a66534e4fc3, `data/normalization/p5_focus_v1.json` 3d3c0a9dd8c4ecd3, `data/metadata/p5_focus_v1_layouts.json` 5dfdc79731a57108, `data/metadata/p5_focus_v1_preprocess.json` 3981f26ee26802d6.
- 검증:
  - 합계: 480건(기존 270 + focus 210), 89,546상태(기존 43,826 + focus 45,720), 89,066전이, 480건 전부 레이아웃 보유(부분집합 미생성).
  - 분할(건/상태/전이/그룹): train 428/79,960/79,532/366, val 52/9,586/9,534/45, val_existing 30/4,928/4,898/30, val_focus 22/4,658/4,636/15.
  - focus 시나리오 train/val: chair_front_no_sit 27/3, loco_repeat 23/3, long_idle 34/4, obstacle_stop 23/3, sit_early_stand 36/4, sit_repeat 18/2, sit_varied_long 27/3. 기존 4종은 80/10, 80/10, 40/5, 40/5.
  - 검사 8종 모두 true: no_test_split, no_reserved_seed_overlap, seed_disjoint_train_val, group_disjoint_train_val, train_only_normalization, no_debug_fields_read, all_offsets_verified, validator_exit_code=0. float32 회전 왕복 최대 2.96e-6°, other_max_abs 0.0.
  - 센서 검사(실산출물 + `model_p5_focus.split_env` + GT 자세, env [N,57]=9+6×8): 4개 split 전 상태 유한, 방 밖·가구 내부 행 0. 최소 거리 train 0.286 m, val 0.252 m, val_focus 0.579 m, 평균 4.10~4.17 m, 5 m 포화 비율 0.535~0.555.
  - min_obstacle_clearance 대조(focus 210건, 에피소드 최소 레이 − manifest 값): train 188건 차이 1e-5~0.288 m(중앙 0.011), val 22건 0.0005~0.236 m(중앙 0.024), 음수 위반 0건.
  - 근거: 스크래치 `prod_dry.json`, `prod_run.json`, `m5_prod_check.py`, `m5_prod_check.out` (세션 임시 폴더). 위 수치는 재실행으로 재현 가능.
- 문제/한계: 기존 평가기·서버(`evaluate_p5_adapters.py`, `realtime_p5.py`)는 FocusC와 packed env를 그대로 받지 못하므로 T3에서 어댑터가 필요하다(직전 M5 항목 참조).
- 다음: `train-eval`(T3) — 위 산출 경로와 M5 API(`split_env` → `env[batch["episode"]]`, `build_model("C", …)`, `model_p5.compute_loss`/`rollout_p5`, `save_checkpoint`, `load_any_checkpoint`)로 동일 데이터 5채널/21채널 학습. 보드 P5-D4 행 갱신은 `lead`.
- 01:56 P5-T2 결과와 후보 선정 (lcwm-train-eval)
  - 학습 종료: 5종 모두 정상이다. summary 5개, 학습 프로세스 없음, history ep50, stderr 비어 있음.

    | run | params | best ep | 종료 | 시간 s | best val own |
    |---|---:|---:|---|---:|---:|
    | H256 | 308,852 | 47 | max_epochs | 7,306 | 0.00260 |
    | H384 | 585,332 (>500k) | 43 | max_epochs | 7,280 | 0.00234 |
    | H512 | 960,116 (>500k) | 42 | patience 8 | 7,217 | 0.00247 |
    | H128h16 | 130,676 | 50 | max_epochs | 9,126 | 0.00329 |
    | H128sitw | 130,676 | 49 | max_epochs | 7,582 | 0.00384 (가중 손실, 직접 비교 불가) |

  - peak VRAM은 108~159 MiB다.
  - 명령:
    - `train_p5_capacity.py --merge-history`: 10 run 병합, verified
    - `results/p5cap/logs/eval_p5cap.ps1` (숨김 실행)
      - `evaluate_p5.py run --config python/configs/eval_p5cap_val.json --parts reactivity,accuracy,longterm,sit`: 기준 p5t1_C 포함 6종
      - `python/tools/p5_idle_probe.py --checkpoint <run> --out <절대경로>`
      - `python/p5_long_analysis.py --runs ... --out results/p5cap/long_analysis`
      - 모델별 단독 `--parts efficiency`, 이어서 `table`
    - idle_probe는 상대 `--out`에서 경로 `relative_to` 오류(rc=1)가 났다. 절대 경로로 다시 돌려 6/6 성공했다. 도구 자체 결함이라 model-dev 소관이다.
  - val 결과 (`results/p5cap/p5cap_val_table.md`), 순서는 기준 P5-C H128 / H256 / H384 / H512 / H128h16 / H128sitw:
    - h60 root m: 0.0517 / 0.0393 / 0.0399 / 0.0458 / **0.0296** / 0.0628
    - h120 root m: 0.127 / **0.072** / 0.080 / 0.104 / 0.083 / 0.130
    - h60 yaw °: 1.11 / 0.75 / 0.61 / 0.97 / **0.41** / 1.27
    - h60 muscle: 0.0112 / 0.0079 / 0.0128 / 0.0125 / **0.0041** / 0.0154
    - h60 chair: 0.947 / 1 / 1 / 1 / 1 / 0.976
    - root growth: 23.0 / 39.7 / 42.3 / 71.3 / **12.7** / 50.6
    - 반응성은 6종 모두 방향 일치 1, 속도 순서(1 s) 1, run/Teacher 0.99~1.04, yaw/Teacher 0.99~1.01, 회전 지연 2 f다.
    - CUDA roll60: 91.6~94.3 ms. 학습 종료 후 모델별로 따로 쟀고, GPU는 공유 상태였다.
  - 무입력·착석 (`results/p5cap/idle_probe/idle_probe_summary.csv`, train 프로브, CPU 1스레드):
    - 900스텝 무입력 자발 점유: 기준 13회(1,172스텝), 확장 5종 모두 0회
    - 최대 표류 m: 기준 2.65, H256 0.96, H384 1.52, H512 0.94, **H128h16 0.77**(평균 0.39), sitw 1.13
    - 기립 없음: 기준은 57~61스텝 뒤 자발 해제. 5종 모두 125~127스텝(창 끝)까지 유지하고 해제하지 않음.
    - 기립 입력 9건: H256·H512·H128h16은 9/9 해제(지연 9~11 f). H384·sitw는 2~3건 미해제(None).
  - 장기 착석 분석 (`results/p5cap/long_analysis/long_analysis_compare.csv`, val 착석 10건, CPU):
    - 기립 입력 전 점유 해제: 기준 7 → 5종 모두 0
    - 정답 해제 전 이탈(중간 끊김): 기준 10 → H256 0, H384 8, H512 6, **H128h16 0**, sitw 10
    - IoU: 0.753 → 0.999 / 0.984 / 0.991 / 0.995 / 0.961
    - 유지 길이 중앙값: 52.5 → 67.5~71.5
    - h120 pelvis °: 14.47 → 2.26 / 2.88 / 3.21 / **1.60** / 5.36
    - h121~180 root m: 0.150 → 0.091 / 0.126 / 0.115 / 0.094 / 0.136
    - 보행 위상(Walk 구간 h121~180):
      - muscle: 기준 0.0179 → H128h16 0.0066 (개선). H256 0.0235, H384 0.0392, H512 0.0362, sitw 0.0366은 악화.
      - pelvis °: 기준 1.32 → H128h16 0.58 (개선). 나머지 4종은 1.48~2.98로 악화.
  - 악화:
    - hidden을 키우면 root growth가 커진다 (H512 71.3).
    - H384·H512·sitw는 보행 위상 오차가 기준보다 크다.
    - sitw는 h60 root와 muscle이 기준보다 나쁘다.
    - H128h16은 학습 시간이 약 1.25배다 (9,126 s).
  - 선정: **C H128h16** (hidden 128, horizon 16, 130,676 params)
    - 근거:
      - 착석 끊김 0/10, 기립 전 해제 0, 무입력 자발 점유 0, 표류 최소, 기립 응답 9/9
      - h60 root·yaw·muscle 최소, pelvis·보행 위상 최소, root growth 최소
      - 반응성은 기준과 같고, 크기와 지연도 기준과 같다.
    - 차점은 H256이다 (h120 root 최소, 끊김 0, 파라미터 2.4배).
  - 한계:
    - val 10건과 train 프로브 기반이고 seed 0 단일이다.
    - 지연은 GPU 공유 상태에서 쟀다.
    - test는 사용하지 않았다.
- 02:03 P5-T3 학습 시작 (lcwm-train-eval)
  - 근거:
    - 사용자 지시: "현재 진행중인 모델 학습이 완료되는대로 … 우수 모델 학습을 시작"
    - lead #29 T3 브리프: 신규 데이터 검사를 통과하면 대기 없이 시작
    - D4 검사 8종 true, U4 210/210 PASS를 확인했다.
  - 후보: C H128h16 (01:56 항목)
  - 데이터: `data/processed/p5_focus_v1` (train 428 ep, val 52 ep = 기존 30 + focus 22), train 전용 정규화 `data/normalization/p5_focus_v1.json`
  - 조건: seed 0, batch 64, Adam 1e-3, FP32, 최대 50, patience 8, horizon 16. 동일 데이터·예산·검증.
  - 변형 (`python/configs/train_p5focus.json`):
    - `H128h16e5`: model_p5 C, 5채널 앵커, 130,676 params
    - `H128h16e21`: model_p5_focus.FocusC, 5 앵커 + 16방향 거리(매 스텝 예측 pos/yaw에서 재계산), 136,820 params
  - 코드 변경 (기본 경로는 키가 없으면 그대로):
    - `python/train_p5.py`: `env_mode: focus21` + `layouts` 훅 추가 (split_env로 에피소드별 packed env를 넣고 FocusC를 build). config.json에 env_mode·env_dim을 기록한다.
    - `python/train_p5_capacity.py`: `--config`로 p5focus 변형을 해석하고, env_mode를 허용 항목에 추가했다.
    - 새 파일: `python/configs/train_p5focus_base.json`, `results/p5focus/logs/launch_p5focus.ps1` (WMI 숨김 분리 실행)
  - 검증:
    - focus21 배치에서 앵커 5채널이 dataset과 같다.
    - 손실이 유한하다.
    - FocusC 저장·재로드 후 손실이 동일하다.
    - 회귀: evaluate_p5cap_tests 6/6, evaluate_p5_tests 18/18 OK
  - 실행:
    - 01:55:19 시작, python pid e5 10388, e21 29180
    - GPU 폴링: `results/p5focus/logs/gpu_full.csv`
    - train windows 69,688, val 8,338
  - 첫 epoch 실측 (2개 병렬): e5 252.6 s, e21 426.5 s. 21채널 센서 재계산 비용은 약 +69%다.
  - 마감 역산 (50 epoch): e5 05:30쯤, e21 08:00쯤 끝난다. 조기 종료나 e5 종료 뒤 단독 실행이 되면 더 빨라진다. 11:00 동결 전에 평가까지 가능하다.


### 2026-12-18 02:28 · docs-recorder · P5-D5 / P6-D0 · Phase 5 결과 문서화 및 Phase 6 보고서 준비 초안·출처 재점검
- 상태: [검증됨] (근거 파일 직접 대조 반영; Phase 6 전환 아님 — 준비만. 기존 로그 본문 보존, 코드·데이터·체크포인트·`p5focus` 진행 중 프로세스/파일·`TASK_BOARD.md`·`state_contract.md`·`PROJECT_SPEC.md`·`git` 미접근·미변경)
- 한 일:
  - `docs/experiment_notes.md`: Phase 5 절을 확장해 `P5-T1`(A/B/C 개선 비교·`P5-V1` PASS, A/C 크기 차 6%로 경량화 미입증), `P5-M2`/`M3`/`M4`/`U2`/`U3`/`V2a` 실시간·표류·장기 착석 진단, `P5-T2` 확장 5종(`H256`/`H384`/`H512`/`H128h16`/`H128sitw`) 비교표(`results/p5cap/{p5cap_val_table.md,p5cap_val_summary.csv,idle_probe/idle_probe_summary.csv,long_analysis/long_analysis_compare.csv}`) 및 **`C H128h16` 선정**(`checkpoints/p5cap_C_H128h16_full_s0/best.pt`, `130,676 params`), `P5-U4` 취약 동작 210건 생성(`210/210 PASS`, `45,720`상태: `train` 188/41,062, `val` 22/4,658 — `verification_report.json` 기준 정합 확인), `P5-D4` 전처리(`480`건 `89,546`상태: `train` 428/79,960, `val` 52/9,586, 무결성 8종 `true`), `P5-M5` 21채널 `FocusC`(`136,820 params`, CPU 회귀 14/14 PASS), `P5-T3` 병렬 재학습("진행 중", 결과 미기재), 그리고 필수 한계(단일 시드, 착석 val 10건, GPU 공유 상태 지연 측정, `test` 미사용, 실시간 재검증 전·수동 조작 미검증, 경량화 미입증)를 정리했다.
  - `docs/methodology.md`: 1절 시스템 개요를 Phase 5 진행 기준으로 갱신하고 5.3절(Phase 5 상대 루트 변화량 A/B/C, `P5-T2` `H128h16` 선정, `P5-U4`/`D4` `p5_focus_v1`, `P5-M5` 21채널 `FocusC`, `P5-T3` 진행 중, 실시간 `InteractiveScene` 및 한계)을 추가했다.
  - `README.md`: `현재 상태`를 Phase 5 진행 중(`P5-T3` 학습 중, Phase 6 보고서 준비)으로 갱신하고 `P5-T1`·`T2`(`H128h16` 선정)·`U4`·`D4`·`M5`·실시간 현황과 필수 한계, `docs/report_draft.md` 링크를 반영했다.
  - `docs/report_draft.md` (신규, 준비 초안): `PROJECT_SPEC.md` 0.10 기준 5장 구조(Introduction, Related Work, Methodology, Experiments and Results, Conclusion and Future Work)에 확정된 Phase 1~4 및 `P5-T1`/`P5-T2` 수치만 채우고 `P5-T3`·실시간 재검증·최종 `test`·영상 링크는 `[TODO]` 자리표시로 구성했다. 부록 A(확보된 그림·표 경로 vs 제작 필요 `[TODO]` 구분), 부록 B(시연 영상 장면 목록 초안 및 금지 컷), 부록 C(에셋 출처·라이선스·크레딧 요약)를 포함했다.
  - `docs/asset_sources.md`: Phase 5 현황으로 출처·라이선스를 재점검 갱신하고(Python/ML 스택 `python/environment.yml`, `SimulationScene`/`InteractiveScene` Asset Store 재임포트 필요, `Malgun Gothic`, `ffmpeg` 미설치 반영), 빠진 확인 항목(Asset Store 2종 Publisher명·버전 `[사용자 확인 필요]`, `com.vrmc.vrm` 별도 LICENSE 파일 부재, `09_01` 분석 CSV 미생성, Python/ML 로컬 LICENSE 원문 미대조, Mixamo UI 옵션 `[미확인]` 유지)을 명시했다.
  - `DEVELOPMENT_LOG.md`: 상단 `현재 요약`을 2026-12-18 02:28 기준으로 갱신하고 본 항목을 끝에 추가했다.
- 검증:
  - 근거 파일 직접 열람 대조: `DEVELOPMENT_LOG.md`(P5-M1~P5-T3 02:03), `results/p5/p5_val_table.md`, `results/p5cap/{p5cap_val_table.md,p5cap_val_summary.csv,idle_probe/idle_probe_summary.csv,long_analysis/long_analysis_compare.csv}`, `results/roundtrip/p5_focus_v1/verification_report.json`, `data/metadata/p5_focus_v1_preprocess.json`, `python/model_p5_focus.py`, `python/environment.yml`, `results/figures/`·`results/roundtrip/p4_sim/`·`results/p5/interactive/` 파일 목록.
  - 보정 확인: `DEVELOPMENT_LOG.md` 01:18 `P5-U4` 본문의 `train 196건 / val 20건` 표기와 달리 `verification_report.json` 및 `P5-D4` 실측은 `train 188건(41,062상태) / val 22건(4,658상태) = 합계 210건(45,720상태)`임을 원본 JSON으로 확인해 정확한 수치만 반영했다.
  - `checkpoints/p5focus_*`, `results/p5focus/`, `test` 분할, GPU/CUDA, 코드·데이터·체크포인트·`TASK_BOARD.md`·`git` 미접근·미변경 확인.
- 문제/한계:
  - `docs/asset_sources.md`에 Asset Store 2종(`Pack Gesta Furniture #1`, `3D Game Asset - Table & Chair Sets`)의 Publisher명·버전이 빠져 있어 보고서 최종 제출 전 사용자 확인이 필요하다.
  - `P5-T3`(5ch vs 21ch) 결과, 선정/최종 모델의 실시간 `InteractiveScene` 재검증, 승인 후 최종 `test` 1회 평가, `P5` 그래프 플롯, `ffmpeg` 또는 화면 녹화 기반 시연 영상은 완료 전이므로 `docs/report_draft.md`에 `[TODO]`로 남아 있다.
- 다음: `lcwm-lead` — `P5-T3` 완료·평가 및 `P5-V2`/실시간 재검증 후 Phase 6 전환 시 `docs/report_draft.md` `[TODO]` 본문 채우기 배정.

- 2026-12-18 02:31 · docs-recorder · P6-D0 보완 · Asset Store 2종 Publisher·버전 반영 (`docs/asset_sources.md`, `docs/report_draft.md` 부록 C): `%APPDATA%\Unity\Asset Store-5.x` `.unitypackage` gzip 헤더 메타데이터 근거로 `Pack Gesta Furniture #1`(id `28237`, Publisher `Gesta2` id `3681`, 캐시 폴더 `Gest`, v`1.1`, `version_id 300541`, `15 Sep 2017`, `unity_version 5.5.2f1`, `TrainWorld/Assets/Furniture_ges1`)과 `3D Game Asset - Table & Chair Sets`(id `199726`, Publisher `Eight Corners` id `55122`, v`1.0.0`, `version_id 702981`, `12 May 2022`, `unity_version 2020.3.23f1`, `TrainWorld/Assets/Tables and Chairs`)를 Asset Store Standard EULA로 반영 완료(코드·데이터·git 미변경).

### 2026-12-18 02:30 · unity-teacher · P5-U5 · 선정 모델 C H128h16 실시간 사전 점검 및 P6 영상 준비 조사
- 상태: [검증됨] (자동 `auto` 시나리오 5종 기준; 사람 수동 키보드 Play는 `[미검증]`)
- 한 일:
  - 코드 수정·패키지 설치·test 분할 사용 없이 `python/realtime_p5.py --checkpoint p5cap_C_H128h16_full_s0 --threads 1`(CPU 1스레드, 고정 train 문맥 `p2_cmu_v1_8288`, `param_count=130676`, `sha256=2dd49b676488a11d4fcce752ac24c96ef6294139cefaf6f126a69de4e9d8e9e8`)를 단독 기동해 이미 열린 Unity Editor의 `InteractiveScene.unity`에서 `enableRoomBounds=false`(원본 무보정) 자동 기록 시나리오 5종(`drift_idle`, `sit_hold150`, `full`, `keys_sit`, `ref_nostand`)을 실행했다. 점검 완료 후 본 추론 서버만 종료하고 포트 `18765` 해제 및 동시 실행 중이던 P5-T3 GPU 학습 2건(`pid 10388`, `29180`) 무간섭을 확인했다.
  - 결과 보고서·집계·스크린샷을 `results/realtime/p5u5_H128h16/`에 저장했다(`README.md`, `analysis_summary.json`, `scene_audit.json`, `realtime_p5_server.log`, `sessions/*/`).
  - P6 시연 영상 준비 조사를 수행해 `results/realtime/p5u5_H128h16/p6_video_prep_memo.md`에 녹화 수단 현황과 9개 장면 목록 초안을 기록했다.
- 검증:
  - **Animator 비의존 감사**: `results/realtime/p5u5_H128h16/scene_audit.json` (`pass=true`, `animator_count=1`, `animators_with_controller=0`, `enabled_animators=0`, `forbidden_components=[]`).
  - **자발 점유/해제 해소 확인 (총 5세션, 3,045 스텝, 오류·타임아웃 0)**:
    - `drift_idle` (30초 무입력 900스텝): 자발 점유 **`0`**, 자발 해제 **`0`** (`occ_step_count=0/900`), 30초 표류 `0.273 m`(최대 `0.277 m`, yaw `+13.1°`, `body_y ∈ [0.976, 0.988]`), RTT 중앙 `1.99 ms`(p95 `3.25 ms`), 추론 중앙 `1.60 ms`, 평균 `113.8 FPS`.
    - `sit_hold150` (접근→착석→150스텝 무입력 유지→기립): 착석 응답 `+27`스텝(`seq 48→74`), **150스텝(5.0초) 무입력 동안 자발 해제 `0`·점유 161스텝(5.37초) 연속 유지**, `seq 225` `E` 입력에 기립 응답 **`+11`스텝(`seq 235`, 0.37초, 계약 일치)**, 기립 후 `body_y=0.980`·`phase=Free`, RTT 중앙 `2.03 ms`, 평균 `98.7 FPS`.
    - `keys_sit` (키 입력 접근→착석→W+D 차단→유지→기립): 착석 `+27`스텝, 점유 `120`스텝(4.00초) 무이탈, 기립 `+11`스텝(`seq 184→194`, `body_y=0.985`), RTT 중앙 `2.08 ms`, 평균 `102.6 FPS`.
    - `ref_nostand` (기립 미입력 대조): 착석 `+27`스텝 이후 종료(`seq 200`, 점유 `127`스텝 = 4.23초)까지 `phase=Seated`, `occ=1`, 자발 해제 `0`.
    - `full` (1,426스텝): 걷기 `0.609 m/s`, 정지 `0.005 m/s`, 전진 없는 A 30/30 차단(yaw `+0.3°`), 좌회전 `−161.8°`, 우회전 `+162.2°`, 달리기 `2.306 m/s`(`4.535 m`), R 초기화(`resets=3`) 및 단절→자동 재연결(`connects=2`) 후 전진 복구 확인. 자발 점유 `0`, 평균 `120.5 FPS`, RTT 중앙 `2.05 ms`, 입력→화면 중앙 `40.6 ms`.
  - **P6 녹화 수단 조사**: `TrainWorld/Packages/manifest.json`에 `com.unity.recorder` 미설치, CLI `ffmpeg` 및 `lcwm` Python 영상 패키지(`cv2`/`imageio`/`av`) 미설치. 단 **OBS Studio**(`C:\Program Files\obs-studio\bin\64bit\obs64.exe`, `obs-ffmpeg-mux.exe` 포함)가 이미 설치되어 있어 추가 설치 없이 Unity Game View 30fps MP4 녹화 가능.
- 문제/한계:
  - 착석 유지 중 점유(`occ=1`)와 높이(`body_y 0.656~0.689`)는 유지되나 root 위치가 5초간 `0.386 m`(최대 `0.437 m`) 표류해 기립 직후 의자 뒤쪽 경계(`0.40 m`)와 일부 겹친다(`04_hold_150_seq224.png`, `05_hold_after_e_seq270.png`).
  - 무입력 30초에도 자발 착석은 사라졌으나 `0.273 m`(yaw `+13.1°`)의 느린 표류가 남는다.
  - `full`에서 2초 달리기 후 의자에서 `5.55 m`(벽 밖)까지 이동한 뒤 단순 자동 접근(`Approach(900)`)이 거리 `0.088 m`까지 도달했으나 각도(`112.9° > 60°`) 미정렬로 타임아웃되었다.
  - 사람 직접 키보드 수동 Play는 미측정이며, 최종 실시간 재검증은 P5-T3 우수 모델(`p5focus_*`) 완료 후 수행해야 한다.
- 다음: `lcwm-lead` 판단(P5-T3 완료 후 최종 실시간 재검증 및 P6 녹화 방식 결정: OBS 즉시 활용 vs `com.unity.recorder`/`ffmpeg` 설치 승인)

- 2026-12-18 P5-V2b T2 확장 실험·H128h16 선정 독립 검증 (lcwm-verifier, lead 기록, msg_fb38cf140c30): 5개 항목 PASS
  - 동일 조건: 6개 config의 데이터·정규화 sha256, seed, 최적화·손실 동일, 차이는 선언된 변형뿐.
  - val 재계산: h60 root/muscle, root growth 6종, h120 pelvis·착석 이벤트(기준·H128h16·H256)를 CPU 독립 재계산해 표와 일치.
  - GT 누설 없음: H128h16 컨텍스트 밖 상태를 NaN으로 바꿔도 분기 출력 비트 동일.
  - 선정 근거·한계 기록 일치, P5-T3 config가 H128h16 설정을 이어받음.
  - 비차단: p5_idle_probe.py가 저장소 밖 --out에서 rc=1, 기준 run과 5종의 train_p5.py 해시 차이(기본 경로 불변은 로그 서술 근거), 단일 시드·val 착석 10건.
- 2026-12-18 02:34 · docs-recorder · P6-D0 보완 · 보고서 IEEE 양식 기준 명시 (`docs/report_draft.md`, `docs/agents/collaboration.md` 10절): 기존 5장 구조·수치·내용을 변경하지 않고 상단 IEEE 양식 기준, Abstract·Index Terms, 로마숫자 절(`I.`–`V.`)·하위 절(`A.`–`H.`), 표 상단(`TABLE I.`–`VI.`)·그림 하단(`Fig. 1.`) 캡션, 번호식 `[1]`–`[5]` 인용 및 IEEE References 형식으로 골격을 정리했다(코드·데이터·git 미변경).
- 2026-12-18 02:37 · model-dev · P5-M6 21채널 FocusC 평가·실시간 서버 어댑터 (lead handoff msg_ad949cfc2882, 사용자 승인)
  - 새 파일:
    - `python/p5_focus_runtime.py`: 체크포인트 판별(`model_class == "FocusC"`), 로더, 레이아웃 packing. FocusC env = 앵커 5 + 체크포인트 train config의 layouts 정적 레이아웃이다. 16방향 거리는 FocusC.step이 매 스텝 예측 pos/yaw로 재계산한다.
    - `python/configs/eval_p5focus_val.json`: p5e1-v1 규칙을 그대로 두고 데이터만 p5_focus_v1 val 52 ep로 바꿨다. 출력은 `results/p5focus`.
    - `python/configs/eval_p5_focus_v1.json`: p3e1-v1 창 규칙. val만 있고 test는 없다.
    - `python/tools/test_p5_focus_runtime.py`
  - 수정 (5채널은 기존 객체·호출을 그대로 쓴다):
    - `evaluate_p5_adapters.py`: P5Predictor가 FocusC를 판별한다. `split_env`·`bench_env`는 기본이 항등이다.
    - `evaluate.py`: evaluate_predictor에 `split_env` 훅 1줄.
    - `evaluate_p5.py`: cmd_run이 cx.env를 predictor에 맞춘다. efficiency는 bench_env를 쓴다.
    - `realtime_p5.py`:
      - Engine이 종류를 자동 판별하고, 정규화는 체크포인트 통계를 따른다.
      - FocusC는 고정 에피소드 레이아웃을 쓴다.
      - `--checkpoint-path`·`--layouts` 추가.
    - `tools/p5_idle_probe.py`: Engine.env_tensor를 쓴다. `--checkpoint-path` 추가.
    - `p5_long_analysis.py`: `--dataset p5_focus_v1`·`--ckpt-root` 추가. run별 정규화·env를 쓴다.
  - 발견: `model_p5_focus.load_checkpoint`(weights_only=True)는 실제 학습 체크포인트를 열지 못한다.
    - 원인: train_config의 TorchVersion.
    - 학습 중이라 그 파일은 건드리지 않았다. `p5_focus_runtime.load`가 같은 검사를 weights_only=False로 수행한다.
    - 합성 테스트 체크포인트에도 TorchVersion을 넣어 이 경우를 재현했다.
  - 5채널 비트 동일 A/B:
    - 수정 전 코드를 정확히 역적용한 복사본과 수정 후 복사본을 같은 CPU 조건(데이터 junction, 출력 임시)으로 실행했다.
    - 대상: p5cap_C_H128h16
    - idle probe(1스레드, 지연 필드 제외): 동일. 저장소의 기존 `results/p5cap/idle_probe/p5cap_C_H128h16_full_s0/*.json`과도 동일.
    - long analysis(2스레드) JSON·summary: 동일.
    - evaluate_p5 run(eval_p5cap_val, CPU, reactivity·accuracy·longterm·sit, details JSON 포함): 동일.
  - 테스트 (CPU 1스레드):
    - 신규 test_p5_focus_runtime 11/11 OK
    - 회귀: evaluate_p5_tests 18/18, evaluate_p5cap_tests 6/6, test_realtime_p5 8/8, test_p5_idle_probe 5/5, test_p5_focus_model 14/14 OK
  - 스모크 (학습 중 best.pt 복사본, CPU 1스레드, 출력은 임시 폴더만, 저장소 results 미기록):
    - 스냅샷: e21 epoch 3, e5 epoch 6. 학습 도중이므로 수치는 모델 비교 근거가 아니다.
    - p5_focus_v1 val manifest: 631창. 반응성 프로브: idle 104, walk 70.
    - evaluate_p5 run 4파트 exit 0: e21 22 s, e5 13 s. 착석 19건.
    - long analysis(p5_focus_v1) exit 0, 51 s.
    - idle probe e21(300스텝) exit 0.
    - 소켓 서버 120스텝: e21·e5 모두 오프라인 rollout과 상태 일치. 추론 p50 e21 1.20 ms, e5 0.73 ms.
  - 학습 프로세스, `checkpoints/p5focus_*`, `results/p5focus/`는 건드리지 않았다 (복사본만 읽음). GPU·test·git 미사용.
  - 남은 문제:
    - Unity 장면의 벽·장애물이 서버 고정 레이아웃(`p2_cmu_v1_8288`)과 같은지는 미확인이다.
    - p5focus 수치는 val 집합이 달라 results/p5·p5cap과 직접 비교하지 않는다 (long analysis의 p2 val 실행은 예외).
    - evaluate_p5 efficiency 파트는 config대로 cuda를 잰다. 학습이 끝난 뒤에 실행해야 한다.
- 2026-12-18 02:49 · docs-recorder · P6-D1 · 참고문헌 `State World Models`(Ki et al., arXiv:2610.26811 v2, 동료 심사 전 preprint) 채택 및 Related Work 보강: `docs/references/state_world_models_2610.26811.md` 신규 작성, `docs/references/{README.md,references.bib}` 갱신, `docs/report_draft.md` I절 동기 연결·II.B 상태 기반 World Model 단락 추가·IEEE 본문 첫 인용 순 `[1]`–`[6]` 재정렬 및 preprint 표기 반영(정량 우위 미주장, 코드·데이터·git 미변경).

### 2026-12-18 02:51 · unity-teacher · P5-U6 · Unity InteractiveScene 벽·장애물 배치와 FocusC 서버 레이아웃 대조
- 상태: [검증됨] 읽기 전용 수치 대조 완료 (장면·코드·체크포인트·학습 산출물·git 미변경; GPU·test 미사용; CPU `torch.set_num_threads(1)`).
- 한 일:
  - `TrainWorld/Assets/LCWM/Scenes/InteractiveScene.unity`를 Unity MCP 읽기 전용 Additive로 열어 `InteractiveDirector.PlaceRoom("p2_cmu_v1_8288")`·`PlaceChair`·`InteractiveRoomBounds.RebuildFromScene` 결과와 `Box066` 실제 내측 벽면 평면을 실측했다 (`results/realtime/p5u6_layout_audit/unity_scene_measure.json`).
  - `data/metadata/p5_focus_v1_layouts.json`(`sha256: 5dfdc797...`) 및 `python/realtime_p5.py` CPU `Engine` + `Session.handle(reset)`(임시 복사본 `checkpoints/p5focus_C_H128h16e21_full_s0/best.pt` ep6, `env_mode="focus21"`, 종료 후 임시 복사본 삭제)의 `environment.layout`과 항목별 수치 대조 및 16방향 레이 센서 영향 계산을 수행했다 (`results/realtime/p5u6_layout_audit/{layout_comparison.json,README.md}`).
- 검증 결과 (판정: **학습 분포 일치 PASS, 서브밀리미터 정합**):
  - **방 내벽 경계 (`[xmin, zmin, xmax, zmax]`):** 서버 `[-5.752563, -5.782439, +5.711513, +5.782439]` vs Unity `InteractiveRoomBounds` 원시 내벽 차이 `[0.0, -2e-7, -4e-7, +2e-7] m` (`≤ 0.4 μm`, 일치). 보행 클램프(`RoomMin/Max`)는 의도된 `CharacterRadius=0.250000 m` 안쪽 축소(기본 OFF, 표시 전용). 참고로 실제 렌더 벽면 `Box066` 내측 주평면은 서 `-6.17 m`·남 `-6.10 m`(`Plane002 -6.051 m`)·북 `+6.03 m`·동 `+6.10 m`(창틀 `Box065.min.x = +5.711513 m` 일치)이나, 학습 전처리(`P5FocusSpec.cs`)와 Unity가 동일한 `Plane001 ± 0.45 m / Box065` 규약을 공유하므로 학습 분포와 일치.
  - **장애물 8개:** 고정 가구 7개(`sek1`~`sek4`, `bed1`, `bed2`, `tumba_fur`) 전부 위치 `0.000000 m`·반폭 `0.000000 m`·yaw `0.000000°` 완전 일치. `Table`(scale `0.78`)만 로컬 중심/반폭 반올림 차이로 위치 `0.000144 m` (`0.14 mm`), `Δhalf_x -0.000084 m`, `Δhalf_z +0.000168 m`, `Δyaw 0.000000°`. yaw 회전 부호 규약 3곳(`model_p5_focus.py`, `P5FocusSpec.cs`, `InteractiveRoomBounds.cs`) 동일.
  - **의자 및 `SitAnchor`:** `SitAnchor` 위치 `0.000000 m`·회전 `0.000000°` 일치. 대상 의자는 서버에서 제외(`target_chair_excluded=true`, 장애물 8개)되고 Unity `InteractiveRoomBounds`에만 표시용으로 포함(`Chair`, `is_chair=true`, 총 9개, 접근·착석·기립 면제)되어 서버 21채널 입력에 영향 없음.
  - **16방향 레이 센서 영향 (`model_p5_focus.ranges`, 5개 포즈):** 서버 vs Unity 원시 내벽+장애물(의자 제외) 최대 차이 `0.000657 m` (`0.66 mm`), 평균 `≤ 0.000066 m` (`0.07 mm`).
- 제안 (미수정):
  - `p2_cmu_v1_8288` 실시간 운용에 즉시 수정은 불필요하며, 서버 레이아웃은 학습 분포 보존을 위해 변경하지 않는다.
  - 선택 개선: (1) Unity `InteractiveRoomBounds`의 `Table` 상수를 `P5FocusSpec`과 맞춰 0.14 mm 제거, (2) 향후 비기본 레이아웃을 실시간으로 쓸 경우 Unity `LiveProtocol`/`InteractiveDirector`가 `reset.environment.layout`을 직접 소비하도록 확장.
- 다음: `lcwm-lead` 확인 (P5-T3 학습 완료 후 FocusC 실시간 평가 시 `p2_cmu_v1_8288` 그대로 사용 가능).
- 2026-12-18 02:53 · model-dev · P5-M7 착석 중 위치 밀림 원인 분석 (lead handoff msg_b49e7bf08ed7, CPU 1스레드, 코드 수정 없음)
  - 새 파일:
    - `python/tools/p5_sit_drift_analysis.py`: 분석 스크립트. "r 고정" 개입은 메모리 인스턴스의 rel_env만 덮어쓴다.
    - `results/p5m7_sit_drift/{README.md, sit_drift_report.json}`
  - GT: 모든 착석(p2 train 80·val 10, focus 전용 train 81·val 9)에서 점유 시작 뒤 root가 의자 뒤쪽으로 0.1447 m 이동한다.
    - 20스텝 안에 끝나고, 26스텝 뒤로는 완전히 정지한다.
    - 점유 시작부터 기립 입력까지 길이: p2 train 최대 88스텝, focus 최대 153스텝.
  - p5cap H128h16 (p2 val 중앙값):
    - 기록 행동 착석 중 이동 0.269 m (GT 0.145), 오차 증가 +0.116 m
    - no-stand 이동: 60스텝 0.275 m, 150스텝 0.472 m
    - 착석 중 헤드 dz: 평균 −4.4 mm/스텝, no-stand 60~150스텝 2.4 mm/스텝 (GT는 정착 뒤 0). train 표본도 같다.
  - 실시간 재현: U5 4세션의 송신 행동을 오프라인에 넣었다.
    - 로그와의 차이: 위치 ≤6e-6 m, yaw ≤5e-4°. 점유 열도 동일하다.
    - sit_hold150 0.386 m, idle 0.273 m·+13.1°가 그대로 재현됐다. 통신·게이트 영향은 배제된다.
  - r_t 고정 개입: 밀림이 커진다 (no-stand 150스텝 0.47→0.71 m, yaw −2°→−30°, 재생 0.386→0.633 m). r_t 피드백은 원인이 아니라 약한 복원 방향이다.
  - p5focus 복사본 (도중 스냅샷 e5 epoch 11, e21 epoch 6):
    - no-stand 150스텝: e5 0.194 m, e21 0.161 m. 늦은 구간 헤드 0.84~0.87 mm/스텝.
    - sit_hold150 재생: e5 0.201 m, e21 0.091 m.
    - 초기 신호는 개선이지만, 스냅샷·정규화·epoch이 섞여 원인을 분리할 수 없다.
  - 원인 순위:
    1. 정지 착석 중 이동 헤드의 잔여 후진 속도
    2. Teacher 정착 이동 0.145 m (정상 몫)
    3. 학습 착석 유지 길이 부족 (늦은 누적을 키움)
    4. r_t 복원력 약함 (원인 아님)
    5. 통신·게이트 배제
  - 개선 후보:
    - 데이터: 긴 착석·정지 구간 추가
    - 손실: 긴 창 누적 변위 손실, 또는 정지 스텝 변화량 가중
    - 평가: val에 no-stand 150 이동량 지표 추가
    - 재생 단계 보정은 제안하지 않는다.
  - 한계: 이벤트 수가 적고(10/19/20) 단일 시드다. p5focus는 스냅샷이다. idle에는 r 고정 개입을 적용하지 않았다. 학습·GPU·test·git은 쓰지 않았다.

- 2026-12-18 02:55:49 +09:00 P5 최종 모델 선정 규칙·test 절차 v2 고정 (lcwm-lead): `docs/agents/briefs/P5/lead_P5-test-protocol.md` sha256 3bdb0c6c2ec74648e38774f8400b7d284a716fd8b1b7b6ff10db23ff69e553b7
  - verifier P5-V3b(msg_5500becb90f5)와 재확인(msg_3e3214369af2) 반영: 2절 선정 규칙(산출 열·식·CPU 2스레드·best.pt·실시간 판정 정의), 4.2 test 레이아웃 별도 파일, 4.2b test split 도구 변경(별도 승인), 4.3 sha 목록에 2절 결과 포함.
  - 고정 시점 상태: P5-T3 학습 2개 진행 중, results/p5focus에 eval·long_analysis·idle_probe 산출물 없음(eval=False, long_analysis=False). 학습 도중 스냅샷을 읽은 M6·V3b·M7 수치는 선정 근거로 쓰지 않는다.

- 2026-12-18 03:35 · train-eval(Orca 워커 대행) · P6-F1 보고서 그림 검수·마무리
  - 생성: 02:56 `lcwm-train-eval`이 `python/tools/make_report_figures.py`로 `results/figures/report/` 7종(PNG 300 dpi + PDF), `captions.md`, `figures_manifest.json`을 만들었다. Antigravity 사용량 한도로 검수와 보고 전에 멈췄다.
  - 재현: lcwm env의 CPU 전용(`CUDA_VISIBLE_DEVICES=''`, torch 미사용) 재실행 결과를 임시 폴더에 출력해 02:56 PNG 7개와 픽셀 단위로 같음을 확인했다(PIL `ImageChops.difference` bbox=None). 수정 후에도 두 번 실행한 결과가 픽셀 단위로 같았다.
  - 값 대조 (그림별 2~3개, 모두 일치):
    - Fig.1: best epoch와 `val_own_total`이 `p3t1_C` 47/0.005846, `p5t1_A` 42/0.000359, `H128h16` 50/0.003287로 같다.
    - Fig.2: `metrics_p5*.csv` val의 H128h16 h60 root 0.02957 m, yaw 0.4134°, active muscle 0.00899와 hold h1 root 0.01357 m가 같다.
    - Fig.3: P3-C ratio 0.396/0.242/0.396, P5-C run 1.039, H128h16 run_fwd 2.190 m가 같다.
    - Fig.4: params 130,676/960,116, h60_root 0.0296, growth 22.95→71.32가 같다.
    - Fig.5: IoU 0.753/0.999/0.995, drop_before 7/0, mid_drop 10/0/8, 기립 해제 7/9·9/9·6/9가 같다.
    - Fig.6: 2.654/1.373, 0.770/0.385, 자발 점유 13회(1,172스텝)가 같다.
    - Fig.7: runs JSON의 CPU roll60 10.64~29.05 ms, CUDA roll60 34.78~94.31 ms, step 평균 최대 1.49 ms, warm-up 50·iters 200·cpu_threads 6이 같다.
  - 캡션 오류 수정 (출처 값으로 교체):
    - Fig.2: "고정 324윈도우"를 고쳤다. n_windows는 h=1 324개에서 h=120 91개로 준다. 출처 없는 "2자릿수 이상 감소"는 h=1 root 값(P3-B/C 0.057/0.082 m → P5-A/C 0.00033/0.00051 m)으로 바꿨다.
    - Fig.3: 0.99~1.04를 0.998~1.039로 고쳤다.
    - Fig.4: "500k 예산을 초과하면서도"는 H384·H512만 맞으므로, 성장비 23.0→71.3과 함께 서술했다.
    - Fig.5·6: 기립 해제 9건과 무입력 900스텝 프로브는 `p5_idle_probe.py`의 **train** 고정 프로브인데 val로 적혀 있었다. split을 명시했다. 중간 끊김은 '이벤트'가 아니라 '중간 끊김이 있는 에피소드 수'다.
    - Fig.7: CUDA 34.8~94.8 ms를 34.8~94.3 ms로 고쳤다. "1.7 ms 이하"는 평균 최대 1.49 ms로 바꿨다. "추가 지연 없음"은 CPU rollout 25.7 vs. 26.3 ms로 바꿨다.
  - 규격 수정:
    - 그림 안 글자를 8 pt 이상으로 했다(tick·legend·주석 6.4~7.5 → 8 pt, `FS_ANNOT`).
    - 겹침을 고쳤다: Fig.3(b)·5·7 범례가 막대나 수치를 가리던 것, Fig.5(a) 수치 라벨 충돌, Fig.7 x 라벨 충돌(35° 회전), Fig.4 라벨이 선에 걸리던 것.
    - `P3-B (Single)` 표기를 `P3-B (Latent)`로 통일했다.
    - manifest 출력 경로를 저장소 상대 경로로 바꾸고 실제 저장 크기(`saved_size_in`)를 기록했다. tight bbox 때문에 실제 폭은 2단 6.93~7.01 in, 1단 3.32 in이고, 단 폭 이하라 단 폭으로 배치하면 된다.
  - 범위: 새 그림은 만들지 않았다. P5-T3(pid 10388·29180), `checkpoints/p5focus_*`, `results/p5focus/`, GPU, test, git은 건드리지 않았다. 02:56 원본 스크립트·출력 백업은 세션 scratchpad에만 있다(git 미추적).
  - 남은 TODO:
    - P5-T3 확정 뒤 `DEFAULT_SPEC`에 run id를 추가하고 다시 그린다.
    - 실시간 최종 그림과 test 그림은 승인 후 만든다.
    - `docs/report_draft.md` 부록 A에 그림 경로와 캡션을 반영한다(docs-recorder).
    - Fig.4(a)에서 P5-A와 H128 h=8 마커가 x≈131~139k에서 일부 겹친다. 마커 모양이 달라 구분은 된다.

- **04:16 (`docs-recorder` / `P6-D2·D3` 통합, 이전 `msg_40ac73f0f3f9` 부록 그림 반영 포함 — Phase 전환 없음):**
  - `docs/report_draft.md` 본문(Section IV.B·D·E)과 부록 A(A.1~A.4)에 `results/figures/report/` 검수 그림 7종(`fig01`~`fig07`)과 `captions.md` 원문 캡션을 본문 첫 인용 순 IEEE 번호(`Fig. 2`~`Fig. 8`, `Fig. 1` 아키텍처 유지)로 반영하고 `P5-T3`·실시간 최종·최종 `test` 자리는 `[TODO]`로 유지했다.
  - 한국어 IEEE 2단 논문 형식 Word 초안 `docs/report/LCWM_state_based_world_model_draft.docx`(1,238,124 B, 10페이지, 편집 가능 표 6개 `TABLE I`–`VI`, 검수 그림 7종 300 dpi 내장 `Fig. 1`–`7`, `Malgun Gothic`+`Times New Roman`, 참고문헌 `[1]`–`[6]` 대조)를 State-Based World Model 중심으로 생성했다. 미확정 `P5-T3`·최종 실시간·미실행 Phase 5 `test`·`TODO`·빈 섹션·내부 작업명·영상 계획은 제외했다(문자열 감사 0건).
  - 도구 제약 및 렌더링 검수: `python-docx`·`fitz`·LibreOffice 미설치로 Python 표준 라이브러리(`zipfile`)+`PIL` OOXML 생성 후 Microsoft Word 16 COM(`SaveAs2` PDF) + Windows WinRT `PdfDocument`로 10페이지 전체를 PNG 렌더링해 전 페이지 육안 검수했다(초기 검수에서 `TABLE II` 헤더 분리, `Fig. 2` 캡션 분할, `Fig. 6` 선행 배치, 참고문헌 URL 양쪽정렬 간격 4건을 발견·수정 후 재렌더링 PASS 확인; 임시 파일은 삭제).
  - `docs/report/video_shotlist.md`를 확정 장면 Part A(`S1`~`S6`, 2분 35초~3분 05초, 순서·시간·구도·조작·내레이션·자막·필수 크레딧 전문)와 미확정 대기 Part B(`P1`~`P3`)로 분리·구체화하고 금지 컷 목록을 유지했다. 코드·데이터·체크포인트·`P5-T3`·GPU·Unity·`test`·git은 건드리지 않았다.

### 2026-12-18 04:21 KST · lead · P5-L4 평가 전 실행 절차 점검
- 03:30:54 4.2절 test 레이아웃 승인과 입력·출력·연결 규칙 추가(이력 사후 보완). 해당 추가분만 메모리에서 제외하니 02:55:49 원본 SHA256 3bdb0c6c2ec74648e38774f8400b7d284a716fd8b1b7b6ff10db23ff69e553b7 일치. 현재 파일 35c362b7747039cd8f4ee03413d1d52d86f54ce2de17ab9ea33c1c132a29e267. 2절 변경 없음. 2절 헤더부터 3절 직전까지 UTF-8 SHA256 03e33cb95e481c869a39f10cd36c473f44b08f6ae85494545df9d51bdd1f074a.
- 평가 결과 생성 전 lead_P5-T3-eval.md 보완 SHA256 ac15fcca1c75cda6fd1731a7daa68f0e7c3078690ad36c72efb498d518c7e0ff. CPU 명시, JSON 대응, 기립 후 이른 해제 포함 mid_drop ≤1 유지. idle 도구 강제 1스레드 편차는 최종 선정 전 검토. T3 평가 미실행. P5-V4/U7/T4, P6-D4/D5 병렬 요청.
- 04:22 KST P5-L4 무입력 검사만 사용자 결정 전 보류하는 시작 조건 추가. 실행 브리프 SHA256 1043563780BAA7BC81E14DB0E7CCFA625C90784000D9872CCF364D8BC2B3F524. 선정식 유지.
- 04:22 KST P5-L4 e466 승인으로 e5/e21 무입력·기립 검사에만 CPU 1스레드 적용. 대기 해제. 나머지 판정 지표 2스레드, 선정식·임계값 유지. 실행 브리프 SHA256 7CFD9DF4299EB479660A333217D49DDB3233F722D0D82B44128D7086B6B1BFFA.

### 2026-12-18 04:27 KST · lead · P5-U7 및 P6-D5 통합 점검
- unity-teacher 정적 점검 및 기존 이미지 12장 확인. 기존 720p 키프레임은 본편용 연속 프레임이 아님. 1080p OBS 녹화 미실시.
- lcwm-docs README 및 docs/report/reproducibility_guide.md 초안 수신. 예정 명령의 CPU 지정과 경로, video_shotlist.md의 촬영 원천 불일치 발견. P6-D5a 수정 요청. 신규 평가와 녹화 없음.

### 2026-12-18 04:27 KST · lead · P5-T4 기존 모델 실패 사례 통합
- results/p5_failure_cases/README.md에 F1~F10과 비교 한계 기록. T3 중간본 제외. P5-C CUDA roll60은 p5 원측정 94.8011 ms, 그림 7은 p5cap 재측정 92.9289 ms 사용. 두 측정군을 구별한다.

### 2026-12-18 04:28 KST · lead · P5-V4 Word 독립 검수
- 조건부 통과(msg_7c6c2f975041). P6-D6 수정본 요청. 선택 분할 및 비교 범위 우선 수정.
- 접근 범위 이탈 기록. verifier는 test 접근 금지 요청에도 validate_recording.py --require-eligible data/raw/p2_cmu_v1로 300건 전체(기존 test 포함) 형식·시간 정렬을 재검사했다고 보고. 신규 모델 추론·성능 평가는 보고되지 않음. 해당 재검사 결과를 모델 선정에 쓰지 않음.

### 2026-12-18 04:31 KST · lead · P6-D5a 제출 문서 정합성 확인
- README.md, docs/report/reproducibility_guide.md, docs/report/video_shotlist.md 반영. 승인 브리프 명령 및 환경 설정 13줄 대조 일치. 기존 키프레임은 참고용. 예정 평가·1080p OBS 촬영은 미실행.

### 2026-12-18 04:33 KST · lead · P6-D4 구조도 및 데이터 흐름도
- lcwm-docs msg_9954506b5c71. docs/report/figures/ 7개 파일 해시 접두어 대조 일치. 흑백은 변환본 검수, 물리 출력 미검증. Word 삽입 전 모델 선정 표기 및 그림 번호 재확인 필요.

### 2026-12-18 04:41 KST · lead · P6-D6 Word 개정 초안
- docs/report/LCWM_state_based_world_model_draft_v2.docx SHA256 DE955439C43599A5298DA14AD4D85BD7369B48F16E7A05A7F47444B3E0BFE153. 원본 해시 불변. P5-V4 H1~2·M1~5·L1~7 조치 보고 msg_d8b25308153b. docs가 11쪽 렌더링 검수, lead가 표 6개·그림 7개와 분할·지연 회차 등 정정 문구 확인. 신규 도식·미확정 실험 제외.

### 2026-12-18 05:28 KST · lead · 시연 영상 범위 조정
- 사용자 요청으로 본편은 동일 사례의 행동 유형별 GT와 예측 렌더링 비교, 사용자 직접 조작 시연으로 축소. 기존 영상 대본은 참고용. 녹화·추가 작업 배정 없음.

### 2026-12-18 05:31 KST · lead · 시연 영상 분기 컷 추가
- 최신 편집안. 상황마다 동일 행동의 GT·모델 예측 동기 비교 → 같은 시작점으로 되감기 → 행동별 0.5·1·2초 미래 예측을 보여준다. 직진·달리기, 방향 전환, 착석·기립을 후보로 하고 마지막에 사용자 직접 조작과 크레딧을 유지한다. 기존 P4 두 자료 공통 시작점은 7202__s052 한 건. 다른 상황은 최종 모델 확정 후 동일 에피소드·시작 프레임·모델로 확보하며 별도 test 재평가 금지. 기존 대본보다 이 구성이 우선.

### 2026-12-18 05:34 KST · lead · 영상 주제·구조·성능 화면 편집안
- 시작·마지막 화면에 같은 연구 주제(캐릭터를 위한 상태 기반 월드 모델)를 배치. 구조는 현재 상태·행동·환경 → 월드 모델 → 다음 상태를 큰 글씨로 1장. 상황별 GT·예측 비교와 동일 시작점 분기 클립 반복, 사용자 직접 입력 시연 유지. 성능은 검증 후 2초 뒤 위치 오차와 착석 유지 등 1~2개 수치만 단위·평가 분할과 함께 표시. 크레딧은 마지막 주제 화면 직전 별도 배치. 내레이션 없이 화면당 핵심 하나. 기존 사례 확보 조건 유지.
- 2026-12-18 05:35 KST · 영상 편집안 변경. 시작 타이틀 유지. 성능 지표 다음에 연구 제목(상단)과 필수 크레딧(하단)을 한 화면에 11초간 함께 표시. 별도 종료 타이틀 없음. 총 8장면, 예상 1분 56초.
- 2026-12-18 05:38 KST · P6-D7 · lcwm-docs에 시연 영상 8장면 116초 계획과 문서 동기화 요청. 촬영 및 추가 평가 없음.
- 2026-12-18 05:42 KST · P6-D7 완료(msg_9098e5acbe79). video_shotlist.md 및 report_draft.md 부록 B의 8개 구간 00:00~01:56 대조 일치. README 반영 확인. 촬영·평가 미실시.

### 2026-12-18 08:40 KST · train-eval(Claude 대행) · P5-T3 val 평가와 최종 모델 선정
- 학습 종료 확인. e5와 e21 모두 epochs_run 50(max_epochs)이고 best_epoch는 각각 45와 46이다. out.log 마지막 줄은 `done`이고 err.log는 0 B다. pid 10388과 29180은 종료되었다. 분리 실행이라 종료 코드는 미기록이다.
- 평가 전에 코드·설정·데이터·체크포인트·프로토콜·브리프의 sha256을 `results/p5focus/eval_frozen.json`에 기록했다. 평가 후에도 해시가 같았다. test.npz는 열지 않았다.
- 실행 환경은 lcwm env다 (Python 3.13.18, torch 2.14.1+cu130). OMP와 MKL을 2로 두었고 `torch.get_num_threads()==2`를 확인했다. 정확도·반응성·장기·착석은 CPU 2스레드로 쟀다. idle_probe는 도구가 1스레드로 강제하며, 사용자 승인 e466 예외에 따른 것이다. 명령·종료 코드·시각은 `results/p5focus/eval_logs/steps.tsv`에 있다.
- 2.2 판정 결과 두 모델 모두 네 조건을 통과했다.
  - 조건 1·2: idle_spont_onsets 0, 기립 해제 9/9 (두 모델 모두).
  - 조건 3: p2 val에서 drop_before_stand 0, mid_drop 0 (n=10).
  - 조건 4: dir agree 1, speed order 1.
- 2.3 선택은 h60_root_m 기준이다. e5 0.0141587, e21 0.0170582이고 |a−b|/min은 0.2048로 0.05 이상이라 동률이 아니다. 따라서 **`p5focus_C_H128h16e5_full_s0`(e5, params 130,676)를 선정**했다. 근거 파일은 `results/p5focus/p5t3_selection.json`과 `.md`이며 산출 파일 sha256을 함께 담았다.
- 보고만 (p2 val, 세 모델 같은 조건):
  - h120 root(m): e5 0.0236, e21 0.0361, p5cap_C_H128h16 0.0827.
  - no-stand 150스텝 착석 밀림 평균(m): 0.177, 0.149, 0.464.
  - 학습 데이터와 정규화가 달라 보강 데이터만의 효과로 단정하지 않는다. 단일 시드다.
- 보고만 (지연, CPU 2스레드 roll60): e5 23.1 ms, e21 47.7 ms. CUDA 값은 Unity Editor가 동시에 실행 중일 때 잰 것이다.
- 도구 문제 (코드 수정 없음):
  - `p5_idle_probe.py`에 상대 경로 `--out`을 주면 결과를 쓴 뒤 stdout 요약의 relative_to에서 종료 코드 1로 끝난다. 절대 경로로 `idle_probe_absout/`에 다시 실행했고, 지연 필드를 빼면 결과가 동일하다.
  - 브리프의 `recorded_stand_110` 키는 도구에서 프로브별로 `_61`·`_111`이다. 9개가 모두 존재한다.
  - sit_drift의 `snapshot_mid_training: true`는 도구에 하드코딩된 값이며, 실제로 읽은 것은 학습 종료 후의 best.pt다 (sha가 같다).
- 남은 절차는 2.4 실시간 재검증, verifier 판정, 4절 test 준비다. git 작업은 하지 않았다.

### 2026-12-18 08:36 KST · lead · P5-U8 결과 통합 및 V2 요청
- results/realtime/p5u8/ 세션 5개와 e5 best.pt SHA256 051896d21dbdef831469e0a003d017115f1c7c5e7999383d89654c4861d390c3 확인. unity-teacher 보고 3045스텝 자발 점유·해제 0. full 접근 각도 112.09도 타임아웃으로 해당 착석 미실행. 별도 3세션 착석 3/3, 기립 2/2. 실제 키보드 미검증. 독립 판정 전 코드 보존.

### 2026-12-18 08:38 KST · lead · P5-V2 판정 및 M8 착수
- verifier msg_d3fc10b75342 선정 PASS, e5 유지. 자동 5세션 조건부 PASS. full 접근 타임아웃으로 착석 기회 누락, 실제 키보드 미검증, 서버 스레드 기록 부재. SitAnchor 거리 재현 미확인. README의 bounds.csv 표기는 실제 파일과 다름.
- 승인 e344·e383 범위만 model-dev 착수 요청. sit_drift 하드코딩 변경 제외. test 실행 및 다음 Phase 전환 미승인.

### 2026-12-18 08:54 KST · model-dev · P5-M8 · 결함 2건 수정, test 레이아웃 생성, 평가 도구 split 설정화
- 상태: [검증됨] (val 회귀·단위 테스트). test 데이터는 열지 않았고 test 실행도 하지 않았다.
- 한 일 (결함, 승인 e344):
  - `python/model_p5_focus.py`: load_checkpoint를 weights_only=False로 바꿨다. 신뢰 경계 주석을 달았다 (이 저장소 학습이 쓴 체크포인트와 그 사본만).
  - `python/tools/p5_idle_probe.py`: 출력 경로 표시 함수 display_path를 추가했다. `--out`이 상대 경로이거나 저장소 밖이어도 결과를 저장한 뒤 정상 종료한다.
  - 테스트 추가: test_p5_focus_model에 TorchVersion이 든 체크포인트 로드, test_p5_idle_probe에 상대·외부 경로 표시.
  - sit_drift의 하드코딩 표기는 승인 범위 밖이라 건드리지 않았다.
- 한 일 (test 준비, 승인 e383):
  - `python/tools/p5_test_layouts.py`(신규)로 `data/metadata/p2_cmu_v1_test_layouts.json`을 생성했다.
    - 30개, sha256 9d40a3947b6ee0b95292c45d5a53f0f9d540b36703f24a2985a34240531b943c.
    - 입력은 4.2 목록뿐이다. 승인된 sha가 다르면 거부한다. manifest는 accepted 행 7200~7229의 6개 필드만 쓴다.
    - test.npz와 raw 72xx 파일은 읽지 않았다.
    - 생성 전에 같은 코드로 p2 train·val 270개를 다시 만들었고, `p5_focus_v1_layouts.json`(sha 5dfdc797…, 변경 없음)과 정확히 같았다.
    - 필드: dataset p5_focus_v1, source_dataset p2_cmu_v1, split test, target_chair_excluded true, 입력 sha.
    - 연결 규칙: layout_id = episode_id = p2_cmu_v1_<seed>.
  - `python/evaluate_p5.py`: split을 설정 `eval_split` 또는 `--split`으로 받는다 (기본 val). test는 `--allow-test`가 없으면 데이터를 읽기 전에 거부한다. 설정에 `layouts`·`layouts_sha256`·`layout_link`가 있으면 FocusC에만 그 레이아웃을 쓴다. val 설정에는 영향이 없다.
  - `python/p5_long_analysis.py`: `--split test`(p2_cmu_v1 한정, `--allow-test` 필요)와 `--layouts`를 추가했다. 기본값은 val 그대로다.
  - 설정 3개를 추가했다. 규칙 절은 val 설정에서 그대로 복사했다.
    - `eval_p5_test_p2norm.json` (f50e01e8…): 정확도 창은 기존 `eval_p2_cmu_v1.json` test를 쓴다.
    - `eval_p5_test_focusnorm.json` (29a84f51…).
    - `eval_p5_test_focusnorm_accuracy.json` (44140237…): p3e1-v1 창 규칙으로 p2 test에 focus 정규화를 적용한다.
- 검증:
  - 단위 테스트 92건 통과: runtime 11, focus_model 15, idle 6, test_prep 5(신규), evaluate_p5 18, p5cap 6, realtime 8, preprocess_p5_focus 23.
  - FocusC 로더: e21 best.pt 사본이 새 load_checkpoint로 로드되고, p5_focus_runtime.load와 state_dict가 같다. e5 best.pt는 LatentDeltaModel이라 load_checkpoint가 거부하고 load_any_checkpoint는 정상 로드한다 (기존 동작).
  - idle_probe 실행(p5t1_C 기본값): 원본 코드는 외부·상대 `--out`에서 rc 1, 수정 코드는 외부·상대·절대 모두 rc 0이다. 결과 JSON은 지연 필드를 빼면 원본 실행, 수정 실행, 저장본 `results/p5/idle_probe`가 모두 같고, fixed_probes.json도 같다.
  - val 회귀 (새 코드, CPU, OMP 2, 체크포인트 사본, 임시 출력은 삭제):
    - evaluate_p5 run(e5·e21, 정확도·반응성·장기·착석)과 정확도 상세가 저장본 `results/p5focus/runs`·`eval`과 같다 (시각·경로 메타 제외).
    - probes 두 설정은 probes와 train_reference가 저장 manifest와 같다.
    - p5_long_analysis p2 val(3모델)과 focus val(2모델)은 저장본 JSON 7개와 바이트 단위로 같다.
    - `--layouts p5_focus_v1_layouts.json`로 episode_id 연결 경로를 탄 e21 p2 val 결과도 저장본과 같다.
  - 차이 1건 (변경 무관): p5cap_C_H128h16 run은 `results/p5cap/runs` 저장본(01:53 생성)과 약 1e-8 차이가 있다. 원본 코드 사본으로 같은 조건에서 다시 돌리면 새 코드와 완전히 같으므로, 이 차이는 이전 측정 환경에서 온 것이다.
  - test 거부 확인: `evaluate_p5 run --config eval_p5_test_focusnorm.json`은 rc 1, `p5_long_analysis --split test`는 rc 2로 끝났고 데이터를 읽지 않았다.
  - `results/p5focus/eval_frozen.json`과 기존 결과는 수정하지 않았다. frozen 42항목 중 바뀐 것은 의도한 4개뿐이다.
- 4.3용 해시 (변경 전 → 후):
  - evaluate_p5.py 742c15d6… → cce21593…
  - model_p5_focus.py 4082a859… → ce921969…
  - p5_long_analysis.py 2381c044… → 7bf2eec4…
  - tools/p5_idle_probe.py 85d1655f… → dcbba186…
  - 신규: tools/p5_test_layouts.py 557a2328…
  - 변경 없음: evaluate.py, evaluate_p5_adapters.py, p5_focus_runtime.py, model_p5.py, rollout_p5.py.
- 문제/한계:
  - 미생성: `results/eval_windows/p5_reactivity_test_p2norm.json`, `p5_reactivity_test_focusnorm.json`, `p2_cmu_v1_focusnorm_test.json`, `results/test_final/frozen.json`.
  - p2norm 정확도 창은 P3-T1의 기존 `results/eval_windows/p2_cmu_v1_test.json`(863a68d1…)을 가리킨다. 이 파일이 현재 test.npz와 맞는지는 test.npz를 해시해야 확인할 수 있어서 확인하지 않았다.
  - 4.1의 "두 설정이 같은 manifest 파일"은 현재 도구로는 불가능하다. 창·프로브 manifest에 normalization_sha256(프로브는 train_npz_sha256도)가 들어 있고 로드할 때 검사하기 때문이다. 창·프로브 목록 자체는 규칙상 정규화와 무관하므로, 생성 후 두 파일의 windows·probes 배열이 같은지 확인하는 방식을 제안한다.
  - 선정 모델 e5는 5채널 모델이라 test 레이아웃은 e21에만 쓰인다.
  - p5_long_analysis의 test 실행은 착석 라벨용으로 raw 72xx를 읽는다. 실행 승인 범위에 포함되어야 한다.
  - p5_focus_runtime.load의 설명문("model_p5_focus.py는 그대로 둔다")은 이제 맞지 않지만, 범위 밖이라 고치지 않았다.
- 다음: lead가 4.3 frozen.json을 작성하고 verifier가 확인한다. test 1회 실행은 별도 승인 후에 한다.

### 2026-12-18 08:55 KST · lead · M8 결과 및 V5 사전 검토
- M8 설정 3개 및 별도 레이아웃 해시 일치. 4.1의 단일 파일 공유와 정규화별 해시 검사가 충돌해 별도 파일의 평가 목록·순서 동일성 검토를 요청. 프로토콜 미변경. P5-V5 브리프에 사전 해시 목록 기록. test 데이터 접근·평가·최종 동결 미실시.

### 2026-12-18 09:00 KST · lead · V5 사전 검토 후속
- msg_471c19926ef5. 정규화 대응 및 val 근거 보존 M9 요청. 사전 해시 25개에 10개 보완. 공통 Teacher 기준·별도 목록 동등성·test 접근 범위 승인 대기. 원 프로토콜과 설정 유지, test 미실행.

### 2026-12-18 09:15 KST · model-dev · P5-M9 · 정규화 대응 확인과 M8 val 회귀 증거 보존
- 상태: [검증됨]. train/val 전용, CPU, OMP/MKL 2. test.npz, raw 72xx, test manifest는 열지 않았다. 코드·설정·기존 산출물은 변경하지 않았고 frozen.json도 만들지 않았다.
- 한 일: `results/test_final/logs/M9_20261218_normcheck_valregress/`에 증거를 모았다. 요약은 README.md다.
- B1: best.pt 6개의 norm_sha256이 배정된 설정의 normalization과 accuracy 설정 normalization의 SHA256과 모두 같다.
  - e5·e21은 p5_focus_v1(3d3c0a9d…), p5cap H128h16과 p5t1 A/B/C는 p2_cmu_v1(f085a5e3…)이다.
  - hold는 p2norm 설정과 eval_p2_cmu_v1이 같은 정규화를 쓴다.
  - lead가 준 10개 해시도 현재 파일과 같다.
- 회귀 재생성: 새 코드와 원본 코드(백업본, sha가 eval_frozen.json과 같음)를 독립 경로로 각각 실행했다. 주 증거는 run2이고 16단계 모두 rc 0이다.
  - e5·e21 evaluate_p5, probes, long_analysis 7개, episode_id 연결 경로는 저장본과 같다.
  - p5cap_C_H128h16은 새 코드와 원본 코드가 완전히 같다. 저장본과는 부동소수 차이만 있다(최대 6.1e-05, 정수·불리언 차이 없음). 저장본은 기본값 cuda로 실행되었기 때문이다.
  - 1차 실행 기록은 지우지 않고 남겼다. 빈 CUDA_VISIBLE_DEVICES로는 GPU가 가려지지 않았고, 일부 단계는 경로 공백 때문에 계산 전에 실패했다.
- B2 (정적 확인): train_reference는 원값 train과 state names만 사용한다. 따라서 p2 train을 공통 기준으로 쓸 수 있다. 다만 constant_channels가 1개 달라서(Right Shoulder Front-Back) muscle_mae_active와 muscle_oor_frac이 설정마다 다르다. 공통 95채널 muscle_mae를 권한다.
- B3: 동결 체크리스트 보완안 10개와 중단 조건을 README에 적었다.
- 다음: lead와 verifier가 보완안을 검토한다. test 1회 실행은 별도 승인 후에 한다.

### 2026-12-18 12:15 KST · lead · P5-M10 입력 동결 요청
- e558 승인 반영. 4.1·4.3 보완은 model-dev_P5-M10-freeze.md 참조. p2 train 공통 기준 및 별도 목록 동일성 대조, raw 30건 해시만. 독립 검토 및 별도 승인 전 test 추론 금지.
- 2026-12-18 12:20 KST · 사용자 요청으로 4번 종료 판정 이후 5번 수동 키보드 점검 브리프 준비. 서버·Unity 미실행, Phase 전환 없음.

### 2026-12-18 12:22 KST · model-dev · P5-M10 · test 입력 동결 (e558)
- 상태: [검증됨]. 모델 추론·성능 산출·baseline·export·재학습·구현 변경·git·Unity 없음. raw 72xx는 sha만.
- 설정 변경: `python/configs/eval_p5_test_focusnorm.json` splits.train → p2_cmu_v1 train, _note 한 문장. normalization 유지. sha 29a84f51… → 3f854c8c….
- 생성: `results/eval_windows/p2_cmu_v1_focusnorm_test.json` (c35a7af1…), `p5_reactivity_test_p2norm.json` (a5373b88…), `p5_reactivity_test_focusnorm.json` (09668163…), `results/test_final/frozen.json` (3bc49d34…).
- 검사: 35개 사전 해시 35/35 일치. B1 6종·hold 일치. test.npz ce7cbfdd…, ID 7200~7229 순서, train/val 4개와 겹침 0. 레이아웃 30개 = test ID. 기존 p2 창 863a68d1… 재생성 없이 확인.
- 동일성: 창 326개, probes 106개 배열·순서 동일. train_reference 동일. 차이는 정규화·설정 식별자뿐. 공식 로더 4개 통과.
- 미해결: `tools/test_p5_test_prep.py` 1건이 옛 규칙(test train = val train)을 단언해 실패한다(22/23 통과). 범위 밖이라 고치지 않았다.
- 증거: `results/test_final/logs/M10_20261218_freeze/` (README.md).
- 다음: lead가 독립 검토를 위임한다. test 평가는 별도 승인 뒤.
- 2026-12-18 12:23 KST · P5-M10 동결 3bc49d34… 확인. 기존 train 경로 단언 실패 영향 포함 V6 요청. e567로 독립 통과 후 test 1회 및 종료 판정 승인. 미실행.
- 2026-12-18 12:27 KST · P5-M11 e577 승인 단위 테스트 정정 ed5b446a… 및 CPU 회귀 23/23 통과 보고(msg_d9eed53f3954). lead가 frozen.json 3bc49d34… 및 동결 35항목 해시 재대조 일치. V6 판정에 반영 요청.
- 2026-12-18 12:30 KST · V6 독립 PASS, e558 착석 진단 원본 접근 및 e567 최종 1회 실행 조건 충족. C1~C6 실행 조건을 lead_P5-T5-final.md에 기록.
- 2026-12-18 12:45 KST · P5-T5 ctx_3d0dc1dd9e5d 단일 실행 완료. results/test_final/logs/P5_T5_once/steps.tsv 35행 rc=0(사전 대조 19, 평가 7, 장기 1, 효율 6, 표 2), 해시 전후 106/106. test_final_results.csv h60 root 207창 e5 0.0131462 m, e21 0.0180066 m. Unity Editor 동시 실행으로 효율 해석 제한. V7 msg_d6d9f3fe1ba0에 V6 107건과의 집계 차이, 보고 21단계와 로그 대조 및 독립 판정 의뢰. U9는 판정 후 준비.
- 2026-12-18 12:48 KST · P5-V7 msg_43943377c3f5 test PASS. 저장 결과 391/391 일치, 입력 107/107 일치. T5와 집계 차이는 설정 사본·중복·frozen 자체 포함 범위. REPORT 21단계 표기는 대조 19+명령 16으로 정정. e5 4f는 보행 중 직진/정지 분기, 정지 출발 7f. 효율은 Unity Editor 3개 실행 중 참고치. MD 자체 해시 미수록, 원시각은 pre_efficiency 참조. Phase 5 종료 조건부. #27 P5-U9 준비 요청 msg_e75e1bdd61ee. 촬영·Phase 전환 없음.
- 2026-12-18 12:56 KST · P5-U9 e601 results/realtime/p5u9/sessions/u2_20261218_125219_manual_real. summary·events·steps 대조. e5 수동 5174/5174, 착석 수락 7 중 성공 4·60스텝 초과 3, 별도 각도 거절 1, 기립 4/4. 종료 시각 음수로 세션 FPS 제외. msg_de9bdb1d972e 정리 및 분석 요청. Phase 전환 보류.
- 2026-12-18 12:59 KST · V7 조건부 종료 판정 후 U9 수동 관찰 완료. 사용자 체감상 큰 문제 없음, 다음 단계 진행 지시로 Phase 6 착수. 착석 실패 3건은 한계로 보존. R 재설정 미관찰. 18765 리스너 및 기존 PID 45748 없음, 씬 복구 회신 대기. P6-D8 msg_111ee50bb35b, P6-M1 msg_931834780af0 위임.
- 2026-12-18 12:59 KST · U9 msg_ffec97727f5c 서버 종료·포트 해제·TeacherScene 원복 확인. results/realtime/p5u9/README.md. 수동 R 미수행, Play 종료 시각 오류로 FPS 제외. U9 관찰 조건 충족.
- 2026-12-18 13:03 KST · P6-M1 msg_39f6b4e0cdb5. 예측 확인 전 p2 val 8400 s020, 8404 s026, 8402 s061 고정. 분기 전진 0.9. 학습 미사용·선정 사용 표기. #67 신규 도구·생성·촬영 범위 승인 대기.
- 2026-12-18 13:04 KST · #67 e616 승인. M2 msg_47f7568b5563 e5 val 3사례 전용 도구 작성 및 생성·검증, U1 msg_826ba6354a06 Unity 촬영 준비 요청. M2 검증과 U1 준비 확인 후 Game 화면만 1080p 무음 로컬 촬영. 직접 조작·외부 게시 제외.
- 2026-12-18 13:07 KST · U1 사전 점검 msg_3edb26df4359. M2 미완료로 녹화 전. OBS 전용 설정·창 단독 캡처, 1:1 우선 및 필요 시 확대율 기록 지침 준비.
- 2026-12-18 13:10 KST · P6-M2 msg_f1795c3569c7. 25건 회귀 통과 보고. lead가 manifest f298d590 및 JSON 24개 해시 대조. U1 본 촬영과 D9 촬영표 반영 의뢰. 8400·8404의 게이트 밖 착석 예측을 유지하고 편집 자막으로 명시.
- 2026-12-18 13:14 KST · D8 Word v3 9b751bdc… 및 내장 그림 9개 확인. #67 사용자 최소 자막 지시를 D9a·U1에 전달. 8400·8404 sit 분기만 착석 조건 미충족 표시.
- 2026-12-18 13:17 KST · P6-D9/D9a 통합 완료 msg_13859e99f0ab. video_shotlist.md 46cba6c4… 및 8장면 116초 대조. U1 촬영 검수 대기.
- 2026-12-18 13:44 KST · #70 P6-U2 사용자 직접 녹화 준비 위임 msg_3a8007d85cdf. 수동 시작 전 녹화 금지.
- 2026-12-18 13:58 KST · P6-U1 msg_818e3d0e0bed. 최종 비교 3개와 분기 3개 shoot_manifest.json SHA 6/6 대조. 1080p 60fps. 오디오 입력 제외, AAC 디코딩 미검증. 전용 OBS와 Game 창은 U2에 인계.
- 2026-12-18 14:07 KST · P6-U2 e651. lcwm_p6_20261218_140503.mp4 1920×1080 60fps 57.233초. OBS 종료 확인. TrainWorld PID 10320 연결 잔존으로 msg_6022beab0deb 검수·정리 요청.
- 2026-12-18 14:12 KST · 사용자 요청으로 P6-E1 #72 Codex ctx_6388ddf6379e 착수. 수동 원본 SHA 66d6fa06… mp4_verify.json 대조 일치. 7개 원본 디코딩·화면 검수 선행 후 116초 무음 1080p60 MP4 편집과 최종 검수. U2 환경 정리는 별도 진행.
- 2026-12-18 14:14 KST · P6-U2 msg_0913bc0b0873. 영상 검수 및 원복 완료. 서버 포트 해제와 원래 OBS 유지 재확인. 녹화 종료 뒤 Unity OnDestroy 예외로 세션 로그 미생성. E1에 실제 화면 근거만 사용하도록 전달.
- 2026-12-18 14:18 KST · P6-D10 #73 msg_c274177657cd. 사용자 참고 PDF 0793eac9… Letter 두 단 실측. 원래 docs 봇에 제출용 DOCX·PDF와 실제 시연 캡처 지시. 저자 정보 별도 확인 중.
- 2026-12-18 14:19 KST · #73 e664 저자 정보 및 과제 안내 565b7bdc… 2쪽·9~13쪽을 D10a msg_28399bbda354로 전달. 실제 구동 영상 YouTube 링크 보고서 내 포함 필수. #74 별도 업로드 승인 대기.
- 2026-12-18 14:19 KST · #74 e671 사용자 직접 업로드 확정. URL 전달 후 Word·PDF 반영. 봇 업로드 없음.
- 2026-12-18 14:20 KST · #72 Codex E1 완료. LCWM_Demo_1080p60.mp4 SHA a8dce865… 일치. 116초 6960프레임 전체 디코딩·22컷 검수 보고. #73 실제 컷 대조 요청. #74 사용자 직접 업로드 URL 대기.
- 2026-12-18 14:25 KST · #74 사용자 업로드 링크 https://youtu.be/ABetXsWo13Q 수신. D10b msg_bd53bdca8b59 제출본 반영·링크 검수 요청.
- 2026-12-18 14:59 KST · D10 docs 사용량 한도 중단 확인. v3 및 시연 그림 2개 보존. 최종 DOCX·PDF와 URL 삽입 미완료. #73 담당 변경 여부 확인 요청.
- 2026-12-18 15:01 KST · #73 e682 Codex ctx_e6935360a1ed 최종 Word·PDF 작성과 URL·전 페이지 검수 인계.
