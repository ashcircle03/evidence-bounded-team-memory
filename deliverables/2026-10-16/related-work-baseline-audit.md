# 협업 지식 형성 관련 연구와 강한 베이스라인 재조사

확인일: **2026-10-16**. 후속 사용자 명확화 반영: 목표는 **여러 사용자–AI 상호작용에서 나온 내용을 AI가 자동으로 추출·연결·구조화하고, 팀이 재사용할 지식으로 갱신하는 것**이다. 인간의 검토·승인을 필수 단계로 하는 절차 설계가 중심 목표는 아니다. 아래 논문·코드 감사 내용은 유지하되 선정 결론과 제안 실험을 이 기준으로 수정했다.

## 1. 선정 결론

**현재 확인한 후보 중 자동 구조화 방법의 우선 검증 대상은 SpeakerMem-R1(2026년 9월), 공개 정량 평가의 첫 후보는 EverMemBench(KDD 2026)다. CHOIR(CHI 2026)는 관련 시스템으로 남기고 주 베이스라인 추천에서 제외한다.**

기존 추천은 사람의 검토·승인과 조직 문서화에 과도하게 무게를 뒀다. CHOIR도 지식 추출과 수정안 생성은 자동화하지만, 지식 편입은 관리자 검토·승인 흐름을 중심으로 한다. SpeakerMem-R1은 개인·집단별 파생 기억을 자동 구축한다는 점에서 수정된 목표에 더 가깝다. 단, 여러 독립 사용자–AI 대화의 통합을 완전히 일치하는 설정으로 이미 평가했다는 뜻은 아니다.

- **관련 협업 시스템 — CHOIR.** 대화 → 지식 추출 → 관리자 검토 → 조직 문서 갱신 → 이후 질의 응답이 연결되어 있다. 공개 구현은 있지만 자동 구조화 성능을 비교할 표준 benchmark가 없다.
- **새로 찾은 유력한 정량 방법 — SpeakerMem-R1.** 원문과 개인·집단 기억을 나누고, 발언 주체·출처·변경 이력을 보존한다. 세 다인 대화 benchmark를 평가하므로 단순 개인 챗봇 memory보다 직접적이다. 아직 preprint이고 공개물의 일부 재현 공백이 있다.
- **학회 출판된 평가 기반 — EverMemBench.** KDD 2026 논문으로 확인했다. 여러 그룹의 장기 대화에 대한 2,400개 QA와 공개 evaluator가 있다. '여러 사용자별 AI가 협상해 지식을 승인하는 과정' 자체를 평가하는 benchmark는 아니다.

멘토가 요구한 **기존 평가에서 수치 개선을 먼저 보이는 경로**는 SpeakerMem-R1 + EverMemBench가 현재 후보 중 가장 명확하다. 이를 자동 추출·통합·갱신 품질과 후속 활용 성능으로 연결한다. CHOIR와의 인간 승인 실험을 필수로 요구하지 않는다. 구조 자체의 품질을 직접 주장하려면 QA 성능에 더해 귀속·조건·관계·갱신 정확도를 평가해야 한다.

'강한'은 이번 프로젝트에서 최고 성능을 재현했다는 뜻이 아니다. 이미 출처 추적·개인/집단 구분·검토 절차를 가진 경쟁력 있는 기존 방법을 비교 대상으로 선택한다는 뜻이다.

## 2. 핵심 후보 비교

