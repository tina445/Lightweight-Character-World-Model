# CLAUDE.md — 모든 에이전트 공통 규칙

**Lightweight Character World Models via Structured Latent State Prediction.**
Unity Teacher(Mixamo→VRM)가 생성한 구조화 상태를 소형 Latent GRU World Model이 예측하고 VRM으로 렌더링한다.
메타버스컴퓨팅 기말 대체 프로젝트로, 제출물은 논문 형식 보고서와 구동 영상이며 기한은 2026-12-17 기준 약 2일이다.

- 연구·개발 명세의 기준 문서: [`PROJECT_SPEC.md`](PROJECT_SPEC.md). 사용자 승인 없이 수정하지 않는다.
- **현재 단계: Phase 1 — Teacher Environment and State Pipeline.** 모델 학습은 금지된다.
- 작업 현황: [`docs/agents/TASK_BOARD.md`](docs/agents/TASK_BOARD.md). 협업 규칙: [`docs/agents/collaboration.md`](docs/agents/collaboration.md).
- 상태·행동 데이터 계약: [`docs/state_contract.md`](docs/state_contract.md). Unity와 Python의 유일한 인터페이스다.
- 참고 문헌 (과제 안내 PDF, AnimeGamer, MVAE): [`docs/references/README.md`](docs/references/README.md).
- 문서·로그·보고는 **한국어**로 작성한다. 코드 식별자와 코드 주석은 영어도 허용한다.

## 역할과 소유 경로

