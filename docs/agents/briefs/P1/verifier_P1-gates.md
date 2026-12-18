# Brief → lcwm-verifier · P1 게이트 판정

- 보낸 이: lcwm-lead
- 먼저 읽을 것: `.claude/agents/verifier.md`, `docs/state_contract.md`(현재 버전), `PROJECT_SPEC.md` Phase 1 Acceptance
- 원칙: 파일을 수정하지 않는다. 근거를 직접 확인하지 못하면 UNVERIFIED다. Unity MCP는 읽기 용도로만 쓴다 (unity-teacher가 Play 모드를 쓰는 중이면 lead에게 시점을 묻는다).

## 게이트 G1 · Round-trip (P1-T6 완료 후)
1. 계약 일치: 계약 문서 ↔ `Assets/LCWM/Scripts/State/*` 기록 코드 ↔ `data/raw/*.json` ↔ `python/tools/validate_recording.py`. 검증기를 실제 기록 전부에 실행하고 출력을 인용한다.
2. 정렬: T action, T+1 state, dt, 기록 시점이 코드상 Action 적용 후 최종 자세인지 확인한다.
3. Animator 비의존: `VRMPoseRenderer`와 `SequencePlayer`에서 `runtimeAnimatorController`, `Animator.Play`, `CrossFade`, `Set(Float|Bool|Trigger|Integer)`, 클립 재생 사용 여부를 grep하고 판정한다.
4. Round-trip 지표: `results/roundtrip/summary.json`이 통과 기준을 만족하는지, 기준값이 사용자와 확정됐는지 확인한다.
5. 판정 표와 "게이트 통과/불통과"를 lead에게 보낸다.

## 게이트 P1-V1 · Phase 1 Acceptance (P1-T7, P1-P2 완료 후)
- AC1~AC8 항목마다 PASS/FAIL/UNVERIFIED와 근거를 낸다 (TASK_BOARD의 Acceptance 매핑 참조).
- 범위 점검: Phase 1에 금지된 작업(학습, UI, 네트워크, ONNX, 5,000 프레임 초과 데이터)이 섞였는지 확인한다.
- 문서 수치 추적성: DEVELOPMENT_LOG와 docs의 수치가 `results/`와 기록 파일에서 재현되는지 확인한다.

## 보고
`orca orchestration send --to bot:lcwm-lead --type status --subject "G1 판정" --body "<verifier.md 보고 형식>"` (P1-V1도 같은 방식). 파일에는 쓰지 않는다.
