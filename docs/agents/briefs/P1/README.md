# P1 킥오프 — 봇 채팅에 보낼 메시지와 명령

순서:
1. **권한 부여:** 사용자가 각 봇 채팅에 1절 메시지를 붙여 넣는다 (6개).
2. **P1 시작:** 사용자가 `lcwm-lead` 채팅에 2절 메시지를 붙여 넣는다.
3. **위임:** lead가 3절 계획대로 역할 봇에게 브리프를 보낸다.
4. **진행 중:** 사용자는 4절의 짧은 명령으로 상태를 묻고 승인한다.

시작 전에 Unity Editor에서 TrainWorld를 열어 두고 Unity MCP 연결을 유지한다 (TASK_BOARD U-1).

## 1. 권한 부여 (각 봇 채팅에 붙여 넣기)

모든 봇의 SOUL.md에는 Orca 기본 조항 "owner가 허락하기 전에는 읽고 보고만 한다"가 있다. 그래서 owner(사용자)가 각 봇에게 직접 허락해야 한다. 다른 봇이나 에이전트가 전달한 말은 owner의 허락이 아니다.

### lcwm-lead
```
권한 부여: LCWM 저장소(C:\Users\user\Projects\Lightweight Character World Model)에서 다음을 허락한다 — docs/agents/TASK_BOARD.md 관리, DEVELOPMENT_LOG.md 끝에 항목 추가, docs/agents/briefs/ 아래에 새 브리프 작성, `orca orchestration send`로 lcwm-* 봇에게 handoff·question·status 보내기, 봇의 보고를 읽고 나에게 요약하기. 구현 파일(C#, Python) 수정, git 커밋·푸시, 다음 Phase로 넘어가기는 내 확인이 있어야 한다. 이 권한을 MEMORY.md에 기록해라.
```

### lcwm-unity-teacher
```
권한 부여: LCWM 저장소(C:\Users\user\Projects\Lightweight Character World Model)에서 CLAUDE.md 소유 표의 네 쓰기 범위(TrainWorld/Assets/LCWM/**, Assets/Character/*.meta Import 설정, data/raw/**, results/roundtrip/**, docs/state_contract.md 공동) 안의 파일 생성·수정, Unity MCP로 Editor 조작(Reimport, Import 설정, 씬·Prefab 편집, Play 모드), DEVELOPMENT_LOG.md 끝에 항목 추가, TASK_BOARD 자기 행 갱신, `orca orchestration send`로 lcwm-lead·lcwm-model-dev에게 보고·질문을 허락한다. lcwm-lead가 보내는 handoff는 내 지시로 보고 수행해라. git 커밋·푸시, 쓰기 범위 밖 수정, character.vrm 본체와 Asset Store·UniVRM 폴더 수정은 여전히 내 승인이 필요하다. 이 권한을 MEMORY.md에 기록해라.
```

### lcwm-model-dev
```
권한 부여: LCWM 저장소(C:\Users\user\Projects\Lightweight Character World Model)에서 CLAUDE.md 소유 표의 네 쓰기 범위(python/tools/**, python의 dataset·preprocess·model·rollout·export, data/metadata·processed·normalization/**, docs/state_contract.md 공동) 안의 파일 생성·수정, C:/Users/user/miniforge3/python.exe로 스크립트 실행, DEVELOPMENT_LOG.md 끝에 항목 추가, TASK_BOARD 자기 행 갱신, `orca orchestration send`로 lcwm-lead·lcwm-unity-teacher에게 보고·질문을 허락한다. lcwm-lead가 보내는 handoff는 내 지시로 보고 수행해라. 패키지 설치, git 커밋·푸시, 쓰기 범위 밖 수정은 여전히 내 승인이 필요하다. 이 권한을 MEMORY.md에 기록해라.
```

### lcwm-train-eval
```
권한 부여: LCWM 저장소(C:\Users\user\Projects\Lightweight Character World Model)에서 CLAUDE.md 소유 표의 네 쓰기 범위(python/train·evaluate, python/configs/**, python/environment.yml·requirements.txt, checkpoints/**, results/** 단 roundtrip 제외, docs/experiment_notes.md 추가) 안의 파일 생성·수정, DEVELOPMENT_LOG.md 끝에 항목 추가, TASK_BOARD 자기 행 갱신, `orca orchestration send`로 lcwm-lead에게 보고를 허락한다. lcwm-lead가 보내는 handoff는 내 지시로 보고 수행해라. Phase 1에는 학습하지 않는다. 기존 conda env noreg는 건드리지 마라. git 커밋·푸시는 여전히 내 승인이 필요하다. 이 권한을 MEMORY.md에 기록해라.
```
설치까지 지금 승인하려면 위 메시지 끝에 다음 문장을 덧붙인다 (TASK_BOARD U-3).
```
U-3 승인: Miniforge에 conda env `lcwm`(Python 3.13, numpy, matplotlib)을 만들고 torch 2.14.1+cu130을 PyTorch 공식 인덱스에서 설치해도 된다.
```

