# AGENTS.md

이 저장소의 공통 규칙은 [`CLAUDE.md`](CLAUDE.md)에 있다. Codex, Antigravity 등 Claude가 아닌 에이전트도 **작업 전에 `CLAUDE.md`를 읽고 그대로 따른다.**

- 역할 정의: `.claude/agents/<역할>.md`. YAML frontmatter(tools, model, color 등)는 Claude Code 전용이므로 무시하고 본문 지시를 따른다.
- 협업 규칙: `docs/agents/collaboration.md`. 작업 현황: `docs/agents/TASK_BOARD.md`. 데이터 계약: `docs/state_contract.md`.
- 기록: `DEVELOPMENT_LOG.md` 맨 끝에 추가만 한다.
- 측정하지 않은 결과를 쓰지 않는다. 사용자가 요청하지 않은 git 커밋과 푸시를 하지 않는다.
