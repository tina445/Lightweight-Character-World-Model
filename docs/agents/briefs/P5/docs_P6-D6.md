# P6-D6 Word 논문 검수 반영
원 담당 lcwm-docs 직접 수행. CLAUDE.md, docs/state_contract.md 0.1, collaboration.md 6절 준수. docs/report/LCWM_state_based_world_model_draft.docx 보존, 같은 폴더에 LCWM_state_based_world_model_draft_v2.docx 신규 작성. IEEE 한국어 2단, State-Based World Model 중심, 기존 편집 표 6개·검수 그림 7개 유지. 미확정 결과·TODO 제외. 아래 P5-V4 의견을 기존 근거와 대조해 반영.
H1 초록·IV.E·한계·결론에서 P5 체크포인트와 변형 선택 및 보고가 같은 val이고 선택 편향이 남으며 해당 모델 독립 test 미평가임을 명시. 기립·무입력은 train 고정 문맥.
H2 은닉 폭 확대보다 전반적으로 우월하다는 주장 삭제. H128h16의 h60·성장비·무입력 장점, H256의 h15·120 root와 착석 IoU 우세, 끊김·기립 동률 구분.
M1 AnimeGamer VRAM은 논문 대신 공식 GitHub README 인용. M2 결론 300건 기록과 test 3건 455프레임 재현 분리. M3 TABLE V 원측정 94.80 ms와 TABLE VI·Fig.7 재측정 92.93 ms 구별. 단일 스텝 최대 1.49와 범위에 측정군 명시. M4 TABLE V h120 chair는 일반 accuracy로 명명, balanced와 구분. M5 P5-A·H512는 50번째 patience 종료, H128h16 마지막 best와 미수렴 가능성 구분.
L1 TABLE IV 고정 모델 test 6창 명시. L2 오라클 범위 val·test 합산 명시. L3 TABLE I 12건 기록 계약 검사와 IV.A 초기 재현 3건 ID 구분. L4 TABLE VI 끊김 에피소드 /10 단위. L5 IV.D P3-C 대비 P5 초기 착석 지표 후퇴 명시. L6 VRM 사양·UniVRM·아바타 라이선스 출처 분리, [3] DOI 확인, 온라인 열람일은 실제 확인분만, State World Models 초록·프로젝트 근거 범위 준수. L7 제목 기반 중복 제거, h16 훈련 창 에피소드당 8개 감소 설명.
현재 결과표와 기존 기록만 사용. test 원자료·학습 파일 접근 및 재검증 실행, 코드·git·GPU·Unity·다른 문서 변경 금지. 전 페이지 렌더 검수, 인용·수치 재대조 후 14건별 조치와 미검증 범위, 파일 경로 회신. 공용 보드 및 로그 lead 담당.
