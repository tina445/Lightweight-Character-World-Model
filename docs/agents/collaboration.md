# 멀티 에이전트 협업 규칙

이 문서는 역할 에이전트(`.claude/agents/*.md`)가 같은 저장소에서 충돌 없이 일하기 위한 규칙이다.
공통 규칙은 루트 `CLAUDE.md`에 있다. 여기서는 운영 방식, 공유 파일 쓰기 규칙, 보고 형식을 정한다.

## 1. 운영 방식

역할 정의의 원본은 `.claude/agents/<역할>.md` 하나다. 아래 세 방식은 같은 정의를 다르게 실행할 뿐이다.

### 방식 O: Orca 봇 (기본)

| Orca 봇 | 역할 파일 | 실행 에이전트 (2026-12-17 `orca bot list`) |
|---|---|---|
| `lcwm-lead` | `.claude/agents/lead.md` | **Codex** |
| `lcwm-unity-teacher` | `.claude/agents/unity-teacher.md` | Claude |
| `lcwm-model-dev` | `.claude/agents/model-dev.md` | Claude |
| `lcwm-train-eval` | `.claude/agents/train-eval.md` | Claude |
| `lcwm-docs` | `.claude/agents/docs-recorder.md` | **Antigravity** |
| `lcwm-verifier` | `.claude/agents/verifier.md` | Claude |

- Codex와 Antigravity 봇은 역할 파일의 frontmatter를 무시하고 본문만 따른다 (`AGENTS.md`).
- 봇에게 작업을 맡기기 전에 owner(사용자)가 봇마다 권한을 허락해야 한다. 각 봇 SOUL.md의 Orca 기본 조항 때문이다. 문구는 [briefs/P1/README.md](briefs/P1/README.md) 1절에 있다.
- Phase별 브리프는 `docs/agents/briefs/<Phase>/`에 두고, lead는 `--body-file`로 보낸다.

- 만드는 절차: [orca/README.md](orca/README.md). `lcwm-lead`는 사용자가 UI에서 만들고, 나머지 다섯은 lead 채팅에서 `orca/create_role_bots.sh`로 제안한 카드를 수락한다.
- 봇은 `~/.orca/bots/<이름>/`에 산다. `SOUL.md`(정체성), `MEMORY.md`(봇 기억), Orca가 관리하는 `AGENTS.md`·`CLAUDE.md`·`bot.json`이 있다.
- 봇 세션은 홈 폴더에서 시작하므로 저장소 `CLAUDE.md`가 자동으로 로드되지 않는다. 그래서 각 봇의 SOUL.md는 "작업 전에 저장소 `CLAUDE.md`와 자기 역할 파일을 읽는다"로 시작한다. 저장소 경로는 `C:\Users\user\Projects\Lightweight Character World Model`이다.
- 봇의 기억(`MEMORY.md`)에는 개인 작업 요령만 둔다. 프로젝트 사실과 결정은 저장소 문서(로그, 계약, 보드)에 둔다.
- 사용자는 `lcwm-lead` 채팅에 지시한다. lead는 역할 봇에게 `orca orchestration send --to bot:lcwm-<역할> --type handoff --subject "<TASK-ID> ..." --body-file <brief>`로 일을 넘긴다. 역할 봇은 끝나면 같은 방법으로 lead에게 `--type status` 보고(6절 형식)를 보낸다.
- 사용자가 역할 봇 채팅에 직접 지시해도 된다. 이때 그 봇이 보드와 로그를 갱신한다.

### 방식 A: 단일 총괄 세션 + 서브에이전트

```
claude --agent lead
```

`lead`가 TASK_BOARD를 보고 작업을 나눈 뒤, 서브에이전트(`unity-teacher`, `model-dev`, `train-eval`, `docs-recorder`, `verifier`)에게 위임한다.
서브에이전트의 최종 보고는 `lead`에게만 돌아간다. 사용자에게 전달할 내용은 `lead`가 정리한다.
독립적인 작업(예: Unity 기록기 구현과 Python 검증기 작성)은 동시에 위임할 수 있다.

### 방식 B: 역할별 병렬 세션 (Orca 등 멀티 세션 환경)

각 창에서 역할을 지정해 세션을 연다. 모든 세션은 **저장소 루트**에서 시작한다.

```
claude --agent lead            # 총괄 (선택)
claude --agent unity-teacher   # Unity
claude --agent model-dev       # Python 데이터·모델 코드
claude --agent train-eval      # 학습·평가
claude --agent docs-recorder   # 문서
claude --agent verifier        # 검증 (필요할 때만)
```

- 역할 에이전트는 시작할 때 `initialPrompt`로 TASK_BOARD와 최근 로그를 읽고, 자기 다음 작업을 요약한 뒤 지시를 기다린다.
- **git worktree를 쓰지 않는다.** Unity `Library` 재임포트(수 GB, 수십 분)와 Editor 프로젝트 잠금 때문이다. 같은 checkout에서 소유 경로를 나눠 충돌을 피한다.
- 세션 사이 소통은 파일로 한다. 보드는 상태, 로그는 이력, 계약은 인터페이스를 담는다. 메시지 기능이 있으면 보조로 쓴다.

## 2. 소유 경로

`CLAUDE.md`의 "역할과 소유 경로" 표를 따른다. 다른 역할의 경로를 고쳐야 하면 다음 순서로 처리한다.

1. 고칠 내용을 구체적으로 적는다 (파일, 이유, 제안 diff 요약).
2. 방식 A에서는 `lead`에게 보고한다. 방식 B에서는 DEVELOPMENT_LOG에 `REQUEST → <역할>` 항목을 추가한다.
3. 소유자가 반영한다. 긴급한 1~2줄 수정이라도 로그에 남긴다.

