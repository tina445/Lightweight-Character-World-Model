# P6-M2 e5 시연 자료 생성 및 검증
사용자 #67 e616 승인. CLAUDE.md, docs/state_contract.md 0.1, docs/report/video_shotlist.md 준수. P2 val 8400 s020 직진·달리기, 8404 s026 좌회전, 8402 s061 착석·기립 고정. e5만 사용. 학습 미사용·선정 사용 val로 표시. test 경로·원자료 접근, 평가 재실행, 재학습, git, 외부 전송, 기존 산출물 덮어쓰기, 공용 보드·로그 수정 금지. collaboration.md 6절 형식으로 근거·검증 및 미검증·계약 영향·조치·다음 담당 회신.
M1 회신 msg_39f6b4e0cdb5의 최소안 실행. 구현은 python/export_p5.py, python/tools/test_export_p5.py 두 신규 파일만. CPU 1스레드, p5focus_C_H128h16e5_full_s0 best.pt(051896d2…), focus 정규화(3d3c0a9d…) 동결 해시 전체 대조. p2 val.npz와 해당 raw 84xx만 사용. P4 export 재실행 금지.
results/prediction_sequences/p6_e5/ 배타 생성. 사례별 GT와 예측 각각 128상태(8+120), 동일 문맥에서 stop/straight/run/turn_left/turn_right/sit 각 69상태. 이동 입력 0.9. 공통 예측 상태 8 이후 분기, 비교는 기록 행동, 미래 GT 상태는 입력 금지. 계약상 T+1, 환경·원천 ID, e5 고유 표시, 출처·선정규칙·해시·경로·명령 manifest 포함.
완료 조건은 미래 상태 교란 시 예측 불변, 문맥·상태 8 동일성, T+1, test 경로 사전 거부, 임시 경로 재생성 해시 일치, test 미접근 회귀 검사. 분기별 실제 거동 관찰 및 Unity 로드 경로 회신. 실패 시 예측 품질에 따라 후보를 교체하지 않는다.
