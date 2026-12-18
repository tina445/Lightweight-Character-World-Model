# P5-U8 선정 모델 실시간 재검증
저장소 CLAUDE.md, docs/state_contract.md 0.1 및 docs/agents/briefs/P5/lead_P5-test-protocol.md 2.4 준수. results/p5focus/p5t3_selection.json 선정 e5 p5focus_C_H128h16e5_full_s0의 best.pt와 eval_frozen.json 해시 대조. U5와 같은 CPU 서버 1스레드, p2_cmu_v1_8288, enableRoomBounds=false, InteractiveScene. 기존 편집 내용 보존, Unity MCP로 안전하게 실행 가능 여부 확인.
drift_idle, sit_hold150, full, keys_sit, ref_nostand 자동 5세션 수행. steps.csv에서 자발 점유 및 기립 없이 점유 해제를 재계산해 gate 카운터와 비교. 차이와 기회 누락 기록. 두 항목 모두 0인지 판정. 발생 시에만 2.4에 따라 e21 동일 조건 재검증, 자동 교체 금지. 통신 오류 세션은 무효로 보존. Animator 감사, 체크포인트 및 서버 소스 해시, 응답 스텝, 30초 표류·착석 밀림·달리기 후 접근·RTT·FPS 보고.
신규 results/realtime/p5u8/ 아래 근거 보존. 실제 사용자 키보드 조작은 미검증으로 분리. 촬영, 구현 변경, 씬 저장, git, test 접근 및 학습 금지. 본인이 띄운 서버만 종료. collaboration.md 6절에 따라 결과·제약과 해시를 lead에 회신. 보드와 로그는 lead가 기록.
