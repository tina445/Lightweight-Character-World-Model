# P5-V2 선정과 실시간 자동 검증 독립 판정
CLAUDE.md, docs/state_contract.md 0.1, docs/agents/briefs/P5/lead_P5-test-protocol.md 2절과 8절, lead_P5-T3-eval.md 적용. 기존 train/val 평가 및 실시간 산출물만 읽기 전용 감사. test 파일·원자료·전체 데이터 검증기 접근 금지. GPU·Unity·모델 실행, 파일 수정 및 git 금지.
results/p5focus/eval_frozen.json, eval_logs, p5t3_selection 및 원본 CSV·JSON으로 모델 출처, 정규화, 4조건, 동률식과 e5 선정 재계산. idle_probe 1스레드 승인, 절대 경로 재실행, recorded_stand 키 차이와 스냅샷 표기, 지연 비교 및 한계 검토.
results/realtime/p5u8/의 e5/sessions 각 steps.csv와 summary, 서버 로그, scene_audit를 대조. 5세션 유효성, 게이트와 독립 점유 재계산, Animator, 체크포인트 해시, 표시 보정, 지연·표류·복구 확인. full 접근 각도 타임아웃으로 착석 기회 누락, 다른 3세션 범위와 수동 키보드 미검증을 구분. 2.4상 교체 여부와 별도 시연 제약 판단.
collaboration.md 6절에 따라 근거와 차단 사항, 선정 및 실시간 각 PASS/조건부/FAIL, 승인된 결함 수정과 4절 준비 진행 가능 여부를 회신. test 실행 및 다음 Phase 판정은 제외.
