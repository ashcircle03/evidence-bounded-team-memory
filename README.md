# Evidence-Bounded Team Memory (v2.0.0)

> **Zero-Extraction Sentence-Span Grounding + Bidirectional State Graph over MCP**  
> 팀의 의사결정·수정·충돌 이력을 원문 문장 스팬 단위로 추적하고, 관리자(`--manager`) 승인 상태에 따라 검증된 근거 패킷만 반환하는 **MCP 기반 팀 메모리 시스템**입니다.

![System Architecture v2](docs/assets/yushiness-architecture-v2.png)

---

## 1. 왜 v2인가? (문제 정의와 핵심 아이디어)

일반 RAG는 팀 문서가 수정·충돌·반려될 때 두 가지 치명적 문제를 겪습니다.
1. **거버넌스 붕괴**: 아직 팀장 승인이 나지 않은 제안(`pending`)이나 기각된 문서(`rejected`)가 최신 유효 정책인 것처럼 답변에 섞입니다.
2. **문맥 오염과 토큰 폭발**: 다중 사실(multi-fact) 문서 일부만 바뀌었을 때 기존 문서와 새 문서 전체를 동시에 검색·주입해 호스트 LLM 컨텍스트를 낭비하고 연쇄 정정(2-hop drift)을 놓칩니다.

**v2.0.0**은 쓰기 시점의 불안정한 구조 추출을 없애고(**Zero-Extraction**), 비교·탐색 책임을 아래 두 메커니즘으로 재설계했습니다.

- **2단계 문장-스팬 비교 (`whole,sent`)**: 새 기록 등록 시 `history.search`로 찾은 후보 문서에 대해 `SCREEN`(변경/충돌 문서 선별) → `SELECT_SENT`(변경된 정확한 원문 문장 스팬 바인딩)를 수행합니다. 다중 사실 문서에서 수정되지 않은 다른 문장은 보존됩니다.
- **양방향 상태 그래프 (`evidence_packet.py`)**: 질의 시 검색된 앵커 스팬을 기준으로 `approved` 후속 정정은 **정방향(Forward)** 으로 따라가 최신 확정 본문을 찾고, `rejected`/`pending` 제안은 **역방향(Backward Fallback)** 으로 직전 유효 원문을 복구합니다. 분기(fork)나 순환(cycle)이 발견되면 임의로 고르지 않고 보류(`abstained`)합니다.
- **MCP 경량 전달 (`get_evidence`)**: 전체 문서 덩어리 대신 현재 유효 스팬·상태 이력·충돌 정보를 담은 컴팩트 JSON 패킷을 반환해 호스트 모델의 토큰 소모를 줄이고 정확도를 높입니다.

### Write Path & Read Path
![Write Path and Read Path](docs/assets/yushiness-write-read-v2.png)

### Deterministic State-Graph Walk (0 LLM Calls)
![State-Graph Walk](docs/assets/yushiness-state-graph-walk-v2.png)

---

## 2. 아키텍처 및 코드 지도 (4-Module Pure v2)

팀원이 코드를 바로 찾아보고 수정할 수 있도록 핵심 4개 모듈과 어댑터·MCP 게이트웨이만 남겼습니다.

