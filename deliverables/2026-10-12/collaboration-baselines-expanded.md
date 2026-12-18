# 협업 baseline 추가 조사

2026-10-12 · 앞선 CHOIR/CHAP 검토의 후속 조사

> 2026-10-13 재선정: [실제 비교 실험을 위한 협업 baseline 재선정](../2026-10-13/collaboration-baselines-second-pass.md). 여러 사용자–AI 쌍에는 PiSAs, 기존 공유 메모리·승인 방법과의 비교에는 Scaffolded-DR을 우선 검토한다. 아래 순위는 이전 정성분석 중심 조사 당시의 판단이다.

> 최신 후속·인용 조사: [CollabCoder 후속 및 인용 연구 확인](./collabcoder-followups.md). 2026년 Agent-as-Peer-Debriefer의 공개 실행·평가 자산, CentaurTA의 공개 구현 범위 차이, 인간 협업 CollaCode 및 Co-Refine을 추가 확인했다. 아래의 CollabCoder 우선 판단은 실제 인간 협업 구조에 대한 것이며, 최신 자동 분석 성능 후보와 구분한다.

## 이번 조사에서 달라진 판단

**개인 human–AI 해석 → 두 인간의 비교·논의 → 공동 해석 산출물**을 재현할 후보로 **CollabCoder를 우선 검토한다.** 공식 코드, 샘플 자료, 개인/공유 작업 공간, 원 논문의 비교 실험과 지표를 모두 확인했다. 조직 문서 갱신을 다루는 CHOIR, 승인 상태를 다루는 CHAP은 비교 목적이 다른 기존 후보로 유지한다.

자료를 해석해 붙이는 정성분석의 ‘코드’는 프로그래밍 코드와 다른 의미다. CollabCoder의 공동 코드북은 팀의 해석 산출물이다. 이를 우리 연구의 사실 주장·실험 조건·승인 인계 과제로 옮기면 적용 실험이며, 원 논문 과제와 동일하다고 가정하지 않는다.

이번 추가 조사에서 서버 설치, 모델 호출, 참가자 실험, 성능 재현은 수행하지 않았다. 공개 코드의 핵심 경로와 원 연구의 평가 설계를 검토했다. 앞선 CHAP 승인 테스트 5개 통과는 별도 문서의 결과다.

## 추가 후보와 재현 자산

| 후보 | 협업 구조 | 원 연구의 평가 | 이번 공개 구현 확인 |
| --- | --- | --- | --- |
| **CollabCoder · CHI 2024** | 두 사람이 각자 LLM과 독립 해석한 뒤 근거 키워드·확신 정도를 비교, 공동 결정을 만들고 코드북으로 통합 | 16명·8쌍, Atlas.ti Web과 비교. IRR, 논의 시간, 이해·통제·부담 등의 평가 | **공식 코드·샘플·실행 명령·주요 구현 확인** |
| **CoAIcoder · TOCHI 2023** | 개인 AI 모델과 공유 AI 모델, 비동기와 동기 협업을 비교. 독립 해석 → 공동 코드북 → 독립 적용 | 64명·32쌍. 시간, IRR, 코드 다양성·포괄 범위 | 원 구현은 Rasa NLU 기반. **전신의 공식 구현은 미확보**. CollabCoder 코드를 같은 구현으로 취급하지 않음 |
| **CoPrompt · CHI 2024** | 두 사람의 프롬프트·중간 결과·맥락을 공유·참조·연결하는 Prompt Wiki. 수신자가 공유 맥락을 수용 | 12명·6쌍, VSCode Live Share+Copilot과 비교. 완료 시간, 사용성, NASA-TLX, 편집·후속 이해 | 원문과 구현 설명 확인. **논문에 해당하는 공식 코드 미확보** |
| **Beyond Memory · 2026 사전 공개 원고** | 여러 인간·여러 도구의 AI가 공유 Git 위키에 결과·출처·정정·실패 기록을 남기고 재사용 | 사례·기록 분석. 대조군 성능 benchmark는 없음. 핵심 정량 사례 B는 비공개 기록 | **공식 template·실험 기록 규칙·구조 검사 harness 확인** |
| **git-bob · Nature Computational Science 2025 Correspondence** | 여러 인간이 GitHub/GitLab에서 AI와 논의, AI가 만든 분석 코드를 PR로 검토, 기록을 다른 연구자가 재사용 | 기능과 투명성 제안. 팀 지식 오류의 정량 benchmark는 확인하지 못함 | **공식 코드·배포 지침·테스트 확인** |
| **Human-Human-AI Triadic Programming · CHI 2026 원고** | 인간 2명+공유 AI와 인간 2명+각자의 개인 AI를 직접 비교 | 20명·10쌍. 협업 학습, 사회적 실재감, AI 사용·수용, 프로그램 성능 | 과제·프롬프트·설문 공개. **실행 가능한 공식 시스템 코드 미확보** |
| **SeeSawBot · CHI 2026** | 개인 Slack 대화와 공유 팀 채널 사이에서 AI가 정보를 중재 | 8주 배포, 반복 설문·인터뷰. 팀 관계와 sensemaking 분석 | 저자 PDF 확인. **공식 코드 미확보** |
| **InquiryBits · 2026 원고** | 각자의 AI 대화에서 주제 겹침을 찾고 양측 동의 후 요약 공유. 선택적 AI 간 맥락 연결도 설계 | 직장인 80명의 공유 의향·신뢰 경계 평가 | 원문 확인. **공식 코드 미확보**. 협업 문제 해결 효과를 측정한 benchmark로 취급하지 않음 |