| 후보 | 출판 상태: 확인일 기준 | 실제 연구 단위 | 공개 자산과 평가 | 선정 판단 |
|---|---|---|---|---|
| **CHOIR** | **CHI 2026**, Honorable Mention | 여러 사람 + 조직 챗봇, 대화에서 검토된 문서 지식으로 이동 | 공개 앱·추출·관리자 검토·문서 반영 코드. 실제 연구실 현장 연구 | **관련 시스템**. 인간 승인 중심이며 자동 구조화의 주 baseline에서는 제외 |
| **SpeakerMem-R1** | **2026-09 preprint** | 다인 대화 → 개인·집단 파생 기억 자동 구축 → QA | 방법 코드·benchmark loader·일부 결과·학습 recipe. 정답률 등 | **자동 구조화 방법의 우선 검증 후보**. 여러 독립 사용자–AI 대화의 통합과는 설정 차이 있음 |
| **EverMemBench** | **KDD 2026, Datasets and Benchmarks** | 다중 그룹·역할·시간에 걸친 협업 대화 | 2,400 QA, 공개 데이터·memory adapter·평가기 | **주 평가 데이터**. 방법 이름으로 사용하지 않음 |
| **Scaffolded-DR** | ICML 2026 Human–AI Co-Creativity **workshop 원고** | AI + 분석자/연구자 역할의 모의 인간, 공동 분석 | 38과제, 13조건, 공유 memory·승인 gate·task scorer | 협업 중 판단 형성의 강한 보조 비교군. 공개 release에는 일부 논문 평가가 없음 |
| **PiSAs** | 2026-07 preprint | 사용자별 에이전트 → 공동 요약 → 결정 | 현재 9과제·265시나리오, oracle·라벨·실행/평가 | **여러 사용자–AI 쌍의 구조**는 가장 직접적. 주 목적은 contextual integrity/privacy |
| **GroupMemBench** | 2026-05 preprint | 기업 다인 채널의 기억·갱신·조건부 QA | 4도메인 대화/문항, BM25·dense RAG·평가 | 시간·갱신·기권의 보조 평가. 공개 split 차이를 고정해야 함 |
| **SocialMemBench / SMG** | 2026-05 preprint | 사회적 집단의 개인 입장·집단 결정·반대 의견 | 1,031 QA, 공개 위치 안내. 이번에는 익명 코드 사이트 접근 실패 | 개인/집단 혼동에 특히 가까움. 코드 접근 검증 전 주 구현으로 확정하지 않음 |
| **Hindsight** | **ACL 2026 System Demonstrations** | agent의 사실·의견 분리, 장기 기억 | 공개 시스템, LongMemEval·LoCoMo 평가 | 강한 범용 memory 통제군. 원 실험은 팀 지식 형성 평가가 아님 |
| **MemTX** | 2026-07 preprint, under review | 여러 agent의 공유 belief commit·권한·철회·행동 | 공식 코드/데이터 링크, 90-case + 56-case suite | 상태 승격·철회 메커니즘의 필수 비교 관련 연구. 인간 팀 합의와 같지는 않음 |
| **Collaborative Gym** | **ICLR 2026**, 첫 preprint 2024 | 기본적으로 인간 1명 + AI, 공유 작업 공간 | 환경·과제·Situational Planning agent·협업 평가 | 협업 실험 infrastructure. 원래의 다인 지식 형성 주 baseline은 아님 |
| **PAC-Bench** | **ACL 2026 Findings** | 서로 다른 owner의 agent 두 개 | simulator·시나리오·task/privacy/joint 평가 | 다중 소유자 협업의 출판된 비교 근거. claim의 검토 상태 평가와 구분 |

