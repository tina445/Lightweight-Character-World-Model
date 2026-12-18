# 메타버스컴퓨팅 기말고사 대체 프로젝트 안내 (2026) — 요약

원문: `pdf/course_project_2026.pdf` (14쪽 슬라이드, 국민대학교 소프트웨어융합대학 Visual Computing Lab). 2026-12-17에 원문을 직접 읽고 정리했다.

## 제출 요건
- 주제는 **(1) Neural Radiance Fields** 또는 **(2) World Models** 범주로 분류될 수 있어야 한다. 본 프로젝트는 World Models 범주다.
- 보고서는 **논문 형식**이어야 하고, **구동 장면을 담은 유튜브 동영상 링크**를 포함해야 한다.
- 주제 선정 참고 목록: Awesome-NeRF, awesome-3D-gaussian-splatting, tiny NeRF, Awesome-World-Models, tinyworlds. 또는 추천 주제 중에서 고른다.

## 추천 주제 (참고)
1. LLM 기반 자연어 명령 3DGS 장면 편집기 (NeRF 계열)
2. LLM 기반 3DGS 공간 합성 시스템 (NeRF 계열)
3. World Model 기반 실공간 디지털 트윈: 실공간 영상으로 경량 World Model(RSSM/DreamerV3 계열 또는 비디오 예측 트랜스포머)을 학습하고 미래 상태 예측을 시각화한다.
4. World Model로부터 3D 모델링·렌더링 데이터 추출: 경량 World Model의 예측과 잠재 공간에서 Blender용 카메라 경로와 공간 구조를 뽑아 재현하고 비교한다.

본 프로젝트(구조화 상태 기반 캐릭터 World Model + Unity/VRM 렌더링)는 추천 주제 그대로가 아니라 World Models 범주의 자체 주제다.
주제 4의 "World Model 출력 → 3D 그래픽스 도구에서 재현" 방향과 겹치는 부분이 있어 보고서에서 연결점으로 쓸 수 있다.

## 보고서 공통 작성 지침 (5단계 구조, 필수)
1. **서론 (Introduction):** 연구 동기와 배경(메타버스컴퓨팅에서의 중요성), 해결하려는 문제(기존 방식의 한계), 주요 기여.
2. **관련 연구 (Related Work):** 핵심 기술의 최신 동향 리뷰, 기존 연구와의 차별점.
3. **방법론 (Methodology):** 데이터 입력부터 모델 추론, 최종 출력과 렌더링까지 전체 파이프라인을 구조도나 순서도로 보인다. World Model 주제라면 상태 전이 모델 구조, 잠재 공간 활용 방식, 3D 데이터 추출·연동 방법을 다룬다.
4. **실험 및 결과 (Experiments & Results):** 실험 설정(데이터셋, 평가 방식). 정성 평가로 결과 캡처와 분석, 영상 주요 장면 설명과 스틸 컷. 정량 평가로 추론 속도(FPS), 렌더링 해상도, 예측 오차 등을 표나 그래프로.
5. **결론 및 향후 과제 (Conclusion & Future Work):** 성과 요약, 한계(예: 하드웨어 메모리 제약, 예측 오차)의 솔직한 분석과 개선 방향.
