# P2-P1 Python 전처리
#16 e151 사용자 승인. docs/agents/briefs/P2/README.md 필독. python/dataset, python/preprocess 및 data/metadata, processed, normalization 소유 범위에서 구현한다. 원본 생성과 병렬로 시작해 p1t7_v3를 임시 테스트에만 사용한다. 신규 배치 준비 전이면 구현·테스트 결과를 먼저 보고하고 최종 적용은 lead의 생성 완료 통지에 이어간다.
- 계약 0.1 §3대로 state/action/environment/next_state 및 에피소드 경계, 고정 채널 순서, 6D 회전·yaw와 역변환 구현. accepted만 사용, debug·미래값 누설 방지. 좌표계·단위·채널·버전·해시 메타 기록. 에피소드 기준 분할 후 train만 정규화 통계 계산, 상수 채널 처리. 평가 시드 분리·누락·중복·비유한값·잘못된 출처와 제외 목록, manifest 불일치 검사.
- 원본 변조 없이 NPZ 등 재현 가능한 산출물, 사용 명령과 테스트를 남긴다. T+1 정렬, 역변환 오차, 경계, 평가값 변경 시 train 통계 불변과 누설 방지 회귀 검사. 본 배치만 최종 처리하고 heldout_plan.json의 실제 생성 내역을 별도 확인 후 갱신. 분할별 분포·한계를 보고한다. 학습 금지.
