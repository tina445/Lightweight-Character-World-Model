# P6-D5a 재현 가이드와 촬영 대본 정합성 수정
저장소 CLAUDE.md, docs/state_contract.md 0.1, collaboration.md 6절 준수. 원 담당 봇이 문서만 보정.
1. docs/report/reproducibility_guide.md와 README.md의 T3 예정 명령을 docs/agents/briefs/P5/lead_P5-T3-eval.md 최신 승인본과 대조. OMP/MKL 2, 두 run --device cpu, idle_probe만 1스레드 승인 및 e5/e21 출력 경로, JSON 집계, 기존 drift 결과 보호, 완료 조건과 실제 실행 범위 일치 확인.
2. docs/report/video_shotlist.md 및 가이드와 README 영상 설명을 P5-U7 결과에 맞게 수정. 기존 1280×720 seq_* 3~13장은 참고 스틸만. 학습 종료 후 Unity Game View 1080p OBS 전용 씬 녹화와 오디오·드롭 점검 계획으로 정정. S1 원본 TeacherScene 보존, 실내 오프닝은 SimulationScene GT로 명시. S2 분할 배지, S3·4 OBS 녹화와 발산 프레임 이탈 주의, S5 7205__s054 우선·7202 대체각과 천장 제약, S6 와이드 그래프 상하 배치, P2 HUD에 없는 표기는 확인 후 편집. 실제 촬영 미검증 명시.
중복·모순 및 경로 확인 후 결과 회신. Word·코드·git·GPU·Unity·OBS·test·공용 보드와 로그 미변경.
