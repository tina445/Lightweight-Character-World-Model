# P5-U3 실시간 시연용 벽·가구 통과 방지 (`InteractiveScene` 표시 전용 옵션) 보고

- 작성일: 2026-12-17
- 담당 역할: `unity-teacher`
- 대상 씬: `TrainWorld/Assets/LCWM/Scenes/InteractiveScene.unity` (기본값 `enableRoomBounds = false`, 기존 원본 모델 모드 기본 유지)
- 연구 무결성 원칙: **표시 전용(display-only) 보정**이며 모델·서버 상태(`p5-live-1`), 학습 자료, 원본 예측 로그(`steps.csv`), `InteractiveGate` 입력 판정은 전혀 변경하지 않는다. 보정 효과는 모델 정확도/성능 지표로 집계하지 않는다(`summary.json`: `"display_only_not_model_metric": true`).

## 1. 구현 요약

- **신규 파일**: `TrainWorld/Assets/LCWM/Scripts/Interactive/InteractiveRoomBounds.cs`
  - **실제 씬 메시 기반 경계**: `ApplyReset()`의 `PlaceRoom()`/`PlaceChair()` 직후 `P2IndoorRoom/Interior` 바닥(`Plane001`: `[-6.203, 6.203] × [-6.232, 6.232]`)과 창틀(`Box065` `min.x=5.712`)에서 내벽 가용 범위 `[-5.503, 5.462] × [-5.532, 5.532]`(캐릭터 반경 `0.25 m`, 내벽 여백 `0.45 m`)를 산출하고, 활성 `Table`(회전 반영 XZ OBB `0.807 × 0.377 m`), `Decor` 7개(`sek1~4`, `bed1~2`, `tumba_fur` 실제 월드 AABB), `Chair`(회전 반영 XZ OBB `0.194 × 0.217 m`)를 장애물로 등록한다.
  - **연속 스윕(swept) 이동 검사**: 원시 스텝 변위 `delta = rawXZ_t − rawXZ_(t-1)`를 `0.04 m` 이하 미세 스텝으로 분할해 벽·가구 OBB 밖으로 투영·슬라이딩시켜 고속 달리기(`~2.25 m/s`)에서도 관통(tunneling)을 방지한다.
  - **착석 시 좌석 접근 허용**: `Gate.Current != Free`, `chair_occupied == 1`, `sitAvailable == true`, 또는 의자 정면 `1.15 m` 이내 접근 시 `Chair` 장애물을 자동 우회(`chair_bypass=1`)해 착석·기립을 방해하지 않는다.
  - **토글 및 초기화**: 기본 OFF(`enableRoomBounds = false`). 실행 중 `B` 키 또는 Inspector/메뉴(`LCWM > Interactive > Play - Keyboard, Real Server (Display Bounds ON)`)로 켜고 끌 수 있으며, OFF 전환 시 즉시 원본 좌표로 복귀(`div = 0.0000 m`), `R` 리셋 시 누적 괴리가 `0.0000 m`로 초기화된다.
- **연동 수정**:
  - `InteractiveDirector.cs`: 표시 전용 루트 위치 적용(`_state` 및 `steps.csv` 원본 유지), 별도 `bounds_steps.csv`(활성 여부·원본/표시 좌표·스텝 차단량·누적 괴리·충돌 장애물·의자 앵커 거리 괴리) 및 `summary.json` `display_bounds` 기록, `B` 키 토글, HUD 상태·괴리량 표기.
  - `InteractiveHud.cs`: 상태/키 안내 패널에 경계 보정 상태·괴리량·`B` 키 안내 추가.
  - `InteractiveScript.cs`: `bounds_wall_return`, `bounds_table_hit` 검증 스크립트 추가.
  - `InteractiveSceneBuilder.cs`: `Display Bounds ON` 메뉴 및 `LaunchAuto(..., bounds, outputDir)` 옵션 추가(기본 메뉴는 OFF 유지).

## 2. 기존 기록 오프라인 재현 검증 (`offline_replay_summary.json`)

기존 U2 실서버 기록(`steps.csv`)과 `manifest.json` `p2_cmu_v1_8288` 수락 배치를 재사용해(`data/raw`·`test` 미접근) 동일 스윕 알고리즘을 오프라인 재현했다.

| 재사용 U2 세션 | 총 스텝 | 원본 관통 스텝 | 보정 표시 관통 스텝 | 차단 스텝(장애물별) | 최대 누적 괴리 (m) | 최종 괴리 (m) | 최대 의자 거리 불일치 (m) |
|---|---:|---:|---:|---|---:|---:|---:|
| `u2_20261217_172614_auto-drift_walk_real` | 1,890 | **1,503** | **0** | 528 (`wall_+X` 393, `Table` 76, `sek4` 59) | 11.9632 | 11.9632 | 11.9632 |
| `u2_20261217_172400_auto-full_real` | 1,426 | **464** | **0** | 135 (`wall_+Z` 100, `Table` 35) | 1.9235 | 0.0000 (`R` 리셋 후) | 1.8978 |
| `u2_20261217_232326_auto-ref_stand110_real` | 200 | 0 | 0 | 0 | 0.0000 | 0.0000 | 0.0000 |