```text
team_memory/
├── records/                 # [Module 1] 불변 원문 저장, 문장 분절·레이아웃 (v2 managed는 record_builder=None)
├── review/                  # [Module 2] Relation / Review
│   ├── whole.py             #   SCREEN → SELECT_SENT 2단계 문장-스팬 비교기
│   ├── managed.py           #   whole / pair / single 기반 검토 제안 생성
│   ├── managed_comparison.py#   PLAN1_FLAGS('sent', 'whole') 정책 컨텍스트 제어
│   ├── claim_relation.py    #   주장 관계 정규화 및 근거 인용 검증
│   └── state.py, policy.py  #   pending / approved / rejected / review_conflict 상태 전이
├── retrieval/               # [Module 3] Retrieval
│   ├── retriever.py         #   BM25 + Dense 임베딩 하이브리드 색인/검색
│   ├── stages.py, reranking.py, review_evidence.py
│   └── indexing.py, feedback.py
├── answering/               # [Module 4] State Graph & Answering
│   ├── evidence_packet.py   #   양방향 상태 그래프 순회(Forward/Backward/Fork Abstain) & 패킷 구성
│   ├── pipeline.py, generation.py, prompts.py, context.py, fallback.py, scoped.py
│   └── strategies/          #   attribution / checking / citations
├── mcp_gateway/             # MCP stdio 서버 및 도구 계층
│   ├── server.py            #   FastMCP(MCPServer) 도구 등록 및 권한 분기
│   ├── managed.py           #   v2 managed_tools (get_evidence, add_record, review)
│   ├── config.py            #   CLI 인자 파싱, Mock / vLLM + HuggingFace 임베딩 초기화
│   └── render.py            #   사람/클라이언트용 응답 포맷터
├── adapters/                # 포트 어댑터 & 실행 조립
│   ├── runtime.py           #   connect_managed(v2 기본: whole,sent + record_builder=None) / connect
│   ├── gateway.py           #   멱등성 저널, 관리자 권한 검사, ingest/ask/review 오케스트레이션
│   ├── records.py, relations.py, retrieval.py, answering.py, reader_bridge.py, ablation.py, legacy.py
├── contracts/               # 포트 인터페이스, 입출력 스키마, 참조 무결성 검증
└── storage/                 # 해시 기반 객체 저장소(objects.py), 파일 락(portable.py), 원문/검증 로그
```

### 의존 방향 요약
- **런타임 조립**: `mcp_gateway/server.py` → `mcp_gateway/managed.py` + `adapters/runtime.py(connect_managed)` → `adapters/gateway.py`
- **쓰기(Ingest) 경로**: `GatewayAdapter.ingest` → `RecordsAdapter` → `RetrievalAdapter(history.search)` → `RelationsAdapter` + `review/whole.py(SCREEN → SELECT_SENT)` → `proposal.submit(pending)`
- **질의(Read) 경로**: `get_evidence` → `RetrievalAdapter(evidence.retrieve)` → `answering/evidence_packet.py(양방향 상태 그래프 해석, expand=True)` → 호스트 LLM 또는 `AnsweringAdapter(ask)`

---

## 3. 빠른 시작 (Quickstart)

### 3.1 설치 (Python 3.11+)
```bash
git clone https://github.com/ashcircle03/evidence-bounded-team-memory.git
cd evidence-bounded-team-memory

python3 -m venv .venv
source .venv/bin/activate

pip install -e ".[dev]"
pip install -e ".[mcp]"        # 또는 pip install -r requirements-mcp.txt
pip install -e ".[reference]"  # 로컬 Qwen/vLLM + HuggingFace 임베딩 사용 시
```

> **macOS / NLTK 참고**: NLTK 3.10+ 환경에서 타 계정 소유의 `nltk_data` 경로 에러가 나면 본인 소유의 `nltk_data`를 지정하거나 (`NLTK_DATA=~/nltk_data`), `python -m nltk.downloader -d ~/nltk_data punkt_tab stopwords`로 내려받아 실행하세요.

### 3.2 테스트 실행
```bash
PYTHONPATH=. pytest -v
```
- 전체 단위/통합 테스트 `tests/` (`69`개 핵심 케이스 + `mcp` SDK 설치 시 MCP delivery E2E `2`개)를 검증합니다.
- `test_managed_mcp_delivery.py`의 2개 MCP E2E 테스트는 `mcp>=2.0` 패키지가 설치된 환경에서 함께 실행됩니다.

### 3.3 MCP 서버 실행

#### (A) 오프라인 Mock 모드 (로컬 개발·연동 확인용)
```bash
python -m team_memory.mcp_gateway.server \
  --root ./team-records \
  --workspace team \
  --principal lead \
  --manager lead \
  --allow-write \
  --allow-review
```

