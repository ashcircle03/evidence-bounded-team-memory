# records + retrieval + answering (Evidence-Bounded Team Memory)

이 브랜치에는 **records·retrieval·answering 모듈과 실행에 필요한 의존 파일만** 있다.
records는 `records` 브랜치의 최신본, retrieval은 `main`의 최신본(PR #4, 2026-11-22)이다.
answering은 main 최신본을 `answering/`으로 모은 것이다. relations·gateway 포트, 평가·테스트·문서·결과는 `main`에 있다. 이 브랜치는 main으로 그대로 합치는 용도가 아니다.

- **records**: 팀 기록의 원문·출처·위치를 보존하고, 원문 구절 위치로 주장·조건·이유·시간·대상을 연결해 저장한다.
- **retrieval**: records snapshot을 색인하고, 질문에 맞는 근거 묶음을 만들고(`evidence.retrieve`), 등록 시 비교할 과거 기록 후보를 찾는다(`history.search`). 회의록 후보는 앞 발화로 재순위한다.
- **answering**: 받은 근거 묶음만으로 답변을 만든다. 근거 완전성 검사, 조건별 구조화 답변, 문장별 인용 소유권, 근거 없으면 답변 보류. 추가 전략(ConflictScore·AQA·인용 보정)은 `answering/strategies/`.

## 구성
```text
team_memory/
├── records/                 records 모듈 (추출·정렬·검증·조건 보정, 2단계·압축·공통 표현은 선택)
├── retrieval/               retrieval 모듈: retriever.py(Retriever 색인·검색), stages.py, reranking.py,
│                            review_evidence.py, indexing.py, feedback.py — answering을 import하지 않음
│                            — 지도: team_memory/retrieval/README.md
├── answering/               answering 모듈: generation.py(ReferenceQA = Retriever + 답변 생성), pipeline.py,
│                            scoped.py, context.py, fallback.py, prompts.py, strategies/ — 지도: team_memory/answering/README.md
├── adapters/                포트: records.py, retrieval.py, answering.py / 공용: legacy.py, reader_bridge.py, base.py
├── storage/, store.py       불변 저장 (store.py는 과거 해시에 묶인 고정 파일)
├── review/                  state.py 제안·승인 상태, policy.py 검토 정책
├── experiments/readers/     answering 전략이 import하는 실험 리더 (기본 경로 밖)
├── _vendor/                 외부 구현 (alce, attribute_first, conflictscore, langchain_citation) + LICENSE·NOTICE
└── contracts/               팀 공통 스키마·검증·포트 (main 최신본 + records 영수증 검사 수정)
```
main의 `readers/`를 `retrieval/`(검색)과 `answering/`(답변 생성)으로 나눴다. 의존 방향은 answering → retrieval 한쪽뿐이다.
main과 경로가 다르다 (원래 위치는 retrieval/README.md, answering/README.md).

## 설치
Python 3.11 이상, Linux (`adapters/records.py`가 `fcntl`을 쓴다).
```sh
pip install -e '.[reference,dev]'
python -m nltk.downloader -d ~/nltk_data punkt_tab stopwords
```
NLTK 3.10 이상은 다른 계정 소유의 데이터 폴더를 읽지 않는다. 본인 소유 폴더를 쓴다.

## Gateway에서 Answering 모델 비교

MCP 서버는 SDK 2.x를 사용한다. 실제 Qwen 실험에는 서버가 접근할 수 있는 Qwen 엔드포인트와 기존 토크나이저·임베딩 폴더를 지정한다. 엔드포인트를 생략하면 개발용 모의 백엔드를 사용한다.

```sh
pip install -e '.[reference,mcp]'
python -m team_memory.mcp_gateway.server --root "$TEAM_MEMORY_ROOT" \
  --model-url "$TEAM_MEMORY_MODEL_URL" --tokenizer-path "$TEAM_MEMORY_TOKENIZER" \
  --embedding-path "$TEAM_MEMORY_EMBEDDING"
```

기본 답변 경로는 `standard`다. 실험용 경로는 서버 시작 시 `--answer-pipeline adaptive` 또는 환경 변수 `TEAM_MEMORY_ANSWER_PIPELINE=adaptive`로 선택한다. 이 설정은 Qwen과 사용자 모델에 공통으로 적용되며, 원문과 질문의 대상이 일치하는 직접 응답, 고정 시점의 이력 응답, 기권 후 제한된 추가 조회를 활성화한다.

1. `ask(question="질문", answer_model="qwen", output="json")`을 호출한다. 기본 모델은 Qwen이고 기본 출력은 인용이 포함된 텍스트다.
2. 같은 질문과 조건으로 `ask(question="질문", answer_model="user", snapshot_id=첫_결과["data"]["answer"]["snapshot_id"], output="json")`을 호출한다.
3. 사용자 모델은 `kind="model_request"`를 받을 때마다 그 안의 `messages`와 출력 형식에 따라 응답을 생성하고, `continue_answer(run_id=..., turn=..., completion=...)`에 원출력을 전달한다. 완료 시 최초 호출에서 지정한 형식으로 최종 답이 돌아온다. 사용자 응답 대기 시간은 턴당 15분이다.
4. JSON 결과의 `data.bundle`이 같은지 확인하고 `data.answer`와 `errors`를 비교한다. 두 경로는 개발 87/100·기존 독립 시험 82/100을 기록한 Qwen 구성의 Answering 단계와 후처리를 공유한다. 이 수치는 당시의 Qwen 평가 결과다.

## 원문 쌍의 검토 관찰 기록

자연어로는 `ask(question="배송지 변경을 누가 승인했어?")`처럼 물을 수 있다. Retrieval은 질문과 검토 주제·원문의 유사도, 기존 검색 순위를 함께 사용해 관련 근거를 찾는다. 검토 이력 인용에는 조회한 범위와 스냅샷 리비전이 포함된다. 실제로 변경을 시행했는지 물으면 시행 결정을 적은 원문을 찾는다.

MCP의 `review_events(source_ids=[원문_ID_1, 원문_ID_2])`는 두 원문의 전체 ID를 받아 현재 스냅샷의 관찰 이력, `snapshot_id`, `revision`을 반환한다. 특정 시점의 이력은 같은 호출에 `snapshot_id`를 지정해 조회한다. 이력에는 각 관찰의 작성자, 선택, 주제, 기록 시각, 리비전이 들어간다.

서버에 `--allow-record-review-event`를 지정하면 `record_review_event`를 사용할 수 있다. 예를 들어 두 원문의 배송지에 대한 거절을 기록하려면 `source_ids`, `choice="reject"`, `subject="배송지"`, 호출자가 정한 `idempotency_key`, 직전에 조회한 `expected_revision`을 보낸다. 주제를 생략하면 `null`로 기록한다. 같은 관찰을 재전송할 때는 키와 최초 리비전을 포함해 같은 요청을 사용한다. 작성자는 서버에서 인증한 계정으로 정해진다. 제안의 승인 상태를 바꾸는 작업은 기존 `--allow-review`와 `review(proposal_id, choice)`가 담당한다.

## records 기본값
| 옵션 | 기본값 | 의미 |
|---|---|---|
| `repair_conditions` | True | 조건절·then·문헌 번호·결과절 조각 중복을 원문 규칙으로 보정 |
| `isolate_invalid` | True | 잘못된 행만 빼고 사유를 diagnostics에 남김 |
| `alignment` | `'token'` | `'source'`: 글자 단위 고유 위치 정렬 |
| `RecordsAdapter(storage=)` | `'full'` | `'compact'`: quote·edges를 읽을 때 복원 |

records 검증(공개 개발셋, 팀원 Slurm 124911과 같은 조건): 원문·출처·위치 보존 1,049/1,049, 조건 정밀도 67.4% → 88.0%,
조건 복구 29/49 → 44/49, QA 20문항 답·근거 20/20 유지. retrieval 평가는 main의 `evaluation/retrieval_dataset/`를 본다.
