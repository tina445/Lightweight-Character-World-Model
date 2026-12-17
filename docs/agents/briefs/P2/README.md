# Phase 2 원본·전처리 공통 기준
사용자 #16 e151 승인과 P1-V1 통과 후 시작한다. CLAUDE.md의 Phase 1 실행 범위·5천 프레임 제한은 해당 단계에만 적용한다. PROJECT_SPEC 0절, docs/state_contract.md 0.1 §3, docs/agents/collaboration.md 준수. 학습·모델 구현·git 작업·원본 덮어쓰기 금지. 역할별 근거와 검증·미검증을 로그 끝과 보드 담당 행 및 lead에게 보고한다.

P2-T1은 data/raw/p2_cmu_v1/ 아래 새 JSON, results/roundtrip/p2_cmu_v1/ 아래 manifest와 검사 근거를 저장한다. 이 배치만 최종 P2-P1에 사용. 300 에피소드 목표, 30,000~60,000 상태 프레임. 에피소드 단위 80/10/10으로 train 8100~8339, validation 8400~8429, test 7200~7229. 모두 양끝 포함. meta.generator.seed로 구분한다. 7200~7299 전체 평가 전용으로 유지하고 생성한 것만 등록한다. 총량 범위를 벗어날 것으로 예상하면 10개 단위 비율을 보존해 조정 전 lead에 알린다. 각 분할에 직진·달리기·양방향 회전·착석 포함. 진단·P1·Mixamo·합성·실패·제외 목록 및 중복 기록은 섞지 않는다.
사용자 추가 요청 4ff736ce. Furniture_ges1 방·가구와 Tables and Chairs 에셋을 실제 생성 환경에 적용한다. 가구 배치와 환경 버전을 manifest로 추적하고 동선·착석 접근 및 복수 시드 화면을 확인한다. 기존 6건 예비 실행은 본 배치와 분리한다.