#### (B) 로컬 vLLM(`Qwen3-8B`) + 임베딩 모델 연동 (v2 프로덕션 권장)
vLLM OpenAI 호환 서버(`http://127.0.0.1:8000/v1`)와 로컬 HuggingFace 토크나이저/임베딩 폴더를 지정합니다.
```bash
python -m team_memory.mcp_gateway.server \
  --root ./team-records \
  --workspace team \
  --principal lead \
  --manager lead \
  --allow-write \
  --allow-review \
  --model-url http://127.0.0.1:8000/v1 \
  --model-name Qwen3-8B \
  --tokenizer-path /path/to/Qwen3-8B \
  --embedding-path /path/to/bge-or-minilm
```

주요 옵션 (`team_memory/mcp_gateway/config.py`):
- `--manager <이름>`: v2 managed 모드(`whole,sent` + 양방향 상태 그래프) 활성화 및 최종 승인 권한자 지정
- `--allow-write` / `--allow-review`: 쓰기(`add_record`) 및 검토(`review`) 도구 노출 제어 (기본값은 읽기 전용)
- `--no-expand-history`: 검색된 증거 바깥의 승인/거절 이력 추적 비활성화 (ablation `M1v2` 비교용)
- `TEAM_MEMORY_MODEL_KEY` / `TEAM_MEMORY_MODEL_KEY_FILE`: vLLM API 키 전달용 환경변수

### 3.4 MCP 클라이언트 설정 예시 (Claude / Codex / Antigravity 등)
```json
{
  "mcpServers": {
    "team-memory": {
      "command": "/path/to/.venv/bin/python",
      "args": [
        "-m", "team_memory.mcp_gateway.server",
        "--root", "/path/to/team-records",
        "--workspace", "team",
        "--principal", "lead",
        "--manager", "lead",
        "--allow-write",
        "--allow-review"
      ]
    }
  }
}
```

### 3.5 핵심 MCP 도구
| 도구 | 권한 | 설명 |
| :--- | :---: | :--- |
| `get_evidence(question)` | Read | **(v2 핵심)** 현재 유효 claims, 원문 문장 스팬, 관련 review 상태 전이(`approved`/`pending`/`rejected`), 진단 정보를 구조화 JSON으로 반환 |
| `ask(question, conditions?)` | Read | 백엔드 모델(`AnsweringAdapter`)이 직접 인용 기반 답변 또는 조건부 답변/보류(`abstained`) 생성 |
| `search(question, limit?)` | Read | 답변 생성 없이 관련 근거 패시지만 조회 |
| `get_source(source_id)` | Read | 인용된 원문 기록 전체 본문 조회 |
| `list_proposals(status?)` | Read | `pending` / `approved` / `rejected` / `informational` 제안 목록 조회 |
| `add_record(text, speaker, location, observed_at?)` | `--allow-write` | 새 기록 저장 + 과거 후보와 자동 비교 후 정정/충돌 제안 생성 (idempotent) |
| `review(proposal_id, choice)` | `--allow-review` + `--manager` | 관리자가 `pending` 제안을 `approve` 또는 `reject`로 확정 (팀원은 호출 불가) |

---

## 4. 검증된 벤치마크 결과 (`test_v2`, `n = 120`)

모든 정량 수치는 동결된 평가 데이터셋(`evaluation/final_mcp_v2/test_v2.jsonl`, Aurora 클러스터 Job `133448`, 로컬 백엔드 `Qwen3-8B`) 기준 결과입니다. 상세 분석과 시나리오별 분해는 [REPORT_V2.md](evaluation/final_mcp_v2/REPORT_V2.md)를 확인하세요.

### 4.1 엔드-투-엔드 비교 (`test_v2_eval`, `n = 120`)
이중 블라인드 심판 패널(합의도 `content 1.000 / citation 0.9803`) 기준 백엔드 답변 성능:

