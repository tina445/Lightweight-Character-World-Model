# Brief → lcwm-unity-teacher · P1-T0 ~ P1-T2b · VRM 임포트 복구와 Mixamo Humanoid 리타게팅

- 보낸 이: lcwm-lead · 계약 버전: `docs/state_contract.md` 0.1-draft (이번 작업과는 무관)
- 먼저 읽을 것: 저장소 `CLAUDE.md`, `.claude/agents/unity-teacher.md`, `PROJECT_SPEC.md` Phase 1 Task 1~2
- 도구: Unity MCP(`unity-mcp`). Editor가 열려 있으므로 batchmode는 쓰지 않는다.
- 하지 말 것: `character.vrm` 본체와 서드파티 폴더 수정, VRM→FBX 변환, Animator Controller와 씬 제작 (P1-T3에서 한다), 커밋

## P1-T0 · character.vrm 재임포트

### 원인 (환경 구축 세션에서 확인한 근거)

| 시각 (KST, 12-17) | 사건 | 근거 |
|---|---|---|
| 01:36:51 | `character.vrm`이 Assets에 들어와 `DefaultImporter`로 임포트됨 (`.meta` 생성) | `Editor-prev.log` 4734행 `Start importing Assets/Character/character.vrm ... (DefaultImporter)`, `.meta` mtime |
| 01:42:04 | UniVRM embedded 패키지가 `packages-lock.json`에 추가됨 | 파일 mtime. 이전 Editor 세션은 com.vrmc.* 를 등록하지 않음 |
| 01:47:48 | Editor 재시작, com.vrmc.gltf/univrm/vrm 등록, 컴파일 오류 없음 | 현재 `Editor.log` 240~242행 |
| 이후 | `character.vrm` 재임포트 기록 없음 → `.meta`가 여전히 `DefaultImporter` | 현재 `Editor.log`에 `character.vrm` 없음 |

- `.vrm`의 담당 임포터는 `com.vrmc.vrm`의 `UniVRM10.VrmScriptedImporter`다 (`[ScriptedImporter(1, "vrm")]`, script GUID `f66ead3390398f443aa127b741826ad9`, 기본값 `MigrateToVrm1=true`, `RenderPipeline=Auto`).
- `com.vrmc.univrm`의 `vrmAssetPostprocessor`는 VRM 0.x 파일만 처리한다. VRM 1.0인 이 파일은 `NotVrm0Exception`으로 건너뛴다.
- 결론: UniVRM이 생기기 전에 기본 임포터로 한 번 임포트됐고, UniVRM 등록 후에는 재임포트가 일어나지 않았다. 재임포트하면 해결된다.

### 할 일
1. MCP로 `AssetDatabase.ImportAsset("Assets/Character/character.vrm", ImportAssetOptions.ForceUpdate)`를 실행한다 (또는 MCP의 reimport 도구). Console 오류를 확인한다.
2. 확인 항목 (모두 근거를 남긴다):
   - `character.vrm.meta` 첫 importer 키가 `ScriptedImporter:`이고 `script:` GUID가 `f66ead3390398f443aa127b741826ad9`다.
   - `AssetDatabase.LoadAllAssetsAtPath`에 `Avatar`가 있고 `isHuman && isValid`다. 루트 GameObject에 `Vrm10Instance`와 `Animator`가 있다.
   - 머티리얼이 URP에서 정상 표시된다 (MToon10 URP 셰이더, 분홍색 아님). 이상하면 importer의 RenderPipeline을 `UniversalRenderPipeline`으로 고정하는 것을 검토하고, 결정을 로그에 남긴다.
3. 재임포트로 해결되지 않으면 Console 오류 원문과 함께 `--type question`으로 lead에게 보고한다. 임의로 다른 방법을 쓰지 않는다.

## P1-T1 · Editor 기반 에셋 조사
MCP로 다음을 확인해 DEVELOPMENT_LOG에 표로 남긴다. `asset_sources.md` 갱신은 lcwm-docs에게 요청한다.
- VRM Avatar: humanoid 매핑 본 수, `humanScale`, Hips 높이.
- FBX 8개: 각 클립의 이름, 길이(s), frameRate, `averageSpeed`, `hasRootCurves`, `hasMotionCurves`, `isLooping`. Walking과 Running이 In-place인지 root 이동이 있는지를 판정한다.
- 의자 후보 `Chair1~5`: bounds 크기, 좌석 높이(추정 방법 명시), 전방 축. 착석에 쓸 의자 1개를 제안하고 근거를 적는다.

## P1-T2a · Mixamo FBX Humanoid 설정 (Editor 스크립트로 재현 가능하게)
1. `TrainWorld/Assets/LCWM/Editor/MixamoHumanoidSetup.cs`에 메뉴 `LCWM/Setup/Configure Mixamo Humanoid`(static 메서드)를 만든다.
   - `Y Bot@T-Pose.fbx`: `animationType = Human`, `avatarSetup = CreateFromThisModel`, 재임포트.
   - 나머지 7개: `animationType = Human`, `avatarSetup = CopyFromOther`, `sourceAvatar` = T-Pose Avatar, 재임포트.
2. MCP로 메뉴를 실행한다. 모든 FBX Avatar가 `isHuman && isValid`이고 Console에 Avatar 설정 오류가 없는지 확인한다.
3. 같은 Y Bot 스켈레톤이라 Source Avatar를 공유한다는 판단의 근거(본 이름 일치)를 기록한다.

## P1-T2b · 클립 Import 설정과 재생 확인
1. 같은 Editor 스크립트에서 클립 설정을 적용한다.
   - Loop Time: Idle, Walking, Running, Left/Right Turn, Sitting Idle은 on, Stand To Sit은 off.
   - Root Transform Rotation, Position(Y), Position(XZ)의 Bake Into Pose와 Based Upon 설정은 P1-T1의 root motion 판정에 따라 정한다.
2. Root Motion 정책을 하나로 정한다: (A) 클립 root motion + `applyRootMotion`, 또는 (B) In-place 클립 + 스크립트 이동. 근거(발 미끄러짐, 속도 일관성)를 기록한다. 이 정책은 P1-T4 TeacherController의 전제가 된다.
3. 임시 확인: `Assets/LCWM/Sandbox/`에 최소 테스트 씬과 컨트롤러를 만들어, VRM에서 Idle, Walk, Run, Stand To Sit, Sitting Idle이 재생되는지 Play 모드(MCP)로 확인한다. Stand To Sit 역재생(speed −1)이 normalizedTime 1에서 시작하는지도 미리 확인한다. Sandbox는 P1-T3 이후 지우거나 유지 여부를 보고한다.
4. Console 로그나 MCP로 얻을 수 있는 화면 캡처를 근거로 남긴다. 캡처를 만들 수 없으면 `[USER ACTION]`으로 사용자에게 Play 모드 확인을 요청한다.

## 완료 조건 (AC1 근거)
- T0: `.meta` importer 전환, Avatar 유효, Vrm10Instance 존재, 머티리얼 정상.
- T1: 클립과 의자 표가 로그에 있다.
- T2a/T2b: 메뉴 실행 결과, Avatar 유효성, 루프와 root 설정 표, Root Motion 정책과 근거, 5개 동작 재생 확인 근거.

## 보고
DEVELOPMENT_LOG.md 끝에 작업별 항목을 추가하고, TASK_BOARD의 P1-T0~P1-T2b 행을 갱신한다. 그다음 lead에게 보고한다.

```
orca orchestration send --to bot:lcwm-lead --type status --subject "P1-T0~T2b 결과" --body "<collaboration.md 6절 형식>"
```
