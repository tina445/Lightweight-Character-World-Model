# Lightweight Character World Models via Structured Latent State Prediction

구조화된 잠재 상태 예측을 활용한 경량 인터랙티브 3D 캐릭터 World Model.
Unity Teacher(CMU Graphics Lab MoCap 애니메이션 → VRM; Mixamo 원본·파생 기록 제외)가 만든 캐릭터 상태 시퀀스로 소형 MLP Autoencoder + GRU 모델을 학습하고, 예측된 상태를 VRM 아바타로 렌더링한다.
메타버스컴퓨팅 기말고사 대체 프로젝트.

- 명세: [PROJECT_SPEC.md](PROJECT_SPEC.md)
- 진행 기록: [DEVELOPMENT_LOG.md](DEVELOPMENT_LOG.md)
- 작업 현황: [docs/agents/TASK_BOARD.md](docs/agents/TASK_BOARD.md)
- 데이터 계약: [docs/state_contract.md](docs/state_contract.md)
- 참고 문헌: [docs/references/README.md](docs/references/README.md)

## 현재 상태
**Phase 5 (반응성 개선·모델 A 비교·C 확장·취약 동작 보강·실시간 Interactive) 진행 중 (`P5-T3` 5채널 vs 21채널 재학습 진행 중, Phase 6 전환 전 보고서 준비 중).** (`P1-V1`, `P2-V1`, `P3-V1`, `P4-V1`, `P5-V1` 독립 검증 게이트 통과.)

- **Phase 1 완료 (`P1-V1` PASS):** **CMU Graphics Lab MoCap (`gbionics/cmu-fbx`, rev `d18e9d3d…`)** 기반 Teacher 파이프라인(계약 `0.1`, 30 Hz `humanpose`, `G1` Controller 비의존 Round-trip PASS, `P1-T7`/`P1-P2` 검증 배치 12건 PASS) 확정. Mixamo 및 혼합 기록은 학습·모델 평가에서 제외했다.
- **Phase 2 완료 (`P2-T1` · `P2-P1` · `P2-V1` V1~V10 PASS):** 실내 환경(`CmuRoom`, `Furniture_ges1` + `Chair2`/`Table1`)에서 **300 에피소드, 48,749 상태 / 48,449 전이**(`data/raw/p2_cmu_v1/`, 300/300 PASS)를 생성하고, `train`(240건·38,898) / `val`(30건·4,928) / `test`(30건·4,923) 에피소드 분할 및 `train` 전용 정규화(`s` 113 / `c` 5 / `a` 5)를 완료했다.
- **Phase 3·4 완료 (`P3-V1` 6/6 PASS, `P4-V1` V1~V7 PASS):** 기본 `LatentWorldModel`(`120,113 params`) B/C 본 학습 및 `test` 1회 평가([results/p3t1_test_table.md](results/p3t1_test_table.md)), 56개 예측 JSON 내보내기(`results/prediction_sequences/p4/`), Teacher와 분리된 `SimulationScene.unity`(Animator Controller 0) VRM 재생·비교·분기 시각화 및 Unity FK Core 20 MPJPE(C 평균 World `841.53 mm`/Pelvis-Rel `31.78 mm` vs B `2513.07 mm`/`93.34 mm`)를 완료했다.
- **Phase 5 진행 현황 (`P5-T1`·`T2`·`U4`·`D4`·`M5` 완료, `P5-T3` 학습 진행 중, `test` 미사용):**
  - **`P5-T1` (`P5-V1` PASS):** 상대 루트 변화량·상대 앵커 조건(`r_t`)을 도입한 모델 A(`138,804`)·B/C(`130,676`)를 val에서 비교해 분기 반응성(`run/Teacher` `1.02~1.04`, `yaw/Teacher` `1.00~1.01`)과 `h=60` root 오차(`0.584 → 0.052 m`)를 크게 개선했다([results/p5/p5_val_table.md](results/p5/p5_val_table.md)).
  - **`P5-T2` C 확장 5종 비교 및 `C H128h16` 선정:** `H256`/`H384`(>500k)/`H512`(>500k)/`H128h16`/`H128sitw` 비교 결과 **`checkpoints/p5cap_C_H128h16_full_s0/best.pt`** (`hidden=128`, `horizon=16`, `130,676 params`)을 선정했다(착석 중간 끊김 `0/10`, 기립 전 해제 `0`, 무입력 자발 점유 `0`, 무입력 최대 표류 최소 `0.770 m`, 기립 응답 `9/9`, `h=60` root `0.0296 m`·yaw `0.41°`·muscle `0.0041`, Walk 장기 위상 개선; 근거: [results/p5cap/p5cap_val_table.md](results/p5cap/p5cap_val_table.md), [results/p5cap/idle_probe/idle_probe_summary.csv](results/p5cap/idle_probe/idle_probe_summary.csv), [results/p5cap/long_analysis/long_analysis_compare.csv](results/p5cap/long_analysis/long_analysis_compare.csv)).
  - **`P5-U4`·`P5-D4` 보강 데이터셋 (`p5_focus_v1`):** 취약 동작 7개 시나리오 **210건(210/210 PASS, 45,720 상태)**을 생성하고 기존 허용 270건과 통합해 **480건 89,546 상태**(`train` 428건·79,960 / `val` 52건·9,586, 무결성 8종 `true`, 480건 전원 레이아웃 보유)로 전처리했다.
  - **`P5-M5` 21채널 환경 확장 및 `P5-T3` 진행 중:** 5채널 앵커 + 매 스텝 예측 자세 기준 16방향 벽·가구 거리 센서 = **21채널** `FocusC`(`136,820 params`, CPU 회귀 14/14 PASS)를 구현했고, `p5_focus_v1`에서 `H128h16` 5채널(`e5`) vs 21채널(`e21`) 병렬 재학습(`P5-T3`)이 **진행 중**이다(결과 미기재).
  - **실시간 Interactive (`P5-M2`/`U2`/`U3`):** 로컬 TCP 서버(`python/realtime_p5.py`)와 `InteractiveScene.unity`(Animator 0, 표시 전용 통과 방지 기본 OFF) 1차 자동 연결을 확인했으나, 선정 모델(`H128h16`) 및 `P5-T3` 모델 기준 실시간 재검증과 수동 키보드 조작은 진행 전이다.