| 방식 (Arm) | 설명 | 통과 (`n=120`) | 정답률 | vs `M2v2` 차이 | 백엔드 토큰 |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **`M2v2` (Ours)** | `whole,sent` + `expand=True` | **105 / 120** | **87.5%** | — | **2,453 (0.89x)** |
| `M1v2` (No-Expand) | `whole,sent` + `expand=False` | 93 / 120 | 77.5% | `-10.00pp` (CI `[+4.17, +16.67]`) | — |
| `B1` (Full-Context RAG) | 전체 원문 RAG + 검토 프롬프트 | 83 / 120 | 69.2% | `-18.33pp` | 3,734 (1.35x) |
| `B0` (Hybrid RAG) | Hybrid RAG + 검토 프롬프트 | 74 / 120 | 61.7% | `-25.83pp` | 2,761 (1.00x) |
| `B2` (Doc Filter) | 문서 단위 메타데이터 필터 | 42 / 120 | 35.0% | `-52.50pp` | 2,781 (1.01x) |

### 4.2 호스트 모델 답변 성능 (`user_v2_claims` & `user_v2_full`)
MCP 클라이언트의 호스트 모델이 도구가 돌려준 컨텍스트만 보고 최종 응답을 생성할 때의 품질과 토큰 효율:

| 평가 모드 | `M2v2` (Ours) | `B1` (Full-Context) | `B0` (Hybrid RAG) | `B2` (Doc Filter) | 핵심 포인트 |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **`user_v2_claims`** (주장 정합성) | **117 / 120 (97.5%)** | 73 / 120 (60.8%) | 65 / 120 (54.2%) | 50 / 120 (41.7%) | `multifact` 60/60, `scale` 57/60 |
| **`user_v2_full`** (전체 패킷) | **118 / 120 (98.3%)** | 111 / 120 (92.5%) | 96 / 120 (80.0%) | 46 / 120 (38.3%) | 평균 **230.7 tok** (`scale` 252.7 vs `B1` 2499.0 = **9.9x 절감**) |

### 4.3 외부 에이전트 메모리 프레임워크 비교 (`Mem0` · `Graphiti`)
동일한 `test_v2` 120케이스와 동일한 `Qwen3-8B` + `MiniLM` 백엔드, 명시적 관리자 `APPROVED`/`REJECTED` 검토 이벤트 주입, 문서 단위 느슨한 출처 허용 조건에서 측정한 외부 메모리 시스템 비교 결과입니다 ([ext_backend_summary.json](evaluation/final_mcp_v2/ext_baselines/ext_backend_summary.json), 이중 심판 합의도 `content 99.7% / κ=0.9922`, `citation 98.5% / κ=0.9622`):

| 시스템 (계열) | 호스트 Strict (`/120`) | 호스트 Content (`/120`) | 백엔드 토큰 (`vs M2v2`) | 백엔드 지연 | 호스트 토큰 (`ALL` / `scale`) | 원문 스팬 일치율 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`M2v2` (Ours · `full_packet`)** | **118 / 120 (98.3%)** | **118 / 120 (98.3%)** | **2,453 (1.0x)** | **14.5s** | **230.7 / 252.7** | **구조적 100%** |
| **`Mem0`** (`mem0ai==2.2.1`) | 115 / 120 (95.8%) | 116 / 120 (96.7%) | 123,153 (**50.2x**) | 55.5s (`3.8x`) | 1,792.2 / 2,119.2 (**7.8x**) | 17.5% (`504/2,881`) |
| **`Graphiti`** (`graphiti-core[relate]`) | 41 / 120 (34.2%) | 45 / 120 (37.5%) | 121,967 (**49.7x**) | 276.1s (`19.0x`) | 807.5 / 889.1 (`3.5x`) | 43.6% (`642/1,474`) |

