# P5-U6: Unity `InteractiveScene` 벽·장애물 배치와 FocusC 서버 레이아웃 대조

- **일시**: 2026-12-18
- **대상 에피소드 / 레이아웃**: `p2_cmu_v1_8288` (`seed=8288`, `layout_id="p2_cmu_v1_8288"`)
- **서버 측 근거**:
  - `data/metadata/p5_focus_v1_layouts.json` (`sha256: 5dfdc79731a57108d1fdec5c3566e4140d2cdef1c8bce29a0908ec7ab8783919`)
  - `python/realtime_p5.py` `Engine` + `Session.handle({"op":"reset","seq":0})` (CPU `torch.set_num_threads(1)`, 임시 복사본 `checkpoints/p5focus_C_H128h16e21_full_s0/best.pt` epoch 6, `param_count=136820`, `env_mode="focus21"`)
- **Unity 측 근거**:
  - `TrainWorld/Assets/LCWM/Scenes/InteractiveScene.unity` (읽기 전용 Additive 로드 후 무저장 닫기)
  - `InteractiveDirector.PlaceRoom("p2_cmu_v1_8288")` + `PlaceChair(env_8288)` + `InteractiveRoomBounds.RebuildFromScene(...)`
  - 원시 측정 JSON: `results/realtime/p5u6_layout_audit/unity_scene_measure.json`
  - 수치 대조 JSON: `results/realtime/p5u6_layout_audit/layout_comparison.json`
- **작업 범위**: 읽기 전용 감사. 장면·코드·체크포인트·학습 산출물 수정 없음.

---

## 1. 종합 판정

- **학습 분포 일치 여부: PASS (서브밀리미터 일치)**.
  - FocusC 서버(`p2_cmu_v1_8288`)의 방 경계, 7개 고정 가구(`sek1`~`sek4`, `bed1`, `bed2`, `tumba_fur`), `SitAnchor` 위치·회전은 Unity `InteractiveScene` 및 `InteractiveRoomBounds` 원시 내벽/장애물과 **최대 0.4 μm / 0.0000°** 이내로 일치한다.
  - `Table`(Table1, scale `0.78`)만 로컬 중심 오프셋 및 반폭 반올림 차이로 **위치 0.0001435 m(0.14 mm), 반폭 -0.000084 m / +0.000168 m, yaw 0.0000°** 차이가 있으며, 16방향 레이 센서 영향은 최대 **0.000657 m(0.66 mm)**로 무시 가능한 수준이다.
- **의도된 설계 구분 3건** (불일치 오류 아님, 수정 시 주의 필요):
  1. `InteractiveRoomBounds.RoomMinX/MaxX/MinZ/MaxZ`는 원시 내벽에서 캐릭터 반경 `0.250000 m`만큼 안쪽으로 축소된 보행 클램프 경계이며, 기본 OFF(표시 전용)이므로 서버 21채널 입력에 영향을 주지 않는다.
  2. 서버 레이아웃은 대상 의자를 장애물에서 제외(`target_chair_excluded=true`, 장애물 8개)하지만, `InteractiveRoomBounds`는 표시용으로 `Chair`(`is_chair=true`)를 포함해 9개를 가진다(접근·착석·기립 시 자동 면제).
  3. **렌더 벽면(`Box066`)과 센서 내벽(`Plane001 ± 0.45 m`) 간 여백**: 서·남·북 벽에서 실제 회벽(`Box066`)이 센서 경계보다 `0.249~0.419 m` 바깥에 있고, 동쪽 창틀(`Box065.min.x = +5.711513 m`)만 정확히 일치한다. 이는 `P5FocusSpec.cs`(학습 전처리)와 `InteractiveRoomBounds.cs` 양쪽이 동일한 `Plane001 ± 0.45 m / Box065` 규약을 공유하기 때문이므로, **실시간 입력은 학습 분포와 정확히 일치**한다.

---

## 2. 항목별 수치 비교

