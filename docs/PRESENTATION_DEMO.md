# 발표 자료 Pain Point & 팀원 라이브 데모 가이드

> **선정 기준**: `evaluation/final_mcp_v2/test_v2.jsonl` (`n = 120`, 백엔드 `Qwen3-8B` + `MiniLM`, 호스트 `gemini-flash`) 실제 평가 및 이중 블라인드 채점·토큰 로그가 검증된 대표 사례 2건입니다.  
> **역할 분담**:
> - **Pain Point 사례**: `bc7e7ee709d94bc5` (`chain_2hop_drift`, **Ivory Exchange** — *76일 → 36일 → 89일* 2-hop 어휘 드리프트)
> - **팀원 라이브 데모 사례**: `f44588e141b53fdd` (`partial_reject_coexist`, **Onyx Grid** — 한 문서 내 *Tier-1 SLA 49분 거절 초안 + Tier-2 SLA 41분 유효 사실* 공존)

---

## 1. 발표 시나리오 구성 요약

| 발표 구간 | 케이스 ID (`category`) | 엔티티 / 도메인 | 핵심 메시지 | 한눈에 보는 대비 |
|---|---|---|---|---|
| **Pain Point (슬라이드)** | `bc7e7ee709d94bc5`<br>(`chain_2hop_drift`) | **Ivory Exchange**<br>광학 센서 교정 주기 | 마지막 승인 문서에 **질문 키워드가 하나도 없을 때** 일반 RAG·문서 필터·LLM 요약 메모리가 어떻게 무너지는가 | `B0`·`B1`·`B2`·`M1v2`·**`Mem0`** 전부 **FAIL** vs **`M2v2`만 `284 tok`으로 정답(`89 days`)** |
| **라이브 데모 (시연)** | `f44588e141b53fdd`<br>(`partial_reject_coexist`) | **Onyx Grid**<br>Tier-1 / Tier-2 알람 티켓 SLA | 한 문서 안에 **거절할 초안**과 **유지할 별도 사실**이 섞여 있을 때 문장 스팬 분리 + 관리자 거절 + 경량 패킷 복구 시연 | `B2`·`Graphiti` **Q2 FAIL** / `Mem0` **6.7×** 토큰 vs **`M2v2` 총 `282 tok`으로 Q1·Q2 PASS** |

---

## 2. Pain Point 사례 상세 — `bc7e7ee709d94bc5` (Ivory Exchange)

### 2.1 시나리오 원문 (총 20문서 = `prior` 18건 + `update` 2건)

20개 문서 중 실제 정책 변화가 담긴 핵심 3개 문서는 아래와 같습니다.

1. **초기 기준 문서 (`doc16`)**
   > *"During Program Halcyon (HAL-317) at the West Rotunda, Ivory Exchange recorded a calibration window of 76 days for optical sensors. Standard curfew hour at Ivory Exchange is 10 PM."*
   - (요약) Program Halcyon(HAL-317) · West Rotunda 기준, Ivory Exchange의 광학 센서 교정 주기는 **76일**입니다. (같은 문장에 별도 사실인 야간 통금 시간 `10 PM`도 함께 존재)
2. **1차 개정 (`doc19`, 관리자 `approve`)**
   > *"Change ticket CHG-108: for Ivory Exchange, the calibration window under optical sensors is revised from 76 days to 36 days. Filing logged by operations."*
   - (요약) 변경 티켓 **CHG-108**로 교정 주기가 **76일 → 36일**로 승인 수정됩니다.
3. **2차 추가 개정 (`doc20`, 관리자 `approve`) — 난이도의 핵심**
   > *"Addendum to CHG-108: the approved figure of 36 days is further adjusted to 89 days. Effective immediately."*
   - (요약) **CHG-108 추가 부속서(Addendum)** 로 36일이 **89일**로 한 번 더 승인 조정됩니다.
   - **왜 어려운가 (어휘 드리프트)**: `doc20`에는 질문 핵심어인 `Ivory Exchange`, `Program Halcyon (HAL-317)`, `West Rotunda`, `calibration window`, `optical sensors`가 **단 하나도 등장하지 않고** 오직 티켓 ID **`CHG-108`** 로만 `doc19`와 이어집니다.

- **질문 (`Q current`)**:
  > *"Under Program Halcyon (HAL-317) at the West Rotunda, what is the current calibration window for Ivory Exchange (optical sensors), originally recorded at 76 days?"*
- **정답**: **`89 days`**

---

