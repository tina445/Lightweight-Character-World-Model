# Brief → lcwm-unity-teacher · P1-T7 · ActionSequenceGenerator와 검증용 데이터

- 보낸 이: lcwm-lead · **전제: verifier의 round-trip 게이트 PASS와 사용자 확인**
- 하지 말 것: 5,000 프레임 초과 생성 (대규모 데이터는 Phase 2에서), 학습, 커밋

## 할 일
1. `Assets/LCWM/Scripts/Teacher/ActionSequenceGenerator.cs`: seed 기반으로 행동 시퀀스를 만들고 `TeacherController.Apply`로 넣는다.
   - 템플릿: Idle → Walk → Run → Stop / Walk → Turn Left(또는 Right) → Walk → Stop / Walk → Approach Chair → Sit → (Sitting Idle) → Stand.
   - 다양화: 전환 시점, 이동 속도, 초기 위치와 방향, 의자 배치(위치와 yaw). seed와 템플릿 이름을 `meta.generator`에 기록한다.
   - 의자 접근은 Teacher 쪽 규칙(목표 방향으로 회전하며 전진)이어도 된다. Teacher는 데이터 생성용이기 때문이다. 다만 그 규칙을 문서에 적는다.
2. 검증용 데이터 **1,000~5,000 프레임**을 `data/raw/`에 생성한다. 에피소드 수, 프레임 수, 템플릿별 개수를 로그에 남긴다.
3. 테스트 분할을 위해 학습에 쓰지 않을 행동 시퀀스(seed 범위)와 가능하면 새 의자 배치를 따로 표시해 둔다 (`data/metadata/heldout_plan.json`은 model-dev에게 요청).
4. model-dev에게 P1-P2(일괄 검증과 분포 요약)를 요청하도록 lead에게 보고한다.

## 보고
DEVELOPMENT_LOG.md 항목 추가 → TASK_BOARD P1-T7 행 갱신 → `orca orchestration send --to bot:lcwm-lead --type status --subject "P1-T7 결과" --body "<6절 형식>"`