- **핵심 한계 (상세: [docs/experiment_notes.md](docs/experiment_notes.md), 보고서 준비 초안: [docs/report_draft.md](docs/report_draft.md)):**
  - *공통·Phase 5:* 단일 시드(`seed=0`), 착석 `val` 10건 소표본, GPU 공유 상태 지연 측정(단독 점유 아님), Phase 5 `test` 미사용, 실시간 재검증 전·수동 조작 미검증, `P5-A`(`138,804`)와 `P5-C`(`130,676`) 크기 차 6%로 잠재 압축 경량화 효과 미입증(AnimeGamer 정량 우위 주장 금지), 전 300건 의자 활성·좌석 높이 `0.4807 m` 고정, `test` 예약 시드 `7230~7299` 미생성, `ffmpeg` 미설치로 MP4 미생성(PNG 시퀀스 대체). 상세 문서: [docs/methodology.md](docs/methodology.md), [docs/experiment_notes.md](docs/experiment_notes.md), [docs/asset_sources.md](docs/asset_sources.md), [docs/report_draft.md](docs/report_draft.md).

## 구조
```
TrainWorld/     Unity 6000.3.11f1 프로젝트 (URP, UniVRM 0.131.5). 프로젝트 코드는 Assets/LCWM/
python/         데이터 파이프라인, 모델, 학습, 평가
data/           raw (Unity 기록 JSON), processed (NPZ), metadata, normalization
checkpoints/    가중치와 설정
results/        metrics, 학습 이력, 예측 시퀀스, 그림
docs/           방법론, 실험 노트, 에셋 출처, 참고 문헌, 에이전트 협업 문서
.claude/agents/ 역할 에이전트 정의
```

## 멀티 에이전트 작업
역할 정의는 `.claude/agents/`에 있고, Orca 봇 `lcwm-*`로도 실행된다. 자세한 내용은 [docs/agents/collaboration.md](docs/agents/collaboration.md)를 본다.

| 역할 | 담당 |
|---|---|
| `lead` | 총괄, 작업 분배, Phase 게이트 |
| `unity-teacher` | Unity Teacher와 Simulation (Retargeting, 기록, 재현) |
| `model-dev` | Python 데이터 파이프라인과 모델 코드 |
| `train-eval` | 학습, 평가, 효율 측정 |
| `docs-recorder` | 문서화, 기록, 보고서 |
| `verifier` | 계약, 무결성, Acceptance 검증 (읽기 전용) |

## 에셋 크레딧 및 재임포트 안내

상세 출처·라이선스와 미확인 항목은 [docs/asset_sources.md](docs/asset_sources.md)에 정리되어 있다.

