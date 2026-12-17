# P5-U2 Unity 실시간 조작 및 의자 상호작용 (`InteractiveScene`) 검증 보고

- 작성일: 2026-12-17
- 담당 역할: `unity-teacher`
- 씬: `TrainWorld/Assets/LCWM/Scenes/InteractiveScene.unity` (기존 `TeacherScene`, `SimulationScene`, `SampleScene` 미수정·보존)
- 프로토콜: `p5-live-1` (`TCP 127.0.0.1:18765`, UTF-8 JSON 1줄+LF, 연결당 독립 상태, 요청 1건 직렬, `LiveProtocol.Info.checkpoint` 객체 스키마 일치)
- 실연결 체크포인트: `p5t1_C_full_s0` (`kind=C`, `epoch=50`, `hidden_dim=128`, `param_count=130676`, `sha256=1e58850ce3454e186a55856474e63f12dd2666759bf741e4bb7b7507189cd744`, 고정 문맥 `p2_cmu_v1_8288`, `seed=8288`, `context_t=7`)

## 1. 구현 요약 및 연구 무결성 감사

- **코드 경로**
  - `TrainWorld/Assets/LCWM/Scripts/Interactive/LiveProtocol.cs`: `p5-live-1` 요청/응답 직렬화·파싱 및 유한값/길이/순번 검사 (`CheckpointInfo` 객체 스키마를 `results/p5/interactive/server/p5m2_live_300_check.json`과 일치)
  - `TrainWorld/Assets/LCWM/Scripts/Interactive/LiveClient.cs`: 워커 스레드 비동기 TCP 통신, 타임아웃(연결 1s·reset 5s·step 2s), 연결 끊김 시 안전 정지(in-flight 정리 포함) 및 1s 주기 자동 재연결
  - `TrainWorld/Assets/LCWM/Scripts/Interactive/InteractiveGate.cs`: 계약 0.1 §4 입력 게이트(W=0.9, A/D 이동 중 회전, Shift 달리기, E 단발, 의자 앞 0.7m/60°/전방 판정, 착석·기립·점유 중 이동·중복 E 차단). 모델 예측 위치·자세·점유는 강제 보정하지 않음
  - `TrainWorld/Assets/LCWM/Scripts/Interactive/InteractiveDirector.cs`: 30 Hz 스텝 루프, `VRMPoseRenderer.Show` 기반 포즈 렌더링, P2 방/의자 앵커 일치 배치(`anchor error = 0.00 m`), HUD/카메라/스크린샷(`WaitForEndOfFrame` 동기화)·세션 로깅(`steps.csv`, `events.csv`, `summary.json`)
  - `TrainWorld/Assets/LCWM/Scripts/Interactive/InteractiveHud.cs`: 한국어 HUD(서버 연결 상태·지연·FPS·키 안내·착석 가능 거리/각도)
  - `TrainWorld/Assets/LCWM/Scripts/Interactive/MockLiveServer.cs`: 개발/검증용 모의 서버(train 기록 재생, `server="mock"`, 동일 `info.checkpoint` 객체 반환)
  - `TrainWorld/Assets/LCWM/Scripts/Interactive/InteractiveScript.cs`: 키보드와 동일한 `InteractiveGate` 경로를 사용하는 자동(`auto`) 검증 스크립트(`full`, `ref_path`, `keys_sit`, `sit_hold150`, `drift_idle`, `drift_walk`)
  - `TrainWorld/Assets/LCWM/Editor/InteractiveSceneBuilder.cs`: `InteractiveScene.unity` 빌드·감사·Play 실행(`playModeStartScene`으로 사용자 미저장 `SampleScene` 보호)
- **Animator 비의존 감사 (`results/p5/interactive/unity/scene_audit.json`)**:
  - `pass: true`, `animator_count: 1`, `animators_with_controller: 0`, `enabled_animators: 0`, `vrm_pose_renderer_count: 1`, `interactive_director_count: 1`, `forbidden_components: []`
- **자동(`auto`) vs 수동(`manual`) 구분**:
  - 본 문서의 7개 Play 검증 세션은 모두 `input_source: "auto"`(스크립트가 키 입력값 `W=0.9`, `A/D=-1/+1`, `Shift`, `E`, `R`을 생성해 키보드와 동일한 `InteractiveGate`→`LiveClient` 경로에 투입)로 측정했다.
  - 사람의 직접 키보드 조작(`input_source: "manual"`, Unity Input System `Keyboard.current`) 경로는 코드에 구현되어 있으며 Editor 메뉴로 실행 가능하나, 사람 수동 Play 세션은 `[미검증]`이다.

## 2. 세션별 측정 결과 (모의 1건 + 실서버 6건)

> 환경 주의: 실서버 6건은 동일 PC에서 Phase 5 확장 학습(`train_p5_capacity.py`) 5개 프로세스가 동시에 실행 중인 상태에서 CPU(`torch_threads=1`)로 측정되었다. 모든 세션에서 `protocol_errors=0`, `server_errors=0`, `timeouts=0`, 의자 앵커 배치 오차 ≤ `1.49e-8 m`(실서버 `0.00 m`).

