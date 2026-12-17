# P3-V1 Phase 3 독립 검증·게이트 판정
읽기 전용. docs/agents/briefs/P3/README.md, PROJECT_SPEC 0.7·0.8·0.9, docs/state_contract.md 0.1, python/README.md와 실제 파일을 대조한다. 파일 생성·수정, 학습 재실행, Unity 조작, git 작업 금지. 임시 스크립트는 저장소 밖 %TEMP% 새 폴더에 두고 끝나면 지운다. Python은 C:/Users/user/miniforge3/envs/lcwm/python.exe.

1. 미래 GT 비입력: python/rollout.py·model.py·evaluate_model.py 코드 경로를 읽고, best.pt로 val 윈도우 일부에서 context 이후 GT 상태를 NaN·난수로 바꿔도 예측이 같은지 직접 확인한다. 분기 복제 독립성.
2. 데이터 누설: 학습·조기 종료·정규화가 train/val만 썼는지, test(7200~7229)가 DEVELOPMENT_LOG 사전 기록(14:18) 이후 1회만 쓰였는지 로그·training_history·체크포인트 config·파일 시각으로 확인한다.
3. 수치 재현: checkpoints/p3t1_{B,C}_full_s0/best.pt로 val과 test의 1·15·30·60·120 프레임 root 위치·yaw·active muscle MAE와 정지 기준선을 다시 계산해 results/p3t1_{val,test}_table.md, results/metrics.csv, results/eval/*.json과 비교한다. 재구성 오라클 분해도 확인한다.
4. 모델 명세 일치: 0.7 구조·설정(Encoder 113→128→64→32, GRU 1층 128, context 8, horizon 8, batch 64, Adam 1e-3, 50 epoch, FP32), 파라미터 120,113개 50만 이하, B single-step·C multi-step 차이.
5. 효율 수치(results/efficiency.csv): 파라미터, 가중치 크기, 학습 시간, Peak VRAM, 60 프레임 rollout 지연 측정 방법(warm-up·synchronize)의 타당성.
6. 보고 수치 표현: A가 없으므로 경량화 효과 주장이 없는지, 시드 1개 한계가 기록됐는지.
collaboration.md 6절 형식, 항목별 PASS/FAIL/UNVERIFIED와 근거·재계산 수치, Phase 3 게이트(PROJECT_SPEC 0.9 "GT 미래 입력 없이 자기회귀 Rollout", B/C 비교) 판정으로 보고한다.
