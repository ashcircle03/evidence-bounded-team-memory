# 멘토 피드백 후 기능별 baseline 검토

2026-10-12 · AI-mediated collaborative knowledge formation

> 협업 구조에 맞춘 최신 검토는 [협업 baseline 추가 조사](collaboration-baselines-expanded.md)를 따른다. 개인 AI 해석의 공동 통합은 CollabCoder, 조직 문서 갱신과 재사용은 CHOIR, 승인·인계 상태는 CHAP을 우선 비교 후보로 둔다. 아래의 Hindsight·MemTX 검토는 기능별 부분 비교와 기존 평가 경로의 기록이다.

## 추천 결정

**사용자가 설명한 멘토의 의도에 맞춰, baseline·공개 benchmark·기존 평가 지표를 함께 선정하고 그 체계에서 정량적 개선을 먼저 입증한다. 이후 그 개선이 우리 협업 시나리오의 문제 해결로 이어지는지 보여준다.** 앞선 검토의 ‘우리 오류 지표를 먼저 만들고 baseline을 적용한다’는 우선순위를 수정한다.

**Hindsight + GroupMemBench**는 공개 다자 대화 QA를 통한 기억 기능의 보조 평가 경로다. 지식 업데이트·화자별 판단·시간 추론과 연결되지만 여러 인간–AI 쌍의 팀 지식 형성 자체를 재현하는 주 baseline으로 확정하지 않는다. **MemTX + 원 논문의 평가 suite**는 다중 에이전트 공유 기억의 검증·정정·행동 영향을 비교할 부분 경로다. 인간의 검토와 팀 수용이 있는 협업 흐름은 후속 문서의 CHOIR·CHAP을 먼저 검토한다.

EGMemory는 매우 가까운 방법이지만, 확인한 원고는 정식 출판 후 코드 공개를 예고한다. 첫 실행 대상으로 확정하기보다 방법과 공개 상태를 계속 추적할 후보로 둔다. Hindsight가 현재 모든 방법 중 최강이라고 주장하지 않으며, 최종 비교군을 확정할 때 최근 방법의 동일 조건 비교 가능성도 확인한다.

현재 의미의 ‘강한 baseline’은 우리 데이터에서 성능이 확인된 방법이라는 뜻이 아니다. 문제와 가까운 기능을 갖추고, 유리한 정보·예산을 공정하게 제공한 뒤 실제 경쟁력을 확인할 후보라는 뜻이다. 이번 작업은 원문·공식 저장소·일부 코드의 정적 검토이며 설치, 추론 실행, 재현 실험은 하지 않았다.

