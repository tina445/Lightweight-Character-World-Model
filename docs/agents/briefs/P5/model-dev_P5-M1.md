# P5-M1 모델 A와 개선 B/C
docs/agents/briefs/P5/README.md 필독. python/model_p5.py, rollout_p5.py, tools/test_p5_model.py 등 model-dev 소유 경로. 구현 즉시 시작. P3 인터페이스 최대한 유지하고 train-eval용 API를 먼저 정해 lead에 전달한다. A 압축 없음, hidden 128, B/C latent 32. 상대 이동량·각도 손실, yaw 경계·좌표계·상수 채널·착석 BCE 확인. 재구성 항은 B/C에만 적용. 단일 배치 검증, 파라미터 수, 정지·회전 누적 왕복, 미래 GT 치환 불변, 분기 격리와 행동 의존성 검증. 본 학습은 train-eval 전담.
