# P6-U2 사용자 직접 키보드 조작 녹화 검수 및 정리 보고

- 작성 시각: 2026-12-18 14:11 KST
- 기준 문서: `CLAUDE.md`, `docs/state_contract.md` 0.1, `docs/report/video_shotlist.md` 장면 6 (`46cba6c4…`), `P5-U9` 기준
- 세션 ID: `u2_20261218_140457_manual_real` (실제 사용자 수동 키보드 조작, `14:04:57 ~ 14:06:54 KST`, `last_seq = 3,370`)
- 모델·서버: `p5focus_C_H128h16e5_full_s0` (`best.pt`, epoch 45, `130,676` params, SHA-256 `051896d21dbdef831469e0a003d017115f1c7c5e7999383d89654c4861d390c3` — `eval_frozen` 7/7 일치, `prep_env_and_hashes.json`), CPU 1스레드 (`--threads 1`, `OMP/MKL_NUM_THREADS=1`), `seed=8288` (`p2_cmu_v1_8288`), `enableRoomBounds=false`.
- Animator 감사 (`scene_audit.json`): `pass=true`, `animator_count=1`, `animators_with_controller=0`, `enabled_animators=0`, `vrm_pose_renderer_count=1`, `interactive_director_count=1`, `forbidden_components=[]`.

---

## 1. 녹화 영상 검수 (`mp4_verify.json`, `video_qa_frames/`)

- **파일 경로**: `C:/Users/user/Videos/lcwm_p6_e5/lcwm_p6_20261218_140503.mp4`
- **녹화 구간**: `14:05:03.895 ~ 14:06:01.441` (OBS 로그 `2026-12-18 13-18-40.txt`)
- **파일 크기**: `220,907,298` bytes (`210.7 MB`)
- **SHA-256**: `66d6fa0679db00997998de0c1f177b13036ff193d9ddff78b354d863deec5810`
- **컨테이너 메타데이터 (Python MP4 박스 파서 + WPF MediaPlayer 검증)**:
  - 길이: **`57.233 s`**
  - 비디오: `avc1` (NVENC H.264 `CQP 16`), **`1920×1080`**, **`60 fps`** (`3,434` video samples in `stts`, OBS 출력 `3,435` frames / drawn `3,453` frames)
  - 확대율: **1.000× (1:1 무확대)** — `LCWM_P6_Game` (`1920×1127`, `crop_top=47`, `scale=1.0`) 단독 WGC 캡처
  - 오디오: OBS `LCWM_P6_e5.json` 전역 오디오 장치 0개, `capture_audio=false`, Audio Mixer `0 숨김` (OBS Simple Output MP4 mux 제약으로 빈 무음 `mp4a` 48 kHz stereo 트랙 포함; PCM RMS 직접 디코딩은 `ffprobe`/`av` 미설치로 미측정)
  - 드롭/지연: OBS 전체 로그 및 정상 종료 요약(`14:09:52`)에서 `rendering lag` **0건**, `encoding lag (skipped)` **0건**, `memory leaks: 0`.
- **6개 키프레임 육안 QA (`video_qa_frames/frame_{02,12,22,32,42,52}s.png`)**:
  - `02 s` (`seq 165`): `서버 연결됨 · 조작 가능 (real 127.0.0.1:18765) · 연결 #1`, `입력: 수동 키보드`, `경계 보정: 꺼짐 (원본 모델)`, `FPS 291.5 · 30.0 Hz`, `왕복 1.5 ms (중앙 1.6, p95 2.2)`, `추론 1.2 ms (중앙 1.3)`, 오류 0.
  - `12 s` (`seq 461`): 달리기(`W+Shift`) 이동, `FPS 283.0 · 30.0 Hz`, `경계 보정: 꺼짐`.
  - `22 s` (`seq 761`): 의자 정상 착석 (`위상 Seated`, `점유 1 · sit occupied after 27 steps`, 우하단 `착석 상태 · E로 기립`), `FPS 281.6 · 30.0 Hz`, `왕복 1.6 ms`, `샘플→렌더 24.1 ms`, `추론 1.3 ms`, 오류 0.
  - `32 s` (`seq 1020`): 정상 기립 (`위상 Free`, `점유 0 · stand released after 11 steps`), 의자 앞 이동 복귀.
  - `42 s` (`seq 1320`): 자유 이동·회전 (`FPS 196.2 · 29.9 Hz`, `경계 보정: 꺼짐`).
  - `52 s` (`seq 1619`): 추가 이동·접근 (`FPS 274.6 · 30.0 Hz`, `왕복 1.6 ms (중앙 1.6, p95 2.2)`, `추론 1.2 ms (중앙 1.3)`, `지연 스텝 4 · 타임아웃 0 · 재연결 0 · 프로토콜 오류 0 · 서버 오류 0`).
  - 전 프레임에서 Unity Editor 툴바·OS 커서·타 창 혼입·분홍 머티리얼·HUD 가림 0건 확인.

---

## 2. 수동 세션 폴더(`u2_20261218_140457_manual_real`) 미기록 원인 분석 (읽기 전용 확인)

