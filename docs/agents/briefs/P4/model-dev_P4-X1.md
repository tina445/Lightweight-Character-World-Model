# P4-X1 예측 상태 JSON 내보내기
docs/agents/briefs/P4/README.md 필독. python/export* 에 구현한다. 이 작업에 한해 출력 폴더 results/prediction_sequences/p4/** 쓰기를 허용한다(원래 train-eval 소유, lead 배정 예외).

- python/export.py: best.pt로 python/rollout.py 경로를 그대로 써서 예측하고, 역정규화한 상태를 docs/state_contract.md 0.1 원본 JSON과 같은 HumanPose 형식(Unity가 기존 재생 경로로 읽을 수 있는 형태)으로 저장한다. 미래 GT 입력 금지는 P3와 동일.
- Comparison: test(7200~7229)에서 직진, 정지, 달리기, 좌·우 회전, 착석·기립을 각각 대표하는 윈도우 최소 6개. context 8 GT + C·B 예측 120프레임, 같은 구간 GT를 짝으로 저장. 윈도우 선택 규칙을 기록하고 결과가 좋은 것만 고르지 않는다(규칙 기반 선택).
- Imagination: 같은 초기 context에서 행동 시퀀스만 다른 분기(정지, 직진, 달리기, 좌회전, 우회전, 의자 근처 착석) 최소 2개 시작점. z와 h는 분기마다 독립 복제. 0.5·1·2초(15·30·60프레임) 시점 인덱스를 메타에 표시.
- Playback: test 에피소드 1개 이상을 처음 8프레임 이후 끝까지 자기회귀 예측.
- 메타: model(B/C), checkpoint SHA-256, 데이터·정규화 해시, episode_id·시작 프레임, 행동 시퀀스, generated_by_model=true, 생성 명령.
- 테스트: 내보낸 JSON이 python/tools/validate_recording.py 형식 검사를 통과하는지(적격성 규칙 중 Teacher 전용 항목은 제외 사유 기록), 역정규화 왕복, 같은 입력 재실행 시 비트 동일.
- 완성되면 형식과 폴더 구조를 python/README.md에 적고 lcwm-unity-teacher가 읽을 수 있게 보고에 경로를 명시한다.
- 보고: collaboration.md 6절. 다음 담당 unity-teacher P4-U1.
