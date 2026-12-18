# 자동 팀 지식 구축·갱신 연구: 문제 정의, 메트릭, 데이터셋 조사

확인일: 2026-10-17. 이전 「강한 baseline 찾기」 대화, 2026-10-16 교수 미팅, 논문 원문, 공식 저장소·데이터 카드 및 일부 실제 파일을 확인했다. **모델 추론·학습·성능 재현은 수행하지 않았다.** 아래 추천과 추가 평가 설계는 연구 제안이다.

## 1. 지금의 프로젝트를 어떻게 정의할 것인가

> **여러 사용자의 작업 기록에서 정보를 자동으로 추출하고, 정보의 주체·적용 조건·시간·근거를 보존하며 공유 지식으로 통합·갱신하여, 후속 사용자의 질문과 작업에 정확히 재사용하는 메모리 시스템을 연구한다.**

작업명으로는 **다인 기록의 조건·출처 보존형 지식 통합 및 갱신**이 적합하다. 영어로는 *condition- and provenance-aware multi-user memory consolidation and updating*이라고 설명할 수 있다. 이는 이번 조사에서 제안하는 문제 표현이며 확립된 벤치마크 명칭은 아니다.

이전 대화의 최신 범위를 반영한다. 사용자–AI 쌍은 한 사용자의 작업 기록으로 취급할 수 있고, 중심 연구 대상은 Writer와 구조화된 공유 기억이다. 사람의 검토·승인 절차를 필수 단계로 놓는 문제 정의는 현재 목표보다 좁거나 다른 방향이다. 최신 미팅 페이지에는 피드백으로 “메트릭, 데이터셋”이 기록되어 있다. [교수 미팅](https://www.notion.so/3fb95aaac3c58095999fff8e0aa1f95f)

평가할 변환은 다음과 같다.

`시점 t까지의 사용자별 기록 → 추출·연결·갱신 → 공유 기억 M_t → 질문에 필요한 근거 → 답변/행동`

핵심 능력은 네 가지다.

| 능력 | 성공 조건 | 대표 실패 |
|---|---|---|
| 추출·귀속 | 주장, 대상 인물, 원문 근거가 맞음 | A가 전한 B의 의견을 A의 의견으로 저장 |
| 통합·범위 보존 | 여러 기록을 연결하면서 개인·집단, 조건이 다른 정보를 구분 | 개인 선호를 팀 결정으로 바꿈; 다른 실험 조건의 수치를 합침 |
| 갱신·이력 유지 | 같은 대상·조건의 정정을 반영하고 관련 없는 유효 정보는 보존 | 정정된 옛 값을 계속 사용; 조건이 다른 결과를 최신값으로 덮어씀 |
| 재사용 | 적절한 시점과 조건의 여러 근거로 답함 | 필요한 근거 일부를 놓침; 자료가 없는데 답을 만듦 |

**주 RQ 제안:** 동일한 기록·답변 모델·검색 예산에서, 조건과 출처를 고려하는 Writer/기억 구조가 다인 정보 통합 및 갱신 질문의 정확도를 높이는가? 그 개선이 실제 기억의 추출·갱신 오류 감소로 설명되는가?

예를 들어 “A는 무작위 분할에서 모델 X가 우수하다고 보고했다”와 “B는 시간순 분할에서 모델 Y가 우수하다고 보고했다”는 함께 보존해야 한다. 반면 “A의 동일 실험에서 계산 오류를 수정했다”는 기존 결과를 정정해야 한다. 단순히 마지막 문장을 택하는 능력만으로는 이 연구 목표를 충족하지 못한다. 이 예시는 설명용이며 데이터셋에서 발견한 실제 오류 사례가 아니다.

## 2. 추천 구성

**하나만 고르면 GroupMemBench. 최소 연구 구성은 GroupMemBench + HaluMem-Medium. 장기 협업 기록에 대한 외부 평가로 EverMemBench-Dynamic을 추가한다.** 개인·집단의 구분을 핵심 기여로 잡으면 SocialMemBench를 주요 평가에 올린다.

선정 기준은 학회 이름보다 ① 목표 능력과의 직접성 ② 실제 공개 데이터·평가기 ③ 학습과 평가의 분리 가능성 ④ 실행 규모다.

| 데이터셋 | 우리 목표와 맞는 부분 | 기존 공식 지표 | 추천 역할·한계 |
|---|---|---|---|
| **GroupMemBench** | 여러 사람·채널의 정보 결합, 사용자에 맞는 해석, 최신 상태, 기권 | LLM judge 기반 QA Accuracy, 유형별 정확도, ingestion 비용·저장량 | **주 평가 1순위.** 조건별 실험 결과의 병존과 정정 관계에 대한 직접 상태 라벨은 부족 |
| **HaluMem** | 기억 추출, 잘못 저장한 정보, 갱신 누락·오류를 단계별 측정 | Memory Recall/Accuracy/F1, FMR, Updating Accuracy/Hallucination/Omission, QA 지표 | **Writer 진단 1순위.** 단일 사용자 중심이므로 팀 지식 통합 전체를 입증하지 못함 |
| **EverMemBench-Dynamic** | 여러 프로젝트·그룹·인물의 장기 협업, 다중 근거, 제약과 갱신 적용 | 단답형 의미 정답 판정 + 객관식 일치 정확도, 3영역·9세부유형 | **장기 협업 외부 평가.** 전체 로그 구축 비용이 큼 |
| **SocialMemBench** | 개인 선호와 집단 결정, 반대 의견, 발언 귀속, 규범 예외, 상태 변화 | 객관식 정확도 + 서술형 0–1 rubric, Mean^Q/Mean^N | **개인·집단 범위 진단에 가장 직접적.** 친목 집단 설정이며 원 평가 코드 접근은 미확인 |
| **QMSum** | 실제 다인 회의에서 질문에 필요한 내용을 찾아 통합 | ROUGE 계열 요약 평가; 근거 span 주석 제공 | **실제 대화 기반 학습·보조 검증.** 장기 UPDATE 행동 정답은 없음 |

출처: [GroupMemBench 논문](https://arxiv.org/html/2605.14498), [HaluMem 논문](https://arxiv.org/html/2511.03506), [EverMemBench 논문](https://arxiv.org/html/2602.01313), [SocialMemBench 논문](https://arxiv.org/html/2605.17789), [QMSum 논문](https://aclanthology.org/2021.naacl-main.472/).

이번 확인 범위에서는 **여러 독립 작업 기록을 조건별로 통합하고, 정정 여부를 판정한 뒤 후속 팀 작업의 성공까지 함께 평가하는 완전 일치 공개 데이터셋은 확보하지 못했다.** 그러나 위 데이터는 핵심 능력을 상당 부분 직접 평가한다. 전체를 새로 만드는 것보다 기존 평가와 작은 추가 진단 세트를 결합하는 편이 타당하다.

## 3. 주요 후보의 실제 공개 상태

### 3.1 GroupMemBench — 바로 시작할 주 평가

[논문](https://arxiv.org/html/2605.14498) · [공식 코드·데이터](https://github.com/UCSB-NLP-Chang/GroupMemBench)

기업 채널을 모사한 합성 대화다. 메시지에 작성자·역할·시간·답글 관계·주제가 있고, 질문에는 `asking_user_id`가 있어 같은 내용도 누구의 질문인지 고려해야 한다. 여섯 유형은 `multi_hop`, `knowledge_update`, `temporal`, `user_implicit`, `term_ambiguity`, `abstention`이다.

공개 commit `e2682e01ff490acfe4fac2940159dce60307dfc9`의 질문 파일 24개를 내려받아 직접 집계했다.

| 유형 | Finance | Technology | Healthcare | Manufacturing | 전체 |
|---|---:|---:|---:|---:|---:|
| Multi-hop | 48 | 41 | 48 | 45 | 182 |
| Knowledge update | 32 | 36 | 17 | 22 | 107 |
| Temporal | 45 | 37 | 37 | 43 | 162 |
| User implicit | 15 | 28 | 2 | 4 | 49 |
| Term ambiguity | 45 | 43 | 7 | 11 | 106 |
| Abstention | 29 | 28 | 34 | 48 | 139 |
| 합계 | 214 | 213 | 145 | 173 | **745** |

**Finance+Technology 427문항을 주 결과로 먼저 사용**하는 것을 권한다. 이 둘은 solvability filtering을 통과했고 공식 기본 sweep도 이 범위를 사용한다. Healthcare·Manufacturing은 미필터링 생성본이다. SpeakerMem-R1의 745문항 결과와 비교하려면 전체 745문항 결과를 별도 표로 내야 한다. 427문항 성능과 745문항 성능을 같은 조건으로 비교하면 안 된다. [공개판 설명](https://github.com/UCSB-NLP-Chang/GroupMemBench/blob/e2682e01ff490acfe4fac2940159dce60307dfc9/README.md)

논문은 GPT-5 judge의 의미 정답 판정을 사용한다. 공개 집계 코드는 유형별 정확도와 `총 정답 수 / 총 문항 수`의 overall을 출력한다. 여섯 유형의 단순 평균은 별도 macro 지표로 표시해야 한다. [집계 코드](https://github.com/UCSB-NLP-Chang/GroupMemBench/blob/e2682e01ff490acfe4fac2940159dce60307dfc9/task_synthesis/summarize_typed_eval.py)

우리 핵심 결과는 전체 정확도와 함께 **knowledge_update, multi_hop, user_implicit, temporal**을 반드시 분리한다. 다만 파일에 정답은 있어도 문항마다 완전한 근거 메시지 ID 집합이 제공되는 형태는 아니므로, 근거 검색 Recall을 곧바로 계산할 수 있다고 가정하면 안 된다.

### 3.2 HaluMem — Writer를 직접 평가할 가장 유용한 보완재

[논문 §5](https://arxiv.org/html/2511.03506#S5) · [공식 코드](https://github.com/MemTensor/HaluMem) · [데이터](https://huggingface.co/datasets/IAAR-Shanghai/HaluMem)

개별 사용자와 AI의 장기 대화에 세션별 memory point, 갱신 여부, 이전 기억, 중요도, QA가 붙어 있다. 저자 공개 통계는 Medium/Long 각각 20사용자, 14,948 memory points, 3,467 QA다. 두 버전은 같은 사용자·기억/QA 내용을 바탕으로 문맥 길이를 달리하므로 **Medium을 학습하고 Long을 독립 테스트로 쓰지 않는다.**

실제 Medium 첫 사용자 JSON을 읽었고, `memory_content`, `memory_type`, `is_update`, `original_memories`, `importance`, `memory_source`를 확인했다. 이 샘플의 `is_update`는 JSON boolean이 아니라 `"True"`/`"False"` 문자열이다. 변환 시 `bool("False")` 같은 처리는 오류를 만든다. 전체 데이터 파일의 전수 검증은 하지 않았다.

기존 지표를 유지하면 “QA가 올랐다” 외에 “추출 누락이 줄었다”, “갱신을 놓치는 비율이 줄었다”를 설명할 수 있다. **FMR(False Memory Resistance)**은 AI가 언급했지만 사용자가 확인하지 않은 방해 정보를 기억으로 저장하지 않는지를 측정한다. 우리 문제의 일부와 맞지만 팀의 검토·합의 전체를 측정하는 지표는 아니다. [평가 정의](https://arxiv.org/html/2511.03506#S5)

한계도 있다. 공식 갱신 검사는 해당 기억을 검색하여 판단하므로 검색 누락이 Writer 오류처럼 보일 수 있다. 개선 원인을 분석할 때 전체 저장 상태를 이용한 별도 진단과 비교한다. 공식 점수는 원 프로토콜 그대로 보고한다.

데이터 카드와 저장소는 **CC BY-NC-ND 4.0**을 표시한다. 우선 공식 평가에 활용하고, 가공 학습셋·변형 데이터의 재배포는 이 조건을 별도로 확인해야 한다. 공개되어 있다는 사실과 제한 없는 가공·재배포는 같은 뜻이 아니다. [데이터 카드](https://huggingface.co/datasets/IAAR-Shanghai/HaluMem)

### 3.3 EverMemBench-Dynamic — 실제 협업에 가까운 장기 평가

[논문](https://arxiv.org/html/2602.01313) · [공식 코드](https://github.com/EverMind-AI/EverMemBench) · [데이터](https://huggingface.co/datasets/EverMind-AI/EverMemBench-Dynamic)

KDD 2026 논문으로 안내된 합성 조직 대화 벤치마크다. 5프로젝트, 15하위 그룹, 170인물, 51,023턴, 약 422만 토큰, 2,400문항을 보고한다. 질문의 근거가 `R`에 날짜·그룹·메시지 인덱스로 제공되어 **근거 검색과 최종 답변을 나누어 진단하기 좋다.**

HF revision `a6b210a32248e841967b7b64a64281d2ff3f669d`의 `01/qa_01.json`부터 `05/qa_05.json`까지 직접 집계한 결과는 다음과 같다.

| 영역 | 세부 유형과 문항 수 | 우리 연구의 활용 |
|---|---|---|
| Fine-Grained Recall | Single 213, Multi 249, Temporal 300 | 여러 기록 연결·시간과 인물 귀속 |
| Memory Awareness | Constraint 402, Proactivity 427, Updating 268 | 조건 적용·새 상태 반영 |
| Profile Understanding | Style 176, Skill 169, Role 196 | 인물 프로필의 보조 평가 |

**서술형 762 + 객관식 1,638 = 2,400문항**이고 모두 `R`이 있다. 원 평가기는 서술형을 의미 정답 판정으로, 객관식을 선택지 일치로 평가한다. 모든 문항을 동일한 자유형 QA로 바꾸면 새로운 평가 설정이 된다. [공식 평가기](https://github.com/EverMind-AI/EverMemBench/blob/e10b3d52f0e4cfc5c124ad406b5d95c59c73738b/eval/src/core/evaluator.py)

공개 데이터 안에는 구형 `dataset/004/qa_004.json` 등도 남아 있다. 실제 확인한 구형 004 파일은 **626문항**이며 현재 `01/qa_01.json`은 **488문항**이다. 이를 섞으면 대상·문항 수·분류가 달라진다. 최신 HF 구성 `dialogues/qars/profiles`, 다섯 topic `01–05`, revision을 함께 고정한다.

`R`은 단일 정답 문장만이 아니라 주변 맥락까지 포함할 수 있다. 따라서 모든 `R` 메시지의 회수를 “정답에 꼭 필요한 최소 근거 회수”와 동일시하지 않는다. 사람이 확인한 최소 충분 근거 집합을 별도로 만들면 더 엄격한 진단이 가능하다. [근거 필드 설명](https://huggingface.co/datasets/EverMind-AI/EverMemBench-Dynamic)

HF의 split 이름은 `train`이지만 이 2,400문항은 벤치마크 평가 문항이다. **이름만 보고 Writer 학습에 넣지 않는다.** 데이터 카드는 Apache-2.0을 표시한다.

### 3.4 SocialMemBench — 개인 입장과 집단 상태의 구분

[논문](https://arxiv.org/html/2605.17789) · [데이터](https://huggingface.co/datasets/anon4data/socialmembench) · [원 코드 안내](https://anonymous.4open.science/r/SocialMemBench/)

43개 사회적 네트워크, 430인물, 7,355턴, 1,031 QA의 합성 데이터다. 그룹 결정과 반대 의견, 발언 귀속, 개인 예외, 관계 변화, 과거·현재 선호를 다룬다. **“한 사람의 의견을 집단 전체로 일반화하지 않는가?”를 평가하려면 가장 직접적이다.** 업무 현장 대신 친구·가족·관심사 집단이라는 도메인 차이는 남는다.

공식 평가는 객관식(Q2/Q4/Q6)의 선택지 일치와 서술형의 0–1 부분점수를 결합한다. 서술형에서 잘못된 인물 귀속은 최대 0.3점이며, Q8은 과거 상태·새 상태·변화 계기를 나누어 평가한다. Mean^Q는 문항 가중, Mean^N은 네트워크 가중 평균이다. **SpeakerMem의 binary accuracy 69.16%와 원 논문의 Mean^Q 수치는 같은 지표가 아니다.** [원 채점 규칙](https://arxiv.org/html/2605.17789#A3.SS3)

이번에는 HF API를 통해 네 구성의 공개 파일과 CC BY 4.0 표시를 확인했고 QA Parquet 파일도 다운로드했다. Parquet 내용의 전수 파싱은 하지 않았다. 익명 코드 사이트는 웹 도구로 열지 못했으므로 원 evaluator의 실행 가능성은 미확인이다. 데이터 접근 문제와 평가 코드 접근 문제는 구분한다.

### 3.5 QMSum — 공식 학습 분할이 있는 실제 다인 회의 자료

[NAACL 2021 논문](https://aclanthology.org/2021.naacl-main.472/) · [공식 데이터·코드](https://github.com/Yale-LILY/QMSum)

학술·제품·위원회 회의의 전사, 질문, 요약 답변, 관련 발언 구간을 제공한다. 실제 다인 대화를 사용하므로 합성 메모리 벤치마크의 도메인 편향을 보완할 수 있다.

공식 commit `83d7768c1f2b4dfeb091385d3dc7e239b8e5bb7e`의 ALL JSONL을 직접 집계했다.

| 분할 | 회의 수 | 질문–요약 쌍 |
|---|---:|---:|
| Train | 162 | 1,257 |
| Validation | 35 | 272 |
| Test | 35 | 281 |
| 전체 | 232 | 1,810 |

논문 초록의 1,808과 현재 공개 파일의 1,810은 다르므로 실험에서는 사용한 commit의 수치를 기록한다. `specific_query_list`에 `relevant_text_span`이 있음을 확인했다.

그대로 학습할 수 있는 것은 **관련 발언 추출·질의 기반 통합 요약**이다. ADD/UPDATE/NOOP, 충돌 관계, 조건별 유효성은 추가 주석이나 teacher 생성이 필요하다. 이런 변환 결과는 원 데이터의 정답 라벨이라고 부르지 않는다. ROUGE 향상만으로 정확한 팀 지식 갱신을 입증할 수도 없다.

## 4. 함께 검토한 보조 후보

| 후보 | 기존 지표·용도 | 주 평가로 우선하지 않는 이유 |
|---|---|---|
| [LongMemEval](https://github.com/xiaowu0162/LongMemEval) | 500 QA, 추출·세션 간 추론·시간·갱신·기권; QA 및 turn/session 근거 검색 평가 | 사용자–assistant 개인 기억 중심. **외부 일반화 평가**로 적합. 현재 공식 README는 `longmemeval-cleaned`를 권장 |
| [MemoryAgentBench / FactConsolidation](https://arxiv.org/html/2507.05257) | 기존 사실과 뒤의 반사실 정정을 입력; SH/MH QA의 Substring Exact Match | 갱신 전파 스트레스 테스트에는 적합하나 “뒤의 정정 사실 우선”이 명시된 설정. 다른 조건의 결과 병존과 인간 팀의 의견 차이는 별개 |
| [Mem2ActBench](https://aclanthology.org/2026.acl-long.370/) | 기억으로 도구 인자를 복원; parameter F1, BLEU-1, Tool Accuracy | QA에서 행동으로 확장할 때 유용. 주 실험은 정답 도구를 주어 인자 복원을 평가하므로 자율 도구 선택·팀 작업 성공으로 확대 해석하면 안 됨 |
| [CoMem-Benchmark-2026](https://huggingface.co/datasets/paper-anon-2026/CoMem-Benchmark-2026) | 시점별 QA, Forgetting Measure, Forward Transfer, All-Correct Ratio | 선호 진화와 TV 대사 기반 인물 추적. 데이터 카드가 학습용으로 검증하지 않았음을 명시. 장기 일관성의 보조 진단 |
| [GateMem](https://rzhub.github.io/GateMem/project.html) | 유용성 U, 접근 위반 A, 삭제 후 노출 F, MGS=U(1−A)(1−F) | 다중 사용자 공유 기억이지만 주 문제는 권한·삭제 준수. 현재 목표인 자동 지식 통합 품질을 대신하는 주 지표로 쓰지 않음 |

LoCoMo와 일반 요약·문서 QA는 범용 메모리·검색 통제로는 쓸 수 있지만 위의 다인 벤치마크보다 직접성이 낮다. 벤치마크 개수를 늘리기보다 한 주 평가와 하나의 원인 진단에서 반복되는 실패를 찾는 것을 우선한다.

## 5. 무엇을 메트릭으로 삼을 것인가

### 5.1 기존 지표를 그대로 쓰는 핵심 결과

| 연구 주장 | 지표 | 데이터·해석 |
|---|---|---|
| 여러 사람의 기록을 더 정확하게 재사용 | **QA Accuracy**, 전체 및 유형별 | GroupMemBench; EverMemBench. 최종 효용의 주 지표 |
| 필요한 내용을 빠뜨리지 않고 정확히 기억 | **Memory Recall, Memory Accuracy, Memory Extraction F1** | HaluMem. F1은 공식 정의의 Target Memory Precision과 Recall로 계산하며, 전체 출력 precision과 동일하지 않음 |
| 정정을 제대로 반영 | **Memory Updating Accuracy**, Hallucination/Omission Rate | HaluMem. 세 비율을 함께 보고하여 아무것도 갱신하지 않는 방법의 낮은 오류율을 성능으로 착각하지 않음 |
| 사람·팀 범위를 유지 | **SocialMemBench Q2/Q4/Q6/Q8 점수**, Mean^Q/Mean^N | 집단 결정·귀속·예외·시간 변화. binary와 partial score를 분리 |
| 근거 부족에서 추측을 줄임 | **Abstention 유형 정확도** + 답 가능한 문항의 정답률 | GroupMemBench/LongMemEval. 기권 비율만 높이는 것을 개선으로 보지 않음 |
| 비용 대비 유용 | 구축 비용, 질문당 비용·토큰·지연, 저장량 | 구축과 질의·judge 비용을 분리. 전체 비용 범위를 동일하게 기록 |

정의 예:

\[
\mathrm{QA\ Accuracy}=\frac{\#\text{정답 문항}}{\#\text{평가 문항}},\qquad
\mathrm{Update\ Accuracy}=\frac{\#\text{올바른 갱신}}{\#\text{정답 갱신 대상}}.
\]

HaluMem의 갱신 Hallucination/Omission도 같은 정답 갱신 대상 수를 분모로 삼는다. 추출 Accuracy와 Target Precision은 서로 다른 모집단을 보므로 공식 evaluator 정의를 유지한다. [HaluMem 지표](https://arxiv.org/html/2511.03506#S5)

**처음 제출할 결과 표는 QA Accuracy와 Updating Accuracy를 중심으로 잡고, 추출 품질·유형별 정확도·비용으로 해석을 보완**하는 것이 명확하다. 서로 다른 벤치마크 점수를 임의로 평균해 하나의 팀 지식 점수로 만들지 않는다.

### 5.2 기존 주석으로 추가 계산할 수 있는 진단

다음은 해당 논문의 원 대표 점수와 구분해서 보고할 **추가 분석 제안**이다.

- **Evidence Recall@budget:** 같은 검색 토큰 예산에서 정답 근거 중 얼마나 회수했는지. EverMemBench의 `R`, LongMemEval의 `answer_session_ids`, QMSum의 근거 span을 사용할 수 있다.
- **Complete Evidence Retrieval Rate:** 여러 근거가 필요한 질문에서 정해 둔 근거 집합을 모두 회수한 질문의 비율. 일부 근거만 찾고도 Recall이 높아지는 현상을 분리한다.
- **근거 일치율:** 답변이 인용한 문장·발언이 실제 주장을 지지하는지. 근거 ID 일치와 의미적 지지는 별개이며, gold 근거 밖의 유효한 인용을 자동으로 오답 처리하지 않도록 사람이 표본 검토한다.

검색 점수와 최종 QA를 함께 보면 “Writer가 잘못 저장했는지, 검색이 빠뜨렸는지, 답변 모델이 잘못 추론했는지”를 분리하기 쉽다. Oracle evidence는 진단용으로만 사용하고, 평가 정답·근거 라벨을 실제 메모리 구축 입력에 넣지 않는다.

### 5.3 우리의 좁은 기여를 주장하려면 추가 라벨이 필요한 부분

**‘다른 조건이면 병존, 같은 조건의 정정이면 갱신’**을 핵심 기여로 잡는 경우, 기존 QA 점수만으로는 부족하다. 소규모 별도 진단 데이터에 다음 의미 관계를 주석하는 것을 권한다.

| 새 기록과 기존 기록의 관계 | 기대되는 최종 기억 |
|---|---|
| 같은 근거의 반복·요약 | 동일 근거로 연결; 독립된 추가 증거로 부풀리지 않음 |
| 독립된 보강 근거 | 별도 출처를 보존하며 연결 |
| 다른 사용자·조건의 결과 | 두 결과와 각 적용 범위를 함께 유지 |
| 같은 대상·조건의 명시적 정정 | 현재 상태를 고치고 이전 상태·정정 관계를 보존 |
| 해결되지 않은 모순 | 임의의 한쪽을 사실로 확정하지 않고 충돌을 유지 |

이 관계 판정의 **Macro-F1**, 정정 후 옛 결론을 쓰는 **stale-state error rate**, 변경과 무관한 기존 유효 정보의 **보존율**을 추가할 수 있다. 모두 **이번 연구에서 정의할 지표**이며 공개 데이터에 완전한 라벨이 이미 있다고 주장하지 않는다. 같은 최종 의미 상태를 만드는 다른 내부 행동 순서는 허용해야 하므로, ADD/UPDATE 명령열의 exact match만으로 시스템을 평가하지 않는다.

초기에는 사람 2명이 근거·조건·정정 여부를 독립 주석하고 불일치를 합의하는 작은 파일럿으로, 실제 baseline 실패가 있는지 먼저 확인한다. 실패가 재현되지 않으면 이 문제를 연구 기여로 고정하지 않는다.

## 6. 학습용 데이터는 별도로 선택해야 한다

### 6.1 가장 직접적인 시작점: SpeakerMem-R1의 Writer trajectory

[저장소 학습 설명](https://github.com/2022hpsk/SpeakerMemR1#writer-training) · [학습 파일](https://github.com/2022hpsk/SpeakerMemR1/tree/e54f2fc8095d9f153a8bef34214e55dbaf5fb322/code/writer_training)

실제 trajectory JSON 15개를 받아 `transitions/actions`를 집계했다.

| 항목 | 직접 집계 결과 |
|---|---:|
| trajectory 단위 | 15 = SocialMem 네트워크 10 + 수동 사례 5 |
| Writer segment | 73 |
| terminal QA | 89 |
| supervised action | 452 |
| ADD / UPDATE / NOOP | **430 / 20 / 2** |

각 transition에는 새 메시지, 이전 상태, 행동, 이후 상태가 있어 Writer SFT 형식을 연구하기에 가장 가깝다. 네트워크 10개의 학습 manifest와 평가 manifest가 겹치지 않음도 확인했다. 별도 held-out은 10네트워크·305질문으로 안내된다.

그러나 데이터가 작고 ADD에 편중된다. 특히 이번 목표의 조건 구분·정정·병존 판단을 충분히 학습시킬 근거는 없다. teacher로 생성한 proxy state와 수동 사례가 섞인 자료이며 독립된 인간 정답 상태 전체를 제공하는 데이터셋은 아니다. 공개 학습 recipe는 있지만 학습된 가중치·optimizer state는 없다.

**이 자료로 학습한 모델을 SocialMemBench 1,031문항 전체에서 테스트했다고 하면 학습 네트워크가 포함된다.** held-out 분할을 사용하고, GroupMemBench·EverMemBench를 외부 평가로 유지한다. 현재 공개 API Writer의 전체 벤치 결과와 학습된 소형 Writer의 held-out 결과도 구분한다.

### 6.2 학습 데이터 활용 우선순위

| 자료 | 바로 가능한 활용 | 추가 작업 |
|---|---|---|
| SpeakerMem trajectory | Writer SFT 입력·정답 형식, ADD/UPDATE/NOOP 학습 파일럿 | 희소 UPDATE/NOOP 및 조건별 병존 사례 보강 |
| QMSum 공식 Train | 관련 발언 추출·질의 기반 통합 요약 학습 | 주장 구조·갱신 행동 라벨은 별도 생성/검증 |
| 독립 생성 기록 | 조건·근거·정정 관계가 통제된 Writer 학습 | 평가와 다른 인물·템플릿·사건을 쓰고 사람 표본 검증 |
| HaluMem | 우선 공식 operation-level 평가 | 학습 전용 재분할을 한다면 사용자 단위 분리와 이용 조건 검토 필요 |
| GroupMem/EverMem/SocialMem 공개 QA | 학습과 분리한 평가 | `train`이라는 배포 split 이름을 학습 승인·독립 train split로 해석하지 않음 |

**Writer 개선이 반드시 파라미터 학습을 뜻하지는 않는다.** 먼저 동일 LLM의 프롬프트·표현·갱신 절차를 바꾸어 반복되는 실패를 줄이는지 확인할 수 있다. 이 경로라면 당장 필요한 것은 대규모 학습셋보다 타당한 평가셋이다. SFT/RL은 효과가 확인된 판단을 작은 Writer에 옮기는 다음 선택지다.

## 7. 권장 실험 순서와 공정 비교

1. **평가 계약 고정.** 입력은 시점 t까지의 원 대화와 동일한 작성자·시간·채널 정보로 제한한다. `answer`, `R`, planted challenge, gold memory state 등 평가용 주석은 모델 입력에서 제외한다.
2. **작은 전체 기록으로 연결 검증.** SocialMem의 비학습 네트워크나 HaluMem의 별도 사용자에서 세션 순서·저장·검색·채점이 연결되는지 확인한다. 큰 대화의 정답 주변 일부만 남긴 축약본을 본 평가로 쓰지 않는다.
3. **GroupMem 427문항 비교.** BM25, dense RAG, SpeakerMem의 공개 LLM Writer 설정, 제안 방법. 같은 답변 모델·judge·입력 metadata·검색 토큰 예산을 사용하고 전체/유형별 정확도를 기록한다. 745문항 설정은 별도 재현 표로 둔다.
4. **HaluMem-Medium으로 원인 진단.** 추출 recall/accuracy, update accuracy/omission, QA를 함께 측정한다. 단순 QA 향상을 Writer 개선으로 바로 결론내리지 않는다.
5. **EverMem 2,400문항 외부 평가.** 동일한 공식 질문 형태와 evaluator를 사용한다. Multi/Temporal/Constraint/Updating을 사전 지정한 핵심 하위 항목으로 보되 전체 점수도 보고한다.
6. **범위 구분이 기여라면 SocialMem 추가.** Q2/Q4/Q6/Q8과 원 Mean^Q/Mean^N을 사용한다. 새 binary 평가를 도입하면 원 rubric 결과와 분리한다.

검색 개수 k만 맞춰도 긴 요약 기억을 쓰는 방법이 더 많은 정보를 볼 수 있다. **답변기에 전달되는 실제 토큰 예산**을 맞추고, 추가 검색 ASK·재시도·judge 호출 비용을 기록한다. Writer만, 구조만, 둘을 함께 바꾼 ablation을 두어 기여를 분리한다.

오류 비교는 동일 문항의 paired comparison으로 하고, 여러 문항이 같은 대화에서 나온 상관을 고려하여 네트워크·프로젝트/사건 단위로 신뢰구간을 계산한다. 도메인 수가 적은 GroupMem/EverMem에서는 넓은 도메인 일반화 주장에 한계가 남는다. LLM judge는 고정 버전·프롬프트를 기록하고, 사람의 블라인드 표본 채점과 불일치를 점검한다.

첫 실험 전에 미리 성공 기준을 정한다. 예를 들어 “공식 QA가 개선되며 갱신 누락이 감소하고, 유효 정보 보존과 비용이 수용 가능한 수준”처럼 복수 조건으로 정의할 수 있다. 아직 관측되지 않은 개선 폭이나 통계적 유의성을 약속하지 않는다.

## 8. 교수님께 전달할 수 있는 설명

> 저희 목표를 여러 사용자의 기록에서 공유 지식을 자동으로 추출·통합·갱신하고 후속 질문에 재사용하는 문제로 구체화했습니다. 주 평가로는 다인 대화의 정보 통합과 사용자별 상태 갱신을 평가하는 GroupMemBench를 선정할 수 있습니다. Writer를 수정하는 연구이므로 최종 QA 정확도와 함께 HaluMem의 기억 추출·갱신 정확도로 개선 원인을 확인하겠습니다. 장기 협업 기록에서는 EverMemBench를 외부 평가로 사용하고, 개인 의견과 집단 상태의 구분에는 SocialMemBench를 활용할 수 있습니다. 학습은 공개 SpeakerMem Writer trajectory로 시작할 수 있지만 갱신 행동이 적어, 조건이 다른 결과의 병존과 동일 조건의 정정을 구분하는 별도 학습·진단 자료가 필요합니다.

## 9. 검증 산출물과 남은 범위

- [파일·문항·라벨 집계](data-audit.json): GroupMem 745/427문항, EverMem 2,400문항·유형·문항 형식, QMSum 분할, Writer action 452개, HaluMem 샘플 구조.
- [공식 출처와 고정 revision](source-manifest.json): GitHub/HF revision 및 다운로드 파일 hash. 추가 Writer trajectory와 HaluMem 샘플의 검사 정보는 data-audit에 기록했다.
- 원자료와 코드의 읽기용 사본은 `.work/metrics-datasets-2026-10-17/`에 있다. 원 저장소·모델·환경을 설치하거나 바꾸지는 않았다.
- SocialMem 원 익명 evaluator 접근, 전체 HaluMem 전수 파싱, 공식 모델 성능 재현, 새로운 데이터 주석·학습은 이번 조사 범위 밖이다.
- 주요 다인 벤치마크는 합성 영어 대화다. 한국어 실제 팀 작업에 대한 효과는 별도 보유 기록/외부 holdout으로 검증해야 한다.
