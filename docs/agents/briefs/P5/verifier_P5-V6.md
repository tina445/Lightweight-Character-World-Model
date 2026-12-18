# P5-V6 최종 test 입력 독립 검증
CLAUDE.md, docs/state_contract.md 0.1, lead_P5-test-protocol.md, model-dev_P5-M10-freeze.md 준수. 사용자 e558 입력 독립 검토 승인. e567 독립 통과 후 별도 담당이 추론하므로 검토자는 읽기 전용, test 추론·성능 집계·baseline·export·파일 변경·GPU·Unity·git 금지. raw 72xx 30건은 해시만 계산, 파싱 금지.
results/test_final/frozen.json SHA256 3bc49d34e716d18a094cafe30b172f37ccff61f261b95a9e6532ab05563371c1 및 실제 파일 해시, M9 회귀 증거와 M10 로그, 선택 근거, 정규화 대응, 30 ID 분리와 레이아웃, 326창·106프로브 전 배열과 순서·공통 p2 train_reference를 독립 재계산. 기존 파일 재생성 금지.
실패한 test_test_configs_copy_val_rules가 e558 이전 기대값 문제인지, 실행 차단인지 독립 판정. 향후 명령은 제안이므로 실제 인자·출력 경로 충돌·정규화·hold·장기 분석·실행 조건·재실행 방지·필수 지표 누락 확인. 95개 공통 근육 지표와 GPU 효율 측정 분리 유의.
collaboration.md 6절 형식으로 실행 전 PASS 또는 차단, 근거·한계·정확한 실행 권고를 lead에 회신. 다른 요청과 중복 시 1회만 검토.