## 3. 공유 파일 쓰기 규칙

| 파일 | 누가 | 어떻게 |
|---|---|---|
| `docs/agents/TASK_BOARD.md` | `lead`가 구조를 관리한다. 각 역할은 **자기 작업 행의 상태 칸만** 고친다 | Edit로 해당 행만 수정한다 |
| `DEVELOPMENT_LOG.md` | 모두 | **맨 끝에 추가만** 한다 (아래 템플릿). 기존 항목은 수정하지 않는다. `docs-recorder`만 상단 요약 섹션을 정리한다 |
| `docs/state_contract.md` | `unity-teacher` + `model-dev` | 변경하면 `schema_version`을 올리고, 로그에 `CONTRACT CHANGE`를 남기고, `verifier` 재검증을 요청한다 |
| `PROJECT_SPEC.md` | 사용자 | 에이전트는 수정하지 않는다. 명세 충돌이나 변경 제안은 로그에 `SPEC QUESTION`으로 남긴다 |
| `CLAUDE.md`, `.claude/**` | `lead` (사용자 승인 시) | 규칙 변경은 사용자에게 먼저 묻는다 |

로그 추가는 셸로 하는 편이 충돌이 적다.

```bash
cat >> DEVELOPMENT_LOG.md <<'EOF'
...entry...
EOF
```

## 4. DEVELOPMENT_LOG 항목 템플릿

```markdown
### YYYY-MM-DD HH:MM · <역할> · <TASK-ID> · <한 줄 제목>
- 상태: [검증됨] | [부분 검증] | [미검증] | [실패] | [보류]
- 한 일: 변경 파일과 핵심 결정
- 검증: 실행한 명령·절차와 결과. 근거 파일 경로를 적는다
- 문제/한계: 발견한 문제, 가정, 남은 위험
- [USER ACTION]: 사용자가 Editor에서 할 일 (없으면 생략). 아래 형식을 따른다
- 다음: 후속 작업과 담당 역할
```

## 5. 사용자 조치 요청 (`[USER ACTION]`) 형식

Unity Editor GUI, Play 모드, 외부 다운로드처럼 에이전트가 직접 할 수 없는 작업은 다음 형식으로 요청한다.

```markdown
[USER ACTION] <짧은 제목>
1. 열 위치: Project 창 > Assets/... (정확한 경로)
2. 할 일: Inspector > Rig > Animation Type = Humanoid ... (클릭 단위로)
3. 확인 방법: Console에 오류가 없는지, ...가 보이는지
4. 알려줄 것: 결과 스크린샷 또는 Console 메시지, 생성된 파일 경로
```

`lead`(또는 방식 B에서는 해당 역할)가 사용자에게 보내는 응답에 미해결 `[USER ACTION]`을 모아 다시 보여준다.

## 6. 작업 보고 형식 (서브에이전트의 최종 메시지)

```
## 결과: <TASK-ID> <완료|부분 완료|실패|차단>
- 변경 파일: ...
- 검증: <무엇을 어떻게 확인했나, 근거 경로>  /  미검증: ...
- 사용자 조치 필요: [USER ACTION] ... (없으면 "없음")
- 계약 영향: 없음 | CONTRACT CHANGE vX → vY
- 다음 담당: <역할> — <작업>
```

## 7. 상태 표기

- TASK_BOARD: `[ ]` 대기, `[~]` 진행 중 (역할·시각), `[x]` 완료 (근거 링크), `[!]` 차단 (사유), `[-]` 제외 (사유).
- 검증 수준: `[검증됨]`은 실행 결과 근거가 있음, `[부분 검증]`은 일부 사례만 확인함, `[미검증]`은 구현만 함, `[실패]`, `[보류]`.
- "완료"와 "검증됨"은 다르다. 코드를 작성한 것만으로는 `[미검증]`이다.

## 8. Phase 게이트

| 게이트 | 통과 조건 | 판정 |
|---|---|---|
| Phase 1 → 2 | PROJECT_SPEC Phase 1 Acceptance 8개 항목, round-trip 오차 리포트, 검증용 데이터 1k~5k 프레임이 `validate_recording` 통과 | `verifier` 보고 후 사용자 확인 |
| Phase 2 → 3 | NPZ와 메타데이터, 에피소드 split, train-only 정규화 통계 | `verifier` |
| Phase 3 → 4 | 단일 배치 overfit, 소규모 학습, B/C 학습 로그, GT 누설 없는 rollout | `verifier` |

## 9. git

- 커밋과 푸시는 사용자가 요청할 때만 한다. `lead`가 역할별 변경을 묶어 제안한다.
- `git add -A`를 쓰지 않는다. 스테이징 전에 `git status`로 대용량 파일과 Unity 생성물이 섞였는지 확인한다.
- Unity 에셋을 커밋할 때는 `.meta`를 함께 넣는다.

## 10. 보고서 양식 기준

- Phase 6 보고서(`docs/report_draft.md` 및 최종본)는 **IEEE 양식을 참고**해 작성한다(2026-12-18 사용자 지시): 기존 5장 구조(Introduction, Related Work, Methodology, Experiments and Results, Conclusion and Future Work)를 유지하되 Abstract·Index Terms, 로마숫자 절 번호(`I.`–`V.`), 표 상단(`TABLE I.`)·그림 하단(`Fig. 1.`) 캡션, 번호식 `[1]` 인용 및 IEEE References 형식을 따른다.
