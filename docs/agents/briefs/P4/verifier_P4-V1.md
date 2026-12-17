# P4-V1 Phase 4 (MVP-1) 독립 검증·게이트 판정
읽기 전용. docs/agents/briefs/P4/README.md, PROJECT_SPEC 0.3·0.5·0.9, docs/state_contract.md 0.1, python/README.md "Phase 4 export" 절, results/roundtrip/p4_sim/README.md와 실제 파일을 대조한다. 파일 생성·수정, 재학습, git 작업 금지. Unity는 확인용 읽기·Play 실행만 허용하고 씬·에셋을 저장하지 않는다. 임시 스크립트는 저장소 밖 %TEMP% 새 폴더에 두고 끝나면 지운다.

1. 예측 출처: results/prediction_sequences/p4/의 예측 JSON이 checkpoints/p3t1_{B,C}_full_s0/best.pt와 python/export.py로 재생성되는지(meta의 체크포인트 SHA-256·명령 대조, 일부 파일 재실행 바이트 비교). 미래 GT 비입력. 사전 제작·Teacher 모션이 예측으로 표시되지 않았는지.
2. 윈도우 선택 규칙: manifest.json 규칙이 예측 오차를 보지 않고 행동 이벤트만으로 고르는지 코드로 확인.
3. Unity 재생 일치: SimulationScene이 예측 JSON 값을 보정 없이 적용하는지(스크립트 읽기, 가능하면 결과 프레임 대조). GT 왕복 수치(gt_roundtrip_summary.json) 재확인.
4. Animator 비의존: scene_audit.json·playmode_check.json과 스크립트 확인, Teacher 경로 파일 SHA-256 불변.
5. Unity FK MPJPE·관절 회전 오차 계산 방법 타당성과 fk_mpjpe_summary 수치 일부 재계산.
6. 화면 근거: playback/comparison/imagination 스크린샷이 모델·"모델 예측"/"Teacher GT" 표시와 0.5·1·2초 분기 복제본·경로를 보여주는지 육안 확인.
7. 한계 표기: 첫 예측 프레임 루트 튐, B 장기 발산·착석 전이 오류, MP4 미생성이 보고·문서에 있는지.
collaboration.md 6절 형식, 항목별 PASS/FAIL/UNVERIFIED와 근거, MVP-1 게이트(PROJECT_SPEC 0.9 "실제 모델 모션과 평가 결과 확보") 판정으로 보고한다.
