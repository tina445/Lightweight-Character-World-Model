# P2-V1 독립 검증
읽기 전용. docs/agents/briefs/P2/README.md, docs/state_contract.md 0.1과 실제 파일을 대조한다. 학습·Unity 조작·파일 수정 금지. collaboration.md 6절 기준 항목별 PASS/FAIL/UNVERIFIED와 근거를 lead에게 보고한다.
1. 즉시 data/raw/p2_cmu_v1과 results/roundtrip/p2_cmu_v1의 manifest, 실제 방 재질·배치, 해시, 300건 엄격 적격·제외·중복·T+1·행동 분포, 시드 분리와 진단 파일 미혼입을 독립 확인한다.
2. model-dev 최종 전처리 완료 통지 후 실제 NPZ와 원본의 프레임 대응과 역변환, 113/5/5 채널, 에피소드 경계, accepted만 사용, train 전용 통계 재계산, heldout·debug·미래 누설 방지, 산출물 추적성과 미학습 확인 후 종합 판정한다. 완료 통지가 없으면 1번만 먼저 보고하고 후속 요청 대기.
