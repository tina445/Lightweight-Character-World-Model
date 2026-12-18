# P3-M1 모델 B/C·손실·rollout 구현
docs/agents/briefs/P3/README.md 필독. 소유 범위 python/model*, python/rollout*, python/dataset*, python/tools/** 안에서 구현한다. 학습 실행(에폭 단위 본 학습)은 하지 않는다. 단, 구현 검증용 단일 배치 overfit은 허용한다.

- 모델: PROJECT_SPEC 0.7. Encoder 113→128→64→32 MLP/ReLU, GRU 1층 hidden 128(입력 concat(z_t, a_t 5, c_t 5)), Projection h→z, Decoder 32→64→128→113, 연속/이진(chair_occupied) 출력 분리. 전체 파라미터 50만 이하를 테스트로 확인하고 수를 보고한다. B와 C는 같은 모듈, 학습 방식만 다르다.
- 입력은 정규화된 상태(data/normalization/p2_cmu_v1.json), 출력도 같은 공간. 역정규화 함수 제공.
- 손실: Reconstruction + Single-step Prediction + Multi-step Rollout 가중 합. 그룹별(docs/state_contract.md 0.1 §3 채널 그룹) MSE 또는 6D 회전 손실, 이진은 BCEWithLogits. 상수 채널은 손실에서 제외하거나 0 가중. 가중치는 설정으로 노출.
- rollout: python/rollout.py. context 8 프레임의 GT 상태로 z와 h를 데운 뒤, 이후에는 예측한 z와 h만 재사용하고 미래 GT 상태를 입력하지 않는다. 행동과 환경만 매 스텝 입력. 분기 예측용으로 z와 h를 독립 복제하는 함수 제공. 학습 시 C의 multi-step 손실도 같은 경로를 쓴다(horizon 8).
- 테스트(python/tools/test_model.py 등): 형상·파라미터 수, rollout이 미래 GT를 읽지 않음(미래 상태를 NaN이나 난수로 바꿔도 예측 불변), 에피소드 경계 미교차, 분기 독립성, 역정규화 왕복, CPU·CUDA 모두 동작, 단일 배치 overfit 손실 감소.
- train-eval이 쓸 인터페이스(모델 생성, 손실 계산, rollout 호출, 체크포인트 저장 형식)를 python/README.md에 문서화하고 보고에 포함한다.
- 보고: collaboration.md 6절. 다음 담당 train-eval P3-T1.
