# TASK BOARD

- 구조 관리: `lead`. 각 역할은 **자기 행의 상태 칸만** 수정한다. 표기 규칙은 [collaboration.md](collaboration.md)를 따른다.
- 현재 단계: **Phase 6 논문 및 시연 영상 자료 정리 (V7·U9 관찰 후 사용자 승인)**
- 상태: `[ ]` 대기 · `[~]` 진행 · `[x]` 완료(근거) · `[!]` 차단 · `[-]` 제외

## 사용자 조치 (Editor/GUI)

| ID | 작업 | 상태 | 비고 |
|---|---|---|---|
| U-0 | Orca 봇 생성: `lcwm-lead`를 UI에서 만들고, lead 채팅에서 역할 봇 5개 카드를 수락한다 | [x] | 2026-12-17 `orca bot list`로 6개 확인 (lead=Codex, docs=Antigravity, 나머지 Claude) |
| U-5 | 봇별 작업 권한 부여: 각 봇의 SOUL.md "Never" 조항 때문에 owner가 허락하기 전에는 읽기와 보고만 한다 | [ ] | 붙여 넣을 문구: [briefs/P1/README.md](briefs/P1/README.md) 1단계 |
| U-1 | Unity Editor에서 TrainWorld를 열어 두고 Unity MCP 연결 상태 유지 (`unity-mcp`) | [ ] | 에이전트의 Editor 조작은 MCP로 한다. MCP가 실패하면 해당 작업을 `[USER ACTION]`으로 요청한다 |
| U-2 | Unity Editor를 열고 닫을 시점 조율 (batchmode 자동화가 필요할 때만 Editor를 닫는다) | [ ] | 필요할 때 `unity-teacher`가 요청한다 |
| U-3 | Miniforge `lcwm` env 생성과 PyTorch `2.14.1+cu130` 설치 승인 | [x] | 2026-12-17 사용자 직접 승인 (train-eval 보고 msg_42cdc283069c). Miniforge 사용 확정, 사용 가능 확인 (CLAUDE.md 환경 사실). torch 휠 약 수 GB. Phase 1과 병렬 가능 (P2-E1) |
| U-4 | 가구 에셋 출처와 라이선스 확인 (`Furniture_ges1`, `Tables and Chairs`) | [x] | Unity Asset Store (사용자 답변). EULA 때문에 공개 저장소에서 제외. 패키지 이름과 URL만 남음 |
| U-6 | Asset Store 패키지 이름과 URL, Mixamo 약관(원본 FBX 공개 가능 여부) 알려 주기 | [x] | 2026-12-17 사용자 제공 상품 28237·199726 및 FBX for Unity, 동적 모션 Without Skin, 30 FPS 확인. [Adobe 커뮤니티 FAQ](https://community.adobe.com/questions-696/mixamo-faq-licensing-royalties-ownership-eula-and-tos-589400?lang=en) 원본 재배포·ML 학습 제한. 원본·메타 16개 제외 확인. [Adobe 약관 17(C)](https://www.adobe.com/legal/terms.html)에 따라 Mixamo 파생 기록 학습·평가 제외. [출처 기록](../asset_sources.md) 반영 확인 (2026-12-17 04:26 P1-D1 후속). |

## Phase 1

| ID | 작업 | 담당 | 의존 | 상태 | Acceptance / 근거 |
|---|---|---|---|---|---|
| P1-T0 | `Assets/Character/character.vrm` **Reimport** (MCP). 현재 `.meta`가 `DefaultImporter`라서 UniVRM이 임포트하지 않은 상태다. Reimport 후 `.meta`가 `ScriptedImporter`(UniVRM10.VrmScriptedImporter)로 바뀌고, 하위 에셋에 Vrm10Instance가 붙은 모델과 Humanoid Avatar가 생기는지 확인한다 | unity-teacher | U-1, U-5 | [x] 04:30 [검증됨] .meta ScriptedImporter(f66ead…, RenderPipeline=URP), Avatar isHuman·isValid, Vrm10Instance, MToon10 URP 20개 — DEVELOPMENT_LOG P1-T0 | 원인 확인됨: UniVRM 등록 전에 임포트됐고 이후 재임포트되지 않음. 브리프: [unity-teacher_P1-T0-T2.md](briefs/P1/unity-teacher_P1-T0-T2.md) |
| P1-T1 | 에셋 조사 마무리: Editor에서 VRM Humanoid Avatar 유효성, FBX 클립 목록, 클립별 Root Motion·In-place 여부(`averageSpeed`), Chair Prefab 크기·좌석 높이 | unity-teacher | P1-T0 | [x] 04:30 [검증됨] VRM·클립·의자 표 (Walking·Running은 root 이동 있음, 의자 Chair2 제안·스케일 조정 필요) — DEVELOPMENT_LOG P1-T1 | 파일 기반 1차 조사는 완료 (DEVELOPMENT_LOG 2026-12-17 setup) |
| P1-T2a | Mixamo FBX Humanoid 설정 Editor 스크립트: `Y Bot@T-Pose` → CreateFromThisModel, 나머지 7개 → CopyFromOther(같은 Y Bot Avatar). 실행 후 Avatar 오류 확인 | unity-teacher | — | [x] 04:30 [검증됨] 메뉴 `LCWM/Setup/Configure Mixamo Humanoid`, 8개 Human, Avatar 오류 없음 — DEVELOPMENT_LOG P1-T2a | AC1 |
| P1-T2b | 클립 Import 설정 (Loop Time, Root Transform Rotation/Position Y/XZ Bake 여부) 결정과 근거 기록 | unity-teacher | P1-T2a | [x] 04:30 [검증됨] Root Motion 정책 (A), 5동작 Play 확인, StandUp은 offset 0(nt 0에서 시작) — DEVELOPMENT_LOG P1-T2b | AC1 |
| P1-CMU | CMU FBX 이동 4개 검증 및 113_15 포함 총 10개 확보 | unity-teacher | P1-T2b | [x] 04:56 [검증됨] 10개 확보 (추가 6개 SHA-256·metadata 대조), 원본 키 30 Hz 누락 0, 수동 Avatar 10개 valid, 10개 모두 f0 T-pose 제외, 113_15 착석 f42–68·유지 f68–146·기립 f146–172. 후속 113_21 추가 확보(총 11개), 140_06 제외. Idle 113_21 f122–267. 원본 10개 → 30 Hz 12클립 (results/roundtrip/cmu_convert/verify_summary.csv), Teacher 전환 미검증. 뒤로 걷기·제자리 회전 없음 — DEVELOPMENT_LOG P1-CMU 04:56 | [CMU 브리프](briefs/P1/unity-teacher_CMU-Wave2.md) · 04:45 이동 4개 Generic 30Hz 확인, Humanoid 직접 임포트 실패. 전체 확보 후 Wave 2 구현 승인. 이동 검증 우선, G1 전 중지 |
| P1-T3 | `Assets/LCWM/Scenes/TeacherScene.unity` (방, 바닥, VRM 1체, 의자 1개 + SitAnchor), Teacher Animator Controller (Locomotion Blend Tree, SittingDown, SittingIdle, StandingUp=CMU 113_15 기립 구간) | unity-teacher | P1-T2b, P1-T0, P1-CMU | [x] 08:53 · TeacherScene Play, Chair2 윗면 0.560 m × 0.6261, ChairURP 적용. 모션 품질 한계는 개발 로그 | AC1 |
| P1-T4 | `ActionData` + `TeacherController` (이동, 회전, run, 착석 가능 판정, sit/stand, 착석 중 이동 제한, 에피소드 리셋, 외부 입력 API) | unity-teacher | P1-T3 | [x] 08:53 · indoor03 좌우 회전, 이동·정지 및 seat03/04 착석·기립 수락·점유 지연 확인 | AC2 |
| P1-C1 | `docs/state_contract.md` v0.1 확정: HumanTrait.MuscleCount와 이름 순서 실측, humanScale, bodyPosition 좌표계, sit/stand 의미(impulse/hold) | unity-teacher + model-dev | P1-T1 | [x] 08:53 · 계약 0.1, 고정 dt·순서·점유·클립 위상 실측, indoor03/seat03/04 엄격 검증 PASS | [계약 0.1](../state_contract.md), [08:53 실측](../../DEVELOPMENT_LOG.md) |
| P1-T5 | `CharacterState`, `HumanoidPoseAdapter`, `StateRecorder`: 30Hz, Animator→UniVRM 이후 최종 자세 기록, State(t)→Action(t)→State(t+1) 정렬, JSON 저장 | unity-teacher | P1-T4, P1-C1 | [x] 08:53 · data/raw/wave2_indoor03.json 351 입력/352 상태, dt 편차 <1.739e−9 s | AC3, AC4, AC5 |
| P1-T5b | `VRMPoseRenderer`, `SequencePlayer`: Animator Controller 없이 JSON으로 자세 재현 | unity-teacher | P1-T5 | [x] 08:53 · 별도 VRM에서 Animator Controller 해제 및 Animator 비활성, SequencePlayer로 JSON 재현 | AC6 |
| P1-P1 | `python/tools/validate_recording.py` (표준 라이브러리만): 계약 검증 (T/T+1, dt, NaN, 쿼터니언 노름, 채널 수, 이진값) + 요약 통계 | model-dev | P1-C1 | [x] 계약 0.1·draft 지원, 회귀 64건 통과. 엄격 검사 8건 중 6 PASS, indoor01/02 R8 실패 보존. 진단용 move01과 보정 전 indoor01/02·seat01/02 제외 후 재현 검증 대상은 indoor03·seat03·seat04 | AC4, AC5 근거 |
| P1-T6 | Round-trip 검증: Idle, Walk, Run, 회전, SittingDown, SittingIdle, StandingUp. Root·Hips 위치 오차, 본별 회전 오차 리포트 (`results/roundtrip/`) | unity-teacher (+사용자 Play) | P1-T5b | [x] 08:53 · results/roundtrip/summary.json 및 CSV 실측, 최대 본 오차 1.180° 미만. G1 기준 사용자 확정(#14 e131) — root 최대 <1 mm, Hips 최대 <1 cm, 본 회전 평균 <1°·최대 <5°. T6b 새 기록 G1 독립 판정 PASS (msg_9774c83a3e12) | AC6 근거 |
| P1-T6b | [착석 허용 범위 확대·CMU 목과 전신 보정](briefs/P1/unity-teacher_P1-T6b.md), Mixamo 육안 비교와 재현 재검증 | unity-teacher | P1-T6 | [x] 10:45 · 착석 0.7 m/60°(CSV 10/10 일치, 장애물·지지 단독 검증 보완 중, seat05/wide01 수평 15 mm·피부 평균 +1.21/+1.39 mm·6위상 +27/+11), CMU 목·흔들림·팔 스윙·접지 교정, 7개 JSON `--require-eligible` PASS, T6 재현 최대 본 오차 ≤1.180° — DEVELOPMENT_LOG 10:45, `results/roundtrip/p1t6b/` | AC6 |
| P1-T7 | `ActionSequenceGenerator` + 검증용 데이터 1,000~5,000프레임 (`data/raw/`) | unity-teacher | P1-T6b 후 G1 통과 | [x] data/raw/p1t7_v3 12개 1,759상태 eligible 12 PASS, 7103 재생성 일치 · results/roundtrip/p1t7/check.txt 및 isolated_controls.csv | AC7, AC8 |
| P1-P2 | 검증용 데이터 일괄 검증과 분포 요약 (행동 비율, 속도 분포, 착석 성공 수) | model-dev | P1-T7 | [x] 2026-12-17 p1t7_v3 12건: 12 PASS·적격·비제외, T+1·manifest sha/seed 일치, 착석 4/4 +27/+11; 근거 `data/metadata/p1p2_p1t7_v3/`, heldout 7200–7299 예약 `data/metadata/heldout_plan.json` | AC8 근거 |
| P1-V1 | Phase 1 Acceptance 8개 항목 판정 보고 | verifier | 전체 | [x] AC1~8 PASS (CMU 대체 기준, msg_7f56367c5aef). Phase 2 사용자 승인 대기 | 게이트 |
| P1-D1 | DEVELOPMENT_LOG 정리, `asset_sources.md` 갱신, `methodology.md` 데이터 수집 절 초안 | docs-recorder | 수시 | [x] (1차 완료, 2026-12-17 04:17 KST) | `docs/asset_sources.md`, `README.md`, `docs/references/{animegamer,mvae_2103.14274}.md`, `docs/methodology.md`, `DEVELOPMENT_LOG.md` (04:17 P1-D1 항목) |

## Phase 2 (학습 금지)

| ID | 작업 | 담당 | 의존 | 상태 | 비고 |
|---|---|---|---|---|---|
| P2-T1 | [CMU 원본 생성](briefs/P2/unity-teacher_P2-T1.md) | unity-teacher | P1-V1 | [x] 실내 300개 48,749상태, results/roundtrip/p2_cmu_v1/{eligible,check}.txt 통과 | 3만~6만 상태, 배치 검증 |
| P2-P1 | [전처리·분할](briefs/P2/model-dev_P2-P1.md) | model-dev | P2-T1과 병렬 | [x] 13:06 [검증됨] p2_cmu_v1 300건(train 240/38,898·val 30/4,928·test 30/4,923), `data/processed/p2_cmu_v1/{train,val,test}.npz`, `data/normalization/p2_cmu_v1.json`, `data/metadata/{p2_cmu_v1_preprocess,heldout_plan}.json`, 회귀 85/85 OK — DEVELOPMENT_LOG P2-P1 | train 통계·누설 방지 |
| P2-V1 | 원본과 전처리 독립 판정 | verifier | P2-T1, P2-P1 | [x] 2026-12-17 [검증됨] V1~V10 전 항목 PASS, 게이트 통과 (원본 300건·NPZ·train 전용 정규화·누설 방지·미학습 독립 재계산) — DEVELOPMENT_LOG P2-V1 | Phase 3 전환은 사용자 확인 대기 |
| P2-E1 | Python 환경: Miniforge `lcwm` env (Python 3.13, numpy, matplotlib) + torch `2.14.1+cu130`, CUDA 동작 검증, `python/environment.yml` | train-eval | U-3, U-5 | [x] (위임 2026-12-17 04:13 KST, 완료 04:15) | U-3 승인 후 완료: torch 2.14.1+cu130, CUDA 13.0, RTX 5060 cap (12,0), GPU matmul이 CPU 결과와 allclose True. 근거: DEVELOPMENT_LOG 2026-12-17 04:15 P2-E1, `python/environment.yml`. env 재생성은 [미검증]. 브리프: [train-eval_P2-E1.md](briefs/P1/train-eval_P2-E1.md) |
| P2-R1 | 참고 문헌 기반 Related Work 초안 (`docs/methodology.md` 배경 절) | docs-recorder | — | [x] (1차 초안 완료, 2026-12-17 04:17 KST) | PDF 원문 대조(`docs/references/{animegamer,mvae_2103.14274}.md`) 및 `docs/methodology.md` 6절 초안 작성 (DEVELOPMENT_LOG 04:17 P1-D1) |

## Phase 3 (B/C 학습·비교, 2026-12-17 사용자 승인)

| ID | 작업 | 담당 | 의존 | 상태 | 비고 |
|---|---|---|---|---|---|
| P3-M1 | [모델 B/C·손실·rollout](briefs/P3/model-dev_P3-M1.md) | model-dev | P2-V1 | [x] 완료 | test_model.py 17/17 OK, 파라미터 120,113, 미래 GT NaN 치환 불변, overfit B·C 감소 (DEVELOPMENT_LOG 13:20) |
| P3-E1 | [평가 지표·효율 측정](briefs/P3/train-eval_P3-E1.md) | train-eval | P3-M1과 병렬 | [x] 완료 | python/evaluate.py·evaluate_efficiency.py·configs/eval_p2_cmu_v1.json, 테스트 11/11 OK(python/evaluate_tests.py), val 기준선 results/metrics.csv·results/eval/. lcwm env의 numpy MKL·OpenMP 충돌 보고 |
| P3-T1 | overfit → 소규모 → 본 학습 B/C, test 평가 | train-eval | P3-M1, P3-E1 | [x] 완료 | overfit·소규모·본 학습 B/C(best ep47), val·test 1회(사용자 승인 e198) 평가, 재구성 오라클 분해, 효율. 표 results/p3t1_{val,test}_table.md, results/metrics.csv, results/efficiency.csv, 그림 results/figures/p3t1_*.png. lcwm env BLAS→OpenBLAS (DEVELOPMENT_LOG 13:24·13:28·14:16·14:18·14:19) |
| P3-V1 | 누설 없음·수치 재현·게이트 판정 | verifier | P3-T1 | [x] 2026-12-17 [검증됨] 6개 항목 PASS, 게이트 통과 (미래 GT 치환 시 120프레임 예측 비트 동일, val·test 재계산 상대 차이 0, test 1회 사용, 0.7 설정 일치) — DEVELOPMENT_LOG P3-V1 | 비차단: 조기 종료 미발동(50 epoch 상한), 지연 재측정 10~20% 큼, 시드 1개. Phase 4 전환은 사용자 확인 대기 |

## Phase 4 (MVP-1 VRM 재생·비교·분기, 2026-12-17 사용자 승인 e208)

| ID | 작업 | 담당 | 의존 | 상태 | 비고 |
|---|---|---|---|---|---|
| P4-X1 | [예측 상태 JSON 내보내기](briefs/P4/model-dev_P4-X1.md) | model-dev | P3-V1 | [x] 14:45 [검증됨] `python/export.py`, `python/tools/test_export.py` 6/6 OK, 56 JSON + manifest (comparison 6·imagination 2×6분기·playback 4, C/B), 재실행 SHA 동일 | 출력 results/prediction_sequences/p4/ (lead 배정 예외), 형식 python/README.md "Phase 4 export" |
| P4-U1 | [SimulationScene·VRM 재생·비교·분기](briefs/P4/unity-teacher_P4-U1.md) | unity-teacher | P4-X1과 병렬 | [x] 14:40 [검증됨] SimulationScene 구축(Animator Controller 0/활성 0 감사·Play 검증 PASS), GT 3에피소드 455f round-trip 일치(root 0m, Hips≤0.48μm, 54본 회전 평균≤0.006°·최대≤1.175°), P4-X1 C/B 예측 Playback·Comparison(6윈도우)·Imagination(2시작점×6분기 0.5/1/2s) 캡처 및 Unity FK MPJPE CSV 산출 — `results/roundtrip/p4_sim/` | GT JSON으로 먼저, Animator 비의존, Unity FK MPJPE |
| P4-D1 | [Phase 2·3 결과 문서화](briefs/P4/docs_P4-D1.md) | docs-recorder | — | [x] 14:31 [검증됨] `docs/experiment_notes.md`, `docs/methodology.md`, `README.md`, `DEVELOPMENT_LOG.md` 갱신 (Phase 2 300건·분할·검증, Phase 3 B/C val·test·효율·그림·필수 한계 8항목 근거 대조) | 한계 명시 |
| P4-D2 | Phase 4 결과 문서화 (행동 반응성 한계·MP4 미생성 포함) | docs-recorder | P4-V1 | [x] 14:46 [검증됨] `docs/experiment_notes.md`, `docs/methodology.md`, `README.md`, `DEVELOPMENT_LOG.md` 갱신 (Phase 4 56 JSON·Animator 비의존·GT 455f·FK Core 20 MPJPE·스크린샷·한계 반영, `p4_sim/README.md` 미수정) | lcwm-docs |
| P4-V1 | 예측 출처·재생 일치·Animator 비의존 판정 | verifier | P4-X1, P4-U1 | [x] 2026-12-17 [검증됨] V1~V7 PASS, MVP-1 게이트 통과 (예측 재생성 값 동일, 윈도우 규칙 오차 비참조, 보정 없는 재생, Animator 0, FK MPJPE 재계산 일치) — DEVELOPMENT_LOG P4-V1 | 비차단: C 분기 행동 반응성 약함, MP4 미생성 표기 보완(docs). Phase 5 전환은 사용자 확인 대기 |

## Acceptance 매핑 (PROJECT_SPEC Phase 1)

AC1 Mixamo 애니메이션 재생 · AC2 행동 벡터 입력 · AC3 Humanoid 상태 추출 · AC4 시간 순서 기록 · AC5 JSON 저장 · AC6 Animator Controller 없는 재현 · AC7 자동 행동 시퀀스 · AC8 검증용 데이터셋

## Phase 5 반응성 개선 및 A/B/C 비교
| ID | 작업 | 담당 | 의존 | 상태 | 근거 |
|---|---|---|---|---|---|
| P5-M1 | [모델 A 및 개선 B/C](briefs/P5/model-dev_P5-M1.md) | model-dev | P4-V1 | [x] 2026-12-17 model_p5.py·rollout_p5.py, test_p5_model.py 16/16 OK, 파라미터 A 138,804·B/C 130,676 | 누적·분기 검사 |
| P5-E1 | [학습·반응성 평가 도구](briefs/P5/train-eval_P5-E1.md) | train-eval | P4-V1 | [x] 15:04 [검증됨] python/evaluate_p5*.py, train_p5.py, configs/eval_p5_val.json(p5e1-v1)·train_p5_base.json, 프로브 results/eval_windows/p5_reactivity_val.json(idle 60·walk 48), 테스트 18/18 OK, P3 C·정지 재평가가 기존 값과 동일 (DEVELOPMENT_LOG 15:04) | 동일 val 비교 |
| P5-T1 | 시드 0 학습 및 검증 비교 | train-eval | M1,E1 | [x] 16:40 [검증됨] A/B/C full 병렬 학습(best ep A42·B47·C50, stderr 0), 고정 val 비교(정지·P3 B/C·P5 A/B/C), 모델별 단독 지연 측정. results/p5/p5_val_table.md·runs/*.json·metrics_p5.csv·training_history_p5.csv, checkpoints/p5t1_*_full_s0 (DEVELOPMENT_LOG 16:40). test 미사용 | 기존 결과 보존 |
| P5-V1 | 독립 검증 | verifier | T1 | [x] 2026-12-17 시드 0 val 비교 PASS msg_2ff7c1c4da84, test 미사용 | 누설·분기·비용 |
## Phase 5 확장 실험과 MVP-2 실시간 조작 (fa695259)
| ID | 작업 | 담당 | 의존 | 상태 | 근거 |
|---|---|---|---|---|---|
| P5-M2 | [로컬 CPU 추론 서버](briefs/P5/model-dev_P5-M2.md) | model-dev | V1 | [x] 확장 C 예비본 5종 소켓 동등성 확인, Unity 통합은 U2 | 소켓·오프라인 예측 일치 |
| P5-U2 | [InteractiveScene](briefs/P5/unity-teacher_P5-U2.md) | unity-teacher | V1, 통합 시 M2 | [x] 기립 경계·종료 송신 독립 PASS. test 원본 30개 포함 집계 오류, train·val 90건으로 정정. 기존 판정 유지, 수동 관찰은 U9 참조 | 실제 입력·착석·복구·지연 |
| P5-M3 | [장기 자세·점유 오류 분석과 개선](briefs/P5/model-dev_P5-M2.md) | model-dev | V1 | [x] M2/M3 16/16, 기존 C 착석 10건 중 7건 기립 입력 전 이탈, 확장 비교는 T2 | H128 단일 변경 비교 |
| P5-T2 | [C 확장·개선 병렬 학습](briefs/P5/train-eval_P5-T2.md) | train-eval | V1, 개선 시 M3 | [x] 5종 50 epoch 종료(01:00~01:32), val 비교 results/p5cap/p5cap_val_table.md, 선정 C H128h16 (DEVELOPMENT_LOG 01:56) | H256/384/512, val 및 비용 |
| P5-V2 | 실시간 조작과 확장 실험 독립 검증 | verifier | M2,U2,M3,T2,T3,U8 | [x] e5 선정 PASS, 자동 5세션 조건부 PASS msg_d3fc10b75342 | 모델 출처·통신·재현·비용·한계 |
| P5-V2a | [실시간 1차 독립 점검](briefs/P5/verifier_P5-V2a.md) | verifier | U2 자동 기록 | [!] 실시간 경로 통과, 자발 점유·해제로 의자 기능 차단 | 착석 유지·입력·통신 |
| P5-M4 | [표류·착석 진단](briefs/P5/model-dev_P5-M4.md) | model-dev | M3 | [x] CPU 진단 5/5 통과 | #26 |
| P5-U3 | [시연용 통과 방지](briefs/P5/unity-teacher_P5-U3.md) | unity-teacher | U2 | [x] 표시 전용 독립 검수 통과 | #27 |
| P5-U4 | [취약 동작 생성기](briefs/P5/P5-focus.md) | unity-teacher | 파일럿 통과·추가 GPU 부하 실측 | [x] 본 생산 210/210 PASS(45,720상태, verification pass=true), GPU 최대 4,141 MiB | #29 |
| P5-D4 | 전처리·분할 검증 | model-dev | U4 | [x] 480건 89,546상태(train 79,960/val 9,586), 검사 8종 true, 센서 정상 | #29 |
| P5-M5 | 환경 5+16채널 | model-dev | CPU 작업 T2 병행 | [x] 21채널 CPU 회귀 14/14 통과(파라미터 136,820) | #29 |
| P5-T3 | 우수 C 재학습 | train-eval | T2 평가·D4, 확장은 M5 | [x] 01:55 e5·e21 병렬 학습 → 50 epoch 정상 종료. 08:40 val 평가(CPU 2스레드, idle_probe 1스레드 e466): 두 모델 2.2 네 조건 통과, h60_root e5 0.01416 < e21 0.01706 (차 20.5%, 동률 아님) → **e5 `p5focus_C_H128h16e5_full_s0` 선정** (`results/p5focus/p5t3_selection.{json,md}`, `eval_frozen.json`, `eval_logs/`). 다음: 2.4 실시간 재검증·verifier | #29 |
| P5-V3a | [생성 전 연결 검수](briefs/P5/verifier_P5-focus-preflight.md) | verifier | U4·D4 준비 | [x] 코드 대조 통과 (msg_77bc97e3a63a). +53 기립 수락·장기 정지 경계·실산출물은 파일럿 확인 | #29 |
| P5-V2b | T2 확장 실험·H128h16 선정 독립 검증 | verifier | T2 | [x] 2026-12-18 [검증됨] 5개 항목 PASS (동일 조건·val 재계산 일치·GT 누설 없음·선정 근거·T3 설정 승계), msg_fb38cf140c30. 비차단: idle_probe 외부 --out rc=1, 단일 시드 | #26 |
| P5-M6 | 21채널 FocusC 평가·실시간 서버 어댑터 | model-dev | M5, M2 | [x] 02:37 [검증됨] FocusC 평가·서버·장기분석·idle 어댑터, 5채널 A/B 비트 동일, 신규 11/11·회귀 51/51, 복사본 스모크 통과 | #29 |
| P5-U5 | H128h16 실시간 사전 점검·영상 녹화 수단 조사 | unity-teacher | T2, U2, M2 | [x] 02:30 [검증됨] H128h16 CPU 1스레드 실시간 5세션(3,045스텝) 자발 점유 0·자발 해제 0·착석 150스텝(5.37s) 유지·기립 +11스텝·RTT 중앙 2.0~2.2ms·96~120 FPS (남은 한계: 착석 중 0.39m·무입력 30초 0.27m 표류), P6 녹화 조사(OBS 설치됨, Unity Recorder/ffmpeg 미설치) 및 장면 초안 — `results/realtime/p5u5_H128h16/` | #27 |
| P5-D5 / P6-D0 | Phase 5 문서화·Phase 6 보고서 초안 준비 | docs-recorder | T2, U4, D4 | [x] 2026-12-18 docs·README 반영, docs/report_draft.md 신규(T3·실시간·test·영상 TODO), asset_sources 재점검. Asset Store 2종 Publisher·버전 반영 완료(Gesta2 v1.1, Eight Corners v1.0.0). 남은 것: ffmpeg 미설치(MP4) | #30 |
| P5-V3b | 21채널 어댑터 독립 검수·test 절차 검토 | verifier | M6 | [x] 2026-12-18 [검증됨] 어댑터 4/4 PASS(msg_5500becb90f5). test 절차 수정 4건 → v2 반영, 재확인 요청 msg_ae890491c761. 절차안 [lead_P5-test-protocol](briefs/P5/lead_P5-test-protocol.md) | #29 |
| P5-U6 | Unity 벽 배치·서버 레이아웃 대조 | unity-teacher | M6 | [x] 02:51 PASS: 방 경계·가구·의자 앵커 ≤0.4 μm 일치, Table 0.14 mm (results/realtime/p5u6_layout_audit) | #27 |
| P5-M7 | 착석 중 위치 밀림 원인 분석 | model-dev | U5 | [x] 02:53 [검증됨] 주원인 착석 중 이동 헤드 잔여 후진 속도(GT 정착 0.145 m 뒤 정지), 실시간 오프라인 재현 일치, r_t 원인 아님 (results/p5m7_sit_drift) | #27 |
| P6-F1 | 보고서 그림(확정 결과분, IEEE) | train-eval | T2 | [x] 2026-12-18 그림 7종 (train-eval 02:56 생성, Claude 작업자 검수·캡션 5건 수정, DEVELOPMENT_LOG 03:35). T3·실시간·test 그림은 이후 | #41 |
| P6-D1 | 참고문헌 State World Models·Related Work | docs-recorder | D0 | [x] 2026-12-18 docs/references 메모·bib, report_draft I.·II.B 반영, IEEE 번호 [1]~[6] 재정렬 (arXiv 2610.26811, preprint) | #41 |
| G-1 | Phase 5 코드 스냅샷 커밋 | lead 작업자 | — | [x] 2026-12-18 phase5-snapshot 5커밋(554ef32, 8720282, e400778, 6e9e920 UniVRM, 782b4be .gitignore), 푸시 없음, .gitattributes·LICENSE 복원 | #38 |
| P5-V2b | 평가 명령·선정식 사전 점검과 실시간 판정표 | verifier | M6, U6 | [x] 사전 점검·판정표 수신 msg_d24ac823a97a, 평가 전 확인 사항 #29 | #45 |
| P6-D2 | 확정 그림 7종 반영과 상태 기반 월드 모델 IEEE DOCX 초안 | docs-recorder | F1, D1 | [x] Word 10쪽·그림 7종 검수, DEVELOPMENT_LOG 04:16 | #43 |
| P6-D3 | 영상 촬영 순서·내레이션·자막 | docs-recorder | D0 | [x] 기존 대본은 참고용. 12/18 사용자 최신 범위는 연구 주제 → 구조 → 상황별 GT·예측 비교와 동일 시작점 분기 반복 → 직접 조작 → 성능 → 연구 주제와 필수 크레딧 통합 엔딩. 큰 글씨·최소 문구 | #44 |
| P5-L4 | 평가 실행 절차 및 이력 | lead | V2b | [x] 원본 해시 재현·실행 절차 보완, idle 1스레드 예외 승인 e466 | #47 |
| P5-V4 | Word 논문 근거와 인용 독립 검수 | verifier | P5 | [x] 조건부 통과, H2건 M5건 L7건 수정본 요청 | #48 |
| P6-D4 | 상태 기반 월드 모델 구조도와 데이터 흐름도 | docs | P5 | [x] 구조도·흐름도 SVG/PNG 및 흑백 검수본·캡션 docs/report/figures/ | #49 |
| P5-U7 | Unity 촬영 환경과 카메라 구도 사전 점검 | unity-teacher | P5 | [x] 정적 점검 완료, 실제 녹화 미검증 msg_ef8f6c8fccf6 | #50 |
| P5-T4 | 기존 모델 실패 사례와 한계 분석 | train-eval | P5 | [x] 실패 유형 10종·한계 정리 results/p5_failure_cases/README.md | #51 |
| P6-D5 | 제출용 README와 실행 재현 가이드 | docs | P5 | [x] P6-D5a README·재현 가이드·촬영 대본 정합성 확인 msg_8e1bffe5b35b | #52 |
| P6-D6 | Word 논문 검수 반영본 | docs | V4 | [x] Word v2 검수 14건 반영·원본 보존·11쪽 검수 msg_d8b25308153b | #54 |
| P6-D7 | 시연 영상 8장면 편집안·부록 B 동기화 | docs | D3,U7 | [x] 무내레이션 116초, 통합 엔딩·부록 B 대조 완료 | #55 |
| P5-U8 | e5 실시간 자동 5세션 재검증 | unity-teacher | T3,M6 | [x] 자동 5세션 PASS, full 접근 각도 타임아웃·수동 미검증 msg_5d801f4c87eb | #27 #29 |
| P5-M8 | 승인된 로더·idle 경로 결함 수정 및 평가 split·배치 준비 | model-dev | V2 | [x] 92건 통과 보고, test 미실행 msg_ecb4c32689b3 | #29 |
| P5-V5 | M8 및 두 정규화의 평가 목록 동등성 검토 | verifier | M8 | [x] 정적 검토 완료, 동결 전 B1~B3 조치 필요 | #29 |
| P5-M9 | 정규화 대조·val 회귀 증거 보존 | model-dev | V5 | [x] 정규화 대응 일치·run2 16단계 정상 종료, test 미접근 | #29 |
| P5-M10 | 공통 Teacher 기준 및 test 입력 동결 | model-dev | V5,M9 | [x] 입력 동결 3bc49d34, 추론 미실행 | #29 |
| P5-U9 | 실제 키보드 조작 준비·관찰 | unity-teacher | 최종 평가 독립 검증·종료 판정 후 | [x] results/realtime/p5u9/README.md 수동 관찰·원복 완료, R 수동 미검증·FPS 제외 | #27 |
| P5-V6 | 동결 입력 및 실행 전 독립 검토 | verifier | M10 | [x] 독립 PASS msg_d9bd18a2b3e9 | #29 |
| P5-M11 | 공통 Teacher 경로 단위 테스트 정정 | model-dev | M10 | [x] 회귀 23/23 보고·동결 35/35 재대조 일치 | #61 |
| P5-T5 | 최종 test 단일 실행 | Claude | V6 | [x] 평가 7개·장기 6개·C6 58/58 보고 | #29 |
| P5-V7 | test 독립 재계산·Phase 5 종료 판정 | verifier | T5 | [x] msg_43943377c3f5 test PASS, Phase 5 조건부, U9 가능 | #29 |

## Phase 6 논문 및 시연 영상 자료 정리

| ID | 작업 | 담당 | 의존 | 상태 | 항목 |
|---|---|---|---|---|---|
| P6-D8 | IEEE Word v3·재현 문서 | docs | V7,U9 | [x] Word v3 9b751bdc, 14쪽 검수 msg_b8b76f2b906a | #65 |
| P6-M1 | e5 비교·분기 영상 소스 점검 | model-dev | V7,D7 | [x] msg_39f6b4e0cdb5 val 3개 후보 확인 | #66 |
| P6-M2 | e5 시연용 export 및 누설 검증 | model-dev | M1 | [x] msg_f1795c3569c7 manifest f298d590, 24/24 해시 일치 | #67 |
| P6-U1 | Unity 비교·분기 촬영 | unity-teacher | M2 검증 후 촬영 | [x] shoot_manifest.json 6/6 SHA 일치 msg_818e3d0e0bed | #67 |
| P6-D9 | 시연 사례 및 한계 자막 반영 | docs | M2 | [x] D9·D9a 통합 video_shotlist.md 46cba6c4 | #67 |
| P6-U2 | 사용자 직접 조작 녹화 준비 | unity-teacher | U1 촬영 후 | [x] results/realtime/p6u2/README.md 영상 검수·원복 완료, 종료 예외로 CSV 미생성 | #70 |
| P6-E1 | 시연 원본 검수 후 116초 마스터 편집·검증 | Codex | U1·U2 녹화본 | [x] 116초 1080p60 a8dce865… QA.md | #72 |
| P6-D10 | 사용자 IEEE 참고 PDF 적용·시연 화면 포함 최종 Word/PDF | Codex | D8,U1,U2 | [~] e682 승인 ctx_e6935360a1ed | #73 |
