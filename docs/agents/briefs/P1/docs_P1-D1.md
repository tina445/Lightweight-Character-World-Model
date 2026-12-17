# Brief → lcwm-docs · P1-D1 · 문서 정비 (1차)

- 보낸 이: lcwm-lead
- 먼저 읽을 것: 저장소 `AGENTS.md`, `CLAUDE.md`, `.claude/agents/docs-recorder.md` (frontmatter는 무시하고 본문을 따른다)
- 하지 말 것: TASK_BOARD 구조와 `state_contract.md` 수정, PROJECT_SPEC 수정, 근거 없는 서술, 커밋

## 할 일
1. **에셋과 라이선스 (사용자 답변 반영 확인):** `docs/asset_sources.md`가 다음 결정을 정확히 반영하는지 확인하고, 빠진 곳을 보완한다.
   - VRM 작성자는 사용자 본인이고, 공개 저장소 게시를 허용했다.
   - 가구 두 폴더는 Unity Asset Store에서 받았고, EULA 때문에 git에서 제외했다.
   - 남은 질문(Asset Store 패키지 이름과 URL, Mixamo 약관)은 `[사용자 확인 필요]`로 둔다.
2. **README 크레딧 절:** VRM(작성자, VRM Public License 1.0, 크레딧 필수), Mixamo, Asset Store 패키지(이름은 확인 후), UniVRM(MIT)을 적는다. 저장소를 받은 사람이 Asset Store 패키지를 다시 임포트해야 한다는 안내도 넣는다.
3. **참고 문헌 원문 대조:** `docs/references/animegamer.md`의 `[원문 대조 필요]` 수치(CLIP-I, DreamSim, 추론 시간, GPT-4V)와 `mvae_2103.14274.md`의 `[summary]` 항목을 `docs/references/pdf/`의 PDF로 확인한다. 확인된 것만 표시를 지우고 쪽과 표 번호를 단다. 확인하지 못한 것은 그대로 둔다.
4. **methodology.md 2절 골격:** Teacher 데이터 수집 절차를 TASK_BOARD와 계약 기준으로 소제목과 빈칸 형태로 만든다. 구현 전 내용은 `[미구현]`으로 표시한다.
5. **DEVELOPMENT_LOG 상단 요약:** 이번 변경(VRM 원인 확인, Miniforge 확인, 라이선스 결정, 봇 6개 생성)을 반영한다.

## 완료 조건
변경 문서 목록과, 원문 대조에서 확인된 항목과 확인 못 한 항목의 목록이 보고에 있다.

## 보고
DEVELOPMENT_LOG.md 항목 추가 → TASK_BOARD P1-D1, P2-R1 행 갱신 → `orca orchestration send --to bot:lcwm-lead --type status --subject "P1-D1 결과" --body "<6절 형식>"`