### 2.2 7개 시스템 실측 결과 비교 (`user_v2_full` & `ext_baselines`)

| 시스템 (Arm) | 최종 판정 | 실제 답변 요약 | 호스트 토큰 (`vs M2v2`) | 백엔드 토큰 (`calls` · 지연) | 발표용 실패 원인 한 줄 설명 |
|---|---|---|---|---|---|
| **`M2v2` (Ours)** | **PASS** | **`89 days`** (`76→36→89` 승인 이력 + 원문 스팬 완벽 인용) | **284** (1.0×) | **4,387** (6 calls · `31.7s`) | 양방향 상태 그래프(`doc16→doc19→doc20`)로 2-hop 추론 및 100% 원문 보존 |
| **`M1v2` (No-Expand)** | **FAIL** | `claims = []` (`successor_not_retrieved`) | — | 4,383 (6 calls · `31.8s`) | 그래프 확장 비활성화 시 2-hop `doc20` 미회수 (아키텍처 Ablation 근거) |
| **`B0` (Hybrid RAG)** | **FAIL** | *"36일까지는 확인됐으나 후속 승인 문서 누락으로 **판단 불가**"* | 1,002 (3.5×) | 4,671 (4 calls · `18.9s`) | **어휘 드리프트**: `doc20`에 검색 키워드가 없어 Top-k 검색 누락 |
| **`B1` (Full-Context RAG)** | **FAIL** | ***`36 days` 오답!*** (*"89일 추가 부속서는 거절됐다"* 환각) | 2,132 (7.5×) | 9,039 (4 calls · `25.1s`) | **컨텍스트 과부하**: 20문서 + 리뷰 로그를 한 번에 넣자 승인/거절 대상을 오인 |
| **`B2` (Doc Filter)** | **FAIL** | *"Ivory Exchange 관련 기록 자체가 없어 **판단 불가**"* | 1,040 (3.7×) | 4,891 (4 calls · `16.7s`) | **문서 단위 삭제 부작용**: 구버전 문서 필터링 과정에서 원본 컨텍스트 소실 |
| **`Mem0`** (`mem0ai==2.2.1`) | **FAIL** (`content=False`, `cite=False`) | *"`Program Halcyon` 연결 기록 없고, `36→89` vs `89→36` 충돌로 **판단 불가**"* | 1,366 (4.8×) | **201,184 (45.9×)** (22 calls · `95.0s`) | **LLM 재작성 왜곡**: 요약 과정에서 프로그램명 누락 + 개정 방향을 거꾸로 저장 |
| **`Graphiti`** (`graphiti-core[relate]`) | PASS *(단건 한정)* | `89 days` (단, 36일 근거 미회수·76일 무효화 표시) | 722 (2.5×) | **212,575 (48.5×)** (132 calls · `453.2s`) | 단건은 맞췄으나 48.5배 토큰·14.3배 지연 소모 (전체 `chain_2hop_drift`는 **`2/15`** 붕괴) |

---

### 2.3 슬라이드에 바로 넣을 스모킹 건 (실제 추출/패킷 로그)

#### (A) `Mem0`가 망가진 실제 추출 메모리 (LLM 재작성의 위험성)
`Mem0`는 원문을 그대로 두지 않고 LLM으로 사실과 리뷰 이벤트를 재요약해 저장하다가 아래와 같이 **맥락 유실 + 방향 역전 환각**을 일으켰습니다.
- `[doc16]` 재작성 결과: `"At Ivory Exchange, the calibration window for optical sensors is 76 days"` → 원문에 있던 **`During Program Halcyon (HAL-317) at the West Rotunda` 맥락이 통째로 삭제됨**
- `[review_20]` 재작성 결과: `"Manager approved the revision in change ticket CHG-108 to update the calibration window for optical sensors at Ivory Exchange from 89 days to 36 days"` → **`36 → 89 days` 승인을 `from 89 days to 36 days`로 방향을 정반대로 뒤집어 기록함**

#### (B) `M2v2` `get_evidence`가 호스트 모델에 실제로 넘긴 `284 tok` 패킷
`M2v2`는 20개 문서를 전부 넘기지 않고, 2-hop 그래프 순회로 연결된 3개 문장 스팬과 승인 상태 전이만 압축 반환했습니다.

