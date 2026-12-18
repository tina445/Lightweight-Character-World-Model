# P5-M8 val·U8·V2 완료, 기존 승인분 착수
lead의 수정 보류를 해제한다. 기존 담당 작업 35와 42를 지금 이어서 실행하라. CLAUDE.md, docs/state_contract.md 0.1 및 lead_P5-test-protocol.md 4절 준수.
1. 사용자 승인 e344 두 결함만 수정. model_p5_focus.load_checkpoint의 실제 FocusC 로딩, p5_idle_probe의 상대 및 외부 --out 종료 오류. 기존 로더·진단 결과 유지, 회귀 검사 포함. sit_drift 표기 오류는 승인 범위 밖이므로 수정하지 않는다.
2. e383 승인 범위에서 test 레이아웃 별도 생성(기보고 입력 목록, 4.2 허용 manifest 필드만, source_dataset 및 입력·출력 sha 기록), evaluate_p5 및 p5_long_analysis의 split 설정화와 4.1 설정 두 개 작성. 기본 val 유지. 기존 val과 비트 동일성 독립 경로 회귀 및 차이 보고. 기존 결과와 eval_frozen.json 보존.
test 상태열·test.npz 접근, test 창·프로브 생성과 실행, 모델 재학습, 다른 코드 수정, git·Unity 금지. 미생성 manifest는 명시하고 4.3 동결용 변경 전후 해시와 잔여 항목을 보고. 실제 test는 별도 승인 후. collaboration.md 6절 형식으로 결과와 회귀 근거·미검증·차단 사유를 이 요청에 회신. 보드는 lead 담당.