| 에이전트 (`.claude/agents/`) | 역할 | 쓰기 소유 경로 |
|---|---|---|
| `lead` | 총괄: 작업 분배, Phase 게이트, 사용자 조치 요청 정리 | `docs/agents/TASK_BOARD.md` |
| `unity-teacher` | Teacher·Simulation Unity 개발 (C#, 씬, Animator, 기록·재현) | `TrainWorld/Assets/LCWM/**`, `TrainWorld/Assets/Character/*.meta` (Import 설정), `data/raw/**`, `results/roundtrip/**` |
| `model-dev` | Python 데이터 파이프라인·모델 코드 (검증기, 전처리, A/B/C 모델, rollout, export) | `python/{tools,dataset,preprocess,model,rollout,export}*`, `data/{metadata,processed,normalization}/**` |
| `train-eval` | 모델 학습·평가·효율 측정·그림, Python 환경 | `python/{train,evaluate}*`, `python/configs/**`, `checkpoints/**`, `results/**`, `python/requirements.txt` |
| `docs-recorder` | 문서화·기록·보고서·영상 자료 | `DEVELOPMENT_LOG.md` (정리), `README.md`, `docs/**` (`docs/agents/TASK_BOARD.md`·`docs/state_contract.md` 제외) |
| `verifier` | 계약·무결성·Acceptance 검증 (읽기 전용) | 없음. 결과는 보고로 전달한다 |

- 공동 소유: `docs/state_contract.md`는 `unity-teacher`(생산자)와 `model-dev`(소비자)가 함께 소유한다.
- 공용 파일: `DEVELOPMENT_LOG.md`는 모든 에이전트가 **끝에 추가만** 한다. 형식은 collaboration.md를 따른다.
- 다른 역할의 소유 경로를 수정해야 하면 직접 고치지 말고 해당 역할(또는 `lead`)에게 요청한다.

## 저장소 구조 (2026-12-17 조사 기준)

```
TrainWorld/                 Unity 프로젝트 (Unity 6000.3.11f1, URP 17.3.0)
  Packages/com.vrmc.*       UniVRM 0.131.5 (embedded: UniGLTF / VRM 0.x / VRM-1.0)
  Assets/Character/         character.vrm (VRM 1.0, VRoid 2.17.1) + "Y Bot@*.fbx" Mixamo 8종
  Assets/Furniture_ges1/    방·가구 에셋 (scene.unity 포함) — Unity Asset Store, git 제외
  Assets/Tables and Chairs/ Chair1~5 / Table1~5 Prefab — Unity Asset Store, git 제외
  Assets/LCWM/              ← 본 프로젝트 코드·씬·컨트롤러 (신규 작성 위치)
python/                     학습 코드 (dataset, preprocess, model, train, evaluate, rollout, export)
data/raw/                   Unity 기록 에피소드 JSON (git 제외)
data/processed/             NPZ (git 제외)    data/metadata/, data/normalization/  스키마·통계 (git 포함)
checkpoints/  results/      가중치·설정 / metrics.csv, training_history.csv, prediction_sequences, figures
docs/                       asset_sources, methodology, experiment_notes, state_contract, references/, agents/
```

Unity 기록 파일은 `Assets` 밖의 저장소 루트 `data/raw/`에 쓴다. 경로는 `Path.Combine(Application.dataPath, "..", "..", "data", "raw")`로 만든다.

## 절대 규칙 (연구 무결성)

1. **측정하지 않은 결과를 쓰지 않는다.** 수치·그림·"검증됨" 표기에는 근거(파일 경로, 명령, 로그)가 있어야 한다. 근거가 없으면 `[미검증]`으로 표기한다.
2. **Teacher Animator는 데이터 생성용이다.** SimulationScene과 추론 경로에서 Animator Controller, 클립 재생, 규칙 기반 이동으로 모델 출력을 대체하지 않는다.
3. **Rollout에서 Context 이후의 Ground Truth를 입력하지 않는다.** 분기 예측에서는 z와 h를 독립적으로 복제한다.
4. 하나의 실험에는 하나의 상태 표현(HumanPose 또는 Bone Local Rotation)만 쓴다. 정규화 통계는 train split에서만 계산한다.
5. 에셋을 다시 다운로드하지 않는다. **VRM을 FBX로 변환하지 않는다.** VRM 모델 자체(메시, 머티리얼, 본)는 수정하지 않는다. VRM은 사용자가 작성자이며 공개 저장소에 포함한다. Asset Store 가구 폴더는 EULA 때문에 git에서 제외되어 있다 (`docs/asset_sources.md`).
6. Phase 게이트: Phase 1 Acceptance를 `verifier`가 확인하기 전에는 대규모 데이터 생성과 학습 구현 확장을 하지 않는다. UI 디자인, 네트워크, ONNX도 하지 않는다.
7. AnimeGamer와의 정량 우위를 주장하지 않는다. 모델 A가 없으면 경량화 효과를 입증했다고 쓰지 않는다.

## Unity 작업 규칙

- **Unity MCP 우선.** 사용자 수준 설정에 `unity-mcp` 서버가 연결되어 있다 (Unity AI Assistant relay `C:\Users\user\.unity\relay\relay_win.exe --mcp`, `com.unity.ai.assistant` 2.23.0-pre.2). 열려 있는 Editor에 대한 Reimport, Import 설정, 씬과 Prefab 편집, Play 모드, Console 로그 확인은 MCP 도구로 직접 한다. 도구 목록은 ToolSearch에서 `unity`로 찾는다.
  - MCP로 한 Editor 조작도 **재현 가능하게** 남긴다. 반복될 설정은 `Assets/LCWM/Editor/` 스크립트로 만들고, MCP는 그 메뉴나 메서드를 실행하는 데 쓴다.
  - MCP가 연결되지 않았거나 실패하면 `[USER ACTION]`으로 사용자에게 단계별로 요청한다.
- Unity Editor는 사용자가 연다. **Editor가 프로젝트를 열고 있으면 batchmode를 실행하지 않는다** (프로젝트 잠금).
- batchmode는 Editor가 닫혀 있을 때만, 컴파일 확인과 `-executeMethod` 자동화에 쓴다.
  ```
  "C:/Program Files/Unity/Hub/Editor/6000.3.11f1/Editor/Unity.exe" -batchmode -nographics -quit \
    -projectPath "<repo>/TrainWorld" -logFile "<repo>/TrainWorld/Logs/agent_batch.log" [-executeMethod Ns.Class.Method]
  ```
- `TrainWorld/Library`, `Temp`, `UserSettings`, `*.csproj`는 읽지도 수정하지도 않는다 (`.claude/settings.json`에서 Read를 거부해 둠).
- `.meta`는 Unity가 생성한다. GUID를 손으로 만들지 않는다. Import 설정은 가능하면 Editor 스크립트(`AssetPostprocessor`/`ModelImporter`)로 재현 가능하게 만든다.
- 서드파티 에셋 폴더(`Furniture_ges1`, `Tables and Chairs`, `Packages/com.vrmc.*`)는 수정하지 않는다. 필요하면 `Assets/LCWM/`에 Prefab Variant나 복사본을 만든다.

## 환경 사실 (2026-12-17 확인)

- GPU: NVIDIA GeForce RTX 5060, 8151 MiB, driver 610.88 (`nvidia-smi`).
- GPU 여유: Unity Editor 실행 중 약 3.0 GB를 이미 쓴다 (`nvidia-smi`, 3046/8151 MiB). 학습과 측정 시 이를 고려한다. Driver CUDA UMD 13.3.
- Python: **Miniforge를 쓴다.** `C:\Users\user\miniforge3` (conda 26.9.4, base Python 3.14.10, channel conda-forge).
  - 프로젝트 env 이름은 `lcwm`(Python 3.13 권장)이고, 아직 만들지 않았다.
  - PyTorch CUDA 빌드 `2.14.1+cu130`이 py3.12~3.14 win_amd64용으로 있다 (PyTorch 인덱스 조회로 확인).
  - env 생성과 설치는 **사용자 승인 후** `train-eval`이 한다 (P2-E1).
  - 기존 env `noreg`(Python 3.13.7, torch 2.9.0+cpu)는 다른 용도의 env이므로 쓰거나 수정하지 않는다.
  - 시스템 Python 3.15.2(`py`)는 쓰지 않는다. 표준 라이브러리만 쓰는 스크립트는 `C:/Users/user/miniforge3/python.exe`로 실행한다.
- Unity Editor: `C:/Program Files/Unity/Hub/Editor/6000.3.11f1`가 설치되어 있고 프로젝트 버전과 일치한다.
- `gh`는 미인증 상태다.

## 협업 요약 (상세: docs/agents/collaboration.md)

- 역할 정의의 원본은 `.claude/agents/<역할>.md`다. 같은 역할이 세 가지로 실행된다.
  1. **Orca 봇** `lcwm-<역할>` (`~/.orca/bots/lcwm-*`): 봇은 자기 홈 폴더에서 시작하므로 작업 전에 이 CLAUDE.md와 자기 역할 파일을 읽는다. 저장소 경로는 `C:\Users\user\Projects\Lightweight Character World Model`이다.
     - 실행 에이전트: `lcwm-lead`는 **Codex**, `lcwm-docs`는 **Antigravity**, 나머지는 Claude다.
     - Claude가 아닌 봇은 역할 파일의 YAML frontmatter(tools, model 등)를 무시하고 본문 지시만 따른다.
     - 저장소 루트 `AGENTS.md`는 이 파일을 가리킨다.
  2. `claude --agent <역할>` 세션 (저장소 루트).
  3. `lead`가 위임하는 서브에이전트.
- 봇끼리 연락할 때는 `orca orchestration send --to bot:lcwm-<역할> --type handoff|question|status --subject ... --body ...`를 쓴다. 봇 목록은 `orca bot list`로 본다. PATH에 `orca`가 없으면 `C:/Users/user/AppData/Local/Programs/orca/resources/bin/orca.exe`를 쓴다.
- `claude --agent` 세션은 **저장소 루트**에서 시작한다. 봇은 홈 폴더에서 시작하므로 저장소 파일을 절대 경로로 다룬다. Unity Library 재임포트 비용과 Editor 잠금 때문에 git worktree는 쓰지 않는다. 모든 역할이 같은 checkout에서 소유 경로를 나눠 일한다.
- 작업 시작 전에 TASK_BOARD에서 자기 작업을 `[~]`로 표시한다. 끝나면 DEVELOPMENT_LOG에 항목을 추가하고 보드를 `[x]`(근거 포함)로 갱신한다.
- 데이터 계약을 바꾸면 `schema_version`을 올리고, 로그에 `CONTRACT CHANGE`를 남기고, 상대 역할과 `verifier`에게 알린다.
- **git 커밋과 푸시는 사용자가 요청할 때만** 한다. 대용량 파일(`data/raw`, `checkpoints/*.pt`, PDF)을 스테이징하지 않는다.
