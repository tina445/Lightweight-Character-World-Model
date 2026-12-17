# Brief → lcwm-train-eval · P2-E1 · Miniforge `lcwm` 환경 구성 (학습 금지)

- 보낸 이: lcwm-lead
- 먼저 읽을 것: 저장소 `CLAUDE.md`(환경 사실), `.claude/agents/train-eval.md`
- **전제: 사용자의 U-3 승인.** 승인이 없으면 1단계만 하고 보고한 뒤 멈춘다.
- 하지 말 것: 기존 env `noreg` 사용과 수정, 시스템 Python 3.15 사용, 학습과 모델 코드 작성, 커밋

## 사전 확인 (환경 구축 세션, 2026-12-17)
- Miniforge: `C:\Users\user\miniforge3`, conda 26.9.4, base Python 3.14.10, channel conda-forge. env는 `base`와 `noreg` 두 개다.
- PyTorch 인덱스 조회 결과: `2.14.1+cu130`, `2.11.0+cu128`이 py3.12~3.14 win_amd64용으로 있다.
- GPU: RTX 5060 8151 MiB, driver 610.88, CUDA UMD 13.3. Unity Editor 실행 중 약 3 GB를 이미 쓴다.

## 할 일
1. (승인 전에도 가능) 위 사전 확인을 다시 실행해 바뀐 점이 있는지 본다. PyTorch 공식 설치 안내를 확인한다.
2. (승인 후)
   ```
   C:/Users/user/miniforge3/Scripts/conda.exe create -n lcwm python=3.13 numpy matplotlib -y
   C:/Users/user/miniforge3/Scripts/conda.exe run -n lcwm python -m pip install torch --index-url https://download.pytorch.org/whl/cu130
   ```
3. 검증:
   - `torch.__version__`, `torch.version.cuda`, `torch.cuda.is_available()`, `get_device_name(0)`, `get_device_capability(0)`를 출력한다.
   - 4096×4096 GPU matmul을 warm-up 후 `torch.cuda.synchronize()`로 감싸 시간을 재고, 결과가 CPU 결과와 허용 오차 안에서 같은지 확인한다.
   - `torch.cuda.mem_get_info()`로 Unity 실행 중 사용 가능한 메모리를 기록한다.
4. `python/environment.yml`(conda export, 빌드 문자열 제외)을 남긴다.

## 완료 조건
env가 생성됐고, 위 검증 출력이 로그에 원문으로 있다. 실패하면 오류 원문과 시도한 명령을 남긴다.

## 보고
DEVELOPMENT_LOG.md 항목 추가 → TASK_BOARD P2-E1 행 갱신 → `orca orchestration send --to bot:lcwm-lead --type status --subject "P2-E1 결과" --body "<6절 형식>"`