### 2.1 방 내벽 경계 (`[xmin, zmin, xmax, zmax]`, 단위: m)

| 기준 | `xmin` | `zmin` | `xmax` | `zmax` | 서버 대비 차이 (`[Δxmin, Δzmin, Δxmax, Δzmax]`) | 판정 |
|---|---:|---:|---:|---:|---|---|
| 서버 `environment.layout.bounds` | `-5.752563` | `-5.782439` | `+5.711513` | `+5.782439` | 기준 | 기준 |
| Unity `InteractiveRoomBounds` 원시 내벽 (`RoomMin/Max ± 0.25`) | `-5.752563` | `-5.782439` | `+5.711513` | `+5.782439` | `[0.0, -2e-7, -4e-7, +2e-7] m` (`≤ 0.4 μm`) | **일치** |
| Unity `InteractiveRoomBounds` 보행 클램프 (`CharacterRadius=0.25`) | `-5.502563` | `-5.532439` | `+5.461513` | `+5.532439` | `[+0.250000, +0.250000, -0.250000, -0.250000] m` | 의도된 반경 축소 |
| 실제 렌더 벽면 `Box066` 내측 주평면 (참고) | `-6.171` | `-6.100` (`Plane002`: `-6.051`) | `+6.100` (`Box065`: `+5.712`) | `+6.031` | `[-0.419, -0.318, +0.388 (창틀 0.000), +0.249] m` | `Plane001 ± 0.45 m` 규약 공유 |

- `Box066` 내측 벽면은 Unity 메시 삼각형의 면적 가중 평면 분석으로 실측: 서벽(`-X`, A=41.4 m²) `-6.17 m`, 남벽(`-Z`, A=41.9 m²) `-6.10 m`, 북벽(`+Z`, A=41.9 m²) `+6.03 m`, 동벽(`+X`, A=25.5 m²) `+6.10 m` 및 동측 창틀 `Box065.min.x = +5.711513 m`.

### 2.2 장애물 8개 (7개 고정 가구 + 테이블)

회전 부호 규약(`lx = cos*rx - sin*rz`, `lz = sin*rx + cos*rz`)도 `python/model_p5_focus.py`, `P5FocusSpec.cs`, `InteractiveRoomBounds.cs` 3곳이 동일함을 확인했다.

| 이름 | 서버 `(x, z)` (m) | Unity `(x, z)` (m) | 위치 오차 (m) | `Δhalf_x` (m) | `Δhalf_z` (m) | `Δyaw` (deg) | 판정 |
|---|---|---|---:|---:|---:|---:|---|
| `sek1` | `(-2.056682, +5.500000)` | `(-2.056682, +5.500000)` | `0.000000` | `0.000000` | `0.000000` | `0.000000` | **일치** |
| `sek2` | `(-1.016682, +5.500000)` | `(-1.016682, +5.500000)` | `0.000000` | `0.000000` | `0.000000` | `0.000000` | **일치** |
| `sek3` | `(+0.023318, +5.500000)` | `(+0.023318, +5.500000)` | `0.000000` | `0.000000` | `0.000000` | `0.000000` | **일치** |
| `sek4` | `(+1.403318, +5.500000)` | `(+1.403318, +5.500000)` | `0.000000` | `0.000000` | `0.000000` | `0.000000` | **일치** |
| `bed1` | `(+1.030294, -5.050000)` | `(+1.030294, -5.050000)` | `0.000000` | `0.000000` | `0.000000` | `0.000000` | **일치** |
| `bed2` | `(-5.050000, +0.969592)` | `(-5.050000, +0.969592)` | `0.000000` | `0.000000` | `0.000000` | `0.000000` | **일치** |
| `tumba_fur` | `(-5.420000, -3.650000)` | `(-5.420000, -3.650000)` | `0.000000` | `0.000000` | `0.000000` | `0.000000` | **일치** |
| `Table` | `(-0.544172, +2.144519)` | `(-0.544313, +2.144491)` | `0.000144` | `-0.000084` | `+0.000168` | `0.000000` | **미세 반올림 차이 (<0.2 mm)** |

