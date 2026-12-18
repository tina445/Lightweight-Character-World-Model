# P5-M9 승인된 M8의 val 회귀 증거 보존과 정규화 대조
CLAUDE.md, docs/state_contract.md 0.1, collaboration.md 6절 준수. verifier V5 후속. 지금은 train/val 전용, CPU 2스레드. 코드·설정·기존 산출물·git 변경 금지. test.npz·raw 72xx·test manifest·전체 원자료 접근, test 설정 실행, GPU 금지.
B1 신뢰된 로컬 best.pt 6개의 norm_sha256을 실제 설정별 normalization 파일 SHA256과 읽기 전용으로 대조. e5/e21은 focusnorm, p5cap H128h16 및 p5t1 A/B/C는 p2norm. hold는 체크포인트 없는 기준선이므로 p2norm 설정과 경로를 별도 확인. 불일치 시 중지. 대응표와 실행 조건을 보존한다.
M8 val 회귀에서 삭제된 증거를 독립 경로에 재생성. e5/e21 val 주요 결과, probes, long_analysis, p5cap 비교의 명령·종료 코드·수치 차이 및 원천 해시와 비교용 출력 JSON을 results/test_final/logs/ 아래 고유 M9 폴더에 보존. 기존 원본 코드 사본이 없으면 전후 동일성 미검증을 분리하고 임의 복원 금지. 실행 전 val 전용 경로 확인. B2 양쪽 p2 train 기준 적용 가능성은 정적 확인만. 완료 시 경로와 한계 회신.
## B3 동결 체크리스트 보완안 (최종 동결 아님)
verifier_P5-V5.md 25개 + 아래 10개. 이후 승인된 설정 최종 해시로 대체. test.npz, 원본 p2 창과 focus 창, 두 반응성 목록, 승인 시 raw 30건, 선정 판정값·근거 해시, 모델별 대응표, CPU OMP/MKL 2 및 명령 포함. 기존 p2 창 재생성 금지. 두 창·프로브의 전체 배열·순서·원천·개수·규칙·분할 및 공통 기준 채택 시 train_reference 동일성 불일치 시 추론 전 중단. 근육 비교는 공통 95채널 사용. 덮어쓰기 금지. 이번에는 test 및 frozen.json 생성 금지.
0DAA27C8A496F10CC030948A6F9EA25419FB825A284EFE1BA291A494D2AB342D  python\configs\eval_p2_cmu_v1.json
9D7B8056F7439B4F32F0A74A0FFC9F14667AB8474F0CD0B6AA9C575F79CEE280  python\dataset.py
013E05DCCDEA36C9925441190ABFEFA7A235C3432866EB8F5620B0EA70E50EFE  python\evaluate_efficiency.py
84DC9A2ED55931B3FA5F50170AD34707EBFBBB6F498F7D7F9F5425D5DF0F188E  python\preprocess.py
F085A5E3415CE48013CD21EC157CD0D5122C838FFE9C9592F87DA0BFAADF10E9  data\normalization\p2_cmu_v1.json
DC6B6510798950C43C284E04F38D84DB390C50F2AAF5ECBC25FDD0C7FFB3167A  data\metadata\p2_cmu_v1_preprocess.json
ECFE4BCE612B9D88DC4CB8B230456908570ACAC4140B6B0A7B4A813F5F6B164E  data\processed\p2_cmu_v1\train.npz
3D3C0A9DD8C4ECD3B2C71FEFB8F81583429EF36FF1FFE60B389AD324494C7438  data\normalization\p5_focus_v1.json
3981F26EE26802D65038B6A7C5E8723BC2678315A4A99A1B6A55BA9637EED0CA  data\metadata\p5_focus_v1_preprocess.json
91DE8FD7C41238EE164788182E1D79A1C0F12FE6F6F89F49533CDD2096561900  data\processed\p5_focus_v1\train.npz