- **`Mem0`**: LLM 추출-수정 루프로 `50.2x`의 백엔드 토큰과 `B1`보다도 큰 `1,792.2` 호스트 토큰을 소모하고 원문 스팬 `82.5%`를 잃으면서도 정확도는 `M2v2`(`98.3%`)보다 낮습니다(`95.8%`, `+2.50 pp`).
- **`Graphiti`**: 미승인 초안 입력 즉시 기존 유효 엣지에 `invalid_at`을 찍어 거절 시 복구하지 못하며(`partial_reject_coexist 0/15`, `scale_retain 6/15`), `chain_2hop_drift`도 `2/15`로 무너져 `M2v2` 대비 **`-64.17 pp`** (95% CI `[+55.83, +72.50]`) 격차를 보였습니다.
- 참고: `SpeakerMem-R1`(`arXiv:2609.26780`)은 핵심 R1 학습 `3B` writer 가중치 미공개 및 다자 대화 도메인 차이로 동일 조건 재현 비교 대상에서 제외했습니다.

### 4.4 모듈별 분해 평가 (`module_eval_summary.json`)
| 단계 | 모듈 | 지표 | 결과 |
| :--- | :--- | :--- | :---: |
| Write-1 | `history.search` | Recall@5 (`n = 120`) | **120 / 120 (100.0%)** |
| Write-2 | `whole.screen` | 문서 선별 P / R / F1 | **93.5% / 95.8% / 94.7%** (`ExactSteps 123/135`) |
| Write-3 | `whole._ground` (`SELECT_SENT`) | Bind / Exact 문장 일치 | **111 / 115 (96.5%)** / **109 / 111 (98.2%)** (허위 형제 링크 `0`) |
| Read-1 | `evidence.retrieve @ A2` | Chain-Seed / Direct | **165 / 165 (100.0%)** / **150 / 165 (90.9%)** |
| Read-2 | `_select` Oracle | Auxiliary 정확도 | **103 / 105 (98.1%)** |
| Read-3 | `expand=True` 효과 | `chain_2hop_drift` / `hist4` | **13 / 15** vs `M1v2 0 / 15`, `hist4` **28 / 30** vs `18 / 30` |

---

## 5. 벤치마크 재현 및 문서

`evaluation/final_mcp_v2/` 디렉터리에 데이터셋 무결성 체크섬, 실행/채점 스크립트, 블라인드 인간 감사 시트가 포함되어 있습니다.

```bash
# 1) 데이터셋 무결성 확인
cd evaluation/final_mcp_v2
shasum -a 256 -c data_v2.sha256

# 2) 모듈별 분해 평가 리포트 확인 (원본 요약 JSON 포함)
cat module_eval_summary.json

# 3) 블라인드 인간 감사 시트 (40건 계층 샘플) 채점
# test_v2_eval/human_audit_sheet.md 에 판정 기입 후:
python3 human_audit.py score test_v2_eval/human_audit_sheet.md
```

- 발표 Pain Point & 팀원 라이브 데모 가이드: [docs/PRESENTATION_DEMO.md](docs/PRESENTATION_DEMO.md) (`bc7e7ee709d94bc5` · `f44588e141b53fdd`)
- 발표 Q&A 부록 슬라이드 (A1–A6): [docs/appendix_slides/README.md](docs/appendix_slides/README.md)
- 프로젝트 인수인계 및 재개 가이드 (브랜치·아카이브 지도): [docs/HANDOVER.md](docs/HANDOVER.md)
- 상세 분석 보고서: [evaluation/final_mcp_v2/REPORT_V2.md](evaluation/final_mcp_v2/REPORT_V2.md)
- 외부 베이스라인 요약: [evaluation/final_mcp_v2/ext_baselines/ext_backend_summary.json](evaluation/final_mcp_v2/ext_baselines/ext_backend_summary.json)
- 모듈 평가 요약: [evaluation/final_mcp_v2/module_eval_summary.json](evaluation/final_mcp_v2/module_eval_summary.json)
- 인간 감사 시트: [evaluation/final_mcp_v2/test_v2_eval/human_audit_sheet.md](evaluation/final_mcp_v2/test_v2_eval/human_audit_sheet.md)
- 변경 이력: [CHANGELOG.md](CHANGELOG.md)
- 기여 가이드: [CONTRIBUTING.md](CONTRIBUTING.md)
