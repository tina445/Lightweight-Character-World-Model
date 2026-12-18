# P4-D1 Phase 2·3 결과 문서화
docs/agents/briefs/P4/README.md 필독. 소유 범위(README.md, docs/**, DEVELOPMENT_LOG 상단 요약·끝 항목 추가)에서 작업한다. 수치는 근거 파일에 있는 것만 쓴다.

- docs/ 아래 실험 결과 문서(기존 docs/experiment_notes.md나 methodology.md 구조를 따름)에 Phase 2 데이터셋(300 에피소드, 분할, 생성 환경, 검증)과 Phase 3 B/C 결과를 정리한다. 근거: results/p3t1_{val,test}_table.md, results/metrics.csv, results/efficiency.csv, results/figures/p3t1_*, DEVELOPMENT_LOG P2·P3 항목.
- 반드시 적을 한계: 모델 A 없음으로 경량화 주장 불가, 학습 시드 1개, 조기 종료 미발동(50 epoch 상한), h1에서 정지 기준선이 최선이며 그중 복원 한계 비중, 전 에피소드 의자 활성·좌석 높이 고정, test 7230~7299 미생성, 루트 변화량 변형 시 test 재개봉 사전 기록, 지연 재측정 편차 10~20%.
- README.md 진행 상황 갱신.
- 보고: collaboration.md 6절.
