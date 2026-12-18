# P6-D8 상태 기반 월드 모델 논문 v3 및 재현 문서
CLAUDE.md, docs/state_contract.md 0.1 준수. IEEE 보고서와 일관성 유지. 구현·설정·git·보드·공용로그·동결 산출물 수정, test 원자료 접근, 평가·추론·Unity·녹화 금지. collaboration.md 6절 형식으로 근거·검증/미검증·계약 영향·필요 조치·다음 담당을 회신.
원 담당 lcwm-docs 직접 수행. docs/report/LCWM_state_based_world_model_draft_v2.docx 보존, 동일 경로 _v3.docx 신규 작성. 한국어 IEEE 2단, State-Based World Model 중심. D4 구조도와 흐름도를 최신 결과에 맞게 별도 사본으로 갱신해 삽입, 정량 그림 7종 유지 및 번호 동기화. docs/report_draft.md·README.md·docs/report/reproducibility_guide.md의 결과와 실행 안내도 정합화. 영상은 미촬영, shotlist 유지.
results/p5focus/p5t3_selection, results/test_final/test_final_results.csv 및 근거 JSON, results/realtime/p5u8,p5u9/manual_session_analysis.json 활용. val 선정 e5와 test 보고 구분, e21 우세 지표 병기. 95근육 공통, 단일 시드, test 과거 사용, 착석 n=10, 4f는 보행 중 직진/정지 분기, e5 정지 출발 7f. 효율은 Unity Editor 3개 동시 실행 참고치. U8 접근 실패와 U9 수동 5174스텝 착석 수락 7 중 성공 4, 각도 거절 별도 1, 기립 4/4, R 미관찰, 종료시각과 FPS 제외. 수동 단일 세션과 자동 평가 분리. 원인 추정 단정 금지.
완료 조건은 수치·인용·그림 대조, Word 전체 렌더링 점검 및 파일 경로·해시 보고.
