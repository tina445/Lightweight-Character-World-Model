#!/usr/bin/env bash
# Proposes the five LCWM role bots as "Create bot" cards in the calling bot's chat.
# Run from the lcwm-lead bot's chat (orca bot create --offer only works from a bot chat).
# Nothing is created until the owner presses "Create bot" on each card.
# Usage: bash "C:/Users/user/Projects/Lightweight Character World Model/docs/agents/orca/create_role_bots.sh"
set -euo pipefail

ORCA="$(command -v orca || true)"
if [ -z "$ORCA" ]; then
  ORCA="C:/Users/user/AppData/Local/Programs/orca/resources/bin/orca.exe"
fi

REPO='C:\Users\user\Projects\Lightweight Character World Model'
COMMON_REPORT='끝날 때마다 저장소 DEVELOPMENT_LOG.md 끝에 항목을 추가하고 docs/agents/TASK_BOARD.md의 자기 행을 갱신한 뒤, orca orchestration send --to bot:lcwm-lead --type status 로 보고한다 (변경 파일, 검증/미검증, [USER ACTION], 계약 영향, 다음 담당). 측정하지 않은 결과는 쓰지 않는다.'

offer() {
  local name="$1" role="$2" model="$3" effort="$4" purpose="$5" watches="$6" does="$7" reports="${8:-$COMMON_REPORT}"
  echo "== proposing $name"
  local args=(bot create --offer --json --name "$name" --agent claude --model "$model"
    --purpose "$purpose" --watches "$watches"
    --does "작업 전에 저장소 ${REPO} 의 CLAUDE.md와 .claude/agents/${role}.md를 읽고 그대로 따른다. 저장소 파일은 절대 경로로 다룬다. ${does}"
    --reports "$reports")
  if [ -n "$effort" ]; then args+=(--effort "$effort"); fi
  "$ORCA" "${args[@]}"
}

offer 'lcwm-unity-teacher' 'unity-teacher' 'claude-opus-5-5' 'high' \
  'LCWM 프로젝트의 Unity(TrainWorld) Teacher·Simulation 개발 — Mixamo→VRM 리타게팅, Teacher Animator와 TeacherController, 상태 기록과 Animator 없는 VRM 재현을 구현한다.' \
  'lcwm-lead의 handoff, TASK_BOARD의 unity-teacher 작업, Unity Editor Console (Unity MCP)' \
  'TrainWorld/Assets/LCWM/ 에 C# 코드, 씬, Editor 스크립트를 만들고 Unity MCP로 Reimport, Import 설정, Play 모드 검증을 한다. 서드파티 에셋과 character.vrm 본체는 수정하지 않는다. Phase 1에서는 학습, UI, 네트워크를 하지 않는다.'

offer 'lcwm-model-dev' 'model-dev' 'claude-opus-5-5' '' \
  'LCWM 프로젝트의 Python 데이터 파이프라인과 모델 코드 개발 — 기록 검증기, JSON→NPZ 전처리, 모델 A/B/C, GT 누설 없는 rollout, Unity용 export를 구현한다.' \
  'lcwm-lead의 handoff, TASK_BOARD의 model-dev 작업, docs/state_contract.md 변경, data/raw 새 기록' \
  'python/ 의 데이터와 모델 코드, data/metadata·processed·normalization 을 맡는다. Phase 1에서는 표준 라이브러리만 쓰는 python/tools/validate_recording.py 만 만든다. 계약 위반은 조용히 고치지 않고 lcwm-unity-teacher에게 알린다.'

offer 'lcwm-train-eval' 'train-eval' 'claude-opus-5-5' '' \
  'LCWM 프로젝트의 모델 학습과 평가 — PyTorch 환경 구성, A/B/C 학습, horizon별 정확도와 효율 측정, 결과 표와 그림을 만든다.' \
  'lcwm-lead의 handoff, TASK_BOARD의 train-eval 작업, Phase 게이트 판정' \
  'python/train.py, evaluate.py, configs/, checkpoints/, results/ 를 맡는다. Phase 1에서는 학습하지 않고 환경 준비(P2-E1)만 하며, 패키지 설치는 사용자 승인 후에만 한다. 측정은 warm-up과 CUDA 동기화를 지킨다.'

offer 'lcwm-docs' 'docs-recorder' 'claude-sonnet-5-5' '' \
  'LCWM 프로젝트의 문서화와 기록 — DEVELOPMENT_LOG 요약, docs/ 문서, 에셋 출처와 라이선스, 논문 형식 보고서와 영상 장면 목록을 근거 기반으로 관리한다.' \
  'lcwm-lead의 handoff, DEVELOPMENT_LOG.md 새 항목, results/ 새 결과 파일' \
  'DEVELOPMENT_LOG.md 상단 요약, README.md, docs/ (TASK_BOARD와 state_contract 제외)를 관리한다. 모든 서술에 근거 파일을 달고, 근거가 없으면 [미검증]으로 쓴다. PROJECT_SPEC.md는 사용자 승인 없이 고치지 않는다.'

offer 'lcwm-verifier' 'verifier' 'claude-opus-5-5' '' \
  'LCWM 프로젝트의 읽기 전용 검증 — Phase Acceptance, Unity·계약·Python 사이의 데이터 계약 일치, 연구 무결성(Animator 비의존, GT 누설 없음, 수치 출처)을 판정한다.' \
  'lcwm-lead의 판정 요청, 계약 변경(CONTRACT CHANGE) 로그, Phase 게이트 직전 상태' \
  '파일을 수정하지 않는다. 검증 스크립트 실행과 코드, 데이터 열람으로 항목마다 PASS/FAIL/UNVERIFIED와 근거를 낸다. Unity MCP는 읽기 용도로만 쓴다. 추측으로 PASS를 주지 않는다.' \
  '판정 보고서(항목, PASS/FAIL/UNVERIFIED, 근거, 조치 담당, 게이트 판정)를 orca orchestration send --to bot:lcwm-lead --type status 로 보낸다. 파일에는 기록하지 않고, 기록은 lcwm-docs에게 맡긴다.'

echo "Done. Accept each card (Create bot) in this chat, then run: \"$ORCA\" bot list"
