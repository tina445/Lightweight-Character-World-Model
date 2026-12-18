# P5-M11 공통 Teacher 기준 단위 테스트 정정
사용자 e577 승인. 저장소 CLAUDE.md, docs/state_contract.md 0.1 준수. M10에서 실패한 python/tools/test_p5_test_prep.py의 test_test_configs_copy_val_rules만 최소 수정. 두 test 설정 모두 splits.train이 data/processed/p2_cmu_v1/train.npz인지 명시적으로 검증. 다른 규칙·모델별 정규화 검사 유지. 검사 삭제·완화 금지.
M10과 같은 단위 테스트 23건을 CPU에서 재실행. 실제 test 데이터·raw·평가 manifest 접근, 최종 평가·추론, GPU, git 및 위 파일 외 변경 금지. frozen.json SHA256 3bc49d34e716d18a094cafe30b172f37ccff61f261b95a9e6532ab05563371c1 및 동결 코드·설정 불변 전후 확인. 테스트 파일이 동결 대상이면 수정 전 중단.
실행 명령·결과·변경 범위·해시·한계를 collaboration.md 6절에 따라 이 요청에 회신. 보드와 로그는 lead가 통합 기록.