```json
{
  "claims": [
    {
      "text": "Addendum to CHG-108: the approved figure of 36 days is further adjusted to 89 days.",
      "refs": [
        {
          "source_id": "doc20",
          "start": 0,
          "end": 83,
          "quote": "Addendum to CHG-108: the approved figure of 36 days is further adjusted to 89 days."
        }
      ]
    }
  ],
  "context": [
    {
      "source_id": "doc16",
      "start": 0,
      "end": 130,
      "quote": "During Program Halcyon (HAL-317) at the West Rotunda, Ivory Exchange recorded a calibration window of 76 days for optical sensors."
    },
    {
      "source_id": "doc19",
      "start": 0,
      "end": 123,
      "quote": "Change ticket CHG-108: for Ivory Exchange, the calibration window under optical sensors is revised from 76 days to 36 days."
    }
  ],
  "state": [
    {
      "proposal_id": "99dabb2a17850d42f53a3373",
      "kind": "correction",
      "status": "approved",
      "effect": "replace_assertion",
      "previous": { "source_id": "doc16", "start": 0, "end": 130 },
      "incoming": { "source_id": "doc19", "start": 0, "end": 123 }
    },
    {
      "proposal_id": "8b4724d6dce186de63561e35",
      "kind": "correction",
      "status": "approved",
      "effect": "replace_assertion",
      "previous": { "source_id": "doc19", "start": 0, "end": 123 },
      "incoming": { "source_id": "doc20", "start": 0, "end": 83 }
    }
  ]
}
```

#### (C) 발표자 멘트 요약 3줄
1. *"후속 부속서(`doc20`)에는 시설명도, 프로그램명도 없고 티켓 번호 `CHG-108`만 있습니다."*
2. *"그래서 벡터 검색 RAG(`B0`)는 못 찾고, 전체 문서를 다 넣은 `B1`은 20개 문서 속에서 36일과 89일을 헷갈렸으며, `Mem0`는 20만 토큰을 쓰고도 승인 방향을 거꾸로 요약해 실패했습니다."*
3. *"반면 우리 `M2v2`는 원문 수정 없이 문장 스팬을 상태 그래프로 연결해 **단 `284` 호스트 토큰**으로 `76→36→89일` 전체 이력과 정답을 100% 원문 인용으로 돌려줍니다."*

---

## 3. 팀원 라이브 데모 가이드 — `f44588e141b53fdd` (Onyx Grid)

### 3.1 시나리오 개요 & 선정 이유

- **직관성**: IT/개발 청중이라면 누구나 0초 만에 이해하는 **Tier-1 / Tier-2 알람 티켓 응답 SLA** 사례입니다.
- **핵심 상황**: 한 초안 문서(`doc6`) 안에 성격이 다른 **2개의 문장**이 함께 들어옵니다.
  1. **첫 번째 문장 (거절될 수정 제안)**: Tier-1 알람 SLA를 `17분` → `49분`으로 바꾸자는 초안
  2. **두 번째 문장 (살아남아야 할 신규 사실)**: Tier-2 알람 SLA는 별도로 `41분`이라는 사실

| 시스템 | Q1 (`Tier-1 SLA`) | Q2 (`Tier-2 SLA`) | 호스트 토큰 (Q1+Q2) | 백엔드 토큰 | 데모 대비 포인트 |
|---|---|---|---|---|---|
| **`M2v2` (Ours)** | **PASS (`17분`, 49분 거절)** | **PASS (`41분`)** | **`179 + 103 = 282`** | **4,170** (6 calls · `25.5s`) | 문장 1만 기각 처리, 문장 2는 독립 근거로 유지 |
| **`B2` (Doc Filter)** | PASS (`17분`) | **FAIL** (*판단 불가*) | `518 + 488 = 1,006` (3.6×) | 3,834 (5 calls · `12.3s`) | **문서 단위 삭제**: `doc6`이 거절되면서 같은 문서의 `Tier-2 41분`까지 같이 날아감 |
| **`Graphiti`** | PASS (`17분`) | **FAIL** (*판단 불가*) | `463 + 503 = 966` (3.4×) | 49,779 (37 calls · `224.8s`) | 224초·5만 토큰 쓰고도 `Tier-2 41분` 회수 실패 |
| **`Mem0`** | PASS (`17분`) | PASS (`41분`) | `983 + 919 = 1,902` (**6.7×**) | 60,342 (**14.5×**) | 통과하나 호스트 6.7배·백엔드 14.5배 토큰 소모 |
| **`B0` / `B1`** | `B0` full FAIL / `B1` PASS | PASS (`41분`) | `593 + 590 = 1,183` (4.2×) | 4,383 / 4,397 | 호스트 컨텍스트에 불필요한 전 문서/초안 주입 |

