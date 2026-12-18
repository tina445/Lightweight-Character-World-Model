# P1-P2 신규 배치 독립 집계
계약 0.1. data/raw/p1t7_v3만 대상으로 --require-eligible 및 제외 목록, T+1, 속도·행동 분포, sit/stand 수락과 실제 점유·해제 횟수와 지연을 집계한다. results/roundtrip/p1t7/manifest.json 배치·seed와 비교하고 집계 근거를 data/metadata 아래 별도 보존한다. 7200~7299를 학습 제외 예약한 heldout_plan.json을 작성한다. 실제 생성된 평가 데이터와 구분한다. 기존 15건 및 타 배치 혼입 금지. 원본·계약 수정 및 Phase 2·학습 금지. 로그와 보드 P1-P2 행에 근거를 남기고 collaboration.md 6절대로 보고한다.
