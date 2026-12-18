# Brief → lcwm-model-dev · P1-P1 · 기록 검증기 `validate_recording.py`

- 보낸 이: lcwm-lead · 계약 버전: `docs/state_contract.md` **0.1-draft** (P1-C1에서 바뀔 수 있다)
- 먼저 읽을 것: 저장소 `CLAUDE.md`, `.claude/agents/model-dev.md`, `docs/state_contract.md`
- 하지 말 것: numpy 등 외부 패키지 사용, 학습과 전처리 코드 작성, 계약 문서의 일방적 변경, 커밋

## 할 일
1. `python/tools/validate_recording.py`를 **표준 라이브러리만으로** 만든다.
   - 실행: `C:/Users/user/miniforge3/python.exe python/tools/validate_recording.py <파일 또는 폴더> [--json report.json]`
   - 계약 4절의 규칙 1~7을 구현한다. `schema_version`이 지원 목록에 없으면 바로 실패한다.
   - `representation`이 `humanpose`이면 muscles 길이를 검사하고, `bone_local_rotation`이면 bones 길이를 검사한다.
   - 출력: 파일별 PASS/FAIL, 실패 규칙과 위치(t 인덱스), 요약 통계(T, 길이(s), 실측 dt 중앙값과 최대 편차, 행동별 활성 프레임 비율, root 속도 크기 min/median/max, `chair_occupied` 전이 횟수).
   - 실패가 하나라도 있으면 exit code 1을 낸다.
2. `python/tools/make_sample_recording.py`로 **합성** 테스트 파일 두 개를 `python/tools/fixtures/`에 만든다: 정상 파일 1개, 규칙 위반을 넣은 파일 1개. 둘 다 "합성 픽스처"라고 이름과 메타에 표시한다. 이것은 검증기 테스트용이며 데이터셋이 아니다.
3. 두 픽스처에 검증기를 돌려 정상 파일은 PASS, 위반 파일은 기대한 규칙에서 FAIL이 나는지 확인한다.
4. 계약 초안에서 모호하거나 검증하기 어려운 점(예: dt 허용 오차, 범위 값)을 목록으로 정리한다. 이것은 P1-C1에서 unity-teacher와 합의할 질문이 된다.

## 완료 조건
- 검증기와 픽스처가 있고, 두 픽스처의 실행 결과(명령과 출력)가 로그에 있다.
- 계약 질문 목록이 lead에게 전달됐다.

## 보고
DEVELOPMENT_LOG.md 항목 추가 → TASK_BOARD P1-P1 행 갱신 → `orca orchestration send --to bot:lcwm-lead --type status --subject "P1-P1 결과" --body "<6절 형식 + 계약 질문 목록>"`