참조한 Codex 대화 「연구 맥락 파악」과 현재 기획안을 확인했다. [10월 11일 멘토 미팅 메모](https://app.notion.com/p/3f595aaac3c58000affbe22101c34cda)에는 baseline/코드 공유와 다음 미팅의 실험 결과 준비가 적혀 있다. ‘강한 baseline을 찾아오라’는 상세 피드백은 이번 사용자의 전달을 기준으로 삼는다. 페이지의 참고 bookmark 하나는 본문이 노출되지 않아 확인하지 못했다.

## 무엇을 이겨야 하는가

연구 질문은 개인 human–AI 작업의 결과가 공유·재사용되면서 **관측이 일반적 사실로, AI 해석이 검증된 결론으로, 개인 확인이 팀 수용으로 바뀌는 오류**가 남는지, 어떤 개입이 이를 줄이는지다. 메모리 QA 정확도와 이 오류율은 서로 다른 지표다.

사용자가 보완한 멘토 의도에 따른 연구 흐름은 다음과 같다.

1. 강한 baseline의 입력·출력·공개 데이터·평가 코드를 확인하고 기존 결과를 재현한다.
2. 기존 평가 항목에서 우리 문제와 연결되는 약점을 분석하고 개선 방법을 설계한다.
3. 같은 평가 조건에서 어떤 지표가 얼마나 개선되는지, 비용이나 정상 과제 성공을 희생하는지 측정한다.
4. 해당 개선이 실제 human–AI 협업 인계에서도 유효함을 사례나 추가 평가로 보여준다.

주 결과는 ‘우리 서비스가 좋아 보인다’가 아니라 **동일 조건에서 baseline 대비 지표가 X에서 Y로 변했다**이다. 값은 실험 후 채운다. 정확도 차이는 percentage point, 오류율은 절대 차이와 상대 감소율을 구분하며, 불확실성과 비용도 함께 보고한다.

| 평가 경로 | 기존 주 지표 | 먼저 볼 세부 항목 | 우리 시나리오로 연결할 질문 |
| --- | --- | --- | --- |
| Hindsight + GroupMemBench | 전체 및 항목별 QA 정확도 | knowledge update, user-implicit reasoning, temporal, abstention | 수정된 결론과 화자별 상태를 올바르게 적용하는 개선이 개인 판단/팀 수용 구분에도 이어지는가? |
| MemTX + 원 평가 suite | task success | 잘못된 믿음에 따른 downstream harm, dirty reads, 정상 사례의 over-abstention, 비용 | 미검증 해석을 행동의 전제로 사용하거나 정정된 근거를 재사용하는 오류가 줄어드는가? |

기존 지표만으로 팀 수용 상태 보존이 입증되는 것은 아니다. **지표 개선의 원인과 우리 문제가 공유하는 메커니즘을 먼저 설명하고**, 인계 사례에서 별도로 확인한다. 전체 정확도 향상만 보고 사후에 어떤 협업 문제든 해결한다고 연결하지 않는다. [GroupMemBench §4.1](https://arxiv.org/html/2605.14498), [MemTX §4](https://arxiv.org/html/2607.23929).

## 외부 방법 선정 근거

| 후보 | 확인한 근거 | 이 연구에서 비교할 부분 | 우선순위와 한계 |
| --- | --- | --- | --- |
| **MemTX** | 관측 기록과 행동 가능한 믿음의 커밋을 분리하고, 충돌·유효성·의존성·철회 처리를 둠. 공식 코드와 공통 MemoryManager 인터페이스 확인 | 검증되지 않은 주장 재사용, 정정 후 파생 기록, 상태 전이 | **행동 성공·정정 영향을 평가할 경로.** 인간의 개인 확인/팀 수용이나 조건부 자연어 함의와 원래 프로토콜의 commit은 별개 |
| **Hindsight** | ACL 2026 System Demonstrations 논문과 MIT 공개 구현 확인. GroupMemBench 원 논문에서 평가한 메모리 시스템 중 평균 정확도 최고 | 공개 QA benchmark의 지식 업데이트·화자별 상태·시간 추론을 개선 | **기존 평가 체계를 출발점으로 삼을 첫 후보.** 논문과 현재 코드의 표현 차이를 고정해야 함 |
| **EGMemory** | 다자 대화의 원본 근거, 활성 상태, 버전, propose–verify–commit 및 반복 탐색을 결합 | 근거 보존과 상태 갱신을 이미 수행하는 방법의 추가 효과 | **가까운 방법으로 추적.** 원고의 코드 공개 예고를 확인했으며 공식 실행 구현은 확보하지 못함 |

MemTX의 기능과 적용 범위는 [논문 §3–4](https://arxiv.org/html/2607.23929), Hindsight의 출판·구조·공개 구현은 [ACL 공식 페이지](https://aclanthology.org/2026.acl-demo.27/)와 [공식 저장소](https://github.com/vectorize-io/hindsight), EGMemory의 방법과 공개 예고는 [저자 원고](https://arxiv.org/html/2609.23465)에 근거한다. 표의 우선순위는 이번 검토의 판단이다.

### MemTX를 우리 인계 시나리오에 적용할 때

확인한 코드에는 `begin_tx`, `stage_write`, `validate_and_commit`, `retrieve`, 철회·파생 기록 처리가 있다. 다만 evidence 검사는 source authority와 writer confidence 임계값을 사용하고, 충돌 검사는 entity/attribute 슬롯과 시점·권한을 다룬다. 이 자체가 원문에 대한 자연어 함의 검증이나 인간 팀의 합의 판정은 아니다. [공통 인터페이스](https://github.com/lxy1134/MEMTX_/blob/4e1124ccd5fd384857463020e3497aa73ec93be6/src/memory_manager.py), [evidence 검사](https://github.com/lxy1134/MEMTX_/blob/4e1124ccd5fd384857463020e3497aa73ec93be6/src/memtx/memtx_manager.py#L493), [충돌 검사](https://github.com/lxy1134/MEMTX_/blob/4e1124ccd5fd384857463020e3497aa73ec93be6/src/memtx/conflict_detector.py).

따라서 `committed = 팀이 사실로 승인함`으로 매핑하면 안 된다. 원래 commit 의미를 유지하고 개인 확인·팀 수용 이벤트를 입력 메타데이터로 함께 전달한 뒤, 공통 reader가 인계 판단을 출력하게 한다. 추출기는 정답을 보지 않고 슬롯·출처·조건·의존성을 만든다. authority/confidence 값을 정답에 맞춰 설정하지 않는다.

원래 검증·철회 구조를 유지하는 **MemTX adapted**와, 팀 수용 검사 등을 추가한 **MemTX + handoff rules**를 분리한다. 후자는 보강 비교이며 원 방법의 재현으로 부르지 않는다. 어떤 공통 어댑터가 의미 판단을 추가했는지 모든 방법에서 공개한다.

### Hindsight를 실제로 비교할 때

GroupMemBench 원 논문의 Table 2는 Hindsight **46.01%**, BM25 **43.22%**, HippoRAG **39.72%**, A-Mem **35.10%**, Mem0 **25.73%**를 보고한다. 이 표에서 Hindsight는 가장 높은 평균 정확도를 보였지만 update 항목은 **17.76%**로 전체 최고가 아니었다. 저자 실험의 QA 결과이며 우리 인계 과제의 측정값이 아니다. [GroupMemBench Table 2와 §4.1](https://arxiv.org/html/2605.14498).

ACL 논문은 world/experience/observation/opinion 네트워크를 설명하지만, 확인한 현재 코드의 `ExtractedFact.fact_type`은 world/experience/observation을 적고 있다. 현재 retain 문서의 world/experience 구분은 **누구의 관점·행동인가**를 중심으로 한다. `world` 라벨을 ‘원자료로 검증된 사실’의 정답으로 해석하지 않는다. [현재 타입](https://github.com/vectorize-io/hindsight/blob/a9eeed77f9bce99d8f97d39a30d3281747300824/hindsight-api-slim/hindsight_api/engine/retain/types.py#L323), [retain 문서](https://github.com/vectorize-io/hindsight/blob/a9eeed77f9bce99d8f97d39a30d3281747300824/hindsight-docs/docs/developer/retain.md).

화자·시점·출처·승인 메시지를 빠뜨리지 않고 retain 입력에 넣는다. 기억을 구축한 뒤 recall 결과를 공통 reader에 제공하는 비교를 기본으로 한다. 자체 reflect를 사용하는 조건은 별도 기록하고 모델 호출·토큰 예산을 맞춰 비교한다. 기본 설정만 실행해서 약한 비교 상대를 만들지 않도록 개발 세트에서 추출·보존 설정을 선택한 뒤 동결한다.

### EGMemory 수치의 해석

EGMemory 원고는 GroupMemBench **68.2%**를 보고하지만, qwen3.7-max 답변 모델과 Kimi-K3 judge 등 원 논문과 다른 설정을 사용한다. **이 수치와 Hindsight의 46.01%를 직접 비교해 최신 순위를 만들 수 없다.** 원고 자체 비교표에는 Hindsight가 포함되지 않는다. 공개 코드가 확보되면 같은 조건에서 비교하고, 그 전 구현은 `EGMemory-inspired reimplementation`으로 명시한다. [원고 §4.2, Table 1, 코드 공개 예고](https://arxiv.org/html/2609.23465).

## 우리 인계 시나리오의 보조 비교 세트

아래 비교는 기존 benchmark의 주 실험을 대체하지 않는다. 공개 benchmark에서 개선을 검증한 방법이 인계 시나리오에서도 유효한지 확인하고, 단순한 표나 지시문의 효과와 구분하기 위한 보조 실험이다.

| ID | 방법 | 강하게 만드는 설정 | 답하려는 질문 |
| --- | --- | --- | --- |
| B0 | **전체 원문 + 강한 프롬프트** | 모든 기록·승인·정정 이벤트, 출처 인용, 상태 구분, 개발 세트에서 선택한 예시·지시문 | 좋은 원문 접근과 지시만으로 충분한가? |
| B1 | **동일 필드 구조화 표 + 검증** | 주장·버전·화자·원문·조건·검토 이벤트를 제공. 초안 후 원문 대조 검증. 제안 방법과 의미 판단 호출 예산 비교 | 표와 검증 이상의 효과가 있는가? |
| B2 | **Hindsight + 공통 reader** | 같은 원자료를 retain, 관련 기억 recall, 같은 최종 출력 형식 | 기존 강한 메모리 시스템보다 인계 상태를 잘 보존하는가? |
| B3 | **MemTX adapted + 공통 reader** | 원 검증·커밋·철회 프로토콜 유지, 팀 수용 이벤트 별도 보존 | 기존 상태 관리 프로토콜 이상의 효과가 있는가? |
| T | **제안 인계 개입** | 같은 입력·필드·reader로 인계 정책의 차이를 평가 | 추가 개입이 오류와 비용에 어떤 영향을 주는가? |

이 보조 비교의 핵심 통제는 **B1**이다. 추가로 B1에 ‘같은 주장 버전의 명시적 수용 이벤트가 있어야 팀 수용으로 출력’, ‘철회된 근거를 그대로 재사용하지 않기’ 같은 최소 결정적 규칙을 넣어 비교한다. 이 작은 규칙으로 충분하다면 해당 시나리오에서 복잡한 상태 엔진의 추가 가치를 주장할 근거가 약해진다. 사실의 타당성과 팀의 수용은 계속 별도로 판단한다.

첫 파일럿은 모든 원문이 모델 컨텍스트에 들어가는 짧은 자료로 한다. 긴 자료에서는 **BM25**와 **BM25 + dense 검색 + reranker**, 검색 후 원문 검증을 추가한다. hybrid가 항상 BM25보다 강하다고 가정하지 말고 둘 다 개발 세트에서 확인한다. 검색으로 출처·조건·승인·정정 메시지가 함께 회수되는지도 기록한다.

## 데이터와 공정한 비교

**선정한 baseline의 기존 benchmark와 지표를 주 평가로 사용하고, 별도 인계 자료로 적용 효과를 확인한다.** GroupMemBench는 화자별 상태·업데이트·시간·거절을 다루지만, 우리의 관측/AI 해석/개인 확인/팀 수용 구분을 그대로 정답으로 제공하는 자료는 아니다. GateMem은 접근 통제와 삭제 이후 기억 문제를 다루므로 이 축을 주제로 선택할 때 별도 후보가 된다. [GroupMemBench](https://arxiv.org/html/2605.14498), [GateMem 논문](https://arxiv.org/abs/2606.18829).

공식 GroupMemBench 저장소에는 질문 파일과 BM25/dense 실행 경로가 있다. README는 Finance/Technology와 Healthcare/Manufacturing의 질문 필터링 상태가 다르다고 적는다. 공개 파일과 논문의 실험 분할이 동일하다고 가정하지 않고 데이터 버전·문항 수·분할을 확인한다. Hindsight 실행 코드가 이 benchmark 저장소에 함께 있다고 가정하지 않는다. [확인한 README](https://github.com/UCSB-NLP-Chang/GroupMemBench/blob/e2682e01ff490acfe4fac2940159dce60307dfc9/README.md).

인계 보조 파일럿 규모는 **약 30개**를 제안한다. ML, 소프트웨어 문제 분석, 문헌 종합에서 승인 유무·조건 일치·근거 정정 중 하나만 바꾼 사례 쌍과 정상 재사용 사례를 포함한다. 이는 적용 효과 확인과 라벨 지침 보완용이며 기존 benchmark를 대체하거나 최종 효과를 통계적으로 입증하는 규모가 아니다. 사례 쌍은 같은 분할에 두고 독립 표본처럼 세지 않는다.

비교 조건은 다음과 같이 고정한다.

- 원자료, 시점 t까지의 이벤트, 최종 reader, 출력 schema, 최대 컨텍스트, 생성 한도와 재시도 정책을 기록한다. 실제 사용 토큰·호출·시간도 보고한다.
- **공통 추출 조건**에서는 같은 추출 결과를 모든 방법에 제공하고 상태 처리 차이를 본다. **전체 파이프라인 조건**에서는 각 시스템의 추출 오류까지 포함한다. 정답 필드를 한쪽에만 주지 않는다.
- 원문 추가 질의, 인간 확인, 더 많은 verifier 호출을 제안 방법이 받으면 baseline에도 같은 기회를 주거나 별도 예산 조건으로 보고한다.
- 프롬프트·설정은 개발 자료에서 선택한다. 보류 자료를 연 뒤 실패에 맞춰 baseline이나 정답을 수정하지 않는다. 실제 기록에 없던 승인·근거는 생성하지 않는다.
- 공통 JSON 판정뿐 아니라 최종 인계 문장도 채점한다. JSON은 ‘개인 확인’인데 본문이 ‘팀 검증 완료’라고 쓰면 출력 오류다.

인계 보조 평가에서는 근거 상승·합의 상승·범위 확장 오류율을 본다. 정상 정보의 **유효 재사용률**, 불필요한 확인 요청, 원문 검색 성공, 비용·지연을 함께 본다. 모든 항목을 보류하는 방법이 유리해지지 않도록 정상 사례를 포함한다. 작은 표본의 차이를 확정적 개선으로 해석하지 않고 쌍별 결과·실패 사례를 먼저 보고한다.

## 다음 미팅의 산출물

1. baseline·benchmark·주 지표를 한 경로로 선정한 이유와 재현 범위를 설명한다.
2. 기존 평가 코드로 얻은 baseline 결과와 비용, 원 논문 결과와의 설정 차이를 가져간다.
3. 우리 문제와 연결되는 세부 항목의 실패를 분석하고, 변경할 메커니즘과 개선 가설을 제시한다.
4. 가능하면 같은 보류 자료의 정량 비교를 가져간다. 이후 협업 인계 사례에서 그 개선의 적용 효과를 확인한다.

첫 실행은 Hindsight와 GroupMemBench의 데이터·평가 코드·동일 모델 연결 가능성을 확인하는 것으로 권고한다. MemTX 경로가 연구 목표에 더 적합하다고 판단되면 원 suite의 task success와 downstream harm을 재현하는 경로로 전환한다. 어느 경로든 baseline 재현 → 실패 분석 → 방법 개선 → 같은 지표의 정량 비교 → 우리 시나리오 검증 순서를 유지한다.

## 이번 확인 범위와 버전

| 저장소 | GitHub commit 응답에서 확인한 SHA | 확인한 부분 |
| --- | --- | --- |
| lxy1134/MEMTX_ | `4e1124ccd5fd384857463020e3497aa73ec93be6` | README, 전체 경로 목록, schema, MemoryManager, MemTX manager, conflict detector |
| vectorize-io/hindsight | `a9eeed77f9bce99d8f97d39a30d3281747300824` | 전체 경로 목록, README, retain 문서, ExtractedFact 타입 |
| UCSB-NLP-Chang/GroupMemBench | `e2682e01ff490acfe4fac2940159dce60307dfc9` | 전체 경로 목록, README, 질문·RAG 실행 경로 존재 |

GitHub connector를 통해 읽었으며 해당 코드를 설치하거나 실행하지 않았다. 원 논문 성능을 재현했다고 주장하지 않는다. 모델·데이터·구현 버전을 고정한 실제 비교 이후에만 ‘우리 과제에서 강한 baseline’이나 ‘추가 효과’를 말할 수 있다.
