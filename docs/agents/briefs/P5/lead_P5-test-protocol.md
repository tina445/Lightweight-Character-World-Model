# P5 test 최종 평가 절차 (사전 고정안, lead 2026-12-18)

상태: **초안 — verifier(P5-V3b) 검토 후 확정**. P5-T3 평가 결과를 보기 전에 작성했다. 확정한 뒤에는 결과를 보고 바꾸지 않는다. 바꿔야 하면 사유와 시각을 이 문서와 DEVELOPMENT_LOG에 남기고 사용자 확인을 받는다.

## 1. 목적
Phase 5의 최종 모델과 비교 모델을 train·val에서 쓰지 않은 데이터로 **한 번만** 평가한다. 보고서(Phase 6)의 최종 수치로 쓴다.

## 2. test 데이터
- `data/processed/p2_cmu_v1/test.npz` (P2 분할의 test 에피소드).
- p5_focus_v1에는 test 분할이 없다. p5_focus_v1 train·val은 p2 train·val 270건과 focus 210건으로만 구성됐다 (P5-D4). 실행 전에 test 에피소드 id가 p5_focus_v1 어느 분할에도 없음을 다시 확인한다.
- 공개: P3-T1에서 B/C 비교로 이 test를 한 번 사용했다. 이번이 두 번째 사용이다. P3 이후 모델·설정 선택은 val만으로 했다. 보고서에 그대로 적는다.

## 3. 평가 대상 (val 결과를 보기 전에 고정)
1. **최종 모델**: P5-T3에서 val 기준으로 선정된 1개 (e5 또는 e21). 선정 규칙은 train-eval의 T3 비교 기준을 따르며, test 결과로 바꾸지 않는다.
2. P5-T3의 다른 변형 1개 (5채널/21채널 비교용).
3. `p5cap_C_H128h16_full_s0` (보강 데이터 전 선정 모델).
4. `p5t1_C_full_s0` (P5 기준 C).
5. `p5t1_A_full_s0`, `p5t1_B_full_s0` (A/B/C 비교 유지).
- 시드: 각 1개(seed 0). 단일 시드라는 한계를 표에 명시한다.

## 4. 규칙
- 프로토콜: p5e1-v1 (`python/configs/eval_p5_val.json`과 같은 창·프로브·지표 규칙)을 split만 test로 바꾼 설정 파일을 새로 만든다. 다른 키는 바꾸지 않는다. 21채널 모델은 P5-M6 어댑터로 같은 규칙을 따른다.
- 실행은 대상 전체를 한 번에 1회. 오류로 중단되면 같은 설정으로 다시 돌리되, 부분 결과를 보고 대상·지표를 바꾸지 않는다.
- 하이퍼파라미터, 체크포인트(best.pt 고정), 임계값은 test 실행 전에 고정한다.
- CUDA 효율 측정은 다른 GPU 학습이 없을 때, warm-up과 동기화를 적용해 잰다.

## 5. 보고 지표 (전부 보고, 일부만 고르지 않음)
- 정확도: h1, h15, h30, h60, h120의 root position 오차(m), 방향 오차(deg), muscle MAE, chair 점유 정확도. 가능하면 MPJPE(FK).
- 장기: root growth, h120 pelvis 오차.
- 착석: test 착석 이벤트 수, 중간 끊김, 기립 입력 전 해제, IoU, 유지 길이.
- 반응성: 방향 일치, 속도 순서, run/Teacher, yaw/Teacher, 회전 지연.
- 효율: 파라미터 수, 가중치 크기, 단일 스텝·60프레임 rollout 지연(CPU, CUDA).
- 착석 이벤트 수가 적으면 그 수를 함께 적고 통계적 결론을 내리지 않는다.

## 6. 산출
- `results/test_final/` 아래 표(md·csv), 실행 설정, 로그, 체크포인트 sha256.
- DEVELOPMENT_LOG 기록. verifier가 재계산으로 독립 판정한다.

## 7. 실행 시점
P5-T3 평가·선정, 실시간 최종 재검증, verifier 판정, 사용자 확인 뒤. Phase 6 보고서 수치 확정 직전.