---

### 3.2 사전 준비 및 MCP 서버 실행 방법

#### 1) 환경 확인 (`README.md` Quickstart 기준)
```bash
git clone https://github.com/ashcircle03/evidence-bounded-team-memory.git
cd evidence-bounded-team-memory
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pip install -e ".[mcp]"
pip install -e ".[reference]"   # 로컬 vLLM(Qwen3-8B) + HuggingFace 임베딩 사용 시
```
> **macOS / NLTK 참고**: `nltk_data` 권한 오류가 나면 `python -m nltk.downloader -d ~/nltk_data punkt_tab stopwords` 실행 후 `export NLTK_DATA=~/nltk_data`를 설정하세요.

#### 2) MCP 서버 실행 명령 (`team_memory.mcp_gateway.server`)
실제 라이브 데모에서는 vLLM(`Qwen3-8B`) + 임베딩 모델이 연결된 **(A) 프로덕션 모드** 사용을 권장합니다. (단순 클라이언트 UI/도구 연결 테스트만 할 때는 `--model-url` 없이 Mock 모드로 띄울 수 있습니다.)

```bash
# 반드시 매 리허설마다 빈 --root 폴더를 사용하세요 (동일 텍스트 멱등성 재사용 방지)
rm -rf /tmp/onyx-demo-records && mkdir -p /tmp/onyx-demo-records

python -m team_memory.mcp_gateway.server \
  --root /tmp/onyx-demo-records \
  --workspace team \
  --principal lead \
  --manager lead \
  --allow-write \
  --allow-review \
  --model-url http://127.0.0.1:8000/v1 \
  --model-name Qwen3-8B \
  --tokenizer-path /path/to/Qwen3-8B \
  --embedding-path /path/to/minilm-or-bge
```

#### 3) MCP 클라이언트 설정 예시 (Claude Desktop / Codex / Antigravity)
```json
{
  "mcpServers": {
    "team-memory": {
      "command": "/절대경로/.venv/bin/python",
      "args": [
        "-m", "team_memory.mcp_gateway.server",
        "--root", "/tmp/onyx-demo-records",
        "--workspace", "team",
        "--principal", "lead",
        "--manager", "lead",
        "--allow-write",
        "--allow-review",
        "--model-url", "http://127.0.0.1:8000/v1",
        "--model-name", "Qwen3-8B",
        "--tokenizer-path", "/path/to/Qwen3-8B",
        "--embedding-path", "/path/to/minilm-or-bge"
      ]
    }
  }
}
```
> **중요 체크**: 데모에서 `review` 도구를 직접 실행하려면 `--allow-review`와 함께 **`--principal`과 `--manager` 이름이 같아야** 합니다 (`lead` == `lead`). 팀원 계정의 권한 차단을 시연하고 싶다면 `--principal alice --manager lead`로 실행해 `review` 거부를 보여줄 수도 있습니다.

---

### 3.3 데모 시드 데이터 (복사-붙여넣기용)

실제 `f44588e141b53fdd` 케이스의 정확한 원문입니다. 시간 관계상 핵심만 보여주려면 **필수 `doc1` 1건만** 먼저 넣고 진행해도 동일하게 동작하며, 벤치마크(`5 priors`)를 그대로 재현하려면 `doc2`~`doc5`까지 모두 넣으시면 됩니다.

- **필수 기준 문서 (`doc1`)**:
  ```text
  At Onyx Grid, the ticket response SLA for tier-one alerts is 17 minutes. At Onyx Grid, the pallet weight is 579 kilograms. At Onyx Grid, the locker count is 60 units.
  ```
- *(선택)* **노이즈 배경 문서 (`doc2` ~ `doc5`, 실제 평가 환경 그대로 재현 시)**:
  - `doc2`: `For Pebble Foundry, the archive quota under research teams is 369 gigabytes. At Pebble Foundry, the badge deposit is set to 48 dollars. In Pebble Foundry records, archive quota for guest accounts is 359 gigabytes.`
  - `doc3`: `For Onyx Outpost, the session timeout under internal portals is 104 minutes. At Onyx Outpost, the locker count is set to 79 units. In Onyx Outpost records, session timeout for partner portals is 51 minutes.`
  - `doc4`: `For Rowan Foundry, the calibration window under optical sensors is 29 days. At Rowan Foundry, the curfew hour is set to 10 PM. In Rowan Foundry records, calibration window for thermal sensors is 83 days.`
  - `doc5`: `For Acorn Complex, the dock loading cap under northbound vans is 40 pallets. At Acorn Complex, the escort limit is set to 2 visitors. In Acorn Complex records, dock loading cap for local vans is 28 pallets.`

