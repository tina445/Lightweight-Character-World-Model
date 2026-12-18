# 에셋 출처 및 라이선스

담당: `docs-recorder`. 미확인 항목은 추측으로 채우지 않는다.
마지막 갱신: 2026-12-18 (Phase 6 보고서 준비 `P6-D0` 출처·라이선스 재점검 반영. 근거: `DEVELOPMENT_LOG.md` Phase 1~5 전 항목, `docs/state_contract.md` `v0.1`, `TrainWorld/Assets/LCWM/Animations/CMU/cmu_clips.json`, `results/roundtrip/{summary.json,p1t6b/*,p1t7/*,p2_cmu_v1/*,p4_sim/*,p5_focus_v1/*,cmu_analysis/sha256_vs_hf.txt,cmu_convert/frame_map.json}`, `data/metadata/{recording_exclusions,heldout_plan,p2_cmu_v1_preprocess,p5_focus_v1_preprocess}.json`, `python/environment.yml`, `TrainWorld/Packages/manifest.json`, 루트 `.gitignore`, 사용자 제공 정보 및 Unity 상품명 대조, UniVRM 라이선스 파일, Adobe General Terms of Use 제17조(C)·18.1조·FAQ 2종, CMU MoCap 원문 및 Hugging Face `gbionics/cmu-fbx` rev `d18e9d3d…`).

| 에셋 | 공개 GitHub 저장소 포함 여부 | 학습·평가 사용 정책 / 비고 |
|---|---|---|
| `character.vrm` | **포함 (미제외)** (작성자인 사용자의 결정) | VRM Public License 1.0, **크레딧 필수** (`creditNotation: required`). `UniVRM10.VrmScriptedImporter` URP 고정 (`humanScale=0.861705`) |
| **CMU FBX (`gbionics/cmu-fbx`, rev `d18e9d3d…`)** | 재배포 조건 충족 시 포함 가능(동일 조건 고지·출처·**NSF EIA-0196217** 표기 필수; `sha256_vs_hf.txt` 13행 모두 HF MATCH — 로컬 보관 12개 중 `140_06` 제외·`16_55` 초기 실험 보존·최신 Teacher 원본 10개 → 12클립, `127_03` 평가 후 삭제) | **채택 (모델 학습·평가 유일 모션 출처).** 원 이용 조건상 연구·상업 제품 사용 및 수정·재배포 가능, **변환본 포함 데이터 자체 직접 재판매 금지**. Phase 1 `G1`·`P1-V1` PASS, Phase 2 `p2_cmu_v1`(300건·48,749상태) `P2-V1` PASS, Phase 5 `p5_focus_v1`(210건·45,720상태) `P5-U4` PASS에 단독 사용 |
| Mixamo FBX 8개 (+ `.meta` 8개) | **제외** (루트 `.gitignore`에 16개 경로 제외 검증 완료) | **학습·평가·혼합 기록·시연 영상 전면 제외.** Adobe 영문 약관 제17조(C)·18.1조 및 Community FAQ 기준 원본 재배포·파생 데이터 직간접 ML 학습·테스트 제한(별도 허가 미확보). Wave 1 참고 이력만 보존 |
| `Furniture_ges1/` (`Pack Gesta Furniture #1`, id `28237`, v`1.1`) | **제외** (Asset Store Standard EULA, 루트 `.gitignore` 등록) | Publisher `Gesta2` (id `3681`), `pubdate 15 Sep 2017` (`%APPDATA%\Unity\Asset Store-5.x` `.unitypackage` gzip 헤더 확인). 복제 후 Asset Store 재임포트 필요(`TeacherScene`·`SimulationScene`·`InteractiveScene` 공용) |
| `Tables and Chairs/` (`3D Game Asset - Table & Chair Sets`, id `199726`, v`1.0.0`) | **제외** (Asset Store Standard EULA, 루트 `.gitignore` 등록) | Publisher `Eight Corners` (id `55122`), `pubdate 12 May 2022` (`%APPDATA%\Unity\Asset Store-5.x` `.unitypackage` gzip 헤더 확인). 복제 후 Asset Store 재임포트 필요(`Chair2`·`Table1`) |
| UniVRM 패키지 (`Packages/com.vrmc.*`) | 포함 (MIT, embedded 패키지) | `com.vrmc.gltf/LICENSE.md`, `com.vrmc.univrm/LICENSE.md` 확인 완료 (`com.vrmc.vrm` 별도 LICENSE 파일 없음) |
| Python/ML 스택 (`Miniforge`, `PyTorch 2.14.1+cu130`, `NumPy`, `Matplotlib`, `OpenBLAS`) | 환경 정의 `python/environment.yml`만 포함 | 로컬 라이선스 원문 미대조 — 아래 `소프트웨어` 절 참조 |

## 캐릭터 (VRM)

