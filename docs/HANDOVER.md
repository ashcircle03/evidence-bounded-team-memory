# 프로젝트 인수인계 및 재개 가이드 (Handover & Quick Resume)

이 문서는 **Evidence-Bounded Team Memory (`v2.0.0`)** 캡스톤 프로젝트를 마친 뒤, 새로운 환경에서 `git clone`만으로 코드·테스트·벤치마크·발표 자산을 바로 이어서 실행하고 후속 연구를 진행할 수 있도록 정리한 안내서입니다.

---

## 1. 클론 후 바로 이어가기 (Quick Resume)

> **macOS 경로 주의**: macOS 한글 폴더(NFD) 등 비-ASCII 경로에서는 NLTK `pathsec.py`가 `PermissionError`를 발생시킬 수 있습니다. 저장소와 `NLTK_DATA` 경로는 가급적 영문(ASCII) 경로(예: `~/dev/evidence-bounded-team-memory`, `~/nltk_data`)를 사용하세요.

```bash
# 1) 저장소 클론
git clone https://github.com/ashcircle03/evidence-bounded-team-memory.git
cd evidence-bounded-team-memory

# 2) 가상환경 및 의존성 설치 (Python >= 3.11)
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-contracts.txt -r requirements-reference.txt -r requirements-mcp.txt -r requirements-dev.txt
pip install -e .

# 3) NLTK 토크나이저 데이터 준비 (최초 1회)
python -m nltk.downloader -d ~/nltk_data punkt_tab stopwords

# 4) 단위·통합·MCP 전달 테스트 실행 (69 + 2건)
NLTK_DATA=~/nltk_data PYTHONPATH=. pytest -q

# 5) 벤치마크 데이터셋 무결성 검증
(cd evaluation/final_mcp_v2 && shasum -a 256 -c data_v2.sha256)

# 6) 오프라인 Mock MCP 서버 동작 확인
python -m team_memory.mcp_gateway.server --help
```

실시간 `Qwen3-8B` + vLLM 엔드포인트 및 클라이언트 연동 방법은 [README.md](../README.md#33-mcp-서버-실행)를 참고하세요.

---

## 2. 저장소 브랜치 및 태그 지도 (Branch & Tag Map)

| 브랜치 / 태그 | 역할 및 포함 내용 |
| :--- | :--- |
| **`main`** (tag **`v2.0.0`**) | **최종 릴리스**. 4-모듈 Pure v2 (`records`, `review`, `retrieval`, `answering`), `mcp_gateway`, `evaluation/final_mcp_v2/` 벤치마크·리포트, 라이브 데모 가이드(`docs/PRESENTATION_DEMO.md`), Q&A 부록 슬라이드(`docs/appendix_slides/`), 본 인수인계 문서(`docs/HANDOVER.md`). |
| **`archive/capstone-deliverables`** | **캡스톤 기획·발표 산출물 아카이브**. 날짜별 연구 기획서·선행연구 검토·기능명세서(`deliverables/`) 및 N1 발표 자료(`n1-presentation/`). |
| `develop`, `feat/review-history-n1`, `feat/relation-three-class`, `feat/gateway-answering-provider`, `integrate/records-v1`, `evaluation/retrieval-dataset-v1`, `docs/team-memory-functional-spec`, `records`, `test` | v1 → v2 개발 및 실험 이력을 보존한 과거 피처·통합·문서 브랜치. |
| `v0.2.0`, `v0.2.1` | v1 `records` 단계 릴리스 태그. |

과거 기획 문서나 N1 발표 자료를 확인하려면:
```bash
git fetch origin archive/capstone-deliverables
git checkout archive/capstone-deliverables
```

---

## 3. 핵심 문서 및 발표 자산 지도

- **개요 및 실행 가이드**: [README.md](../README.md), [CHANGELOG.md](../CHANGELOG.md), [CONTRIBUTING.md](../CONTRIBUTING.md)
- **발표 Pain Point & 라이브 데모**: [docs/PRESENTATION_DEMO.md](PRESENTATION_DEMO.md) (`bc7e7ee709d94bc5` · `f44588e141b53fdd`)
- **발표 Q&A 부록 슬라이드 (A1–A6)**: [docs/appendix_slides/README.md](appendix_slides/README.md) (`2560 × 1440` PNG + 벡터 SVG)
- **v2 아키텍처 다이어그램**: [docs/assets/](assets/) (`yushiness-architecture-v2`, `yushiness-write-read-v2`, `yushiness-state-graph-walk-v2`)
- **v2 벤치마크 최종 보고서**: [evaluation/final_mcp_v2/REPORT_V2.md](../evaluation/final_mcp_v2/REPORT_V2.md)
- **모듈 분해 평가 & 외부 베이스라인 요약**: [module_eval_summary.json](../evaluation/final_mcp_v2/module_eval_summary.json), [ext_backend_summary.json](../evaluation/final_mcp_v2/ext_baselines/ext_backend_summary.json)
- **블라인드 인간 감사 시트 (40건)**: [human_audit_sheet.md](../evaluation/final_mcp_v2/test_v2_eval/human_audit_sheet.md) (`python3 human_audit.py score test_v2_eval/human_audit_sheet.md`)

---

## 4. 후속 연구 및 개발 이어가기 (Next Steps)

현재 v2.0.0의 확인된 한계(`docs/appendix_slides/A6_limitations_future_work.png` 및 `REPORT_V2.md` 참고)와 다음 작업 후보는 다음과 같습니다.

1. **인간 블라인드 감사 완료**: `evaluation/final_mcp_v2/test_v2_eval/human_audit_sheet.md` (40건 계층 샘플)에 인간 판정을 기입하고 `human_audit.py score`로 LLM 이중 심판과의 Cohen's $\kappa$를 확정합니다.
2. **다중 백엔드 모델 및 다국어·실제 코퍼스 검증**: 현재 `test_v2` 평가는 단일 `Qwen3-8B` 백엔드와 합성 영어 코퍼스 기준입니다. 타 LLM 백엔드(14B/32B 등) 및 한국어/실제 팀 회의록·문서 코퍼스 평가로 일반화를 확장할 수 있습니다.
3. **다중 문장 `SELECT_SENT` 바인딩 고도화**: 한 문서 내 여러 문장이 동시에 개정/대체되는 복합 업데이트 케이스에 대한 문장 스팬 바인딩 정밀도를 개선합니다.
4. **오류 귀인 기반 모듈 개선**: `module_eval_summary.json`에서 확인된 `whole.screen` 누락(`4/15`) 및 `_select` 과잉 인용(`9/15`)을 표적으로 리트리벌/프롬프트 튜닝을 진행할 수 있습니다.

---

## 5. 의도적으로 Git에서 제외된 항목 (`.gitignore`)

저장소 용량과 블라인드 평가 공정성을 위해 아래 항목은 Git에 포함되지 않습니다([`.gitignore`](../.gitignore)).

- 로컬 가상환경 및 캐시: `.venv/`, `.cache/`, `.pytest_cache/`, `.ruff_cache/`, `.workbench/`
- 대용량 실행 산출물 및 압축 아카이브: `*.tar.gz`, `*.json.gz`, `evaluation/final_mcp_v2/fm*/`, `evaluation/final_mcp_v2/ext_baselines/ext*/`
- 블라인드 채점 키 및 중간 파일: `private.jsonl`, `human_audit_key.jsonl`, `blind*.jsonl`, `index.jsonl`, `input-*.jsonl`, `answers-*.jsonl`
