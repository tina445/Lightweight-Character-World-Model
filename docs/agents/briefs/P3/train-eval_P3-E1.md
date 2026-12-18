# P3-E1 평가 지표·효율 측정 준비
docs/agents/briefs/P3/README.md 필독. 소유 범위 python/{train,evaluate}*, python/configs/**, results/** 안에서 구현한다. P3-M1(model-dev)과 병렬로, 모델 코드에 의존하지 않는 부분만 만든다. 학습은 하지 않는다.

- python/evaluate.py: 예측 상태 시퀀스와 GT를 역정규화 공간에서 비교하는 지표. Root Position Error(m), 방향(yaw) 각도 오차(도), Muscle MAE, 관절 회전 오차(도), 가능하면 MPJPE, chair_occupied 정확도. 예측 구간 1·15·30·60·120 프레임(30 Hz). 에피소드 길이가 context 8 + horizon보다 짧으면 해당 구간에서 제외하고 표본 수를 함께 기록한다.
- 평가 윈도우 규칙(시작 위치, 간격, 분할)을 설정 파일로 고정해 B/C가 같은 context·행동·환경을 쓰게 한다.
- 효율 측정 도구: 전체 파라미터 수, 가중치 파일 크기, 학습 시간, Peak VRAM, 단일 스텝·60 프레임 rollout 지연(CUDA warm-up과 synchronize 포함, CPU도 별도). 모델은 인자로 받는 형태로 만든다.
- 검증: 기준선으로 (1) 정지(context 마지막 상태 유지), (2) GT 자기 자신(오차 0) 두 가지를 val에 돌려 지표 코드를 테스트하고 결과를 results/ 아래에 기록한다. 기준선 수치는 이후 B/C 비교표에 함께 넣는다.
- 보고: collaboration.md 6절. 다음 담당 train-eval P3-T1 (P3-M1 완료 후 lead가 지시).