| 항목 | 값 | 근거 |
|---|---|---|
| 경로 | `TrainWorld/Assets/Character/character.vrm` (18.0 MB) | 파일 |
| 규격 | VRM 1.0 (`VRMC_vrm` specVersion 1.0), glTF 2.0 | glTF JSON 헤더 |
| 생성 도구 | VRoid Studio 2.17.1 | `asset.generator` |
| 이름 / 작성자 | tina / tina | `VRMC_vrm.meta` |
| 라이선스 | VRM Public License 1.0 (https://vrm.dev/licenses/1.0/) | `licenseUrl` |
| 아바타 사용 허가 | `onlyAuthor` (작성자만) | meta |
| 상업 이용 | `personalNonProfit` | meta |
| 재배포 | `allowRedistribution: false` | meta |
| 수정 | `modification: prohibited` | meta |
| 크레딧 표기 | `creditNotation: required` → 보고서와 영상에 크레딧을 넣는다 | meta |
| Humanoid | humanBones 54개 (`HumanTrait.BoneCount` 55 중 `Jaw` 누락), `HumanTrait.MuscleCount` 95, `Animator.humanScale` 0.8617, SpringBone joint 237개, node constraint 없음 | VRMC_vrm, VRMC_springBone, P1-T1 Editor 실측 |
| 임포터·렌더러 (P1-T0) | `UniVRM10.VrmScriptedImporter`(GUID `f66ead3390398f443aa127b741826ad9`), `RenderPipeline: 2`(URP 고정), 하위 에셋 1,010개, Avatar `humanoid` (`isHuman=True`, `isValid=True`), `Vrm10Instance`, 머티리얼 20개 `VRM10/Universal Render Pipeline/MToon10` (`isSupported=True`) | `MixamoHumanoidSetup.cs` (`Configure VRM Importer`), P1-T0 검증 |
| 치수 (rest pose, 원점) | Hips 높이 0.8154 m (Standing Idle 중 0.805 m), Head 높이 1.3078 m, 렌더러 bounds 1.319 × 1.576 × 0.754 m (머리카락·치마 포함) | P1-T1 Editor 실측 |

- **작성자 확인 (2026-12-17, 사용자 답변):** 작성자 "tina"는 사용자 본인이다. 본 프로젝트에서 사용하고 **공개 GitHub 저장소에 함께 올린다** (사용자 결정, 루트 `.gitignore` 미제외). 18.0 MB라 Git LFS 없이 올릴 수 있다 (GitHub 단일 파일 한도 100 MB).
- 메타의 라이선스 필드(재배포 불가, 수정 불가 등)는 제3자에게 적용되는 조건으로 그대로 둔다. README 크레딧에 작성자와 VRM 라이선스를 적는다.
- 애니메이션 리타게팅은 모델 수정이 아니다. 프로젝트에 필요하지 않으므로 머티리얼, 메시, 본 구조는 바꾸지 않는다.

## 애니메이션 — 채택 출처 (CMU Graphics Lab MoCap / `gbionics/cmu-fbx`)

사용자가 **CMU FBX**를 채택했다 (2026-12-17). **향후 모델 학습과 평가는 출처가 확인된 CMU 모션 기반 기록만 대상으로 하며, Mixamo 및 Mixamo가 혼합된 기록은 제외한다.**

### 1. 원 출처 및 이용 조건 (2026-12-17 원문 직접 대조 완료)
- **원 출처 URL:** https://mocap.cs.cmu.edu/ · FAQ: https://mocap.cs.cmu.edu/faqs.php (Carnegie Mellon University Graphics Lab Motion Capture Database; 2,605 trials, Vicon MX-40 12대 120 Hz·41마커 캡처)
- **이용 허용 범위 (원문 직접 대조):**
  - 메인 페이지: *"This dataset of motions is free for all uses."* / *"This data is free for use in research projects."*
  - FAQ (*How can I use this data?*): *"The motion capture data may be copied, modified, or redistributed without permission."*
- **데이터 자체 재판매 제한 (원문 직접 대조):**
  - 메인 페이지: *"You may include this data in commercially-sold products, **but you may not resell this data directly, even in converted form.**"* (변환본을 포함해 모션 데이터 자체를 직접 재판매하는 행위 금지)
- **필수 출처 표기 및 NSF 사사 (보고서·README·영상 크레딧 반영):**
  > `"The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217."`
  *(원문은 논문 출판 시 `jkh+mocap@cs.cmu.edu`로 인용 전달 권장, 상단에 `NSF Grant #0196217` 병기.)*
- **원문 주의·면책 사항 (`mocap.cs.cmu.edu`, `faqs.php`):**
  - 데이터 품질 보증 없음(Disclaimer 1), 동작 분류 정확성 면책(Disclaimer 2).
  - 피험자별로 캘리브레이션된 스켈레톤이 다르다. `"toe"`·`"hand"` 관절은 노이즈가 있을 수 있으며, `"finger"`·`"thumb"`는 편집 편의용 더미이므로 실제 캡처 동작으로 취급하지 않는다.

### 2. FBX 변환 경로 및 배포본 조건 (`gbionics/cmu-fbx`, 직접 대조 완료)
- **Hugging Face 데이터셋:** https://huggingface.co/datasets/gbionics/cmu-fbx
- **고정 리비전 (commit SHA):** `d18e9d3d14c08318eaa6c0602a6ead7fac40e58c` (`lastModified: 2026-03-05T17:34:20.000Z`, `V1_01`, 총 2,548개 `.fbx`, dataset card `license: other` / `license_name: cmu-mocap`)
- **변환 경로 (`README.md` rev `d18e9d3d…` 직접 대조):**
  1. **원본 캡처:** CMU Graphics Lab (`http://mocap.cs.cmu.edu`, NSF EIA-0196217)
  2. **BVH 변환:** cgspeed (Bruce Hahn, https://sites.google.com/a/cgspeed.com/cgspeed/manifesto) — 추가 제한 없이 BVH 변환
  3. **FBX 변환:** RancidMilk (https://rancidmilk.itch.io/free-character-animations) — Blender + Auto-Rig Pro로 Quaternius(https://quaternius.com) CC0 캐릭터 모델에 리타게팅한 뒤 **`Anims_Only FBX`**(bones-only armature, 메시 없음, root motion 포함, 손가락 애니메이션 없음) 배포
  4. **Hugging Face 재배포:** `gbionics/cmu-fbx` (로보틱스·애니메이션·게임·ML 연구 활용 목적 기재; 원저작자·변환자 보증 부재 고지)
- **배포본 이용 조건 (`README.md` License 절 직접 대조):** CMU 원 이용 조건을 그대로 적용(무료 사용·수정·재배포·상업 제품 포함 가능, 변환본 포함 데이터 자체 직접 판매 금지). 재배포 시 동일 조건을 수령인에게 명확히 알리고 `mocap.cs.cmu.edu` 및 `NSF EIA-0196217` 출처를 표기해야 한다.
- *(참고: rev `d18e9d3d…`의 `README.md`는 `metadata.csv` 컬럼을 `file_name, clip_id, subject_id, motion_id, label`로 안내하나, 실제 `metadata.csv` 헤더는 `file_name,description,dataset_type="cmu",root_node_name="hip"`이다.)*

### 3. CMU 확보·평가 원본 13개(최신 Teacher용 10개 · 초기 실험 보존 1개 · 제외 1개 · 평가 후 삭제 1개) 및 변환 결과 12클립
근거: `TrainWorld/Assets/LCWM/Animations/CMU/cmu_clips.json`(최신), `results/roundtrip/cmu_convert/frame_map.json`(최신), `results/roundtrip/cmu_analysis/sha256_vs_hf.txt`(13행 전부 HF LFS `X-Linked-ETag` `MATCH`), `results/roundtrip/cmu_convert/verify_summary.csv`(05:05 초기 개별 클립 실험 스냅샷), `DEVELOPMENT_LOG.md` 04:45·04:56·05:05·05:25.

#### (a) 확보·평가 원본 13개 (`TrainWorld/Assets/LCWM/Sandbox/CMU/*.fbx` 로컬 12개 + 평가 후 삭제 1개)

| 원본 클립 ID | HF `metadata.csv` 설명 (rev `d18e9d3d…`) | 크기 (B) | 전체 SHA-256 vs HF LFS (`sha256_vs_hf.txt`) | 현재 용도 / 구분 |
|---|---|---|---|---|
| `113_21.fbx` | `Standing Still` | 216,972 | `82e4bdb649c5b8ec958e8b3ba52119fc3e62f99672dd5d2d4a83000ee717a26a` (`MATCH`) | **최신 Teacher용 (`Idle` `f122–267`, Loop Pose)** |
| `16_15.fbx` | `walk` | 141,116 | `e237e607ebae52418621cd6bfac82fe5d6d42c51b1ddf3a59c208669d744c01b` (`MATCH`) | **최신 Teacher용 (`Walk` 주기 루프 `f16–50`, Loop Pose)** · 초기 개별 클립 실험(`f1–117` 전체 구간)과 구분 |
| `09_01.fbx` | `run` | 100,412 | `b5969596d5713091ca212da901514029ace3b2b4be7f571df3678ac99c10d427` (`MATCH`) | **최신 Teacher용 (`Run` 주기 루프 `f2–24`, Loop Pose)** — 37f, 30 Hz 누락 0, f0 T-pose, Avatar valid(05:25). 분석 CSV·Animator 재생 검증 `[미확인]` |
| `16_17.fbx` | `walk, 90-degree left turn` | 145,916 | `d1ff08029084cd386c71e8f304fceb3005f6a8ce1d5c415e8771d107a89237c1` (`MATCH`) | **최신 변환 포함 (`WalkTurnL90` `f1–129`)** |
| `16_19.fbx` | `walk, 90-degree right turn` | 133,500 | `0c28010b83c0fd66d8d5107392aba1cb1d034bad227738850700e95fd51fb3fb` (`MATCH`) | **최신 변환 포함 (`WalkTurnR90` `f1–102`)** |
| `16_41.fbx` | `run/jog, 90-degree left turn` | 101,980 | `2c433fde37374ab50d4c56b716b3d46c6c249be1ae97f73d1d94954ebe4776b0` (`MATCH`) | **최신 변환 포함 (`RunTurnL90` `f1–39`)** |
| `16_44.fbx` | `run/jog, 90-degree right turn` | 109,244 | `b87227f0932168e8898732ee9e2d3243d64a47eba53adf48e7f629185c555484` (`MATCH`) | **최신 변환 포함 (`RunTurnR90` `f1–53`)** |
| `16_08.fbx` | `run/jog, sudden stop` | 112,332 | `e108ab67ac04b09de9607b45caad5e854d09a6fc2e8bb80c8eaae569ed8ea1cc` (`MATCH`) | **최신 변환 포함 (`RunStop` `f1–59`)** |
| `16_33.fbx` | `slow walk, stop` | 118,252 | `1ae8877eee28b582c9025960549706e1395967642680aa62587130fe43cac3ab` (`MATCH`) | **최신 변환 포함 (`WalkStop` `f1–71`)** |
| `113_15.fbx` | `Sit in chair and get up` | 190,492 | `41ebc7780c72718db231b6b9ea18df2be6d207a60c595e030bd4634fd800feb9` (`MATCH`) | **최신 Teacher용 (3클립 분할: `SittingDown` `f42–94`, `SittingIdle` `f94–136`, `StandingUp` `f136–172`)** |
| `16_55.fbx` | `run` | 105,516 | `74b738c15feefa1bd1d664f63c882238fc8fbe706e10d136eb180f11b22440c6` (`MATCH`) | **초기 개별 클립 실험 기록 보존** (04:56 `16_55.csv`, 05:05 `Run` `f1–45` 검증; 가속 위주라 최신 Teacher용 `Run`은 `09_01` `f2–24`로 교체) |
| `140_06.fbx` | `Idle` | 462,300 | `b7d3e36d111d871dc10c0930972a70f8ee78eb4727b469ce82c43147d8bea83f` (`MATCH`) | **제외 (미사용)** — `f1–65`만 선 자세이고 `f6–60` 루프 이음새가 발 0.117 m·muscle L2 0.607로 불연속 → `113_21`로 대체 |
| `127_03.fbx` | `Run` | 119,580 | `37d615bcf4d9e913c46f61718f8f44224a0c75f6d98e5be3655e6106f86931a3` (`MATCH`) | **평가 후 삭제 (미사용)** — 대부분 서 있다가 가속하는 클립이라 Assets에서 삭제, 해시 기록만 보존(05:25) |

#### (b) 최신 Teacher용 변환 12클립 (`cmu_clips.json`, `frame_map.json`)과 기존 개별 클립 실험 (`verify_summary.csv`, 05:05) 구분
최신 `TrainWorld/Assets/LCWM/Animations/CMU/cmu_clips.json`과 `results/roundtrip/cmu_convert/frame_map.json`에서는 `Walk`(`16_15` `f16–50`, Loop Pose)와 `Run`(`09_01` `f2–24`, Loop Pose)이 **Teacher용 주기 루프**로 갱신되었다. 반면 `results/roundtrip/cmu_convert/verify_summary.csv`는 05:05 초기 개별 클립 실험 시점 스냅샷이므로, **주기 루프로 갱신된 `Walk`·`Run`의 Animator 재생 이음새·직진 편향·발 미끄러짐·Play 검증은 `[미측정]` / `[미검증]`**으로 표기한다.

| 변환 클립 | 최신 원본 (`cmu_clips.json`) | 최신 원본 프레임 (`frame_map.json`) | 프레임 / 길이 (s) | Loop | 검증 근거 상태 (05:05 초기 실험 vs 05:25 원본 이음새 구분) |
|---|---|---|---|---|---|
| `Idle` | `113_21` | `f122–267` | 146 / 4.8333 | True (Loop Pose) | PlayableGraph 검증(05:05): muscle 0.24849, Hips 0.01093 m / 발 0.00596 m, 이음새 L2 0.078 / 발 0.5 mm, root `(0,0)` |
| `Walk` *(Teacher 주기)* | `16_15` | **`f16–50`** | 35 / 1.1333 | **True (Loop Pose)** | 원본 이음새(05:25): muscle L2 `0.120`, 발 `1.6 cm`, yaw `-1.0°`. **Animator 재생 오차·직진 편향·발 미끄러짐·Play `[미측정 / 미검증]`** |
| `Run` *(Teacher 주기)* | **`09_01`** | **`f2–24`** | 23 / 0.7333 | **True (Loop Pose)** | 원본 이음새(05:25): muscle L2 `0.327`, 발 `1.9 cm`, yaw `-0.5°`, 속도 `2.73~3.47 m/s`. **분석 CSV·Animator 재생 오차·직진 편향·발 미끄러짐·Play `[미확인 / 미검증]`** |
| `WalkTurnL90` | `16_17` | `f1–129` | 129 / 4.2667 | False | PlayableGraph 검증(05:05): muscle 0.02021, Hips/발 0.00000 m, root `(-1.488, 2.001)` / `-96.82°` |
| `WalkTurnR90` | `16_19` | `f1–102` | 102 / 3.3667 | False | PlayableGraph 검증(05:05): muscle 0.01224, Hips/발 0.00000 m, root `(1.084, 1.601)` / `+91.64°` |
| `RunTurnL90` | `16_41` | `f1–39` | 39 / 1.2667 | False | PlayableGraph 검증(05:05): muscle 0.00299, Hips/발 0.00000 m, root `(-1.129, 1.682)` / `-91.30°` |
| `RunTurnR90` | `16_44` | `f1–53` | 53 / 1.7333 | False | PlayableGraph 검증(05:05): muscle 0.00293, Hips/발 0.00000 m, root `(1.815, 1.761)` / `+89.34°` |
| `RunStop` | `16_08` | `f1–59` | 59 / 1.9333 | False | PlayableGraph 검증(05:05): muscle 0.01136, Hips/발 0.00000 m, root `(0.077, 2.601)` / `-0.18°` |
| `WalkStop` | `16_33` | `f1–71` | 71 / 2.3333 | False | PlayableGraph 검증(05:05): muscle 0.01014, Hips/발 0.00000 m, root `(0.030, 1.400)` / `+1.47°` |
| `SittingDown` | `113_15` | `f42–94` | 53 / 1.7333 | False | PlayableGraph 검증(05:05): muscle 0.01145, Hips/발 0.00000 m, root `(-0.016, -0.344)` / `+7.39°` (좌석 f68, 정지 f94) |
| `SittingIdle` | `113_15` | `f94–136` | 43 / 1.4000 | True (Loop Pose) | PlayableGraph 검증(05:05): muscle 0.53693(Head Nod), Hips 0.00542 m / 발 0.00635 m, 이음새 L2 0.080 / 발 6.8 mm |
| `StandingUp` | `113_15` | `f136–172` | 37 / 1.2000 | False | PlayableGraph 검증(05:05): muscle 0.02694, Hips/발 0.00000 m, root `(-0.023, +0.255)` / `+2.36°` (숙임 f136, 이석 f146, 기립 f172) |

- **초기 개별 클립 실험 기록 보존 (`results/roundtrip/cmu_convert/verify_summary.csv`, 05:05 스냅샷 — Teacher 주기 클립과 구분):**
  - 초기 `Walk` (`16_15` `f1–117`, 117f, 3.8667 s, `loop=False`): PlayableGraph muscle maxabs `0.01152`, Hips/발 오차 `0.00000 m`, 최종 root `(-0.099, 3.659) m`, yaw `+0.25°`.
  - 초기 `Run` (`16_55` `f1–45`, 45f, 1.4667 s, `loop=False`): PlayableGraph muscle maxabs `0.00290`, Hips/발 오차 `0.00000 m`, 최종 root `(-0.413, 3.805) m`, yaw `-14.01°` (`results/roundtrip/cmu_analysis/16_55.csv` 보존).
- **검증·시각 품질 한계·G1 판정 구분 (`DEVELOPMENT_LOG.md` 08:53·10:45·`model-dev`·`msg_9774c83a3e12`):**
  - **계약 `0.1`(P1-T6b 파라미터 갱신)·G1 독립 판정 PASS:** `P1-T6b` CMU 독립 전신·목·흔들림 보정에서도 12클립 출처(`cmu_clips.json`, SHA-256, `source_frames`)는 불변이다. 현행 7건(`p1t6b_*`) `validate_recording.py --require-eligible` **7/7 PASS**, 재현 3건(`p1t6b_indoor04`, `p1t6b_seat05`, `p1t6b_seat_wide01`) 기준 **`G1` 독립 판정 PASS (`msg_9774c83a3e12`)**로 `P1-T7`에 착수했다. 기존 `data/raw` 15건(13 PASS·2 FAIL) 전부는 `data/metadata/recording_exclusions.json`에 의해 학습·모델 평가에서 제외되어(`test_motion_source.py` 회귀 **64/64 PASS**), `P1-P2`는 새 `P1-T7` 배치만 집계한다.
  - **시각·접지 한계 (`[부분 검증]`):** `P1-T6b` 보정으로 `Idle`/`Run`/`SittingIdle`/`StandingUp` 머리 기울기·골반 Y·Walk 팔 스윙·좌석 수평 오차 등 평균 지표가 개선됐으나, **전환 순간 `|ΔHead|` 피크 증가**(`Walk 0.78→3.39°`, `Run 1.24→2.05°`, `seat05` 전 구간 및 `SittingDown` 평균 `21.61→33.43°`), **일부 지지발 수평 속도 악화**(`Idle 0.149→0.224`, `WalkLeft 0.422→0.482`, `Run 0.497→0.552`, `RunRight 0.559→0.658 m/s`), 전환부 잔여 발 관통(`Walk -10.94 mm`, `WalkLeft -9.67 mm`, `SittingIdle -12.73 mm`)은 남아 있다. 상세 수치는 `docs/methodology.md` 2.2~2.5절 참조.
  - **오프라인 육안 비교 분리:** `P1-T6b`에서 수행한 Mixamo vs CMU 비교(`results/roundtrip/p1t6b/mixamo_vs_cmu_*.png`)는 격리 PreviewScene 육안 확인용이며 Mixamo 수치·곡선·자세는 보정·Controller·기록에 일절 쓰지 않았다.

## 애니메이션 — 제외된 기존 출처 (Mixamo, Wave 1 참고 이력)

> **사용 제외 정책:** 아래 Mixamo 클립과 그 파생 기록(및 Mixamo가 혼합된 기록)은 Adobe General Terms of Use 제17조(C)·18.1조 영문 기준에 따라 **향후 모델 학습과 모델 평가에서 제외**한다. Wave 1(`P1-T1~T2b`)의 Editor 실측은 이력 보존용이며, Wave 2 CMU 파이프라인에 Mixamo 클립·좌석 수치·역재생 설정을 전용하지 않는다.

아래 길이·속도·root 이동 수치는 `DEVELOPMENT_LOG.md` 04:30 `P1-T1` Humanoid 설정 후 Unity Editor 실측 기준이다 (`averageSpeed`는 Y Bot 단위, 모든 클립 `hasMotionCurves=False`, `hasRootCurves=True`, `humanMotion=True`).

| 파일 (`TrainWorld/Assets/Character/`) | 용도 (계획) | 길이 (s) / fps / 프레임 | `averageSpeed` (x, y, z) / 각속도 | root 이동 (clip 전체) | 판정 |
|---|---|---|---|---|---|
| `Y Bot@T-Pose.fbx` | Source Avatar (`CreateFromThisModel`, `humanScale` 1.0352) | 0.033 / 30 / 2 | 0 / 0 | 없음 | 정지 |
| `Y Bot@Standing Idle.fbx` | Idle | 6.000 / 30 / 181 | 0 / 0 | 없음 | 제자리 |
| `Y Bot@Walking.fbx` | Walk (Locomotion Blend Tree) | 0.967 / 30 / 30 | `(0.0017, 0, 1.5475)` / 0 | `z +1.501 m` | **root 이동 있음** (In-place 아님) |
| `Y Bot@Running.fbx` | Run (Locomotion Blend Tree) | 0.700 / 30 / 22 | `(0.0386, 0, 3.3282)` / 0 | `z +2.445 m` | **root 이동 있음** (In-place 아님) |
| `Y Bot@Left Turn.fbx` | 제자리 좌회전 | 1.167 / 30 / 36 | `(0.029, 0, -0.039)` / `-1.345 rad/s` | `yaw -89.9°`, XZ `0.026 m` | 제자리 회전 (root 회전) |
| `Y Bot@Right Turn.fbx` | 제자리 우회전 | 1.167 / 30 / 36 | `(-0.028, 0, 0.091)` / `+1.346 rad/s` | `yaw +90.0°`, XZ `0.026 m` | 제자리 회전 (root 회전) |
| `Y Bot@Stand To Sit.fbx` | SittingDown 및 **역재생(speed -1, offset 0) StandingUp** | 2.233 / 30 / 68 | `(0.003, -0.132, -0.155)` / 0 | `z -0.332 m`, body `Y -0.312 m` | 뒤로 앉음 (골반 0.47 m 뒤로) |
| `Y Bot@Sitting Idle.fbx` | SittingIdle | 6.400 / 30 / 193 | 0 / 0 | 없음 | 제자리 |

- **출처 및 다운로드 설정 (2026-12-17, 사용자 제공 + Editor 실측 구분):**
  - 출처 URL: https://www.mixamo.com/#/?page=1&query=idle&type=Motion%2CMotionPack (Y Bot 기준 클립 8종)
  - 사용자 확인 다운로드 옵션: 형식 **`FBX for Unity`**, 동적 애니메이션 클립 **`Without Skin`**, 프레임률 **`30 FPS`**.
  - 다운로드 옵션 미확인 항목 vs Unity 실측 구분: 다운로드 화면의 클립별 `In Place` 체크 여부와 `Y Bot@T-Pose.fbx`의 `Skin` 선택 옵션 자체는 사용자 확인 전으로 `[미확인]`(추정 금지). 단, Unity Editor 실측 결과 `Walking`/`Running`은 root 이동이 있고(In-place 아님, P1-T1), `Y Bot@T-Pose.fbx`(68 transform)는 나머지 7개(66 transform) 대비 메시 오브젝트 `Alpha_Joints`·`Alpha_Surface` 2개를 포함한다 (P1-T2a).
- **라이선스 및 이용 제한 (약관 본문 및 FAQ 출처 구분):**
  - **Adobe General Terms of Use (영문 본문 해석 기준):** https://www.adobe.com/legal/terms.html — **제18.1조(Section 18.1)**에 따라 영문 본문이 해석 기준이며, **제17조(C)(Section 17(C), AI/ML 제한)**는 명시적 예외(별도 허가) 없이 Adobe 서비스·소프트웨어 및 그로부터 수령하거나 **파생된 콘텐츠·데이터·출력물**을 사용해 **직간접적으로 ML/AI 모델을 생성·학습(train)·테스트(test)·개선하는 행위를 제한**한다.
  - **일반 이용 안내 (Adobe HelpX 공식 FAQ):** https://helpx.adobe.com/creative-cloud/faq/mixamo-faq.html — 개인·상업·비영리 프로젝트(게임, 영상, 일러스트 등)에서의 로열티 프리 일반 이용을 안내한다.
  - **재배포 및 ML 학습 제한 안내 (Adobe Community Mixamo FAQ — Licensing, Royalties, Ownership, EULA and TOS):** https://community.adobe.com/questions-696/mixamo-faq-licensing-royalties-ownership-eula-and-tos-589400?lang=en — 일반 이용 안내와 구분해 **(1) 원본 캐릭터·애니메이션 파일의 무료·독립 재배포 금지** 및 **(2) 머신러닝 모델 학습(ML training) 사용 제한**을 안내한다.
- **본 프로젝트 판단 및 현재 조치:**
  - **공개 저장소 제외 완료:** 원본 Mixamo FBX 8개와 `.meta` 8개(총 16개 경로)를 루트 `.gitignore`에서 제외하고 검증 완료했다 (`character.vrm`은 미제외 유지).
  - **파생 데이터 판단 및 학습·평가 제외 권고:** Mixamo 애니메이션을 VRM에 리타게팅해 추출하는 **Unity 자세 기록(Teacher 상태 기록)**은 Mixamo 콘텐츠에서 **파생된 데이터**로 판단한다. 현재 **별도 허가를 확보하지 않았으므로**, 영문 약관 제17조(C)·18.1조 기준에 따라 Mixamo 기반 자세 기록은 **ML 학습 및 모델 평가(테스트)에서 제외할 것을 권고**하며, 모델 학습을 **보류**한다.
  - **독립적인 모션과의 구분:** 위 제한은 Mixamo 원본 및 그 파생 기록에 해당하며, Mixamo에서 파생되지 않은 **독립적인 모션**(별도 허용 라이선스의 독립 모션캡처·자체 제작 모션 등)과는 구분된다.
- **현재 Import 상태 (P1-T2a, P1-T2b 검증 완료):** `TrainWorld/Assets/LCWM/Editor/MixamoHumanoidSetup.cs`(`LCWM/Setup/Configure Mixamo Humanoid`)로 재현 가능하게 설정 완료. `Y Bot@T-Pose.fbx`는 `Human` + `CreateFromThisModel`(`Y Bot@T-PoseAvatar`, `isHuman=True`, `isValid=True`, 52본 매핑 일치), 나머지 7개는 `Human` + `CopyFromOther`로 같은 Avatar를 공유하며 Avatar 오류·경고가 없다. Root Motion 정책 (A) 및 클립별 Bake 설정은 `docs/methodology.md` 2.1절 참조.

## 환경

| 에셋 | 경로 | 패키지명 / ID / URL | Publisher / 버전 (캐시 메타데이터 확인) | 내용 | 라이선스 |
|---|---|---|---|---|---|
| 방과 가구 | `TrainWorld/Assets/Furniture_ges1/` | **Pack Gesta Furniture #1** · id `28237` · https://assetstore.unity.com/packages/3d/props/furniture/pack-gesta-furniture-1-28237 | **Gesta2** (publisher id `3681`, 캐시 폴더명 `Gest`) · v`1.1` (`version_id 300541`, `pubdate 15 Sep 2017`, `unity_version 5.5.2f1`) | interior, bed, glass_table, sek, tv, speaker 등 FBX와 `scene.unity` | Asset Store Standard EULA |
| 테이블과 의자 | `TrainWorld/Assets/Tables and Chairs/` | **3D Game Asset - Table & Chair Sets** · id `199726` · https://assetstore.unity.com/packages/3d/props/3d-game-asset-table-chair-sets-199726 | **Eight Corners** (publisher id `55122`) · v`1.0.0` (`version_id 702981`, `pubdate 12 May 2022`, `unity_version 2020.3.23f1`) | `Prefabs/Chair1~5.prefab`, `Table1~5.prefab`, 샘플 씬 | Asset Store Standard EULA |

- **메타데이터 확인 출처 (2026-12-18, 사용자 승인 환경 조회):** Unity Asset Store 다운로드 캐시(`%APPDATA%\Unity\Asset Store-5.x`)의 `.unitypackage` gzip 헤더 메타데이터에서 Publisher·ID·버전·배포일·Unity 버전을 확인했다. 라이선스는 `Asset Store Standard EULA`로 표기하며 패키지 메타데이터에서 확인하지 않은 조건은 기재하지 않는다.

- **의자 프리팹 치수 실측 (`Chair1~5`, 원점·회전 0·스케일 1, P1-T1 9×9 레이캐스트 최빈값 기준, 모두 전방 = local `+Z`):**

| 의자 | bounds 크기 (x × y × z) m | 좌석 높이 (레이캐스트 최빈값) m | 좌석 중심 (local) | 등받이 위치 (local) |
|---|---|---|---|---|
| `Chair1` | 0.635 × 1.327 × 0.724 | 0.62 | (0, 0.626, +0.094) | z -0.232 |
| `Chair2` | 0.584 × 1.049 × 0.649 | 0.56 | (0, 0.556, +0.112) | z -0.245 |
| `Chair3` | 0.569 × 1.319 × 0.706 | 0.66 | (0, 0.653, +0.116) | z -0.208 |
| `Chair4` | 0.635 × 1.327 × 0.724 | 0.62 | (0, 0.622, +0.094) | z -0.232 |
| `Chair5` | 0.635 × 1.327 × 0.724 | 0.64 | (0, 0.632, +0.202) | z -0.232 |

  - **CMU `113_15` 좌석 실측·정정 및 재빌드 적용 (`DEVELOPMENT_LOG.md` 05:25·08:53):**
    - *VRM 착석 실측:* `SittingDown` 끝 앉은 Hips 높이 `0.4572 m`, 치마를 제외한 Hips·UpperLeg 가중치 피부 정점 최저점(엉덩이·허벅지 접촉 높이) **`0.3506 m`** *(치마 포함 초기 오측정 `0.2115 m` 정정)*.
    - *`Chair2` 좌석 높이 3기준 비교:* (a) P1-T1 9×9 레이캐스트 `0.56 m` · (b) 1차 빌더 방향 무관 수평면 최대 면적 `0.48 m`(**좌석 밑면 오측정** → 배율 `0.7305` 적용 캡처 `seat_check_side_front.png`에서 좌석 윗면 약 `0.41 m`로 약 6 cm 묻힘) · (c) 법선 `y >= 0.9` 윗면 분포 `0.55 m` / `0.56 m` ((a)와 일치).
    - *1차 재빌드 (`08:53`, `wave2_seat04`):* `Chair2` 윗면 `0.5600 m`, 피부 접촉 `0.3506 m`, 배율 `0.62613255`, `ChairURP` 적용 확인. `wave2_seat04` 안정 유지(`t=94~195`) `SitAnchor` 수평 거리 평균 `87.44 mm`, 피부 최소 수직 간격 평균 `+2.46 mm`, 최대 관통 `0.13 mm`(4f), 기립 최대 `3.91 mm` *(기존 `0.5 mm`는 상의 자락 포함 정적 배치, `34 mm`는 다른 기록의 단일 시점 `t=73`; G1 Round-trip 오차와 구분)*.
    - *`P1-T6b` 순수 피부 재측정, 착석 `0.7 m / 60°` 실측 및 `P1-T7` 단독 거부 시험 (`10:45`·`10:57`, `results/roundtrip/p1t6b/*_contact_{frames.csv,side_check.png}`, `results/roundtrip/p1t7/isolated_controls.csv`):* `MeasureSeat()`를 순수 피부(`Body_00_SKIN`, 치마·상의 자락 제외) 기준으로 정정해 `contactY = 0.3730 m`, `Chair2` 배율 **`0.6661`**, `SitAnchor = (0.0153, 0.4807, 2.3768)`로 갱신했다(원본 Prefab 미수정). **`p1t6b_seat05`**는 시작 `t=94` `13.97 mm`·안정 구간(`t=94~195`, 102f) 수평 평균 **`15.04 mm`**(`10.60~19.15 mm`), 순수 피부 수직 간격 평균 **`+1.21 mm`**(`-0.81~+3.18 mm`, 관통 20f·최대 1정점, `SittingDown` 최대 관통 `6.41 mm`·`StandingUp` `4.75 mm`); 확대 조건 **`p1t6b_seat_wide01`**(`0.62 m, 54°`)은 안정 구간(`t=73~150`, 78f) 수평 평균 **`14.94 mm`**·순수 피부 수직 평균 **`+1.39 mm`**(관통 12f·최대 1정점)를 실측했다. 기존 `sit_boundary_tests.csv` 10행(10/10 일치)을 유지한 채 `results/roundtrip/p1t7/isolated_controls.csv`에서 동일 조건(거리 `0.55 m`, 각도 `0°`, 전방 `0.932 m`)으로 `ok`(`True`), `no_seat_support`(`False`), `obstacle:T7Block`(`False`) 단독 거부 시험을 완료했다.

- **공개 저장소 처리:** Unity Asset Store EULA는 원본 에셋 파일을 공개 저장소로 재배포하는 것을 허용하지 않으므로, 두 폴더와 폴더 `.meta`(`TrainWorld/Assets/Furniture_ges1/`, `TrainWorld/Assets/Furniture_ges1.meta`, `TrainWorld/Assets/Tables and Chairs/`, `TrainWorld/Assets/Tables and Chairs.meta`)를 루트 `.gitignore`에서 제외했다 (`git check-ignore` 확인). 저장소를 받은 사람은 위 Unity Asset Store URL에서 두 패키지를 다시 임포트한다. GUID가 패키지에서 오므로 `TeacherScene`, `SimulationScene`, `InteractiveScene`의 씬·프리팹·메시 참조가 복구된다.
- 프로젝트 코드와 씬(`Assets/LCWM/`)은 이 폴더들을 수정하지 않고 참조만 한다(`Assets/LCWM/Materials/`에 URP/Lit 머티리얼 복사본만 생성). 필요하면 Prefab Variant를 `Assets/LCWM/`에 만든다.
- 영상과 보고서의 렌더링 이미지에 가구가 나오는 것은 EULA상 일반적인 "제품 내 사용"에 해당한다. *(Publisher·버전 정보는 상단 표와 같이 `.unitypackage` 캐시 메타데이터에서 확인 완료.)*

## 소프트웨어

| 이름 | 버전 | 근거 / 라이선스 비고 |
|---|---|---|
| Unity | `6000.3.11f1` | `TrainWorld/ProjectSettings/ProjectVersion.txt`, URP `17.3.0`, Input System `1.19.0` (`Packages/manifest.json`) |
| UniVRM | `0.131.5` | `Packages/com.vrmc.{gltf,univrm,vrm}` embedded. MIT License 확인 (`com.vrmc.gltf/LICENSE.md` Copyright 2018 ousttrue, `com.vrmc.univrm/LICENSE.md` Copyright 2020 VRM Consortium; `com.vrmc.vrm`은 `package.json`상 author VRM Consortium이며 별도 LICENSE 파일 없음) |
| Unity AI Assistant | `2.23.0-pre.2` | `Packages/manifest.json`, Unity MCP relay 제공 |
| Miniforge / Python | `conda 26.9.4`, `Python 3.13.18` | `python/environment.yml` (`lcwm` env, `conda-forge` 채널; env 재생성 `conda env create -f python/environment.yml`은 `[미검증]`) |
| PyTorch (CUDA) | `2.14.1+cu130` (CUDA `13.0`) | `DEVELOPMENT_LOG.md` `P2-E1`·`python/environment.yml` (`https://download.pytorch.org/whl/cu130`; 로컬 LICENSE 파일 미대조) |
| NumPy / Matplotlib / OpenBLAS | `numpy 2.5.5`, `matplotlib 3.11.2`, `libopenblas 0.3.34` | `python/environment.yml` (P3-T1 `e190`에서 MKL→OpenBLAS 교체; 로컬 LICENSE 파일 미대조) |
| HUD 폰트 (`Malgun Gothic`) | Windows 시스템 폰트 | `SimulationScene`·`InteractiveScene` HUD 표시용 OS 내장 폰트 참조(저장소 재배포 미포함) |
| `ffmpeg` | **미설치** | Phase 4 시연 영상 MP4 인코딩 미수행(PNG 프레임 시퀀스로 대체) |

## 출처·라이선스 재점검 결과 및 빠진 항목 (2026-12-18 `P6-D0`)

보고서·영상 제출 전 최종 점검 기준에서 확인 완료 항목과 빠진/확인 필요 항목을 구분한다.

### 확인 완료 항목
1. **VRM 아바타 (`character.vrm`):** 작성자 `tina`(사용자 본인), VRoid Studio 2.17.1, VRM Public License 1.0, 공개 저장소 포함(작성자 허용), `creditNotation: required`(보고서·README·영상 크레딧 기재 대상).
2. **CMU Graphics Lab MoCap (`gbionics/cmu-fbx`, rev `d18e9d3d14c08318eaa6c0602a6ead7fac40e58c`):** 원 출처(`mocap.cs.cmu.edu`)·NSF EIA-0196217 필수 사사·변환 경로(cgspeed BVH → RancidMilk `Anims_Only FBX` → HF `gbionics/cmu-fbx`)·데이터 자체 직접 재판매 금지 조건·로컬 13개 SHA-256 HF MATCH 대조 완료. Phase 1~5 전체 학습·평가(`p2_cmu_v1` 300건, `p5_focus_v1` 210건)의 유일한 모션 출처이며 `R8` 검증기에서 상시 검증한다.
3. **Mixamo FBX 8종:** Adobe General Terms of Use 제17조(C)·18.1조 및 Community FAQ 근거로 원본·`.meta` 16개 경로 `.gitignore` 제외 완료 및 학습·모델 평가·시연 영상 전면 제외 유지.
4. **Unity Asset Store 2종 (`Pack Gesta Furniture #1` id `28237` / Publisher `Gesta2` id `3681` / v`1.1`, `3D Game Asset - Table & Chair Sets` id `199726` / Publisher `Eight Corners` id `55122` / v`1.0.0`):** 패키지명·URL·Publisher·버전·배포일(`%APPDATA%\Unity\Asset Store-5.x` `.unitypackage` gzip 헤더 메타데이터 확인)·Asset Store Standard EULA·`.gitignore` 제외 확인 완료.
5. **UniVRM `0.131.5`:** `com.vrmc.gltf/LICENSE.md`, `com.vrmc.univrm/LICENSE.md` MIT 확인 완료.

### 빠진 항목 · 보고서/제출 전 확인 필요 (`[사용자 확인 필요]` / `[미확인]`)
1. **`com.vrmc.vrm` 별도 LICENSE 파일 부재 (`[확인됨 — 파일 없음]`):** `TrainWorld/Packages/com.vrmc.vrm/`에는 별도 `LICENSE.md`가 없고 `package.json`의 author `VRM Consortium`만 확인했다(동일 UniVRM 0.131.5 MIT 배포본이나 파일 유무 그대로 표기).
2. **Mixamo 다운로드 UI 세부 옵션 (`[미확인]` 유지):** 클립별 `In Place` 체크 여부와 `Y Bot@T-Pose.fbx`의 `Skin` 선택 옵션 자체는 미확인이다(Mixamo를 학습·평가·시연에서 전면 제외했으므로 추가 조치 불필요).
3. **CMU `09_01` 원본 분석 CSV 미생성 (`[미생성]`):** `09_01.fbx`의 HF SHA-256 MATCH·Avatar valid·Teacher Play·`p2_cmu_v1`/`p5_focus_v1` 전체 기록 검증은 완료되었으나 초기 `cmu_analysis/09_01.csv` 개별 분석 파일은 미생성 상태다.
4. **공개 저장소 재배포 시 CMU FBX(`TrainWorld/Assets/LCWM/Sandbox/CMU/*.fbx`) 및 RancidMilk/Quaternius 고지 여부 (`[제출 전 확인]`):** 공개 GitHub에 CMU FBX나 변환 `.anim`을 포함할 경우 원 이용 조건(직접 재판매 금지, `mocap.cs.cmu.edu`, `NSF EIA-0196217`, cgspeed·RancidMilk·`gbionics/cmu-fbx` 경로) 고지를 README·LICENSE 안내에 유지해야 한다.
5. **Python/ML 패키지 공식 라이선스 텍스트 대조 (`[미대조]`):** `PyTorch`, `NumPy`, `Matplotlib`, `OpenBLAS`, `Miniforge`의 버전은 `python/environment.yml`에서 확인했으나 로컬 설치 디렉터리의 LICENSE 원문은 직접 대조하지 않았다.
6. **제외·금지 시각 자료 재확인:** `results/roundtrip/p1t2b_sandbox/*.png`(Mixamo), `results/roundtrip/p1t6b/mixamo_vs_cmu_*.png`(Mixamo 비교), `results/roundtrip/teacher_scene/seat_check_side_front.png`(구배치 오측정)는 보고서·시연 영상의 정상 결과 컷으로 사용하지 않는다.