| 세션 ID | 서버 | 입력 구분 | 스텝 | 시간(s) | 평균 FPS | 지연 스텝 | 왕복 RTT 중앙/p95/최대 (ms) | 추론 중앙/p95/최대 (ms) | 입력→화면 중앙/최대 (ms) | 연결/재연결/리셋 |
|---|---|---|---:|---:|---:|---:|---|---|---|---:|
| `u2_20261217_171822_auto-full_mock` | mock (`8102`) | auto (`full`) | 585 | 23.50 | 117.8 | 8 | 0.22 / 0.41 / 2.89 | 0.00 / 0.00 / 0.00 | 103.8 / 126.4 (n=12) | 2 / 1 / 3 |
| `u2_20261217_172215_auto-ref_path_real` | real (`8288`) | auto (`ref_path`) | 236 | 10.93 | 62.6 | 5 | 4.97 / 29.28 / 53.56 | 4.56 / 28.90 / 53.13 | 53.1 / 143.9 (n=4) | 1 / 0 / 1 |
| `u2_20261217_172241_auto-keys_sit_real` | real (`8288`) | auto (`keys_sit`) | 273 | 11.83 | 69.5 | 3 | 4.63 / 23.10 / 36.82 | 4.24 / 22.70 / 36.39 | 42.0 / 130.7 (n=7) | 1 / 0 / 1 |
| `u2_20261217_172322_auto-sit_hold150_real` | real (`8288`) | auto (`sit_hold150`) | 270 | 12.21 | 69.2 | 7 | 3.48 / 24.24 / 43.00 | 2.98 / 23.81 / 42.57 | 34.4 / 143.0 (n=4) | 1 / 0 / 1 |
| `u2_20261217_172400_auto-full_real` | real (`8288`) | auto (`full`) | 1,426 | 52.22 | 80.2 | 11 | 5.35 / 27.61 / 50.65 | 4.88 / 27.09 / 50.25 | 52.5 / 162.8 (n=46) | 2 / 1 / 3 |
| `u2_20261217_172513_auto-drift_idle_real` | real (`8288`) | auto (`drift_idle`) | 900 | 33.23 | 79.0 | 6 | 6.33 / 28.21 / 47.02 | 5.88 / 27.82 / 46.46 | - (무입력) | 1 / 0 / 1 |
| `u2_20261217_172614_auto-drift_walk_real` | real (`8288`) | auto (`drift_walk`) | 1,890 | 66.23 | 82.3 | 8 | 4.68 / 26.15 / 42.35 | 4.21 / 25.68 / 41.95 | 53.8 / 332.7 (n=33) | 1 / 0 / 1 |

## 3. 실입력 조작·게이트·복구 검증 (`full` 실서버)

