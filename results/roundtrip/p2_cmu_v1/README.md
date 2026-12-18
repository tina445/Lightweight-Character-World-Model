# P2-T1 CMU 실내 원본 재현

- 학습·평가 대상은 data/raw/p2_cmu_v1/*.json 한 폴더뿐이다. 0.1 HumanPose, 30 Hz. T6b 보정 CMU 클립·스크립트·씬·원본 SHA-256은 manifest.json, 추가 메시·재질·텍스처는 room.sha256, 실행 중 조회한 재질은 runtime.tsv에 있다. 가구는 상태 벡터에 추가하지 않았다. 시드별 가구 정보는 manifest.json에서 reason이 accepted인 행과 episode_id로 연결한다.
- Unity 6000.3.11f1 Editor에서 LCWM의 TeacherScene을 Play 시작 씬으로 지정한다. SampleScene을 그대로 둔 채 Unity MCP에서 EditorSceneManager.playModeStartScene을 설정했고 종료 후 복원한다. 자동 녹화가 꺼진 Play에서 Application.runInBackground=true로 실행했다.
- 재현 표본은 LCWM.ActionSequenceGenerator.Phase2(6,"p2_replay_new01")로 생성한다. 재실행 때마다 사용하지 않은 p2_replay_ 접두 이름을 지정한다. 진단 원본은 results/roundtrip/해당이름/raw에만 기록된다. 6 대신 300이면 전체다. P1 재현은 기존 Generate("p1t7_new01",7101,12) 경로를 유지한다.
- 생산 경로는 Phase2(6) 완료 후 Phase2()로 이어서 실행했다. 이미 검증한 파일의 SHA-256, 순서, 입력 해시와 개수를 확인한다. 중단 후 같은 메서드를 실행하면 마지막 manifest 저장분 다음부터 재개한다. 기록과 manifest 교체 사이에 중단되어 고아 JSON이 있으면 중단한다. 이때 마지막 체크포인트 밖의 파일은 별도 보존한 뒤 재시도한다. 기존 JSON은 교체하지 않는다.
- 열거 순서는 8100~8339, 8400~8429, 7200~7229다. 6개 단위로 직진 걷기·달리기 두 번, 좌우 회전 각 한 번, 양쪽 접근 착석·기립 각 한 번이다. System.Random(seed)로 배치와 동작을 추출하고 거절하면 다음 난수를 사용한다. 거절 시각은 사유 뒤 @스텝으로 기록한다. 배치 단계 거절은 스텝이 없다.
- Furniture_ges1/scene.unity를 미리보기로 열어 Plane001 바닥, Box066 벽, Box065 창, Plane002 벽지, Cube (1) 천장, background를 복사한다. 원본 UV와 floor.png 1×1, wall.jpg 2×2, wallpaper.jpg 1×1을 URP/Lit로 사용한다. 원본 구형 조명 데이터는 누락·버전 경고가 있어 사용하지 않고 실시간 방향광과 점광원을 사용한다. 가구 decor 배열은 sek1, sek2, sek3, sek4, bed1, bed2, tumba_fur 순서의 월드 경계 상자다. Chair2와 Table1은 공통 방향으로 회전하고 테이블은 전방 1.58~1.82 m, 측면 ±0.2 m에 둔다. 원경 8100_wide_30.png와 3인칭 8101_actor_30.png 등은 생성 중 30번째 입력 후 실제 카메라 출력이다.
- 벽·창·가구는 평면 경계와 AABB로 검사한다. root 중심 반폭 0.22 m, 의자 로컬 반폭 0.12 m이며 착석·전환 중 의자 접촉을 허용한다. 팔다리·머리카락·옷의 전신 충돌, 프레임 사이 연속 충돌, 손으로 테이블에 닿는지는 보장하지 않는다.
- 예비본은 results/roundtrip/p2_replay_room2/에 있다. 6개 990상태, 11:21:58.766~11:22:27.162 KST 벽시계 약 28.4초(포커스 대기 포함), 약 34.9상태/초, 300개 환산 49,500상태. 배경 실행 후 생산 첫 6개는 11:22:44.832~11:22:50 KST다. 이전 빈 방 예비본 p2_empty_pilot과 조명 수정 전 p2_replay_room1은 진단 전용이다.
- 저장소 루트에서 Miniforge base로 아래 두 명령을 실행한다. check.py는 출처 검사와 별도로 해시, 시드와 배치 중복, 가구와 경계·이동, 행동 수락 및 착석 점유 지연, 예비본과 상태·행동·환경 일치를 검사한다.

```
C:/Users/user/miniforge3/python.exe python/tools/validate_recording.py --require-eligible data/raw/p2_cmu_v1 --json results/roundtrip/p2_cmu_v1/eligible.json
C:/Users/user/miniforge3/python.exe results/roundtrip/p2_cmu_v1/check.py
```