- `Table` 차이 원인: `P5FocusSpec.cs`는 `TableHalfExtents = (0.807084, 0.376832)`와 로컬 중심 `TableLocalCenter = (-0.000027, +0.000141)`을 쓰는 반면, `InteractiveRoomBounds.cs`는 `DefaultTableHalfExtents = (0.807, 0.377)`과 로컬 중심 `(0, 0)`을 사용했다.

### 2.3 의자 장애물 및 `SitAnchor`

| 항목 | 서버 (`reset.environment`) | Unity `InteractiveScene` | 차이 | 판정 |
|---|---|---|---|---|
| `SitAnchor` 위치 (m) | `[-2.204880, 0.480719, 2.114139]` | `[-2.204880, 0.480719, 2.114139]` | `0.000000 m` | **일치** |
| `SitAnchor` 회전 (quat `xyzw`) | `[0, 0.704404116, 0, 0.70979917]` (`yaw 89.562843°`) | `[0, 0.704404116, 0, 0.70979917]` (`yaw 89.562843°`) | `0.000000°` | **일치** |
| 대상 의자 장애물 포함 여부 | 제외 (`target_chair_excluded=true`, 총 8개) | 포함 (`Chair`, `is_chair=true`, `(-2.3180, 2.0980)`, 반폭 `(0.194, 0.217)`, 총 9개) | 의도된 구분 | 서버 16-ray 입력에 미영향 |

### 2.4 16방향 거리 센서(`model_p5_focus.ranges`) 영향 확인

동일 5개 시험 위치(`start_s7`, `origin`, `near_table`, `near_east_wall`, `near_west_decor`)에서 서버 레이아웃과 Unity 원시 내벽 + 장애물(의자 제외)의 16방향 레이 거리를 비교한 결과:

| 시험 위치 | `max |Δrange|` (m) | `mean |Δrange|` (m) |
|---|---:|---:|
| `start_s7` | `0.000657` | `0.000066` |
| `origin` | `0.000062` | `0.000004` |
| `near_table` | `0.000082` | `0.000021` |
| `near_east_wall` | `0.000001` | `0.000000` |
| `near_west_decor` | `0.000333` | `0.000021` |

---

## 3. 정렬 제안 (수정 미수행)

1. **기본 고정 레이아웃(`p2_cmu_v1_8288`)은 즉시 수정 불필요**: 서버와 Unity가 이미 `≤ 0.17 mm` (`16-ray ≤ 0.66 mm`), `0.0000°`로 일치하며, 방 내벽 규약(`Plane001 ± 0.45 m / Box065`)도 학습 전처리(`P5FocusSpec`)와 동일하므로 **서버 측 레이아웃은 변경하지 말 것**(변경 시 재학습 필요).
2. **(선택, 저우선) Unity `InteractiveRoomBounds` 상수 통일**: 완전 일치를 원할 경우 서버가 아니라 **Unity 측** `InteractiveRoomBounds.cs`의 `DefaultTableHalfExtents`/`TableLocalCenter`만 `P5FocusSpec.cs` 상수로 맞추면 0.14 mm 차이를 0으로 줄일 수 있다.
3. **(선택, 향후 커스텀 레이아웃 대비) Unity `LiveProtocol`/`InteractiveDirector`에서 `reset.environment.layout` 소비**: 현재 Unity 클라이언트는 `reset` 응답의 `environment.layout`을 읽지 않고 `P2ManifestLookup.TryGetLayout(episode_id)`로 가구를 복원한다. `p2_cmu_v1_8288`에서는 양쪽이 일치하지만, 향후 `p5_focus_v1`의 다른 에피소드나 커스텀 레이아웃을 실시간으로 띄울 계획이라면 **Unity 측**이 `reset.environment.layout`을 직접 읽어 배치·검증하는 쪽을 권장한다.