| 구분 | 에셋 / 패키지 | 출처 및 라이선스 | 비고 |
|---|---|---|---|
| VRM 아바타 | `TrainWorld/Assets/Character/character.vrm` | 작성자 `tina` (저장소 소유자 본인, VRoid Studio 2.17.1) · [VRM Public License 1.0](https://vrm.dev/licenses/1.0/) | **크레딧 표기 필수** (`creditNotation: required`). 작성자 허용으로 공개 저장소에 포함(루트 `.gitignore` 미제외)하며, 제3자 재배포·수정 금지 조건은 메타데이터를 따른다 |
| 모션 (채택) | CMU FBX (`gbionics/cmu-fbx`, rev `d18e9d3d14c08318eaa6c0602a6ead7fac40e58c`; 원본 12개 확보 — `140_06` 제외·`16_55` 초기 실험 보존, 최신 Teacher용 원본 10개 → 12클립, `P1-T6b`·G1 PASS) | [CMU Graphics Lab MoCap](https://mocap.cs.cmu.edu/) ([FAQ](https://mocap.cs.cmu.edu/faqs.php)) → cgspeed BVH → RancidMilk FBX → [Hugging Face `gbionics/cmu-fbx`](https://huggingface.co/datasets/gbionics/cmu-fbx) | **향후 학습·평가 유일 모션 출처.** 연구·상업 제품 포함 및 복사·수정·재배포 무료, **변환본 포함 데이터 자체 직접 재판매 금지**. 출처 및 **NSF EIA-0196217** 사사 표기 필수 |
| 모션 (제외) | `TrainWorld/Assets/Character/Y Bot@*.fbx` (8종 + `.meta` 8개) | [Adobe Mixamo](https://www.mixamo.com/#/?page=1&query=idle&type=Motion%2CMotionPack) (FBX for Unity, 동적 애니메이션 Without Skin, 30 FPS; 다운로드 UI `In Place`·`T-Pose` Skin `[미확인]`) | [Adobe General Terms of Use](https://www.adobe.com/legal/terms.html) 제17조(C)·18.1조(영문 기준: 명시적 예외 없이 파생 데이터의 직간접 ML 학습·테스트 제한) 및 [Adobe Community FAQ](https://community.adobe.com/questions-696/mixamo-faq-licensing-royalties-ownership-eula-and-tos-589400?lang=en)(원본 무료 재배포·ML 학습 제한)를 일반 이용 안내([Adobe HelpX FAQ](https://helpx.adobe.com/creative-cloud/faq/mixamo-faq.html))와 구분해 명시. **루트 `.gitignore`에 원본 FBX 8개·`.meta` 8개 제외 완료**, **향후 모델 학습·평가 및 혼합 기록에서 제외** |
| 방·가구 | `TrainWorld/Assets/Furniture_ges1/` | [Pack Gesta Furniture #1](https://assetstore.unity.com/packages/3d/props/furniture/pack-gesta-furniture-1-28237) · Standard Unity Asset Store EULA | EULA에 따라 공개 저장소에서 제외(`.gitignore`) |
| 테이블·의자 | `TrainWorld/Assets/Tables and Chairs/` | [3D Game Asset - Table & Chair Sets](https://assetstore.unity.com/packages/3d/props/3d-game-asset-table-chair-sets-199726) · Standard Unity Asset Store EULA | EULA에 따라 공개 저장소에서 제외(`.gitignore`) |
| VRM 로더 | UniVRM 0.131.5 (`TrainWorld/Packages/com.vrmc.{gltf,univrm,vrm}`) | VRM Consortium / ousttrue · MIT License | Embedded 패키지 (`com.vrmc.gltf/LICENSE.md`, `com.vrmc.univrm/LICENSE.md` 확인) |

### CMU MoCap 사사 (Acknowledgements)
> "The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217."

FBX 변환 경로: CMU Graphics Lab → cgspeed (Bruce Hahn) BVH → RancidMilk Blender/Auto-Rig Pro (Quaternius CC0 리타게팅, `Anims_Only FBX`) → Hugging Face [`gbionics/cmu-fbx`](https://huggingface.co/datasets/gbionics/cmu-fbx) (revision `d18e9d3d14c08318eaa6c0602a6ead7fac40e58c`).

### 저장소 복제 후 제외 에셋 복구
- **Unity Asset Store 에셋 (EULA 제외):** `TrainWorld/Assets/Furniture_ges1/`와 `TrainWorld/Assets/Tables and Chairs/`(및 각 폴더 `.meta`)는 Unity Asset Store EULA 준수를 위해 루트 `.gitignore`에서 제외되어 있다. 저장소를 복제한 뒤 아래 두 패키지를 `TrainWorld/`에 다시 임포트하면 패키지 원본 GUID가 유지되어 씬과 프리팹 참조가 복구된다.
  1. [Pack Gesta Furniture #1](https://assetstore.unity.com/packages/3d/props/furniture/pack-gesta-furniture-1-28237) → `TrainWorld/Assets/Furniture_ges1/`
  2. [3D Game Asset - Table & Chair Sets](https://assetstore.unity.com/packages/3d/props/3d-game-asset-table-chair-sets-199726) → `TrainWorld/Assets/Tables and Chairs/`
- **Mixamo FBX (원본 재배포 제한 제외):** `TrainWorld/Assets/Character/Y Bot@*.fbx` 8개와 각 `.meta` 8개도 루트 `.gitignore`에서 제외되어 있다(`character.vrm`은 포함). Mixamo 기반 파생 기록의 학습·평가 제외 권고 및 대안은 [docs/asset_sources.md](docs/asset_sources.md)를 참조한다.
