# 참고 자료 (Project Sources)

에이전트는 아래 요약 문서를 먼저 읽는다. 수치나 세부 사항을 보고서에 인용할 때는 원문 PDF로 대조한다.
PDF는 `docs/references/pdf/`에 로컬로만 둔다. 저작권과 배포 문제로 git에서 제외했다.

| 자료 | 요약 | 원문 (로컬) | 링크 | 이 프로젝트에서의 용도 |
|---|---|---|---|---|
| 메타버스컴퓨팅 기말고사 대체 프로젝트 안내 (2026) | [course_project_2026.md](course_project_2026.md) | `pdf/course_project_2026.pdf` | — (수업 자료) | 제출 요건, 주제 범주(World Models), 보고서 5단계 구조 |
| AnimeGamer (Cheng et al., 2025, arXiv:2504.01014) | [animegamer.md](animegamer.md) | `pdf/animegamer_cheng2025_arxiv2504.01014.pdf` | https://github.com/TencentARC/AnimeGamer · https://arxiv.org/abs/2504.01014 | 연구 배경. "행동 조건부 다음 게임 상태 예측"의 영상 생성형 사례이며 구조 비교 대상이다 |
| Character Controllers Using Motion VAEs (Ling et al., SIGGRAPH 2020, arXiv:2103.14274) | [mvae_2103.14274.md](mvae_2103.14274.md) | `pdf/mvae_ling2020_arxiv2103.14274.pdf` | https://arxiv.org/abs/2103.14274 · 코드 https://github.com/electronicarts/character-motion-vaes | 가장 가까운 선행 연구. 자기회귀 포즈 예측, 포즈 표현, scheduled sampling(rollout L=8)이 모델 C 설계의 근거다 |
| AnimeGamer README 스냅샷 (2026-12-17 수집) | [animegamer_repo_README.snapshot.md](animegamer_repo_README.snapshot.md) | — | 위 GitHub | 공개된 범위(추론 코드, 가중치)와 요구 VRAM 확인 |
| State World Models (Ki et al., 2026, arXiv:2610.26811, preprint) | [state_world_models_2610.26811.md](state_world_models_2610.26811.md) | — (프로젝트 페이지·arXiv 초록 확인) | https://ivg-yanranzhang.github.io/StateWorldModel/ · https://github.com/Zhangyr2022/StateWorldModel | 상태 기반 world model 흐름 사례(명시적 상태·규칙 분리 vs 본 연구의 학습된 잠재 휴머노이드 동역학). 동료 심사 전 preprint, 정량 비교 금지 |

## 인용 규칙
- 요약 문서의 `[summary]` 표시는 원문을 직접 읽지 않고 요약을 거친 내용이다. 보고서에 쓰기 전에 PDF로 확인한다.
- AnimeGamer와 정량 비교를 하지 않는다. 같은 조건에서 실행하지 않았기 때문이다. 하드웨어 요구량 비교는 "공개된 요구 사양 대비"로만 쓴다.
- BibTeX는 [references.bib](references.bib)에 있다.
