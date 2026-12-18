# P3-T1 B/C 학습과 test 평가
docs/agents/briefs/P3/README.md 필독. 소유 범위 python/{train,evaluate}*, python/configs/**, checkpoints/**, results/** 안에서 구현·실행한다. 모델·손실·rollout은 P3-M1 결과(python/model.py, python/rollout.py, python/README.md 인터페이스)를 그대로 쓰고 고치지 않는다. 고칠 필요가 있으면 lead에게 보고한다.

- python/train.py와 설정(python/configs/): PROJECT_SPEC 0.7 초기 설정. batch 64, Adam 1e-3, 최대 50 epoch, val 손실 기준 조기 종료, FP32, context 8, rollout horizon 8. B는 single-step, C는 multi-step rollout 손실. 시드 고정, 설정·시드·git 상태 없음 표시·데이터 해시를 체크포인트와 로그에 기록.
- 순서: (1) 단일 배치 overfit B/C, (2) 소규모 학습(train 일부, 몇 epoch)으로 손실 곡선·val 지표 확인, (3) 본 학습 B/C. 단계마다 결과를 results/ 아래와 DEVELOPMENT_LOG 끝에 남긴다. 각 단계에서 이상이 보이면 다음 단계 전에 lead에 보고한다.
- 평가: P3-E1의 python/evaluate.py·고정 윈도우(results/eval_windows/)로 val에서 B/C·정지 기준선 비교. 설정 확정 후 test(7200~7229)는 최종 1회만 평가하고 그 결과로 다시 학습하지 않는다. 1·15·30·60·120 프레임 지표와 python/evaluate_efficiency.py 효율 수치(파라미터, 가중치 크기, 학습 시간, Peak VRAM, 단일 스텝·60 프레임 지연 CPU/CUDA)를 results/metrics.csv와 표로 남긴다. 학습 곡선 그림은 results/figures/.
- 환경 주의 (P3-E1 보고): lcwm env를 conda activate 없이 실행하면 numpy MKL 행렬곱이 죽고, torch와 numpy 행렬곱을 한 프로세스에서 쓰면 OMP Error #15가 난다. env 패키지 변경·재설치는 사용자 승인 전 금지. activate된 셸(또는 conda run -n lcwm) 사용, 학습 프로세스 안의 numpy 행렬곱 회피 등 코드·실행 방식으로 우회한다. KMP_DUPLICATE_LIB_OK 사용 금지. 우회가 안 되면 즉시 멈추고 lead에 보고한다.
- GPU: Unity Editor가 약 3 GB 사용 중일 수 있다. Peak VRAM을 기록한다.
- 보고: collaboration.md 6절. 다음 담당 verifier P3-V1.