- **관찰된 현상**:
  - `results/realtime/p6u2/sessions/u2_20261218_140457_manual_real/` 폴더는 생성되었으나 `steps.csv`·`events.csv`·`summary.json` 파일이 비어 있었고, 서버(`127.0.0.1:18765`)의 `14:04:57 connect 127.0.0.1:50199` 연결이 `14:07:54` 60초 idle timeout(`last_seq=3370`)까지 유지된 뒤 `14:07:55`에 재연결(`59867`)되었다.
- **확정된 근본 원인 (Unity Console 로그 `14:06:54` 스택트레이스)**:
  1. 사용자가 `14:06:54`에 Unity Play 정지(Stop)를 눌렀을 때, Unity가 VRM 아바타의 `Animator` 컴포넌트를 `InteractiveDirector.OnDestroy()`보다 먼저 파괴했다.
  2. `InteractiveDirector.OnDestroy()` (`InteractiveDirector.cs:724`) → `EndSession()` (`716`) → `DoFinishNow()` (`634`) → `PumpResults()` (`279`) → `ApplyStep()` (`358`) → `VRMPoseRenderer.Show()` (`VRMPoseRenderer.cs:55`) 경로에서 정지 직전 수신 큐에 남아 있던 1건의 서버 응답을 처리하려다 이미 파괴된 `Animator`의 `transform`에 접근해 `MissingReferenceException`이 발생했다.
  3. 이 예외로 인해 `DoFinishNow()` 후반의 `WriteOutputs()`(CSV/JSON 기록)와 `_client.Dispose()`(TCP 소켓·백그라운드 스레드 종료)가 모두 건너뛰어졌고, 그 결과 세션 파일 미기록 및 소켓 잔존(`14:07:54 timeout, last_seq=3370`)이 발생했다.
- **영향 및 구분**:
  - **녹화 영상(`14:05:03 ~ 14:06:01`) 자체에는 영향 없음** — 오류는 녹화 중단 후 53초 뒤인 `14:06:54` Play 종료 시점에만 발생했으며, 영상 내 전 구간(`seq 165~1619`)과 Unity 콘솔 이벤트(`[14:05:23] seq 676: sit occupied after 27 steps`, `[14:05:29] seq 880: stand released after 11 steps`)가 정상 동작을 입증함.
  - **미검증**: `steps.csv` 미기록으로 인해 전체 3,370스텝에 대한 CSV 기반 자발 점유/해제 전수 재계산은 본 U2 세션에서 불가(단, 동일 모델·체크포인트·코드의 정량 검증은 `P5-U8`/`P5-U9`에서 완료됨). 코드 수정 금지 원칙에 따라 `InteractiveDirector.cs`는 미수정.

---

## 3. 전용 환경 원복 및 기존 자산 보존 확인

- **전용 서버 종료**: PID `43528` (`task-898`) 정상 종료, `127.0.0.1:18765` `PORT_18765_FREE` 확인, `server_stdout.log` 보존.
- **전용 OBS 종료 및 설정 원복**:
  - PID `47504` (`task-563`, `LCWM_P6_e5`) 정상 종료 (`OBS_47504_EXITED=True`, `Number of memory leaks: 0`).
  - `C:/Users/user/AppData/Roaming/obs-studio/user.ini` 원복 완료: `Profile=제목 없음`, `ProfileDir=제목_없음`, `SceneCollection=제목 없음`, `SceneCollectionFile=제목_없음.json`.
  - 사용자 기존 OBS 인스턴스 **PID `46936`** (`OBS 33.0.1 - 프로파일: 제목 없음 - 장면: 제목 없음`) 정상 실행 유지.
  - 사용자 원본 OBS 설정 해시 불변 확인:
    - `basic/profiles/제목_없음/basic.ini`: `da653006bc7e519fd4d64b0cfa7cabfe4ef5e0a64ee6c49176b0573a12ce1fc1`
    - `basic/scenes/제목_없음.json`: `0479e819fb14598174a6c97634656173a1c5ad0ae7d51168a615f7a27ee065c1`
- **Unity Editor 원복**:
  - 열린 씬: `Assets/LCWM/Scenes/TeacherScene.unity` (`isDirty=False`, `isPlaying=False`).
  - `playModeStartScene=null`, `SessionState["LCWM.U2.Launch"]=<empty>`, 임시 분리 Game View(`LCWM_P6_Game`) 잔존 0개.
  - 씬 파일 해시 무변경 (`SimulationScene.unity` `aae8f89e…`, `InteractiveScene.unity` `cab312…`, `TeacherScene.unity` `9cf6cd…`).
- **영상 파일 보존**:
  - `C:/Users/user/Videos/lcwm_p6_e5/`: U1 6개(`01_…`~`06_…`) + U2 1개(`lcwm_p6_20261218_140503.mp4`) 총 **7개** 보존.
  - `C:/Users/user/Videos/`: 기존 4개(`2026-12-12 06-12-35.mp4`, `2026-12-12 16-46-58.mp4`, `2026-12-13 02-31-48.mp4`, `desktop.ini`) 무손상 보존.