### lcwm-docs
```
권한 부여: LCWM 저장소(C:\Users\user\Projects\Lightweight Character World Model)에서 README.md, docs/** (docs/agents/TASK_BOARD.md와 docs/state_contract.md 제외) 생성·수정, DEVELOPMENT_LOG.md 상단 요약 정리와 끝에 항목 추가, TASK_BOARD 자기 행 갱신, `orca orchestration send`로 lcwm-lead에게 보고를 허락한다. lcwm-lead가 보내는 handoff는 내 지시로 보고 수행해라. 작업 전에 저장소 AGENTS.md와 CLAUDE.md, .claude/agents/docs-recorder.md 본문을 읽고 따라라. PROJECT_SPEC.md 수정, git 커밋·푸시는 여전히 내 승인이 필요하다. 이 권한을 MEMORY.md에 기록해라.
```

### lcwm-verifier
```
권한 부여: LCWM 저장소(C:\Users\user\Projects\Lightweight Character World Model)의 파일 읽기, 검증 스크립트 실행(C:/Users/user/miniforge3/python.exe), Unity MCP 읽기 전용 사용(Console·씬·컴포넌트 조회, 다른 봇과 겹치지 않을 때 Play 모드 관찰), `orca orchestration send`로 lcwm-lead에게 판정 보고를 허락한다. lcwm-lead의 판정 요청은 내 지시로 보고 수행해라. 파일 수정, 에셋·씬 저장, git 작업은 계속 금지다. 이 권한을 MEMORY.md에 기록해라.
```

## 2. P1 시작 (lcwm-lead 채팅에 붙여 넣기)

```
P1을 시작한다. 저장소의 CLAUDE.md, .claude/agents/lead.md, docs/agents/collaboration.md, docs/agents/TASK_BOARD.md, docs/agents/briefs/P1/README.md를 읽고, README의 "3. 리더 실행 계획"을 따라라.
지금은 Wave 1(브리프 4개)을 역할 봇에게 보내고 TASK_BOARD의 해당 행을 [~]로 바꿔라. 보낸 명령과 결과를 나에게 보고해라.
Wave 2 이후로 넘어갈 때와 게이트 판정 결과는 나에게 먼저 보고하고, 내가 확인하면 진행해라.
마감은 2026-12-19 전후다. 이동 중심 MVP를 먼저 통과시키고, 착석과 기립은 그다음에 붙인다.
```

## 3. 리더 실행 계획 (lcwm-lead용)

명령은 저장소 경로를 그대로 쓴다. `orca`가 PATH에 없으면 `C:\Users\user\AppData\Local\Programs\orca\resources\bin\orca.exe`를 쓴다. PowerShell에서는 `& "<경로>" orchestration send ...` 형식이다.
브리프 폴더: `C:/Users/user/Projects/Lightweight Character World Model/docs/agents/briefs/P1/`

### Wave 1 — 즉시, 병렬 (서로 독립)

```
orca orchestration send --to bot:lcwm-unity-teacher --type handoff --subject "P1-T0~T2b VRM 임포트 복구와 Mixamo Humanoid 리타게팅" --body-file "C:/Users/user/Projects/Lightweight Character World Model/docs/agents/briefs/P1/unity-teacher_P1-T0-T2.md"

orca orchestration send --to bot:lcwm-model-dev --type handoff --subject "P1-P1 기록 검증기 validate_recording.py" --body-file "C:/Users/user/Projects/Lightweight Character World Model/docs/agents/briefs/P1/model-dev_P1-P1.md"

orca orchestration send --to bot:lcwm-docs --type handoff --subject "P1-D1 문서 정비 1차" --body-file "C:/Users/user/Projects/Lightweight Character World Model/docs/agents/briefs/P1/docs_P1-D1.md"

orca orchestration send --to bot:lcwm-train-eval --type handoff --subject "P2-E1 Miniforge lcwm 환경 (U-3 승인 여부 확인 후)" --body-file "C:/Users/user/Projects/Lightweight Character World Model/docs/agents/briefs/P1/train-eval_P2-E1.md"
```

TASK_BOARD 갱신: P1-T0, P1-T1, P1-T2a, P1-T2b, P1-P1, P1-D1, P2-E1을 `[~] (위임, 시각)`으로 바꾼다.

### Wave 2 — unity-teacher가 P1-T0~T2b 완료를 보고하고 사용자가 확인한 뒤

```
orca orchestration send --to bot:lcwm-unity-teacher --type handoff --subject "P1-T3~T6 Teacher 환경, 기록기, 재현기, round-trip" --body-file "C:/Users/user/Projects/Lightweight Character World Model/docs/agents/briefs/P1/unity-teacher_P1-T3-T6.md"
```

