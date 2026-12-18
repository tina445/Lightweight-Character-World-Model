# Phase 3 모델 학습·B/C 비교 공통 기준
사용자 Orca 항목 "Phase 3 모델 학습 착수 승인" 2026-12-17 e181 승인과 P2-V1 게이트 통과(V1~V10 PASS) 후 시작한다. CLAUDE.md의 "Phase 1, 학습 금지" 문구는 이 승인으로 Phase 3 범위에 한해 해제된다. PROJECT_SPEC 0.3, 0.7, 0.8, 0.9, docs/state_contract.md 0.1 §3, docs/agents/collaboration.md 준수.

- 데이터: data/processed/p2_cmu_v1/{train,val,test}.npz, data/normalization/p2_cmu_v1.json만 사용한다. 원본·전처리 산출물·정규화 통계 수정 금지. 하이퍼파라미터 선택과 조기 종료는 val만 쓴다. test(시드 7200~7229)는 최종 평가 1회에만 쓰고, 그 결과로 설정을 다시 고치지 않는다.
- 목표: 모델 B(Encoder+GRU+Decoder, single-step 학습)와 C(같은 구조, multi-step rollout 학습)를 PROJECT_SPEC 0.7 초기 설정으로 학습·비교한다. 모델 A(직접 상태 GRU)는 Phase 5 범위이며, A가 없으므로 경량화 효과를 주장하지 않는다.
- 완료 기준: context 8 이후 미래 Ground Truth를 입력하지 않는 자기회귀 rollout이 코드와 테스트로 확인되고, B/C 체크포인트와 test 평가 수치(1·15·30·60·120 프레임), 효율 수치가 근거 파일과 함께 남는다.
- 순서: 단일 배치 overfit → 소규모 학습 → 본 학습. 각 단계 설정·시드·결과를 로그에 기록한다.
- GPU: RTX 5060 8 GB, Unity Editor가 약 3 GB 사용. lcwm env(C:/Users/user/miniforge3/envs/lcwm/python.exe, torch 2.14.1+cu130). FP32.
- 금지: git 커밋·푸시, Unity 조작, 다른 역할 소유 경로 수정, 측정하지 않은 수치 보고, ONNX·UI·네트워크.
- 보고: collaboration.md 6절 형식으로 lead에게. TASK_BOARD 담당 행과 DEVELOPMENT_LOG 끝 항목도 갱신한다.

| ID | 담당 | 의존 | 내용 |
|---|---|---|---|
| P3-M1 | model-dev | — | 모델 B/C, 손실, 자기회귀 rollout 구현과 테스트 |
| P3-E1 | train-eval | P3-M1과 병렬 | 평가 지표·효율 측정 코드 준비 (데이터·GT 기준선만으로 테스트) |
| P3-T1 | train-eval | P3-M1, P3-E1 | overfit → 소규모 → 본 학습 B/C, test 평가 |
| P3-V1 | verifier | P3-T1 | 누설 없음·수치 재현·게이트 판정 |