`u2_20261217_172400_auto-full_real` 구간별 실측(연결 #1):
- **정지(idle, seq 1→30)**: 이동 0.008 m (0.008 m/s), yaw 변화 +0.2°, `body_y=0.989`
- **전진(W=0.9, seq 31→120)**: 이동 1.807 m (0.609 m/s), yaw 변화 +1.6°, `body_y=0.965`
- **정지(stop, seq 121→165)**: 이동 0.038 m (0.026 m/s), yaw 변화 +0.7°
- **전진 없는 A 입력(seq 166→195)**: 게이트 차단 30/30 (`turn/run dropped: no forward`), yaw 변화 +0.5°
- **좌회전(W=0.9+A=-1, seq 196→255)**: 이동 0.770 m, yaw 변화 **−160.2°**
- **우회전(W=0.9+D=+1, seq 256→315)**: 이동 0.842 m, yaw 변화 **+164.1°**
- **달리기(W=0.9+Shift, seq 316→375)**: 이동 4.420 m (**2.248 m/s**), yaw 변화 +1.7°
- **달리기 후 정지(seq 376→420)**: 이동 0.085 m (0.058 m/s)
- **원거리/의자 뒤쪽 E 입력(seq 421)**: 게이트 차단 1/1 (`sit dropped: behind seat`, 거리 5.597 m, 각도 92.5°)
- **착석 중 중복 E / 이동 차단 (`keys_sit`)**: 착석 동작 중 `seq 49` 중복 E 차단 1건(`E dropped: sitting down`), 착석 점유 중 `W+D` 차단 30건(`move dropped: seated`)
- **R 초기화 및 연결 끊김 복구 (`full`)**: `script R` 초기화 성공(`reset_ok`, rtt 0.4 ms) 후 `DropConnection`으로 강제 단절 → 안전 정지(`_ready=false`, 포즈 유지) → 1초 후 자동 재연결(`connection 2`) → 자동 `reset_ok`(rtt 0.4 ms) → W 전진 30스텝 정상 복구(`08_after_reconnect_seq30.png`)

## 4. 착석 유지 결함 확인 (`ref_path`, `keys_sit`, `sit_hold150`)

모델 출력을 강제 교정하지 않고 `p5t1_C_full_s0`의 원 출력을 그대로 렌더링·관찰한 결과, 3개 세션 모두 동일한 조기 이탈 패턴이 재현되었다.

| 항목 | `ref_path` (seed 8288 기준 입력) | `keys_sit` (W=0.9, W+D, E) | `sit_hold150` (별도 reset → 착석 후 150스텝 무입력 → E) |
|---|---|---|---|
| `sit=1` 수락 시점 | `seq 48` (`a54`, 거리 0.524 m, 각도 46.1°) | `seq 48` (거리 0.546 m, 각도 46.1°) | `seq 48` (거리 0.546 m, 각도 46.1°) |
| **첫 점유 (`occ=1`)** | **`seq 74`** (+27스텝, `body_y=0.6751`, `pos=(-2.0824, 2.1401)`) | **`seq 74`** (+27스텝, `body_y=0.6744`, `pos=(-2.0829, 2.1383)`) | **`seq 74`** (+27스텝, `body_y=0.6744`, `pos=(-2.0829, 2.1383)`) |
| **첫 해제 (`occ=0`, 무입력 조기 이탈)** | **`seq 135`** (점유 61스텝 유지 후 해제, `pos=(-2.1888, 2.2953)`, `seq 74` 대비 0.188 m 표류, `body_y=0.6929`) | **`seq 135`** (점유 61스텝 유지 후 해제, `pos=(-2.1827, 2.2980)`, 0.188 m 표류, `body_y=0.6906`) | **`seq 135`** (점유 61스텝 유지 후 해제, `pos=(-2.1827, 2.2980)`, 0.188 m 표류, `body_y=0.6906`) |
| 해제 이후 무입력 자세 변화 | `seq 135→157` 사이 스스로 기립(`body_y 0.693→0.947`, `pos=(-2.041, 2.327)`, 0.192 m) | `seq 135→174` 사이 스스로 기립(`body_y 0.691→0.981`, 0.212 m) | `seq 135→224`(150스텝 무입력 끝) 완전 기립 유지(`body_y=0.9812`, `pos=(-2.0090, 2.3427)`, 0.217 m, yaw 96.5°) |
| `stand` 의도 `E` 시점 | `seq 158` (`a164`) | `seq 184` | `seq 225` (150스텝 무입력 후) |
| **실제 전송된 액션** | **`stand=0`, `sit=1` (재착석으로 전환!)** (`stands_sent=[]`) | **`stand=0`, `sit=1` (재착석으로 전환!)** (`stands_sent=[]`) | **`stand=0`, `sit=1` (재착석으로 전환!)** (`stands_sent=[]`) |
| 후속 결과 | 60스텝 내 재점유 실패 (`seq 217: sit FAILED`, 기립 유지) | 60스텝 내 재점유 실패 (`seq 243: sit FAILED`, 기립 유지) | **24스텝 만에 실제 재착석 성공** (`seq 248`, `occ=1`, `body_y=0.6820`, `pos=(-2.2002, 2.3425)`) |

- **원인 확인**: `p5t1_C_full_s0`가 착석 점유 후 약 61스텝(~2.0초)이 지나면 기립 입력 없이 자발적으로 `chair_occupied=0`과 기립 자세로 전환한다. 클라이언트가 예측 점유를 강제 보정하지 않으므로 `InteractiveGate`는 `Free` 위상으로 돌아가고, 이후 사용자의 기립 의도 `E` 입력이 의자 앞 범위(0.27~0.29 m, 11~12°) 안에서 **재착석(`sit=1`)으로 전환**된다.
- **미검증 항목**: 점유가 유지되는 초기 구간(`seq 74~134`, 61스텝 미만)에 명시적 `stand=1`을 전송했을 때의 기립 응답은 본 배치에서 별도 측정하지 못했다(6개 실서버 세션 종료 후 추가 스크립트 컴파일 시 Unity 내장 Roslyn `/shared` 서버의 일시적 CLR 오류 `0x80131506` 발생; 기존 검증 코드로 원복함).

## 5. 장기 표류 및 실패 사례

1. **무입력 30초 표류 및 자발적 착석/기립 주기 (`drift_idle`, 900스텝)**:
   - 입력이 전혀 없는데도 `seq 100`(0.046 m) 이후 의자 쪽으로 약 1.3~1.8 m 표류하며 약 **270스텝(~9초) 주기로 자발적 착석→조기 기립을 3회 반복**했다(`seq 174→235`, `445→503`, `715→772`, 각 점유 57~61스텝). 기립 상태에서 캐릭터가 의자 메시와 일부 겹침(`01_idle_10s_seq301.png`, `03_idle_30s_seq900.png`).
2. **연속 이동 63초 벽 통과 (`drift_walk`, 1,890스텝)**:
   - 월드 모델에 벽/가구 충돌 제약이 없어 `1,486/1,890` 스텝 동안 실내 범위(`|x|>5.4` 또는 `|z|>5.4`)를 벗어나 최종 `pos=(15.44, 3.79)`(의자에서 17.34 m, 창밖)까지 이동했다(`04_walk_end_seq1890.png`). 다만 1,890스텝 동안 발산(NaN/Inf)이나 자세 붕괴(`body_y∈[0.944, 1.000]`)는 없었다.
3. **장거리 이탈 후 자동 접근 실패 (`full`, `05_run_seq376.png`, `06_approach_seq1321.png`)**:
   - 2초 달리기 후 의자에서 5.47 m(벽 밖)까지 이동했다가 단순 웨이포인트 추종으로 0.62 m 거리까지 복귀했으나, 좌석 방향 정렬(각도 163° > 60°)을 900스텝 내에 완료하지 못했다.

## 6. 대표 스크린샷 경로

- 초기화 및 착석(`ref_path`): `sessions/u2_20261217_172215_auto-ref_path_real/00_ref_reset_seq0.png`, `02_ref_seq120_seq120.png`
- 착석 유지 150스텝 조기 이탈 및 E 재착석(`sit_hold150`): `sessions/u2_20261217_172322_auto-sit_hold150_real/01_hold_0_seq75.png`, `03_hold_100_seq174.png`, `04_hold_150_seq224.png`, `05_hold_after_e_seq270.png`
- 전 조작·리셋·재연결(`full`): `sessions/u2_20261217_172400_auto-full_real/01_walk_seq120.png`, `05_run_seq376.png`, `06_approach_seq1321.png`, `07_after_reset_seq15.png`, `08_after_reconnect_seq30.png`
- 장기 표류(`drift_idle`, `drift_walk`): `sessions/u2_20261217_172513_auto-drift_idle_real/01_idle_10s_seq301.png`, `03_idle_30s_seq900.png`, `sessions/u2_20261217_172614_auto-drift_walk_real/04_walk_end_seq1890.png`
- 모의 서버(`full_mock`): `sessions/u2_20261217_171822_auto-full_mock/01_walk_seq120.png`, `07_after_reset_seq15.png`

## 7. 수동 키보드 조작 및 재현 절차

1. 저장소 루트에서 로컬 추론 서버 실행(포트 `18765` 미점유 확인):
   ```powershell
   C:/Users/user/miniforge3/envs/lcwm/python.exe python/realtime_p5.py
   ```
   (기본 체크포인트 `p5t1_C_full_s0`, `seed 8288`, `127.0.0.1:18765`)
2. Unity Editor(`TrainWorld`) 상단 메뉴에서 **`LCWM > Interactive > Play - Keyboard, Real Server`** 선택 (열려 있는 `SampleScene`을 닫거나 저장하지 않고 `InteractiveScene.unity`를 Play 모드로 시작). 모의 서버 테스트는 `Play - Keyboard, Mock Server`.
3. 조작 키: `W` 전진(0.9), `W+A/D` 이동 중 좌/우 회전, `W+Shift` 달리기, `E` 착석/기립 단발(의자 앞 0.7 m·60° 이내), `R` 문맥 초기화, `F12` 스크린샷, 우클릭 드래그/휠 카메라 회전·줌.
4. Play 종료 시 `results/p5/interactive/unity/sessions/u2_<timestamp>_manual_real/`에 `steps.csv`, `events.csv`, `summary.json`, PNG가 자동 저장된다.
5. 참고: Unity Console에 내장 Roslyn 컴파일러 서버의 일시적 `Fatal error. Internal CLR error. (0x80131506)`가 남아 Play 진입이 막히면, Unity Editor를 재시작하거나 `Assets > Reimport`로 컴파일러 데몬을 초기화한 뒤 실행한다.

## 8. 후속 보충: 점유 중(`seq 110`) 명시적 `stand=1` 실소켓 대조 검증 (Unity Play·수동 조작과 구분)

- **검증 채널**: **Python 로컬 실소켓(`127.0.0.1:18765`, `p5-live-1`, `auto_socket`)** — Unity Play 검증 및 수동 키보드 조작과 엄격히 구분함.
- **Unity 차단 사유**:
  1. 17:37 Unity MCP 확인 시 `EditorUtility.scriptCompilationFailed=True` (`Fatal error. Internal CLR error. (0x80131506)`, `csc.dll /shared`, 미저장 `SampleScene.unity` 보존)로 Play 진입 불가.
  2. 22:54 Orca 재시작 이후 Unity Editor 프로세스 미실행(`Get-Process Unity*` 없음) 및 `unity-mcp` 도구 미연결 상태(Editor 강제 실행·재시작·전체 재임포트 금지 준수).
- **실행 조건**: 로컬 서버 `C:/Users/user/miniforge3/envs/lcwm/python.exe -u python/realtime_p5.py` 숨김 프로세스 단독 기동(PID 23692, 검증 후 본인 PID만 종료·포트 `18765` 해제 확인, 당시 동시 학습 프로세스 0건). 체크포인트 `p5t1_C_full_s0`, `seed=8288`.
- **근거 파일**: `results/p5/interactive/unity/socket_stand_seq110_check.json`, `results/p5/interactive/unity/socket_stand_seq110_steps.csv` (기존 Unity 7개 세션 폴더 보존).

| 경로 (`auto_socket`, 각 200스텝) | `sit=1` | 첫 점유 | `stand=1` (점유 중) | 첫 해제 (`occ=1→0`) | `body_y` (`seq 110 → 134 → 146 → 200`) | RTT / 추론 중앙 (ms) |
|---|---:|---:|---:|---:|---|---|
| `ref_path_seq110_stand` (seed 8288 기준 + `seq 110` `stand=1`) | `seq 48` | `seq 74` (+27) | **`seq 110`** (`occ_before=1`) | **`seq 118`** (`seq 110` 포함 +9스텝 / 이후 +8스텝, 대조 대비 17스텝 조기 해제) | `0.7142 → 0.8051 → 0.9713 → 0.9864` (`occ=0` 유지) | 1.353 / 1.122 |
| `ref_path_no_stand_control` (seed 8288 기준, `stand` 미전송 대조) | `seq 48` | `seq 74` (+27) | 없음 | `seq 135` (무입력 +61스텝 자발 해제) | `0.7084 → 0.7034 → 0.7623 → 0.9903` | 1.824 / 1.534 |
| `keys_seq110_stand` (W=0.9·W+D·E + `seq 110` `stand=1`) | `seq 48` | `seq 74` (+27) | **`seq 110`** (`occ_before=1`) | **`seq 118`** (`seq 110` 포함 +9스텝 / 이후 +8스텝) | `0.7133 → 0.8029 → 0.9711 → 0.9865` (`occ=0` 유지) | 1.413 / 1.164 |

- **판정 요약**: 점유가 유지되는 구간(`seq 110`, `chair_occupied=1`)에 실제 `stand=1`을 전송하면 `ref_path`와 `keys` 경로 모두 무입력 자발 해제(`seq 135`)보다 17스텝 앞선 **`seq 118`**에 점유가 해제되고 `seq 146`(+36스텝)에 기립 자세(`body_y≈0.971`)로 복귀함을 실소켓으로 확인했다. 단, 이는 Python 로컬 소켓 대조 결과이며 Unity Play 내 렌더링·입력 게이트 경유 `seq 110` 기립 확인 및 사람 수동 키보드 Play는 Unity Editor 재기동·컴파일 정상화 이후 확인이 필요한 `[미검증]` 잔여 항목이다.

## 9. V2a 지적 보완 및 Unity Play 실서버 `seq 110` 기립(`stand=1`) 검증 완료 (22:58~23:02)

TrainWorld Unity Editor 재실행·`unity-mcp` 재연결·컴파일 정상(`errorCount=0`, `scriptCompilationFailed=False`, `SampleScene` 미수정) 확인 후, V2a 지적 3건을 `InteractiveDirector.cs`에 반영하고 `InteractiveScript.cs`에 `keys_stand110`·`ref_stand110`을 추가해 실서버(`realtime_p5.py`, 숨김 PID 14928 단독 기동 후 종료, 포트 `18765` 해제·5개 학습 프로세스 무영향)와 Unity Play에서 직접 검증했다. 모델 예측 위치·자세·점유 강제 보정은 추가하지 않았다.

- **V2a 보완 3건**:
  1. **`phase_before` 기록 시점**: `SendStep()`에서 `Gate.Evaluate(_raw, _state)` 호출 **이전**에 `Gate.Current`를 캡처하도록 수정 (`seq 48` `sit=1`에서 `phase_before=Free`, `seq 110` `stand=1`에서 `phase_before=Seated` 확인).
  2. **종료 시 미기록 응답 구분**: `summary.json`에 `steps_sent`, `steps_ok`, `unrecorded_responses_at_end`, `in_flight_at_end`를 추가하고, `steps_sent > steps_ok` 또는 종료 시 in-flight가 남아 있으면 `events.csv`에 `unrecorded_at_end` 이벤트를 명시 기록(`ref_stand110`에서 `steps_sent=200, steps_ok=199, unrecorded_responses_at_end=1`을 누락 없이 구분 확인).
  3. **지연 표기 명확화**: HUD 라벨을 `샘플→렌더`로 보완하고 `summary.json`에 `input_sample_to_camera_render_end_ms` 및 `input_to_screen_definition`("`SampleInput()` 입력 변화 시각부터 `RenderPipelineManager.endCameraRendering` 카메라 렌더 종료까지; 30 Hz 스텝 대기 포함, OS 입력 드라이버·디스플레이 스캔아웃 제외")을 명시.
- **Unity Play 실연결 `seq 110` 기립 결과 (`input_source="auto"`, 수동 조작 아님)**:

| 세션 ID | 경로 | 전송/기록/미기록 | `seq 48` (`sit=1`) | `seq 74` 첫 점유 | `seq 110` (`stand=1`) | `seq 118` 해제 | `seq 146` → 끝 기립 | FPS / RTT 중앙 / 추론 중앙 / 샘플→렌더 중앙 |
|---|---|---|---|---|---|---|---|---|
| `u2_20261217_230134_auto-keys_stand110_real` | `keys_stand110` (`W=0.9`, `W+D`, `E`) | 200 / 200 / 0 | `phase_before=Free` | +27스텝 (`occ=1`, `body_y=0.6744`) | `phase_before=Seated` (`occ=1`) | +9스텝 (`occ=0`, `body_y=0.6816`) | `body_y=0.9711 → 0.9865` (`Free`, `occ=0`) | 61.8 FPS / 3.98 ms / 3.51 ms / 55.3 ms |
| `u2_20261217_230206_auto-ref_stand110_real` | `ref_stand110` (`seed 8288` 기준 + `seq 110` `E`) | 200 / 199 / 1 (`unrecorded_at_end` 기록) | `phase_before=Free` | +27스텝 (`occ=1`, `body_y=0.6751`) | `phase_before=Seated` (`occ=1`) | +9스텝 (`occ=0`, `body_y=0.6810`) | `body_y=0.9713 → 0.9868` (`Free`, `occ=0`) | 84.2 FPS / 5.56 ms / 5.17 ms / 57.3 ms |

- **대표 스크린샷**: `sessions/u2_20261217_230134_auto-keys_stand110_real/{01_k110_seated_seq75,02_k110_unocc_seq118,03_k110_stood_seq147,04_k110_end_seq200}.png`, `sessions/u2_20261217_230206_auto-ref_stand110_real/{01_r110_seated_seq74,02_r110_unocc_seq118,03_r110_stood_seq146,04_r110_end_seq200}.png`.
- **남은 미검증 항목**: 사람의 직접 수동 키보드 조작 세션(`input_source="manual"`)은 `[미검증]`.

## 10. 종료 후 송신 차단·카운터 일치 수정 및 Teacher `SittingIdle` 기립 수락 시점 대조 (23:11~23:17)

### 10.1 종료 후 `Update`·비동기 송신 차단 및 서버 `last_seq` 일치 실측

- **원인**: 9절 실행 시 `Finish("script end")`가 `_pendingFinishWhy`를 설정하거나 `Finished=true`를 기록한 뒤에도 `PollAutoExit`가 Play 모드를 종료하기 전 1프레임의 `Update()`가 `SendStep()`을 한 번 더 호출해 `summary.json`의 `steps_sent=200` 이후에 `seq 201`이 서버로 추가 송신되었다(`realtime_p5_server_u2_v2a.out.log`: `last_seq=201`).
- **수정 (`InteractiveDirector.cs`, `InteractiveGate.cs` 정책 미변경)**:
  - `IsClosingOrFinished` (`Finished || _pendingFinishWhy != null`)로 `Update()`, `SendStep()`, `SendReset()`, `LateUpdate()`, `OnEndCamera()`에서 종료 진입 후 송신·갱신을 즉시 차단.
  - `DoFinishNow()`에서 최종 `PumpResults()`로 워커 큐 잔여 응답을 모두 기록한 뒤 `summary.json`(`last_seq_sent`, `steps_sent`, `steps_ok`, `unrecorded_responses_at_end`, `in_flight_at_end`)을 쓰고 즉시 `_client`/`_mock`을 `Dispose()`하여 종료 후 비동기 송신을 원천 차단.
- **실연결 대조 결과 (`realtime_p5_server_seqfix.out.log`, 숨김 PID 6404 단독 기동·종료, 포트 `18765` 해제, 5개 학습 프로세스 무영향)**:

| 세션 ID | 서버 `disconnect last_seq` | Unity `last_seq_sent` | `steps_sent` | `steps_ok` | `steps.csv` 데이터 행 | `unrecorded_responses_at_end` | `in_flight_at_end` |
|---|---:|---:|---:|---:|---:|---:|---|
| `u2_20261217_231545_auto-keys_stand110_real` (`127.0.0.1:63410`) | **200** | **200** | **200** | **200** | **200** | **0** | `false` |
| `u2_20261217_231621_auto-ref_stand110_real` (`127.0.0.1:63442`) | **200** | **200** | **200** | **200** | **200** | **0** | `false` |

### 10.2 `seed 8288` 점유 시작 vs Teacher `SittingIdle` 기립 허용 시점 대조 (`seq 80~105` 구분)

- **코드 근거**:
  - `TeacherSceneBuilder.cs:76`: `SittingDown → SittingIdle` 전이는 `hasExitTime=true, exitTime=1f, duration=0f` (`SittingDown` 52프레임 전체 재생 후 전환).
  - `TeacherController.cs:471–477`: `ChairOccupied = true`는 `SittingDown` 시각 `≥ 26/30 s − 0.5/30 s` (`cf=26`, `113_15 f68`)에서 켜지지만, `CurrentPhase = Phase.Seated`는 `SittingIdle` 진입 시점에만 바뀐다.
  - `TeacherController.cs:183–188`: `if (CurrentPhase != Phase.Seated) o.stand = false;` — `SittingDown` 중에는 `ChairOccupied=true`여도 `stand=1`을 버린다(`docs/state_contract.md` §4).
- **기록 데이터 근거 (`data/raw/p2_cmu_v1/p2_cmu_v1_8288.json` 및 verifier 독립 검증 `train` 80건·`val` 10건)**:
  - `verifier` 독립 집계 기준 `train` 80건(`8100~8339`)과 `val` 10건(`8400~8429`) 전부 `sit` 수락 액션 `t_sit` 대비 첫 `chair_occupied=1`은 **항상 `t_sit + 27`**, 첫 `debug.teacher_state == "SittingIdle"`은 **항상 `t_sit + 53`**(고정 **26스텝 차이**)이다. 실제 기록된 `stand=1` 액션 범위는 `train` **`t_sit + 61`~`+115`**(`seed 8288`은 `t_sit + 110 = a164`), `val` **`t_sit + 66`~`+115`**다.
  - **[정정 — 과거 집계 범위 문제 명시]**: 23:12~23:13 당시 최초 작성된 본 절의 "전체 100건"은 분할 필터 없이 `data/raw/p2_cmu_v1/p2_cmu_v1_*.json` 전체 300파일을 순회한 일회성 집계(`train` 80 + `val` 10 + `test` 10 = 100건)로, `test` 원본 `7200~7229`에 비의도적 접근이 발생한 범위 오류가 있었다. 해당 집계는 `actions[].sit`/`stand`, `states[].chair_occupied`, `states[].debug.teacher_state`만 읽어 전체 min/max/unique 요약만 출력했으며, `test` 개별 수치는 출력·저장되거나 모델·학습·게이트 임계값(`53`, 코드·계약·`seed 8288` 고정 근거)에 사용되지 않았다. 재접근 없이 `verifier`의 `train` 80건·`val` 10건 근거로 본 절과 11.3절을 정정했다.
  - `seed 8288` (`p5-live-1` 매핑: `seq 0 = s7`, `seq k` = 액션 `a_(k+6)` 전송 후 상태 `s_(k+7)` 수신):
    - `sit=1` 수락: `a54` = **`seq 48`**
    - 첫 점유(`chair_occupied=1`): 상태 `s81` = **`seq 74`** (`SittingDown`, `cf=26, sf=68`)
    - `SittingDown` 마지막 점유 상태: 상태 `s106` = **`seq 99`** (`SittingDown`, `cf=51, sf=93`) → 직후 액션 `a106`(**`seq 100`**)까지 Teacher는 `SittingDown` 위상으로 `stand=1` 거부
    - 첫 `SittingIdle` 도달 상태: 상태 `s107` = **`seq 100`** (`SittingIdle`, `cf=0, sf=94`, `CurrentPhase=Seated`) → 직후 액션 **`a107` = `seq 101`**부터 Teacher가 `stand=1` 수락
- **`seq 80~105` 구간 구분 (게이트 정책 미변경, 현행과 차이 명시)**:
  - **`seq 80~100`** (`a86..a106`, 직전 상태 `s86..s106`, `SittingDown cf=31..51`): `chair_occupied=1`이나 Teacher는 아직 `SittingDown`이므로 **Teacher 기준 기립 수락 불가 구간**이다. (단, 현행 `InteractiveGate.cs`는 `chair_occupied=1` 시점 `seq 74`에서 즉시 `Seated`로 전환하므로 `seq 75`부터 `stand=1`을 허용하는 차이가 있으며, 이번 작업에서는 정책을 변경하지 않고 차이만 기록함.)
  - **`seq 101~105`** (`a107..a111`, 직전 상태 `s107..s111`, `SittingIdle cf=0..4`): `chair_occupied=1`이면서 Teacher가 `SittingIdle`(`Phase.Seated`)에 도달한 **Teacher 기준 기립 수락 가능 구간**이다. (실서버 기립 검증 시점 `seq 110`은 `SittingIdle cf=9`로 수락 가능 구간 내부에 해당한다.)

## 11. 계약 0.1 기반 `sit` 이후 +53스텝 기립 게이트 적용 및 독립 Reset 경계 검증 (23:18~23:25)

### 11.1 게이트 구현 규칙 (`InteractiveGate.cs`, 입력 제한 전용)

- **규칙**: 본인이 수락한 `sit`의 시뮬레이션 행동 인덱스(`AcceptedSitActionIndex`, `seq`)로부터 **`actionIndex - AcceptedSitActionIndex >= 53`** (`StandMinStepsAfterSit = 53`)이고 **현재 예측 점유 `s.chair_occupied == 1`**일 때만 `stand=1` 전송. 점유 변화 시각(`seq 74`)에 고정 26을 더하는 방식은 사용하지 않는다.
- **전환 중/자발 점유 E 처리**:
  - `delta < 53` 구간에서 들어온 `E`는 `stand dropped: sitting down transition (<delta>/53 steps since sit)` 사유를 HUD·`steps.csv`·`events.csv`(`gate_drop`)·`summary.json`(`stand_rejected_settling`)에 기록하고 즉시 버리며 예약하지 않는다.
  - 수락 `sit` 없이 모델이 자발 점유(`occupied without sit input`)에 진입한 경우 `AcceptedSitActionIndex = -1`, `spontaneous_occupancies++`로 별도 기록해 숨기지 않으며 해당 상태의 `E`는 `stand_rejected_spontaneous`로 차단한다.
  - `Reset()`(초기 연결, `R`, 재연결) 시 `AcceptedSitActionIndex = -1`로 초기화한다.
  - 본 규칙은 입력 게이트에만 사용하며 Animator·`debug`·미래 정답·모델 예측 위치/자세/점유 강제 보정은 일절 사용하지 않는다.

### 11.2 Unity Play 독립 Reset 경계·지연·종료 `seq` 일치 실측 (7세션)

실서버 `realtime_p5.py` 숨김 프로세스 단독 기동(PID `25820`, 검증 후 본인 PID만 종료·포트 `18765` 해제, 5개 학습 프로세스 무영향) 및 `realtime_p5_server_gate53.out.log` 대조. **7건 모두** `server disconnect last_seq == 200 == Unity last_seq_sent == steps_sent == steps_ok == steps.csv 200행`, `unrecorded_responses_at_end == 0`, `in_flight_at_end == false`, 프로토콜/서버/타임아웃 오류 0. (`input_source="auto"`, 수동 조작 아님.)

| 세션 ID | 경로·E 시점 (`sit=seq 48` 대비 차이) | E 판정 | `stand=1` 전송 | 첫 해제 `seq` (수락 포함 / 이후 지연) | 무입력(`seq 135`) 대비 | `body_y` (`seq 135 → 146 → 200`) | 서버 `last_seq` / Unity `sent`/`ok`/`미기록` |
|---|---|---|---|---|---|---|---|
| `u2_20261217_232134_auto-ref_nostand_real` | `ref` 무입력 대조 | — | 없음 | `seq 135` (자발 해제, `occupancy_lost_without_stand=1`) | 기준 (`0`) | `0.6929 → 0.7623 → 0.9903` | `200` / `200`/`200`/`0` |
| `u2_20261217_232202_auto-ref_stand100_real` | `ref` `seq 100` (`+52`) | **거부·미예약** (`52/53`, `stand_rejected_settling=1`) | 없음 (`seq 101`도 `0`) | `seq 135` (자발 해제, 무입력 대조와 궤적 일치) | `0` (미예약 입증) | `0.6929 → 0.7623 → 0.9903` | `200` / `200`/`200`/`0` |
| `u2_20261217_232236_auto-ref_stand101_real` | `ref` `seq 101` (`+53`) | **수락** (`Seated`) | `seq 101` | **`seq 127`** (포함 **+27** / 이후 **+26스텝 지연**) | **8스텝 조기 해제** | `0.7361 → 0.9144 → 0.9887` | `200` / `200`/`200`/`0` |
| `u2_20261217_232302_auto-ref_stand105_real` | `ref` `seq 105` (`+57`) | **수락** (`Seated`) | `seq 105` | **`seq 118`** (포함 **+14** / 이후 **+13스텝 지연**) | **17스텝 조기 해제** | `0.8158 → 0.9706 → 0.9866` | `200` / `200`/`200`/`0` |
| `u2_20261217_232326_auto-ref_stand110_real` | `ref` `seq 110` (`+62`) | **수락** (`Seated`) | `seq 110` | **`seq 118`** (포함 **+9** / 이후 **+8스텝 지연**) | **17스텝 조기 해제** | `0.8209 → 0.9713 → 0.9864` | `200` / `200`/`200`/`0` |
| `u2_20261217_232352_auto-keys_stand100_real` | `keys(W=0.9·W+D)` `seq 100` (`+52`) | **거부·미예약** (`52/53`, `stand_rejected_settling=1`) | 없음 (`seq 101`도 `0`) | `seq 135` (자발 해제) | `0` (미예약 입증) | `0.6906 → 0.7648 → 0.9903` | `200` / `200`/`200`/`0` |
| `u2_20261217_232420_auto-keys_stand101_real` | `keys(W=0.9·W+D)` `seq 101` (`+53`) | **수락** (`Seated`) | `seq 101` | **`seq 127`** (포함 **+27** / 이후 **+26스텝 지연**) | **8스텝 조기 해제** | `0.7349 → 0.9115 → 0.9888` | `200` / `200`/`200`/`0` |

### 11.3 관찰된 지연·한계

- **수락 후 모델 응답 지연**: `seq 101`(`+53`)은 게이트 경계에서 정상 수락되었으나 실제 점유 해제가 `seq 127`(**+26스텝 지연**, Teacher +10/+11스텝 대비 +16스텝 지연)에 일어났고, `seq 105`(`+57`)는 `seq 118`(+13스텝 지연), `seq 110`(`+62`)는 `seq 118`(+8스텝 지연)에 해제되었다. `verifier` 독립 검증 기준 `train` 80건(`8100~8339`)의 기립 액션 범위가 `t_sit + 61`~`+115`(최단 `t_sit + 61`, `seed 8288` 기준 `seq 109`; `val` 10건 `8400~8429`는 `+66`~`+115`)이므로 `seq 101~108`은 학습 분포 경계 밖(초기 `SittingIdle`)에 해당해 모델 반응 지연이 커진다. (기존 "100건" 표기는 10.2절 정정 사유에 따라 `train` 80건·`val` 10건으로 정정함.)
- **미검증**: 사람 수동 키보드 조작(`input_source="manual"`).
