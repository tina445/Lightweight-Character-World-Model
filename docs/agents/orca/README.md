# Orca 봇 구성 (LCWM)

역할 정의의 원본은 `.claude/agents/<역할>.md`다. Orca 봇은 이 정의를 읽고 따르는 실행 단위다.
봇은 `~/.orca/bots/<이름>/`에 살며, 홈 폴더에서 시작한다. 그래서 각 봇은 저장소 경로를 절대 경로로 다루고, 작업 전에 저장소 `CLAUDE.md`와 자기 역할 파일을 읽는다.

**상태 (2026-12-17):** 6개 모두 생성됨 (`orca bot list`). 다음 단계는 봇별 권한 부여와 P1 시작이며, 문구는 [../briefs/P1/README.md](../briefs/P1/README.md)에 있다.

| 봇 | 역할 파일 | 실행 에이전트 (실제) | 하는 일 |
|---|---|---|---|
| `lcwm-lead` | `.claude/agents/lead.md` | Codex | 총괄, 위임, Phase 게이트, 사용자 조치 정리 |
| `lcwm-unity-teacher` | `.claude/agents/unity-teacher.md` | Claude | Unity Teacher와 Simulation, Unity MCP |
| `lcwm-model-dev` | `.claude/agents/model-dev.md` | Claude | Python 데이터 파이프라인과 모델 코드 |
| `lcwm-train-eval` | `.claude/agents/train-eval.md` | Claude | 학습, 평가, 효율 측정 |
| `lcwm-docs` | `.claude/agents/docs-recorder.md` | Antigravity | 문서화, 기록, 보고서 |
| `lcwm-verifier` | `.claude/agents/verifier.md` | Claude | 읽기 전용 검증 |

## 만드는 방법

`orca bot create --offer`는 **이미 있는 봇의 채팅에서만** 실행된다 (일반 채팅에서는 `Run this from a bot's chat.` 오류).
그래서 lead 봇 하나만 사용자가 직접 만들고, 나머지 다섯은 lead가 카드로 제안한다.

### 1단계: `lcwm-lead`를 Orca UI에서 만든다
Orca에서 **Create a bot**을 누르고 다음 값을 넣는다.

- 이름: `lcwm-lead`
- 에이전트: Claude, 모델: Opus 5.5
- 목적 (purpose, 한 문장):
  ```
  LCWM(경량 캐릭터 World Model) 프로젝트 총괄 — Phase 작업을 나눠 역할 봇(lcwm-*)에게 넘기고 진행 상황, Phase 게이트, 사용자 조치를 관리한다.
  ```
- 작업 공간(workspace)은 지정하지 않는다. 지정하면 그 작업 공간을 봇이 넘겨받는다. 저장소는 경로로 접근한다.

### 2단계: lead 채팅에 첫 메시지를 보낸다
아래 내용을 그대로 붙여 넣는다.

```
너는 lcwm-lead다. 저장소는 C:\Users\user\Projects\Lightweight Character World Model 이다.
1) 저장소의 CLAUDE.md, .claude/agents/lead.md, docs/agents/collaboration.md, docs/agents/orca/README.md 를 읽어라.
2) SOUL.md를 써라: 첫 줄은 목적 한 문장, 그다음 "## How I work"에 "작업 전에 저장소 CLAUDE.md와 .claude/agents/lead.md를 읽고 따른다", 보는 곳(TASK_BOARD, DEVELOPMENT_LOG, 역할 봇 status 보고), 보고하는 곳(나에게 요약, 역할 봇에게는 orca orchestration send)을 적어라.
3) bash "C:/Users/user/Projects/Lightweight Character World Model/docs/agents/orca/create_role_bots.sh" 를 실행해 역할 봇 다섯 개를 카드로 제안해라.
4) 내가 카드를 모두 수락하면 orca bot list 로 확인하고 TASK_BOARD 기준으로 지금 시작할 작업을 제안해라.
```

### 3단계: 카드 다섯 장을 수락한다
lead 채팅에 `lcwm-unity-teacher`, `lcwm-model-dev`, `lcwm-train-eval`, `lcwm-docs`, `lcwm-verifier` 카드가 뜬다. 각각 **Create bot**을 누른다 (Edit로 먼저 고쳐도 된다).
새 봇은 첫 턴에서 읽고 보고만 한 뒤 자기 SOUL.md를 쓴다.

### 4단계: 확인
`orca bot list`에 여섯 개가 보이면 된다. 각 봇의 SOUL.md 첫 단락에 저장소 경로와 역할 파일 이름이 있는지 확인한다.

## 쓰는 방법
- 평소에는 `lcwm-lead` 채팅에 지시한다. lead가 `orca orchestration send --to bot:lcwm-<역할> --type handoff`로 일을 넘기고, 역할 봇은 끝나면 `--type status`로 보고한다.
- 특정 작업은 역할 봇 채팅에 직접 지시해도 된다. 이때도 그 봇이 TASK_BOARD와 DEVELOPMENT_LOG를 갱신한다.
- 봇의 `MEMORY.md`에는 개인 작업 요령만 둔다. 프로젝트 사실과 결정은 저장소 문서에 둔다.
- 모델이나 effort를 바꿀 때는 `orca bot set --bot lcwm-<역할> --model <id> --effort <level>`.

## 주의
- 모든 봇은 같은 checkout에서 일한다 (Unity Library와 Editor 잠금 때문에 worktree를 쓰지 않는다). 쓰기 범위는 `CLAUDE.md`의 소유 표를 따른다.
- Unity Editor 조작은 `lcwm-unity-teacher`가 Unity MCP로 한다. `lcwm-verifier`는 읽기 용도로만 쓴다. 두 봇이 동시에 Play 모드를 다루지 않도록 lead가 조율한다.
- 저장소의 `.claude/settings.json` 권한 규칙은 저장소 루트에서 시작한 세션에만 적용된다. 봇 세션에는 적용되지 않으므로 쓰기 범위는 역할 파일의 지시로 지킨다.