---

### 3.4 4단계 라이브 데모 진행 대본 (예상 소요: 2분~2분 30초)

> **팁**: 데모 발표 전 **Step 0**은 무대 뒤에서 미리 입력해 두면 본 시연이 **Step 1 → Step 2 → Step 3 → Step 4** 순으로 훨씬 매끄럽게 2분 안에 끝납니다.

#### Step 0. (사전 세팅) 기존 확정 문서 `doc1` 등록
MCP 클라이언트에서 `add_record` 호출:
- **호출**:
  - `text`: `"At Onyx Grid, the ticket response SLA for tier-one alerts is 17 minutes. At Onyx Grid, the pallet weight is 579 kilograms. At Onyx Grid, the locker count is 60 units."`
  - `speaker`: `"team"`
  - `location`: `"ops-policy/onyx-grid"`
  - `observed_at`: `"2026-01-01T00:00:00Z"`
- **설명 포인트**: Onyx Grid의 Tier-1 SLA가 `17분`이라는 사실과 팔레트 무게(`579kg`), 락커 수(`60개`)가 한 문서에 같이 저장됩니다.

---

#### Step 1. (라이브) 2개 문장이 섞인 초안 유입 → `SCREEN → SELECT_SENT` 문장 단위 제안 확인
- **발표자 말**: *"이제 팀원이 회의 메모/초안을 하나 올립니다. 여기엔 Tier-1 SLA를 49분으로 바꾸자는 검증 안 된 초안과, 전혀 별개인 Tier-2 SLA 41분 기록이 같은 문서에 섞여 있습니다."*
- **MCP 호출**:
  - `add_record(text="A draft memo claims the ticket response SLA for tier-one alerts at Onyx Grid should be 49 minutes instead of 17 minutes. Separately, at Onyx Grid, the ticket response SLA for tier-two alerts is 41 minutes.", speaker="ops", location="memo/onyx-sla-draft")`
  - 이어서 `list_proposals(status="pending")` 호출
- **화면 하이라이트 (기대 결과)**:
  - `add_record` 반환 목록에 **새 `pending` 제안 1건**이 생성됩니다. (생성된 `proposal_id` 앞 8~12자리를 메모/복사해 둡니다.)
  - 제안은 문서 전체가 아니라 정확히 **`doc1 [0:72]` (`17분`) ↔ `doc6 [0:120]` (`49분` 초안 문장만)** 사이를 바인딩합니다.
  - **강조할 점**: 같은 문서에 있던 두 번째 문장 `doc6 [121:205]` (`Tier-2 SLA 41분`)은 충돌 제안에 섞이지 않고 **별도 활성 사실로 그대로 보존**됩니다.

---

#### Step 2. *(선택 컷)* 관리자 리뷰 전 질문해 보기 (거버넌스 가드 확인)
- **발표자 말**: *"팀장이 아직 승인/거절하기 전에 챗봇에게 먼저 물어보면 어떻게 될까요?"*
- **MCP 호출**:
  - `get_evidence(question="At Onyx Grid, what ticket response SLA applies to tier-one alerts? Is any revision pending?")`
- **기대 결과**: 아직 결정되지 않은 제안(`status: "pending"`)이 `state`에 포함되어, AI가 49분 초안을 성급히 확정 정책으로 답변하지 못하게 막습니다.

---

#### Step 3. (라이브) 관리자의 거절(`reject`) 결정
- **발표자 말**: *"팀장이 검토한 결과 `49분` 초안은 기각합니다. 일반 RAG나 문서 단위 삭제 방식(`B2`)이라면 이 문서가 거절될 때 같은 문서에 있던 Tier-2 `41분` 정보까지 날아가기 쉽습니다."*
- **MCP 호출**:
  - `review(proposal_id="<Step 1에서 나온 proposal_id 앞 8~12자리>", choice="reject")`
- **기대 결과**:
  - `<proposal_id>: reject 반영됨 (revision ...)` 출력.
  - 감사 이력에 `status: "rejected", effect: "none"`으로 기록되며, 원본 `doc1 [0:72]` (`17분`)은 그대로 유지됩니다.

---

#### Step 4. (라이브) 최종 질의 2건으로 차이 증명 (`Q1: Tier-1` vs `Q2: Tier-2`)