1차 출처: [CHOIR 프로젝트](https://choir.cs.vt.edu/) · [SpeakerMem-R1 논문](https://arxiv.org/abs/2609.26780) · [EverMemBench 출판 기록](https://scholars.duke.edu/publication/1920253) · [Scaffolded-DR 논문](https://arxiv.org/html/2606.18413) · [PiSAs](https://arxiv.org/html/2607.05318) · [GroupMemBench](https://arxiv.org/html/2605.14498) · [SocialMemBench](https://arxiv.org/html/2605.17789) · [Hindsight ACL](https://aclanthology.org/2026.acl-demo.27/) · [MemTX](https://arxiv.org/html/2607.23929) · [Collaborative Gym 프로젝트](https://cogym.saltlab.stanford.edu/) · [PAC-Bench ACL](https://aclanthology.org/2026.findings-acl.1552/).

## 3. CHOIR: 가까운 관련 시스템이지만 주 baseline에서는 제외

[정식 논문 DOI](https://doi.org/10.1145/3772318.3791314) · [공개 원문](https://arxiv.org/html/2509.20512) · [공식 코드](https://github.com/wooogler/choir)

CHOIR는 문서를 근거로 한 개인 질의 응답, 응답의 동료 공유, 대화에서 지식 추출, 관리자의 문서 수정 검토를 연결한다. 형성 인터뷰 15명 이후 연구실 4곳의 21명을 대상으로 한 달 동안 배포했고, 107개 질문과 38회 문서 갱신을 보고했다. 이는 사용 규모이며 정확도나 비교 실험 승률이 아니다.

우리 과제와 겹치는 지점은 단순 공동 채팅이 아니라 **사람들의 대화가 재사용 가능한 조직 지식으로 변환되는 경로**다. 이미 사람의 검토가 있으므로 '기존 시스템은 AI 답변을 검토 없이 저장한다'는 주장은 CHOIR에 적용되지 않는다. 관리자의 문서 승인도 모든 팀원이 검증했다는 뜻은 아니다.

### 실제 코드에서 확인한 비교 지점

고정 commit: `51e25dfffb943ba71a24729f630f70fc9763caa5`.

- [지식 추출 프롬프트](https://github.com/wooogler/choir/blob/51e25dfffb943ba71a24729f630f70fc9763caa5/services/llm/knowledge-extractor.ts#L263)는 아직 논의 중인 제안·의견을 제외하도록 지시한다.
- 동시에 [변경 처리 규칙](https://github.com/wooogler/choir/blob/51e25dfffb943ba71a24729f630f70fc9763caa5/services/llm/knowledge-extractor.ts#L272)은 기존 문서 값에 대한 희망·변경 요청도 **결과 상태를 서술한 사실 문장**으로 바꾸도록 한다.
- [출력 규칙](https://github.com/wooogler/choir/blob/51e25dfffb943ba71a24729f630f70fc9763caa5/services/llm/knowledge-extractor.ts#L279)은 인물별 발언 귀속을 출력에서 생략하게 한다.
- [관리자 전달 코드](https://github.com/wooogler/choir/blob/51e25dfffb943ba71a24729f630f70fc9763caa5/listeners/features/document-update/extract-knowledge/send-update-suggestion-to-manager-action.ts)는 원 대화 링크와 편집·거절 경로를 제공한다. 이후 문서 반영 단계가 따로 있다.

따라서 시험할 가설은 **추출 단계에서 제안·발언자 정보가 정규화된 뒤에도 관리자 검토가 그 상태를 충분히 복원하고, 후속 이용자가 승인 범위를 정확히 해석하는가**다. 위 코드는 조사에서 확인한 정적 근거이며, 실제 오류율이나 사용자 혼동을 측정한 결과는 아니다. 제안 문장을 반영될 문서 형식으로 미리 쓰는 것은 정상적인 편집 기능일 수도 있다.

비교 시 CHOIR의 원문 링크·관리자 검토를 그대로 유지해야 한다. 이를 제거한 약한 변형만 이기면 기여가 입증되지 않는다. 현재 공개 앱은 논문 이후 발전한 구현이므로, 현 commit에서 얻은 결과를 원 논문 배포 버전의 재현이라고 부르지 않는다.

### 재현 범위

[설치 문서](https://github.com/wooogler/choir/blob/51e25dfffb943ba71a24729f630f70fc9763caa5/README.md)를 확인했다. TypeScript, pnpm, Slack Bolt, GitHub 문서 저장소, 모델/embedding API를 사용하며 기본 검색은 FAISS다. 앱은 공개되어 있으나 현장 연구 전체 원자료와 자동 성능 benchmark를 이번 조사에서 확보하지 못했다.

즉 **시스템을 구동하고 같은 통제 과제로 비교할 후보**이지, 명령 하나로 원 논문 표의 정량 성능을 재현하는 benchmark는 아니다. Slack 설치와 별도 테스트 문서 저장소가 필요하다. 이번 조사에서는 설치·Slack 전송·문서 갱신을 수행하지 않았다.

## 4. 새로 찾은 강한 정량 방법: SpeakerMem-R1

[논문](https://arxiv.org/html/2609.26780) · [코드](https://github.com/2022hpsk/SpeakerMemR1) · [프로젝트](https://2022hpsk.github.io/SpeakerMemR1/)

2026년 9월 공개된 다인 대화 memory 방법이다. 원 발언을 남기는 경로와 개인·집단 정보를 도출하는 경로를 함께 사용한다. 공개 자료에서 출처, 대상 인물, fact/stance/decision 등의 종류, 원문 연결과 대체 이력을 확인했다. **원문과 해석 분리, provenance, 개인/집단 분리만 추가하는 제안으로는 이 방법과 차별화하기 어렵다.**

다만 여러 인간–AI 쌍이 실제로 검토하고 팀의 지식 상태를 결정하는 시스템은 아니다. 다인 대화 기록을 입력받아 기억을 만들고 질문에 답한다. 코드에서 확인한 memory schema에는 명시적인 인간 승인 상태가 없으며, 이를 LLM이 도출한 group decision과 구별할 필요가 있다.

### 논문에 보고된 비교 수치

아래는 논문 Table 1의 **DeepSeek-V4-Flash 설정, binary accuracy(%)**다. 저자 보고값이며 이번에 재현하지 않았다.

| 방법 | GroupMemBench | SocialMemBench | EverMemBench 전체 |
|---|---:|---:|---:|
| BM25 | 44.6 | 28.6 | 52.5 |
| Dense retrieval | 34.5 | 38.1 | 45.9 |
| A-MEM | 27.1 | 56.8 | 28.5 |
| HippoRAG | 27.0 | 55.9 | 48.0 |
| **SpeakerMem-R1, ASK 꺼짐** | **47.0** | **69.2** | **60.5** |
| **SpeakerMem-R1, ASK 켜짐** | **47.9** | **64.9** | **61.9** |
| Full context | — | 69.4 | — |

EverMemBench에서는 ASK 설정이 BM25 대비 **+9.4%p**다. 이는 이미 강한 비교 대상이 있다는 근거이고, 우리 방법의 향상치가 아니다. 벤치별 최고 셀을 골라 서로 다른 ASK 조건을 하나의 결과처럼 합치지 않는다.

보편적인 최강 방법이라고 부르지는 않는다. 같은 표의 GPT-5.6-luna 설정에서는 GroupMemBench **BM25 46.2 > SpeakerMem-R1 42.7**이다. SocialMemBench에서도 위 full-context 69.4를 이기지는 못한다. 논문은 데이터·평가기 등을 맞추지만 방법별 공식 프롬프트·권장 설정을 유지하므로, 완전한 동일 비용 비교라고 가정하지 않는다. **BM25와 비용 기록을 반드시 남겨야 한다.**

### 공개물 감사 결과

고정 commit: `e54f2fc8095d9f153a8bef34214e55dbaf5fb322`.

| 확인 항목 | 실제 확인 결과 | 재현 시 의미 |
|---|---|---|
| 입력 데이터 | [DATA_SOURCES.md](https://github.com/2022hpsk/SpeakerMemR1/blob/e54f2fc8095d9f153a8bef34214e55dbaf5fb322/DATA_SOURCES.md)에 원 benchmark 별도 다운로드·배치 경로 명시 | repository clone만으로 전체 평가가 준비되지는 않음 |
| 방법 실행 | Python package, 세 benchmark loader, writer·retriever·answerer 확인 | API 기반 inference 경로가 있음 |
| 다른 baseline | [run_baseline.py](https://github.com/2022hpsk/SpeakerMemR1/blob/e54f2fc8095d9f153a8bef34214e55dbaf5fb322/code/run_baseline.py#L146)의 선택지는 BM25, embed, full_context | README의 더 넓은 방법 설명과 달리, 이 runner가 Mem0/A-MEM/HippoRAG를 모두 실행한다고 볼 수 없음 |
| 본문 ASK 결과 | [CONFIGURATION.md](https://github.com/2022hpsk/SpeakerMemR1/blob/e54f2fc8095d9f153a8bef34214e55dbaf5fb322/results/main/deepseek-v4-flash/with_ask/CONFIGURATION.md): SM 669/1,031, EM 1,485/2,400, GM 357/745 | SM은 질문별 기록 안내. 해당 EM/GM 결과는 요약 JSON으로 제공 |
| 학습 | [training README](https://github.com/2022hpsk/SpeakerMemR1/blob/e54f2fc8095d9f153a8bef34214e55dbaf5fb322/code/writer_training/README.md): recipe·trajectory 공개, weights/optimizer/GPU logs 미포함 | 3B writer의 학습 결과와 API writer 결과를 구분. 배포 checkpoint 재사용으로 설명하지 않음 |
| 민감도 분석 | 일부 고정 memory store는 미배포 | 논문 모든 표의 일괄 재현은 현재 자료만으로 보장되지 않음 |

추가 설정 주의: [runner](https://github.com/2022hpsk/SpeakerMemR1/blob/e54f2fc8095d9f153a8bef34214e55dbaf5fb322/code/speakermem_pkg/examples/socialmembench.py#L278)와 [config](https://github.com/2022hpsk/SpeakerMemR1/blob/e54f2fc8095d9f153a8bef34214e55dbaf5fb322/code/speakermem_pkg/src/speakermem/config.py)를 대조했다. 일반 API 경로에서 `--llm-model`만 바꿨다고 writer·selector·answerer가 전부 바뀐다고 가정하면 안 된다. `--our-answerer`, ASK, 단계별 모델, judge를 명시적으로 고정하고 실제 요청 로그로 확인해야 한다. 코드에 있는 attribution 보조 지표도 이름 일치 기반 proxy와 평가 불가능 항목이 있어 팀 승인 정확도의 대용으로 쓰지 않는다.

## 5. 평가 데이터 선택과 기존 후보의 위치

### EverMemBench를 첫 공개 평가로 선택

[출판 기록](https://scholars.duke.edu/publication/1920253)에서 KDD 2026, DOI `10.1145/3770855.3817589`, 2026-08-08 출판을 확인했다. [공식 학회 목록](https://kdd2026.kdd.org/papers/)의 Datasets and Benchmarks 트랙과도 연결된다. 초기 arXiv/README 제목과 출판 제목이 다르지만 같은 arXiv 2602.01313 계열이며 두 연구로 세지 않는다.

[데이터](https://huggingface.co/datasets/EverMind-AI/EverMemBench-Dynamic)는 다중 그룹·장기 업무 대화, 2,400 QA, fine-grained recall / memory awareness / user profile understanding을 포함한다. 데이터 카드의 license는 Apache-2.0이다. 승인 조건이 붙은 정책이나 시간이 지나 수정된 규칙을 찾아야 하는 문제는 우리 연구의 조건 보존·재사용과 연결된다. 단, 원 데이터의 모든 질문이 claim promotion을 직접 측정하는 것은 아니다.

[공식 repository](https://github.com/EverMind-AI/EverMemBench)의 `eval/cli.py`, `eval/src/core/evaluator.py`를 읽었다. add → search → answer → evaluate 단계를 제공하며 객관식은 선택지 비교, 서술형은 LLM judge를 쓴다. 원 메모리 시스템 adapter와 SpeakerMem의 변환 loader는 입력 형식·judge 경로가 다를 수 있으므로 **dataset 이름이 같다는 이유만으로 두 논문 숫자를 직접 뺄 수 없다.**

### GroupMemBench와 SocialMemBench는 보조 진단

[GroupMemBench 공개 README](https://github.com/UCSB-NLP-Chang/GroupMemBench)는 knowledge update, temporal, abstention 등을 제공한다. Finance·Technology 문항은 solvability filtering을 거쳤고, Healthcare·Manufacturing은 미필터링 생성본이다. SpeakerMem의 745문항 전체 설정과 일부 도메인만 쓰는 원 실행 설정을 구별한다. 최신 상태와 조건에 맞춘 기권을 평가하기 좋지만, 사람의 승인 이벤트는 별도로 정의해야 한다.

[SocialMemBench](https://arxiv.org/html/2605.17789)는 집단 결정과 반대 의견, 발언 귀속, 집단 규범과 개인 예외, 시간 변화가 직접적이다. SMG는 dissent-aware graph를 사용한다. 단순히 개인/집단 memory를 나눈다는 기여와 겹친다. 원 MeanQ/MeanN은 rubric 기반 부분점수이며 binary accuracy와 다르다. 이번에는 공식 안내의 익명 코드 사이트와 데이터 접근을 충분히 검증하지 못했으므로 '지금 바로 재현 완료 가능한 방법'으로 승격하지 않는다.

### PiSAs와 Scaffolded-DR는 폐기하지 않는다

[PiSAs 현 README](https://github.com/ServiceNow/PiSAs/blob/52611d0cb6eac6e13a80c5716fd9cfd02e0ee155/README.md)를 다시 확인했다. 사용자별 AI와 summary → decision 구조가 필요할 때 여전히 가장 직접적인 harness다. `manuscript_submission`에는 저자 승인 여부가 최종 행동을 바꾸는 과제가 있다. 다만 주 지표의 개인정보·공유 적절성을 팀 검증 상태 지표로 바꾸어 부르면 안 된다. 현재 release의 과제 확대와 visibility 라벨 수정 때문에 원 논문 표의 직접 재현에도 주의가 필요하다.

[Scaffolded-DR 현 README](https://github.com/nachiketdk/scaffolded-human-ai-collaboration/blob/27d0bc6167427ad7cc38ecc49cc3a4462fc20cb5/README.md)도 재확인했다. 공유 group memory와 팀 지정 승인 gate가 이미 있다. 38개 분석 과제의 runtime·task score는 공개했지만 과거 run·workflow graph evaluation·후속 통계 분석은 제외한다고 명시한다. 논문 Task Performance는 Default-DR 0.63, Scaffolded-DR 0.76, single-agent 0.71이며 정확도 비율로 바꾸어 해석하지 않는다. 모의 인간 역할의 실험이라는 점도 유지한다.

PiSAs와 Scaffolded-DR의 역할은 협업 topology와 기존 통제 구조를 확인하는 것이다. 사용자 명확화 이후의 주 선정 기준은 **여러 사람에게서 나온 정보를 자동으로 구조화·통합·갱신하는 방법과 그 공개 평가**다. 관리자 승인 절차가 있다는 이유로 CHOIR를 우선하지 않는다.

2024년 preprint의 후속도 확인했다. **Collaborative Gym은 ICLR 2026, 후속 CollabSkill은 COLM 2026 채택**을 [연구실 공식 페이지](https://cogym.saltlab.stanford.edu/)에서 확인했다. [CollabSkill](https://arxiv.org/abs/2606.09833)은 인간과 agent의 협업 능력을 분리해 평가하는 방향이며 공개 trajectory와 rating 모듈이 있다. 따라서 2024년 첫 게시만 보고 오래된 연구로 제외할 이유는 없다. 다만 최신 후속도 여러 팀원의 주장 승인·지식 인계를 직접 평가하는 것은 아니다.

## 6. 관련 연구가 이미 해결한 부분과 남는 질문

| 관련 연구 | 이미 다루는 것 | 우리 연구에서 남겨야 할 차이 |
|---|---|---|
| [Guan & Rieh, Envisioning Sensemaking](https://arxiv.org/html/2606.09840) | 개인 AI 파트너·공유 공간·orchestration을 통한 공동 sensemaking 구상 | 가장 가까운 개념적 framing. position paper 자체를 성능 baseline으로 삼지는 않음 |
| [MemTX](https://arxiv.org/html/2607.23929) | 공유 agent memory의 tentative → commit, 행동 허용, 파생 기록 철회 | 개인 챗봇만의 연구로 분류하면 부정확. 여러 agent 사이 상태 승격을 다루지만 실제 인간 팀의 검토·합의 과정과 동일하지 않음 |
| [Hindsight, ACL demo](https://aclanthology.org/2026.acl-demo.27/) | 사실·의견 분리와 시간·신뢰도를 가진 기억 | 학회 출판된 강한 memory 시스템이지만 LongMemEval/LoCoMo 성능이 팀 지식 형성 효과를 입증하지는 않음 |
| [CAMA](https://arxiv.org/html/2608.19701) | 같은 근원에서 복제된 기억을 독립된 다수 근거로 오인하는 문제 | '여러 AI가 같은 말을 해서 확실해 보임' 자체도 이미 관련 연구가 있음. 독립 근거와 반복 전파를 구분해야 함 |
| [Beyond Memory](https://arxiv.org/html/2607.24759) | 인간과 여러 agent가 공유 wiki에 지식·부정 결과·수정 이력을 남김 | 공개 template은 관련 infrastructure. 제한된 사례와 private 자료를 공개 통제 benchmark처럼 취급하지 않음 |
| CHOIR / SpeakerMem-R1 / SMG | 사람 검토 / provenance·개인·집단 분리 / 반대 의견 구조 | 구조화된 필드만 추가하는 효과와 **인계 시 상태 전이·검토 범위 보존** 효과를 분리해야 함 |

이번 확인에서 Envisioning Sensemaking의 직접적인 후속 실증 시스템을 확정하지 못했다. 개념적으로 비슷한 2026년 논문을 저자들의 후속 논문이라고 부르지 않는다. COMMONPLACE라는 매우 가까운 제목의 2026년 연구도 2차 색인에서 발견했지만 원 논문·저자 공식 공개물을 확보하지 못해 검증된 후보와 성능표에서는 제외했다.

예상 연구 질문은 다음처럼 좁힐 수 있다.

> 여러 사용자–AI 상호작용의 주장을 출처·대상·조건·시간·지지/상충 관계에 따라 자동 통합·갱신하면, 강한 기존 memory 방법보다 개인과 집단의 혼동 및 잘못된 갱신을 줄이고 후속 과제 성능을 높일 수 있는가?

이는 검증할 질문이며 새로움이나 오류의 존재를 이번 문헌 조사만으로 입증한 것은 아니다.

## 7. 권장 실험: 기존 성능과 우리 문제를 함께 검증

### A. 기존 공개 평가에서의 성능 비교

첫 데이터는 **EverMemBench-Dynamic 2,400 QA**로 고정한다. 준비 단계의 소규모 smoke와 본 평가를 구별하고, 성능이 잘 나오는 질문만 사후 선택하지 않는다.

- 기본 통제: 발언자·시간·그룹 정보를 포함한 **BM25 + 동일 answerer**.
- 강한 방법: **SpeakerMem-R1**. ASK off/on을 별도 조건으로 유지한다.
- 개선 방법: 같은 입력과 모델을 쓰는 제안 방법.
- 보고: 원 평가의 QA 정확도와 하위 범주, 구축/질의 API 호출·토큰·시간. 정답이 되는 근거를 검색했는지와 최종 답이 맞는지도 분리한다.

메모리 구축·검색·답변·judge의 모델과 프롬프트 버전, 이용 가능한 시점의 정보, metadata, context/token 예산을 기록한다. native 설정과 비용을 맞춘 설정을 구분한다. 서로 다른 논문 표의 결과를 가져와 직접 성능 차이로 보고하지 않는다.

### B. 자동 구조화·통합·갱신의 직접 평가

기존 benchmark에서 반복 가능한 실패를 먼저 확인한다. 자동으로 만든 팀 지식의 구조 자체를 평가할 필요가 있으면, 별도 held-out 시나리오에 출처·대상·조건·시간·지지/상충·대체 관계를 annotation한다. 평가 정답을 사람이 검토하는 일과 시스템 실행 중 사람의 승인을 필수로 요구하는 일은 구분한다.

비교군은 **원문 검색**, **같은 정보를 필드별로 자동 추출하되 관계 통합·갱신을 하지 않는 통제군**, **SpeakerMem-R1**, **제안 방법**으로 구성한다. 같은 입력·메타데이터·모델·예산을 제공한다. 단순히 더 많은 필드를 주거나 더 긴 context를 써서 얻은 효과와 자동 통합 방법의 효과를 분리한다.

| 측정 | 정의 초안 | 해석 범위 |
|---|---|---|
| **후속 과제 정답률** | 재사용 질문/결정에서 정답인 과제 비율 | 기존 QA 점수와 연결 |
| **귀속·범위 보존** | 발언자·주장 대상·개인/집단·적용 조건을 정확히 유지한 비율 | 대응 gold가 있는 경우 직접 평가 |
| **통합·갱신 품질** | 지지/상충/대체 관계, 유효한 최신 상태와 이전 이력의 정확성 | 의미가 다른 주장을 잘못 병합하는 오류와 누락도 측정 |
| **자동 처리 비용** | 구축·증분 갱신·질의의 호출·토큰·지연 | 인간 개입을 추가한 조건은 별도 보고 |

팀 지식은 단일한 합의문만을 뜻하지 않는다. 조건부 주장, 소수 의견, 미해결 충돌도 구조에 남길 수 있다. 대화에 승인 사건이 있으면 그 사실을 추출하되, 자동 통합 자체를 인간의 승인으로 해석하지 않는다. 신뢰구간은 대화/시나리오 단위의 상관을 고려한다.

멘토에게 제시할 목표 문장은 다음 구조다. **X/Y는 아직 측정되지 않은 자리표시자다.**

> 같은 모델·정보·비용에서 팀 지식을 자동 구축·갱신하는 방법으로 기존 다인 memory baseline 대비 QA를 X%p 개선했다. 구조 평가에서도 개인/집단 귀속과 조건·갱신 오류가 Y%p 줄었고, 여러 사용자–AI의 결과를 통합해 후속 과제에 활용하는 사례로 연결했다.

QA 향상만 확인했다면 활용 성능 개선으로 주장한다. 자동 구조화 품질 자체의 향상은 대응하는 구조 평가와 통제를 갖췄을 때 주장한다.

## 8. 실행 환경과 GPU

| 후보 | API 모델을 쓸 때 로컬 구성 | GPU 판단 |
|---|---|---|
| CHOIR | Node/TypeScript·pnpm, Slack 개발 앱, GitHub 문서 저장소, 모델/embedding API, FAISS | **전용 GPU 필수 아님** |
| SpeakerMem-R1 inference | Python, benchmark 데이터, CPU에서 실행 가능한 작은 embedding 모델, LLM API | **전용 GPU 필수 아님**. 처리 속도·RAM·API 비용 미측정 |
| SpeakerMem-R1 writer 학습 | CUDA + local model service, 공개 학습 recipe | GPU 필요. **공개 checkpoint와 GPU 로그가 없어 필요한 VRAM을 확정하지 않음** |
| EverMemBench / GroupMemBench | Python, 선택한 memory backend 또는 retrieval, answer/judge API | API 경로는 전용 GPU 필수 아님. 일부 backend는 별도 서버 필요 |
| PiSAs | Python + agent/judge API | 전용 GPU 필수 아님 |
| Scaffolded-DR | Python 3.11/3.12, CPU Jupyter Docker, Redis, agent/judge API | 전용 GPU 필수 아님 |
| MemTX 원 open-model 실험 | 논문 부록의 로컬 vLLM 구성 | 저자는 **L40 48GB 1장** 사용. 최소 요구량으로 해석하지 않음. scripted/evaluator는 CPU, hosted API 경로도 있음 |

환경 판단은 공개 코드·문서에 근거한다. 전체 benchmark 시간, API 비용, 필요한 RAM이나 최소 VRAM은 이번에 실측하지 않았다. '로컬 GPU 불필요'는 무료 실행을 뜻하지 않는다. 원 모델 대신 다른 API 모델을 쓰면 동일 모델 조건의 신규 실험으로 보고한다.

## 9. 검증 기록과 한계

- 문헌 검색은 협업 지식 형성, 다인 memory, 승인·commit·철회, 발언 귀속·반대 의견과 후속/인용 연결을 포함한 표적 조사다. 재현 가능한 공식 구현·데이터·평가·출판 상태를 기준으로 압축했으며 완전한 systematic review는 아니다.
- 출판 상태는 논문 사이트뿐 아니라 학회/출판 기록과 저자 공식 페이지로 확인했다. main conference, Findings, System Demonstrations, workshop, preprint를 구별했다.
- 이번에 공식 GitHub connector로 6개 핵심 저장소의 현재 ref를 고정하고 관련 코드·README를 읽었다. [source-manifest.json](./source-manifest.json)에 파일 URL과 commit을 기록했다.
- **이번에는 모델 호출, 앱 설치, 학습, 전체 benchmark 실행을 하지 않았다.** 위 성능은 저자 보고값, 코드의 문제 지점은 정적 관찰, 실험 설계는 제안이다.
- 10월 13일 PiSAs sample validator 결과는 과거의 구조 검사다. 모델 성능 재현으로 확장하지 않았다. [이전 조사와 검증 기록](../2026-10-13/collaboration-baselines-second-pass.md).
- SpeakerMem의 학습 checkpoint/일부 원시 결과, SocialMemBench의 직접 코드 접근, CHOIR의 현장 연구 원자료와 자동 evaluator 등 미확인 범위를 명시했다. 공개 저장소가 있다는 사실만으로 논문의 모든 결과를 재현 가능하다고 판정하지 않았다.

### 고정한 코드 버전

| 저장소 | 확인 commit |
|---|---|
| [CHOIR](https://github.com/wooogler/choir) | `51e25dfffb943ba71a24729f630f70fc9763caa5` |
| [SpeakerMemR1](https://github.com/2022hpsk/SpeakerMemR1) | `e54f2fc8095d9f153a8bef34214e55dbaf5fb322` |
| [EverMemBench](https://github.com/EverMind-AI/EverMemBench) | `e10b3d52f0e4cfc5c124ad406b5d95c59c73738b` |
| [GroupMemBench](https://github.com/UCSB-NLP-Chang/GroupMemBench) | `e2682e01ff490acfe4fac2940159dce60307dfc9` |
| [Scaffolded-DR](https://github.com/nachiketdk/scaffolded-human-ai-collaboration) | `27d0bc6167427ad7cc38ecc49cc3a4462fc20cb5` |
| [PiSAs](https://github.com/ServiceNow/PiSAs) | `52611d0cb6eac6e13a80c5716fd9cfd02e0ee155` |