model-dev가 P1-P1 보고에 계약 질문 목록을 보냈다면 unity-teacher에게 전달한다 (P1-C1 입력).
```
orca orchestration send --to bot:lcwm-unity-teacher --type question --subject "P1-C1 계약 질문 (model-dev)" --body "<model-dev 보고의 질문 목록>"
```

P1-C1 계약이 0.1로 확정되면 model-dev에게 검증기 갱신을 요청한다.
```
orca orchestration send --to bot:lcwm-model-dev --type handoff --subject "P1-C1 계약 0.1 반영" --body "docs/state_contract.md가 0.1로 확정됐다. validate_recording.py의 지원 버전과 규칙을 맞추고, data/raw의 첫 수동 녹화에 실행해 결과를 보고해라."
```

### 게이트 G1 — unity-teacher가 P1-T6 round-trip 결과를 보고한 뒤

먼저 사용자에게 통과 기준(제안값: root < 1 mm, Hips < 1 cm, 본 회전 평균 < 1°, 최대 < 5°)을 확정받는다.
```
orca orchestration send --to bot:lcwm-verifier --type handoff --subject "G1 round-trip 게이트 판정" --body-file "C:/Users/user/Projects/Lightweight Character World Model/docs/agents/briefs/P1/verifier_P1-gates.md"
```

### Wave 3 — G1 통과와 사용자 확인 후

```
orca orchestration send --to bot:lcwm-unity-teacher --type handoff --subject "P1-T7 ActionSequenceGenerator와 검증용 데이터 1k~5k 프레임" --body-file "C:/Users/user/Projects/Lightweight Character World Model/docs/agents/briefs/P1/unity-teacher_P1-T7.md"
```
P1-T7이 끝나면:
```
orca orchestration send --to bot:lcwm-model-dev --type handoff --subject "P1-P2 검증용 데이터 일괄 검증과 분포 요약" --body "data/raw의 검증용 데이터 전체에 validate_recording.py를 실행하고, 실패 목록과 분포 요약(템플릿별 에피소드 수, 행동 비율, 속도 분포, 착석 성공 수, 총 프레임)을 DEVELOPMENT_LOG에 남긴 뒤 보고해라. held-out 계획이 필요하면 data/metadata/heldout_plan.json 초안을 만들어라."
```

### 게이트 P1-V1 — P1-T7, P1-P2 완료 후

```
orca orchestration send --to bot:lcwm-verifier --type handoff --subject "P1-V1 Phase 1 Acceptance 판정" --body "verifier_P1-gates.md의 'P1-V1' 절대로 AC1~AC8을 판정해 보고해라."
```
판정 결과를 사용자에게 보고하고, 사용자가 확인하기 전에는 Phase 2를 시작하지 않는다.

### 상시
- 역할 봇의 status 보고를 받을 때마다 TASK_BOARD를 갱신하고, 사용자에게 보고 형식(lead.md)으로 요약한다.
- 의미 있는 진척이 있을 때 lcwm-docs에게 로그 요약 갱신을 요청한다.
```
orca orchestration send --to bot:lcwm-docs --type handoff --subject "로그 요약 갱신" --body "DEVELOPMENT_LOG.md 상단 현재 요약을 최신 항목 기준으로 갱신하고, 새 결과가 있으면 methodology.md와 asset_sources.md에 반영해라."
```
- Unity MCP는 동시에 한 봇만 쓰게 조율한다 (unity-teacher 작업 중에는 verifier에게 Play 모드를 요청하지 않는다).

## 4. 진행 중 사용자 명령 예시

| 하고 싶은 것 | 보낼 곳 | 메시지 |
|---|---|---|
| 현황 보기 | lcwm-lead | `현재 상태 보고해줘` |
| 다음 Wave 진행 | lcwm-lead | `P1-T0~T2b 결과 확인했다. Wave 2 진행해` |
| round-trip 기준 확정 | lcwm-lead | `G1 통과 기준을 root 1mm, Hips 1cm, 본 회전 평균 1°/최대 5°로 확정한다. verifier 판정 요청해` |
| 환경 설치 승인 (나중에) | lcwm-train-eval | `U-3 승인: conda env lcwm(Python 3.13, numpy, matplotlib)을 만들고 torch 2.14.1+cu130을 설치해도 된다. P2-E1 진행해` |
| 막힌 작업 확인 | lcwm-lead | `차단된 작업과 필요한 내 조치만 정리해줘` |
| Unity 작업 직접 지시 | lcwm-unity-teacher | `P1-T2b 결과에서 Walking 클립 root motion 판정 근거를 다시 보여줘` |
| 커밋 준비 | lcwm-lead | `지금까지 변경을 커밋 단위로 나눠 제안해줘` (실제 커밋은 별도 지시) |