- 근거 파일: `results/p5/interactive/bounds/offline_replay_summary.json`, `offline_drift_walk_bounds.csv`, `offline_full_bounds.csv`.

## 3. 짧은 실서버 Unity Play 검증 (4세션)

로컬 실서버 `realtime_p5.py` 숨김 프로세스 단독 기동(PID `26980`, 검증 후 본인 PID만 종료·포트 `18765` 해제, 5개 학습 프로세스 `22304/4968/28964/29236/29528` 무영향, `SampleScene` 미수정) 후 `results/p5/interactive/bounds/sessions/`에 4세션을 기록했다. 전 세션 프로토콜/서버/타임아웃 오류 0, 서버 `last_seq` == Unity `last_seq_sent`, `unrecorded_responses_at_end == 0`. (`input_source="auto"`, 수동 조작 아님.)

| 세션 ID | 시나리오·옵션 | 스텝(`sent`/`ok`/서버 `last_seq`) | 차단 스텝(장애물) | 최대 누적 괴리 (m) | 최종 괴리 (m) | 최대 의자 거리 불일치 (m) | 핵심 확인 |
|---|---|---|---|---:|---:|---:|---|
| `u2_20261217_234111_auto-bounds_wall_return_real` | 벽 달리기→180° 되돌아오기→B OFF→B ON+R 리셋 | 245 / 245 / `20` | 97 (`wall_+Z` 64, `sek1` 33) | **2.757** | **0.000** (`R` 후) | **2.699** | `seq 90` 벽 차단(`raw_z=7.48` vs `disp_z=5.53`), 되돌아오기 즉시 이탈(`disp_z 5.53→4.02`), B OFF 즉시 `div=0`, R 리셋 후 `div=0` |
| `u2_20261217_234142_auto-bounds_table_hit_real` | 테이블 직진 충돌→이탈 (ON) | 178 / 178 / `178` | 68 (`Table` 68) | **1.071** | **1.071** | **1.057** | `seq 51~93` 테이블 관통 방지(`raw_x=-0.40` vs `disp_x=-1.17`) |
| `u2_20261217_234207_auto-keys_stand110_real` | 의자 접근·착석·`seq 110` 기립 (ON) | 200 / 200 / `200` | **0** | **0.000** | **0.000** | **0.000** | `sit_occupied=1`(+27), `stand_released=1`(+9), `steps.csv` 원본과 200/200행 완전 일치(`diff_rows=0`) |
| `u2_20261217_234233_auto-keys_stand110_real` | 동일 경로 기능 해제 (OFF, 기본값) | 200 / 200 / `200` | **0** | **0.000** | **0.000** | **0.000** | 기존 U2 `u2_20261217_231545_auto-keys_stand110_real`과 200/200행 완전 일치(`diff_rows=0`) |

- 대표 스크린샷:
  - 벽 차단: `sessions/u2_20261217_234111_auto-bounds_wall_return_real/01_bwr_wall_seq91.png`
  - 테이블 차단: `sessions/u2_20261217_234142_auto-bounds_table_hit_real/01_btbl_hit_seq93.png`
  - 경계 ON 착석 허용: `sessions/u2_20261217_234207_auto-keys_stand110_real/01_k110_seated_seq75.png`

## 4. 누적 괴리·되돌아오기·의자 접근 시 좌표 불일치 점검 및 한계

1. **되돌아오기 반응 vs 누적 괴리 트레이드오프**:
   - 본 구현은 증분 델타 스윕(`display_t = sweep(display_(t-1) + raw_delta)`)을 채택해 벽·테이블에서 방향을 돌릴 때 벽에 붙어 멈추는 현상 없이 즉시 실내로 되돌아올 수 있다(`bounds_wall_return` `seq 155→215`: `disp_z 5.53→4.02 m`).
   - 반면 한 번 벽·가구에 막히면 모델 내부 상태(`raw`)는 벽/테이블 너머로 계속 진행하므로, 되돌아온 뒤에도 **누적 괴리(`|display − raw|`)가 `R` 리셋 또는 `B` 해제 전까지 남는다**(`bounds_wall_return` 2.757 m, `bounds_table_hit` 1.071 m, `drift_walk` 11.963 m).
2. **의자 접근 시 좌표 불일치**:
   - 벽·가구와 충돌하지 않은 정상 경로(`keys_stand110` ON)에서는 `chair_mismatch = 0.000 m`로 의자 접근·착석·기립이 원본과 완전히 동일하다.
   - 그러나 **벽·가구 충돌로 누적 괴리가 생긴 상태에서 `R` 리셋 없이 의자에 접근하면**, `InteractiveGate`와 월드 모델은 원본 좌표(`raw`) 기준으로 착석 거리·각도와 좌석 이동을 계산하는 반면 화면 캐릭터는 표시 좌표(`display`)에 있으므로 최대 `1.06~2.70 m` 수준의 시각적 의자 위치 불일치가 발생할 수 있다. 따라서 시연 중 큰 괴리가 누적되면 HUD의 `괴리` 수치를 보고 `R`로 리셋하거나 `B`로 원본 모드로 전환해야 한다.
3. **미검증**: 사람 수동 키보드 조작(실시간 `B` 키 토글 포함)은 `[미검증]`.
