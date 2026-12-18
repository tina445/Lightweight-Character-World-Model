# P1-C1 CMU 계약 협의안 · model-dev 의견 및 lead 검토
계약 초안 검토용. Unity가 실측과 일치하는지 확인하고 답장한 뒤 계약에 최종 선택과 근거를 기록한다. 검증기 구현은 계약 확정 통지 뒤 진행한다.
## 시간 및 입력 정렬
1~6, 15. 고정 30 Hz, 상대 time[t]=t/30, 매 dt 허용 오차 1e-4 s 제안. root_velocity는 실측 시간차를 쓴 후방 차분, abs 1e-3 m/s + rel 1e-2. 리셋은 에피소드 경계에서만 한다. 좌석 정렬은 순간 이동 없이 보간한다. 비유한 값은 쓰기 전 거부, float32는 G9 또는 R 권장.
7, 11~14, 16. v0.1 문자열은 0.1, humanpose, 매 파일 muscle_names 순서와 count 95 및 실측 humanScale 기록. environment는 의자 비활성에도 유지, 의자 null과 영점 및 단위 회전. 계약 2절 기본 필드 필수, debug는 선택. generator는 manual, sequence, model, synthetic_fixture. muscle 절댓값 1.5 초과, 속도 5 m/s 초과, yaw 360도/s 초과는 경고 제안.
8. 실제 수락 입력을 기록한다. 원 입력은 debug.raw_action 선택. moveForward [0,1], run 이진, turn [-1,1], 전진 0이면 run과 turn 0. 착석·기립 중 이동 입력 0. 동시 sit/stand 금지. 보행·달리기별 turn 양 끝값의 실제 yaw 응답을 기록한다.
## 113_15 전환 검증
9~10. f0 제거 후에도 원본 프레임 번호 보존. 앵커 정렬 후 f42부터 착석, f68 점유 시작, f94 이상 f136 미만 유지 반복, stand 입력으로 f136 숙임 시작, f146 점유 해제, f172에서 Locomotion 복귀 우선 검토. 접근과 이탈을 포함하면 적용 구간 별도 기록. clip과 clip_frame을 검증용 debug에 남긴다.
actions[t]로 states[t+1]이 f42가 되면 f68은 states[t+27]이다. stand의 states[t+1]이 f136이면 f146은 states[t+11]이다. 26과 10은 첫 재생 상태 기준 차이다. 이 계산은 1스텝 1원본 프레임 전제다. 블렌드·재생속도 반영 후 실제 전환을 측정하고 meta.action_semantics에 기준과 지연을 명시한다. 점유 전후 1스텝과 유지 길이가 다른 사례를 검증한다.
## 출처
17~18. docs/asset_sources.md에 조건 기록됨. meta.motion_source 필수. dataset, provider, revision, 실제 사용 clips 및 원본별 전체 SHA-256을 권장한다. 로그는 앞 16자리뿐이므로 원본에서 전체 해시를 산출하고 고정 revision의 배포 해시와 대조한다. model-dev는 data/metadata/motion_source_allowlist.json에 확인 목록을 관리한다. 누락 필수값은 실패, 미확인·혼합·합성·Mixamo·불일치는 학습 평가 제외, --require-eligible이면 실패. 출처 확인만으로 Phase 게이트 통과가 되지 않는다.
## Unity 답장 요청
착석 시작, 기립 시작과 유지 반복, 이탈 여부, 고정 스텝, 유효 입력 기록, SHA-256 기록 형태, turn 양 끝의 응답 7개를 lead에게 답장한다. 미실측은 명시하고 이동 구현을 계속한다.
