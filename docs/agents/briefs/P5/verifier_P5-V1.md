# P5-V1 시드 0 검증 분할 독립 판정
CLAUDE.md, .claude/agents/verifier.md, docs/agents/briefs/P5/README.md 및 T1·E1 기준을 읽고 P5-T1 완료본을 독립 점검한다. 저장소 읽기 전용. train/val만 허용. test 접근, 재학습, Unity, git, 기존 결과 덮어쓰기 금지.
- 모델·평가 코드에서 문맥 이후 미래 정답 및 debug 누설, s7 기준 a7 첫 분기 정렬, 분기 독립성, 학습 기반 이동 누적과 공통 평가 조건 확인.
- results/p5/의 원자료와 실행 설정, 모델별 history·summary, metrics_p5.csv, p5_val_summary.csv, p5_val_table.md 및 DEVELOPMENT_LOG 16:40을 대조하고 주요 수치를 독립 재집계. 체크포인트 선택, 파라미터·단독 지연과 병렬 시간 구분 확인.
- P3-C 대비 A/B/C의 60·120스텝 위치·자세·점유, 착석 IoU와 성공률, 양방향 회전과 속도의 Teacher 대비 비율을 구분. P3-B speed order 0.40 보고와 표 0.4792의 기준 시점 차이 또는 오류 확인. 시드 하나, C 수렴 여부와 장기 악화 등 한계 검토.
- 항목별 PASS/FAIL/미검증 근거와 명령, 차단 여부, 조치 담당을 lead에 회신. 이번 판정은 검증 분할 비교에 한정.