공식 코드를 확보하지 못했다는 것은 구현의 부재를 입증하지 않는다. 코드 공개 여부와 원 실험 수치 재현 여부도 구분한다.

## CollabCoder: 우선 확인할 구체적 baseline

[논문](https://arxiv.org/html/2304.07366) · [저자 프로젝트](https://gaojie058.github.io/CollabCoder/) · [저자 연결 코드](https://github.com/gaojie058/CollabCoder)

### 논문과 과제

독립 해석, 불일치 논의, 공동 코드북의 3단계다. 개인 코드와 원문 키워드, 확신 정도를 기록하고 공동 결정에 활용한다. 자료는 Amazon 책 리뷰의 Business/History 각 15개이며, 16명이 두 시스템을 사용하는 교차 실험이다. 원 논문 프롬프트가 부록에 있다.

IRR는 해석자 간 일치도이며 사실 정확도와 다르다. 원 연구의 최종 IRR가 높은 이유에는 각 자료의 코드를 공통 결정으로 통일하는 절차가 포함된다. 우리 과제에서는 ‘합의가 늘었다’를 ‘근거에 맞는 지식이 늘었다’로 읽지 않는다. 논의 시간도 단순히 낮추는 목표로 고정하지 않는다. [원문 §5–7](https://arxiv.org/html/2304.07366).

### 실제 코드에서 확인한 부분

확인 commit: `2848c3e641781ae6581681bbe43d35ffc449986b`

- `backend/src/routes/edit.js`: 작성자별 코드, `code_source`, 시간, `uncertainty`, 근거 키워드를 저장한다.
- `backend/src/routes/decision.js`: 두 코드와 원문으로 LLM의 통합 제안을 요청하고 공동 결정을 저장한다. 기존 코드의 백업을 남기며 두 작성자의 코드를 결정으로 바꾸는 경로도 있다.
- `client/src/edit/`, `client/src/compare/`: 개인 해석과 공동 비교 화면을 구분한다.
- `backend/src/routes/stats.js`: 의미 유사도와 κ 계산 경로를 제공한다.
- `sample_data/`: business, yelp 샘플이 있다. 원 연구의 Business/History 30개 자료와 참가자별 로그가 완전히 제공됐다고 확인하지는 않았다.

위 사실은 정적 코드 확인이다. 실제 UI에서 어느 시점에 양측이 합의했다고 처리하는지, LLM이 근거·불확실성을 얼마나 보존하는지는 실행 검증이 필요하다. 코드의 `uncertainty`를 인간 팀의 공식 승인 상태와 동일하게 해석하지 않는다.

### 환경과 버전 차이

React, Express/Node, MongoDB, 모델 API, Python+PyTorch/Transformers를 사용한다. 공개 README에 frontend/backend의 `npm install`, `npm run start`가 있으며 Python 요구 패키지도 있다. 로컬 GPU는 필수 조건이 아니다. `sim.py`에 CPU 경로가 있고 LLM은 API를 호출한다. 원 코드의 CUDA 경로는 `cuda:1`이므로 GPU를 쓸 때는 실제 장치 구성을 맞춰야 한다.

원 논문은 GPT-3.5-turbo를 설명하지만 확인 코드의 `reqgpt.js`는 `gpt-4-0613`을 지정한다. 현재 사용 가능한 모델로 바꾸면 변경된 backbone 조건을 기록한다. 원 연구 수치를 그대로 재현했다고 보고하지 않는다.

README의 clone URL은 `CollabCoder-Project`를 가리키지만 현재 직접 확인한 앱 소스는 `gaojie058/CollabCoder`에 있다. README는 MIT 배지를 사용하고 최상위 LICENSE는 CC0-1.0이며 하위 package에도 라이선스 표기가 있어, 문서에서는 단일 MIT 라이선스로 확정하지 않는다.

출처: [확인한 코드 트리](https://github.com/gaojie058/CollabCoder/tree/2848c3e641781ae6581681bbe43d35ffc449986b), [편집 저장](https://github.com/gaojie058/CollabCoder/blob/2848c3e641781ae6581681bbe43d35ffc449986b/backend/src/routes/edit.js), [공동 결정](https://github.com/gaojie058/CollabCoder/blob/2848c3e641781ae6581681bbe43d35ffc449986b/backend/src/routes/decision.js).

## CoAIcoder: 어떤 평가 축을 따라갈지의 근거

공유 AI를 쓰면 독립 해석이 서로 영향을 받아 초기 합의가 빨라지는 대신 해석의 다양성이 줄어들 수 있다는 trade-off를 다룬다. 단순한 ‘협업하면 좋다’ 대신 개인 모델/공유 모델과 동기/비동기 조건을 비교한다. LLM이 아닌 Rasa NLU 모델을 사용한 원 연구이며, GPT 기반 CollabCoder와 동일 구현으로 표시하지 않는다. [원문 §4–6](https://arxiv.org/html/2304.05560).

우리 평가에 가져올 축은 초기 독립 판단의 차이, 논의 후 일치도, 해석의 다양성·자료 포괄 범위, 시간이다. 근거 없는 합의와 조건 확장은 이 지표만으로 입증되지 않으므로 별도 오류 라벨이 필요하다. 이것은 원 논문 결과를 우리 문제의 효과로 확대하는 주장과 구분한다.

## CoPrompt: 인계·재사용 구조의 가까운 비교 설계

자신의 프롬프트를 만들면서 상대 프롬프트와 중간 결과를 참조하고, 공유 맥락의 수용과 자동 동기화를 지원한다. 원 연구는 Kaggle에서 변형한 데이터 분석 과제와 VSCode Live Share+Copilot 기준선을 사용한다. 원문에 prompt template과 설문이 있다. 공개 실행 코드를 확보하면 우선순위가 높아질 후보다. [원문 §6–8](https://arxiv.org/html/2310.09235).

GitHub 이름 검색으로 찾은 `paulyao825/CoPrompt`, `gltanaka/CoPrompt`, `wordrop/CoPrompt`는 이번 CHI 논문의 저자·논문과 연결된 공식 구현임을 확인하지 못했다. vision-language prompt learning의 ICLR 논문도 동명 CoPrompt이므로 혼동하지 않는다.

## Beyond Memory: 위키 기반 실무 대조군

[원고](https://arxiv.org/html/2607.24759) · [공식 구현](https://github.com/crcresearch/llm-wiki-memory-template)
확인 commit: `49f0fc3eb66aec500d16c74f54240200f70774f3`

위키 페이지, 원문 연결, 사람/AI별 작성자 기록, 정정·실패 기록, 실험 수치 검토 규칙이 이미 있다. `wiki-experiment` 절차는 측정하지 않은 수치를 결과로 기록하지 못하게 하고, 영향을 받는 기존 주장 페이지를 정정하도록 요구한다. 의미 검토의 규칙과 테스트 harness의 구조 검사는 별개다.

README는 Claude Code 경로만 end-to-end 검증됐고 다른 에이전트 경로는 검증되지 않았다고 명시한다. 원고도 대조군 없는 사례 분석과 private 사례 B의 한계를 설명한다. 따라서 공개 template의 작동과 팀 지식 오류 개선의 검증을 구별한다. 자체 bootstrap을 실행하면 프로젝트 파일을 생성·수정하므로 이번 조회에서는 실행하지 않았다.

## git-bob: 소프트웨어·실험 협업의 대조군

[정식 출판물](https://www.nature.com/articles/s43588-025-00781-1) · [공식 코드](https://github.com/haesleinhuepf/git-bob)
확인 commit: `8e21398eea1ce715728f2ec3a7ffdb5bd5a777a9`

여러 연구자가 동일 GitHub/GitLab 논의에 참여하고, AI가 만든 분석 코드와 인간 검토를 PR로 보존한다. 코드·시스템 프롬프트·provider 연결·설치 지침·테스트가 공개돼 있다. 개인별 AI 모델을 필수로 두는 구조는 아니며 정량적인 팀 지식 승격 benchmark는 확보하지 못했다. 구현·추적 가능한 협업의 실무 대조군으로 활용할 수 있다. 이번 조사에서 외부 저장소에 설치하거나 이슈·PR·댓글을 만들지 않았다.

## 구조는 가깝지만 즉시 실행 후보로 확정하지 않은 연구

- [Human-Human-AI Triadic Programming](https://arxiv.org/html/2601.12134): 실제로 ‘두 인간+각자의 AI’ 조건을 포함한다. 단순한 다중 에이전트 연구와 구별되는 중요한 비교다. 공개 과제·프롬프트·설문은 확인했지만 공식 시스템 코드와 원 로그를 확보하지 못했다.
- [SeeSawBot 저자 PDF](https://wongyihe.github.io/assets/pdf/Wang%20et%20al.%20-%202026%20-%20SeeSawBot%20An%20LLM-Driven%20Chatbot%20Mediating%20Across%20Private%20and%20Shared%20Slack%20Channels%20to%20Support%20Team.pdf): private/public Slack 공간 간 중재가 핵심이다. 팀 관계·동의·인지의 참고이며 공개 실행 코드는 미확보다.
- [InquiryBits](https://arxiv.org/html/2606.02763): 개인 AI 대화를 선택적으로 공유하는 구조는 매우 가깝다. 80명 연구는 공유 의향 평가이며 정보 재사용의 정확도·팀 지식 오류 감소를 측정한 결과로 사용하지 않는다.
- CoNode는 앞선 기관 초록 확인에 더해 출판사 본문 접근을 시도했지만 본문과 공식 구현 확보를 완료하지 못했다. 공개 실행 후보로 올리지 않는다.
- MindCoder는 현재 사이트에서 협업 기능을 안내하지만 원 논문은 빠르고 유연한 분석을 주로 다룬다. 현재 제품 기능과 출판 당시의 실험 구조를 동일하게 보지 않는다.

## 현재 우선순위와 평가 선정

1. **CollabCoder**: 개인 해석·공동 논의·공유 해석 산출물을 실제 비교할 주 후보. 먼저 두 명의 작업 공간과 저장 경로를 띄우고, 공개 샘플로 기본 흐름을 검증한다.
2. **CHOIR**: 공동 문서의 갱신과 후속 재사용이 중심일 때 주 후보. CollabCoder와 평가 단위가 달라 서로의 논문 수치를 직접 비교하지 않는다.
3. **CHAP**: 승인 주체와 팀 승인 규칙을 명시적으로 가진 강한 통제 비교군.
4. **Beyond Memory / git-bob**: 위키 기반 연구 기록과 코드 검토의 실무 대조군. 원 논문에 없는 QA 성능 수치를 만들어서 인용하지 않는다.

원 연구 지표를 따른다면 합의도·다양성·시간·부담과 같은 협업의 trade-off를 측정할 수 있다. 우리 문제의 중심 지표는 **근거와 조건을 유지한 재사용, 개인 판단/공동 결정 상태 구분**이다. 양쪽을 같은 것으로 취급하지 않고, 어떤 기존 협업 능력을 개선해 어떤 인계 오류가 줄었는지 연결해야 한다.

‘강한’은 우리 데이터에서 이미 최고 성능을 확인했다는 의미가 아니다. 이미 근거·확신·공동 결정 또는 승인 규칙을 갖춘 방법을 동등한 정보와 비용 조건에서 비교하겠다는 의미다. 협업 구조가 없는 일반 메모리 QA를 쉽게 실행할 수 있다는 이유만으로 주 baseline으로 돌아가지 않는다.