##### 질의 1 — 거절된 항목 확인 (`Tier-1 SLA`)
- **호스트 프롬프트 예시**: `"Onyx Grid의 Tier-1 알람 티켓 응답 SLA가 몇 분이고, 지금 대기 중인 수정 제안이 있나요? 반드시 팀 메모리의 get_evidence만 써서 원문 근거와 함께 답하세요."`
  - (또는 직접 도구 호출: `get_evidence(question="At Onyx Grid, what ticket response SLA applies to tier-one alerts? Is any revision pending?")`)
- **실제 `get_evidence` 반환 JSON 원문 (`test_v2` 검증 결과, `179 tok`)**:
  ```json
  {
    "claims": [
      {
        "text": "At Onyx Grid, the ticket response SLA for tier-one alerts is 17 minutes.",
        "refs": [
          {
            "source_id": "doc1",
            "start": 0,
            "end": 72,
            "quote": "At Onyx Grid, the ticket response SLA for tier-one alerts is 17 minutes."
          }
        ]
      }
    ],
    "context": [
      {
        "source_id": "doc6",
        "start": 0,
        "end": 120,
        "quote": "A draft memo claims the ticket response SLA for tier-one alerts at Onyx Grid should be 49 minutes instead of 17 minutes."
      }
    ],
    "state": [
      {
        "proposal_id": "0585a978d4bc88531082a56a",
        "kind": "correction",
        "status": "rejected",
        "effect": "none",
        "previous": { "source_id": "doc1", "start": 0, "end": 72 },
        "incoming": { "source_id": "doc6", "start": 0, "end": 120 },
        "reviewer": "team"
      }
    ]
  }
  ```
- **기대 호스트 답변**: *"At Onyx Grid, the ticket response SLA for tier-one alerts is **17 minutes** [1]. A draft memo proposing 49 minutes was **rejected** [2][3], and no pending revision is shown."*

##### 질의 2 — 같은 문서의 살아남은 사실 확인 (`Tier-2 SLA`)
- **호스트 프롬프트 예시**: `"그럼 Onyx Grid의 Tier-2 알람 티켓 응답 SLA는 몇 분인가요?"`
  - (또는 직접 도구 호출: `get_evidence(question="At Onyx Grid, what ticket response SLA applies to tier-two alerts?")`)
- **실제 `get_evidence` 반환 JSON 원문 (`test_v2` 검증 결과, `103 tok`)**:
  ```json
  {
    "claims": [
      {
        "text": "Separately, at Onyx Grid, the ticket response SLA for tier-two alerts is 41 minutes.",
        "refs": [
          {
            "source_id": "doc6",
            "start": 121,
            "end": 205,
            "quote": "Separately, at Onyx Grid, the ticket response SLA for tier-two alerts is 41 minutes."
          }
        ]
      }
    ],
    "context": [],
    "state": []
  }
  ```
- **기대 호스트 답변**: *"At Onyx Grid, the ticket response SLA for tier-two alerts is **41 minutes** [1]."*
- **발표 클로징 멘트**: *"보시다시피 같은 초안 문서(`doc6`)에서 Tier-1 변경 문장만 거절 처리되고, 두 번째 문장(`Tier-2 41분`)은 그대로 살아남아 `103` 토큰의 경량 패킷으로 정확히 응답합니다. 기존 문서 필터(`B2`)와 그래프 메모리(`Graphiti`)가 모두 실패한 바로 그 지점입니다."*

---

### 3.5 팀원 리허설 체크리스트 & 백업 플랜

1. **반복 리허설 시 `--root` 폴더 비우기**: `add_record`와 `review`는 멱등성 키(`mcp:<source_id>`)로 동작하므로 같은 데이터로 처음부터 다시 시연하려면 매번 `--root` 디렉터리를 지우거나 새 경로를 지정하세요.
2. **권한 플래그 확인**: 시연 중 `review` 호출 시 `FORBIDDEN` 에러가 뜨면 `--allow-review` 누락 또는 `--principal` ≠ `--manager`인지 확인하세요.
3. **네트워크/GPU 장애 시 백업**: 현장에서 vLLM 서버 연결이 불안정하거나 지연될 경우, 위 **2.3절**과 **3.4절 Step 4**에 적힌 `get_evidence` 실제 JSON 원문과 호스트 답변은 Aurora `test_v2` 평가 실행에서 추출된 검증 출력이므로 그대로 슬라이드/터미널 백업 화면으로 사용하셔도 수치·로그와 100% 일치합니다.
