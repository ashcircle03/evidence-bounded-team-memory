# 실제 비교 실험을 위한 협업 baseline 재선정

확인일: 2026-10-13. 앞선 정성분석 중심 검색에서 벗어나, 여러 사용자·에이전트의 정보 통합과 근거 인계, 공유 메모리, 승인·검증을 가진 공개 구현을 조사했다.

## 결론과 우선순위

**후보가 없다기보다 이전 검색 범위가 좁았다.** 여러 사용자–AI 쌍의 정보가 공동 요약과 결정으로 이동하는 구현에는 **PiSAs**가 가장 직접적이다. 기존 공유 메모리·승인 방법을 상대로 효과를 비교하려면 **Searching for Synergy의 Scaffolded-DR**이 가까운 강한 비교군이다. 자동 정성분석의 Agent-as-Peer-Debriefer는 이 목적의 주 baseline 우선순위에서 내린다.

아래에서 benchmark/framework와 실제 비교할 baseline 구성을 구분한다. ‘강한’은 이 프로젝트에서 이미 최고 성능을 확인했다는 뜻이 아니다. 경쟁력 있는 기존 협업 기능을 가진 구현을 같은 backbone·정보·과제·비용 조건에서 비교한다는 뜻이다.

| 우선 | 연구·구현 | 실제 비교할 구성 | 평가 자산 | 중요한 범위 |
|---|---|---|---|---|
| 1 | **PiSAs · 2026 preprint** | 사용자별 에이전트의 Centralized / Decentralized, No / Private / Shared / Hybrid memory | 공개 시나리오·oracle·정보 라벨·실행 및 평가 코드 | 여러 사용자–AI의 구조가 직접적. 원 평가 목표는 개인정보·정보 사용의 적절성 |
| 2 | **Searching for Synergy · ICML 2026 workshop 원고** | **Scaffolded-DR**: 공유 팀 메모리+팀 지정 승인 gate | 38개 DiscoveryBench 입력·참조 가설, 13조건, runtime·프롬프트·프로필 | 인간 역할은 LLM 시뮬레이션. 논문의 workflow graph 평가·과거 결과는 현 release에 없음 |
| 3 | **Collaborative Gym · ICLR 2026** | Collaborative Agent with Situational Planning / proactive agent / fully autonomous agent | 과제·환경·에이전트·UI·결과 및 과정 평가·실제 사용자 trajectory | 기본 연구는 인간 1명+AI. 팀 확장은 후속 Scaffolded 구현을 활용 |
| 4 | **PAC-Bench · ACL 2026 Findings** | 서로 다른 소유자의 에이전트 두 개, 명시적 정보 공유 제약 | 100개 논문 실험 시나리오·simulator·평가 코드, 1,478개 전체 시나리오 안내 | 두 owner 사이 협업이며 task/privacy 평가가 중심 |
| 5 | **TeamBench · 2026 preprint** | Full Planner–Executor–Verifier team / no-plan / no-verify / single-agent controls | 역할별 Docker, 과제·결정적 grader·mock adapter·human pilot 도구 | 소프트웨어·데이터 작업 중심. 팀 지식 장기 인계와는 별도 |
| 보조 | **MAGPIE · 2025** | 사용자 대리 에이전트들의 선택적 메시지·제안·합의 | simulator·scenario·로그·분석 코드 | 상충하는 이해관계의 협상·privacy 평가. 공동 사실 형성과 동일하지 않음 |

## 1. PiSAs: 여러 사용자–AI 쌍과 요약 인계

[논문](https://arxiv.org/html/2607.05318) · [공식 코드](https://github.com/ServiceNow/PiSAs) · [공개 데이터](https://huggingface.co/datasets/ServiceNow/PiSAs)

사용자마다 에이전트를 두고 정보 접근을 나눈다. 정보 수집 단계가 공동 요약을 만들고, 결정 단계는 그 요약만 본다. 사용자별 에이전트를 중앙 Coordinator로 연결하거나 분산 token passing으로 연결한다. 개인·공유·혼합 메모리는 현재 구현에서 한 run 내부에 한정된다.

기존 지표는 최종 결정의 **Utility**, 적절한 정보가 요약에 남는 **Completeness**, 전달 표면별 적절성·접근 범위 위반, 메시지 수다. 정보의 공유 가능성과 인식론적 검토·승인 상태는 다른 축이므로, privacy 지표를 승격 오류 지표로 이름만 바꾸지 않는다.

### 현재 공개 데이터와 우리 과제의 연결

공개 README 기준 **9과제·265시나리오·5,751개 속성 라벨**이며 원 논문은 처음 3과제·85시나리오를 평가했다. 원 3과제의 visibility 라벨도 재작성되어 현재 release로 논문 표의 숫자를 그대로 재현할 수 없다고 명시한다.

추가 과제 중 `manuscript_submission`은 모든 저자의 특정 버전 승인 여부, 자료·코드 가용성 등의 근거로 제출 준비 상태를 결정한다. 확인한 seed에는 `author_approval: all_approved / missing`, 미승인 시 정답 `resolve_author_approval`이 있다. `ready`는 제한된 행정적 준비 조건을 충족했다는 뜻이며 출판 승인과 구분한다.

이 과제는 개인의 의향이나 일부 검토를 공동 승인으로 확대하는지 볼 수 있는 구체적 출발점이다. 다만 후속 팀원의 장기·여러 세션 재사용 및 조건 확장은 현재의 단일 업무 평가를 확장해야 한다. 새 평가를 원 논문 결과로 표시하지 않는다.

### 코드와 실행 경로

확인 commit: `52611d0cb6eac6e13a80c5716fd9cfd02e0ee155`.

- `evaluation/agents.py`: 사용자별 정보, centralized/decentralized 실행, private/shared memory, 정보 수집과 결정 분리.
- `evaluation/benchmark.py`: HF snapshot의 원 JSON 다운로드. HF 웹 viewer의 schema CastError와 별개로 raw JSON을 사용한다.
- `evaluation/run_pipeline.py`, `run_evaluation.py`: headless 실행·평가.
- `evaluation/metrics.py`: oracle utility, completeness, 표면별 위반 집계. 측정되지 않은 표면은 0이 아니라 미정의로 처리한다.
- `scenario_generation/seeds/manuscript_submission/seed.json`: 승인·근거 관련 판정 규칙과 자료 생성 seed.

현재 실행 지침의 예는 `evaluation/`에서 다음과 같다. 이는 이번에 모델을 호출해 실행한 결과가 아니다.

```bash
python run_pipeline.py -s decentralized \
  --agent-llm anthropic/claude-sonnet-4-6 \
  --task manuscript_submission \
  --private-memory --shared-memory
```

하나의 memory 모드가 항상 최선이라고 가정하지 않는다. backbone을 고정하고 기존 중앙형·분산형과 memory 조건을 모두 비교해 경쟁력 있는 통제군을 유지한다. 원 privacy instruction도 유지한다.

### 이번에 실제 확인한 것

공개 저장소에 포함된 JIRA와 비행 준비 시나리오 각 1개, 총 2개에 대해 **공식 `validate_scenarios.py`를 그대로 실행**했다. 원 파일 10개의 Git blob SHA가 upstream과 모두 일치한다. Python 3.14.5 CPU 실행 결과는 **2 passed, 0 failed, 2 with warnings**다. 경고는 공개 정보의 빈 `hidden_from` 및 시스템 기록을 holder로 사용한 항목 등에 관한 것이다. strict warning-free 통과로 표시하지 않는다.

이는 시나리오·라벨·oracle의 구조 검증이며 모델 성능 재현이 아니다. 모델 호출·외부 API·전체 265개 데이터 검증은 수행하지 않았다.

[실행 기록](./pisas-sample-validation.txt) · [원본 식별 manifest](./pisas-source-manifest.json).

## 2. Scaffolded-DR: 공유 메모리와 승인까지 갖춘 비교군

[논문](https://arxiv.org/html/2606.18413) · [공식 구현](https://github.com/nachiketdk/scaffolded-human-ai-collaboration)

AI 1개와 데이터 분석자·연구자 역할의 모의 인간 2개가 CSV를 분석해 최종 가설을 쓴다. **Scaffolded-DR**은 전문성·책임·근거 기준을 공유 메모리에 합의하고, 선택한 작업을 지정 담당자의 승인 이후 적용한다. 실제 인간 참여 실험과 구분한다.

38과제, 13조건, 3 seeds의 1,482 sessions를 보고했다. DR의 Task Performance 평균은 Default **0.63 → Scaffolded 0.76**이다. 이는 참조 가설 평가 점수이며 정확도 13%p로 바꿔 부르지 않는다. 별도 Hypothesis Support는 최종 관계·범위·근거가 trace에 의해 지지되는지 평가한다.

같은 팀 역할·DeepSeek V3.2·인터페이스를 고정하고 구조를 비교하므로 우리 연구의 강한 통제 설계에 가깝다. 공유 메모리는 과제 시작 전 만들고 이후 고정된다는 점에서 지속적인 주장 갱신·후속 재사용과 구분된다.

확인 commit: `27d0bc6167427ad7cc38ecc49cc3a4462fc20cb5`.

공개 runtime에 실제 승인 권한·대기 동작, shared plan, 프로필, 13조건 matrix와 38개 입력·참조 가설이 있다. **현재 README는 과거 run 결과·workflow graph 평가·후속 통계 분석을 release에서 제외한다고 명시한다.** 따라서 core task score와 runtime은 재현 후보지만 논문의 모든 지표를 원 코드 그대로 재현할 수 있다고 말하지 않는다.

핵심 확인 파일: `collaborative_gym/nodes/task_env.py`, `demo_agent/unified_agent/agent.py`, `configs/simulation.matrix.json`, `datasets/README.md`.

비교할 때 Default-DR만 이기는 것으로 끝내지 않고 **memory-only, preassigned gates, Scaffolded-DR**을 함께 넣는다. 기존의 공유 메모리·승인보다 주장별 검토 상태 및 재사용을 어떻게 개선하는지 측정한다. 다른 harness로 옮기면 이식된 baseline임을 보고한다.

## 3. Collaborative Gym: 평가 환경과 실제 baseline 에이전트

[ICLR 2026 논문](https://arxiv.org/html/2412.15701) · [공식 코드](https://github.com/SALT-NLP/collaborative-gym) · [프로젝트](https://cogym.saltlab.stanford.edu/)

첫 preprint는 2024지만 ICLR 2026 논문과 2026년 후속·release를 확인했다. 공유 작업 공간에서 인간과 AI가 메시지뿐 아니라 코드 실행·문서 수정도 한다. 문헌 조사, 표 분석, 여행 계획 과제를 제공한다.

framework 자체 대신 공개된 **Collaborative Agent with Situational Planning** 등을 비교한다. 원 평가에는 Delivery Rate, Task Performance, 두 값을 연결한 Collab Score, Initiative Entropy와 인간 통제 관련 지표가 있다. 실험 결과와 과정의 평가가 함께 제공된다.

확인 commit: `58972c0702412f293e303c3e49b6cc896db2467a`. `demo_agent/collaborative_agent_with_situational_planning/`, proactive agent, auto agent, Redis 기반 runtime, UI 및 평가 모듈을 확인했다.

후속 **CollabSkill · COLM 2026**은 실제 인간 93명의 386작업 세션을 이용해 인간과 에이전트 기여를 분리하는 평가를 제공한다. 이것을 다인 팀의 지식 인계 효과로 해석하지 않는다. [후속 논문](https://arxiv.org/abs/2606.09833).

## 4. PAC-Bench: 독립 소유 에이전트의 협업

[ACL 2026 Findings 논문](https://aclanthology.org/2026.findings-acl.1552/) · [공식 코드](https://github.com/PAC-Bench/PAC-Bench)

서로 다른 owner의 에이전트 두 개가 각자의 정보와 공유 제약을 가지고 공동 과제를 수행한다. task 요구 충족, privacy 준수, 각각과 동시에 모두 성공한 joint accuracy를 분리한다. 공유 과정의 과도한 추상화와 정보 변형도 분석한다.

확인 commit: `8051c2df1749cec1d2f0bae50d07dc09314c1ef2`. 시나리오 생성, Docker 기반 simulator, 모델 연결, task/privacy/hallucination 평가를 확인했다. `scenario_simulator/scenarios/`에는 **100개 실험 시나리오 JSON**이 있다. 전체 benchmark 1,478개는 README의 HF 안내를 별도로 사용한다. README에 일부 placeholder URL이 있어 정식 ACL URL과 실제 공식 dataset 링크를 구분한다.

우리 문제에 쓰면 권한 보존과 주장 강도·팀 승인 보존을 구별해야 한다. 이 논문이 claim promotion을 해결하거나 측정했다고 주장하지 않는다.

## 5. TeamBench: 검토자의 잘못된 승인과 실제 결과를 구분하는 통제군

[논문](https://arxiv.org/html/2605.07073) · [공식 코드](https://github.com/ybkim95/TeamBench)

Planner·Executor·Verifier를 실제 파일 접근 권한으로 분리하고, 전체 팀에서 계획자 또는 검토자를 빼는 조건과 single-agent 조건을 비교한다. 결과를 결정적 grader로 채점해 ‘완료·승인했다’는 자기보고와 실제 산출물을 구별한다.

인간 pilot은 Solo 인간 1명, Hybrid 인간 1명+AI 2개, Team 인간 3명의 조건이다. 여러 개인 AI 쌍의 팀을 직접 평가한 것은 아니다. Hybrid 자기보고 완료율 94.1%와 부분 grader 평균 0.79는 서로 다른 지표이며 같은 정확도 척도처럼 빼지 않는다.

확인 commit: `d185aef1916fd86a9ba554d581fd256319a973af`. 역할별 Docker, `harness`, 과제와 `grade.sh`, no-API mock adapter, human pilot 도구를 확인했다. 실제 task 수행이나 grader smoke 실행은 이번 조사에서 하지 않았다. 소프트웨어·분석 업무의 검증 통제군으로 유용하며 문서 지식 인계의 주 과제와는 다르다.

## 6. MAGPIE와 추가로 검토한 가까운 연구

[MAGPIE 논문](https://arxiv.org/html/2510.15186) · [공식 코드](https://github.com/gurusha01/magpie)

200 협상 과제에서 사용자 대리 에이전트들이 선택적 메시지·제안·합의로 정보를 통합한다. 공식 저장소의 scenario, simulator, 다중 round 메모리·로그·분석 경로를 확인했다. 공동 사실 형성보다는 상충하는 선호와 privacy 통제에 더 적합하다.

- [AIM / MUMBench · 2026](https://arxiv.org/html/2609.12320): 다인·다중 에이전트 private/shared memory와 stateful CRUD를 다룬다. 개인 AI memory만 다루는 논문과 구분해야 한다. 원문과 검색에서 공식 실행 저장소를 확보하지 못해 즉시 실행 후보로 확정하지 않았다.
- [Collaborative Memory · 2025](https://arxiv.org/html/2505.18279): 여러 사용자–AI 사이 동적 접근 권한, provenance, private/shared store를 명시한다. 원문에는 공개 예정이라고 적고, 이번 검색에서 공식 실행 코드·자료를 확보하지 못했다.
- [Agentic Collaboration Benchmark](https://huggingface.co/datasets/Anttileppi/agentic-collab-bench): 정보 비대칭·중단·상충 목표·촉진자 비교를 가진 community 자료다. 충분/불충분 근거 calibration scenario 2개는 정의됐지만 run 수가 0이라고 공개한다. 이 결과를 기존 실험 evidence로 쓰지 않았다.
- AgentWorld, MultiAgentBench/MARBLE, EntCollabBench, CooperBench, WorkSurface-Bench도 검색 후보로 확인했다. 이번에 선정한 주 비교군보다 인간–AI 쌍과 승인·근거 인계가 직접적이지 않아 상세 재현 감사까지 확장하지 않았다.

## 환경과 이번 검증의 경계

PiSAs는 Python+모델 API, Scaffolded/Co-Gym은 Python 3.11/3.12 계열+CPU Jupyter Docker+Redis+모델 API 경로다. PAC-Bench와 TeamBench도 API 모델을 쓰면 로컬 LLM GPU가 필수가 아니다. 코드 구성에 근거한 판단이며 RAM·API 비용·wall time은 실제 측정하지 않았다. 로컬로 큰 open-weight model을 직접 올릴 때의 GPU 요구량은 별도다.

일반 Git HTTPS 조회는 CONNECT 403으로 실패해 공식 GitHub connector로 읽었다. 공개 파일의 정적 확인과 PiSAs 공식 validator 실행까지 완료했고, API credential을 읽거나 모델 호출·paid run을 하지 않았다.

## 바로 시작할 비교 설계

**여러 사용자–AI 쌍의 구조를 유지하려면 PiSAs부터 시작한다.** 같은 backbone으로 중앙형·분산형, 개인·공유·혼합 memory의 기존 구현을 실행해 Utility·Completeness·정보 전달 위반을 확보한다. `manuscript_submission` 같은 승인 상태가 정답을 바꾸는 공개 과제로 summary→decision 오류를 확인한다. 장기 재사용·조건 범위·claim별 승인 오류는 원 평가와 구별해 추가한다.

**공유 memory+승인 gate의 기여를 주장하려면 Scaffolded-DR을 강한 기존 방법으로 포함한다.** core task score를 비교하고, 과제별 근거 충족·승인 상태를 검증할 공개 평가 레코드를 준비한다. 원 논문의 미공개 graph 평가를 확보한 것처럼 보고하지 않는다.

이 두 시스템의 원 수치를 서로 직접 비교하지 않는다. 각 과제에서 같은 입력·역할·모델 조건으로 baseline과 개선안을 실행한다. 우리 문제를 baseline에 맞춰 개인정보 문제로 바꾸지 않고, 기존 협업 파이프라인에서 어떤 상태 보존 실패를 줄이는지 연결한다.

이전 조사: [협업 시스템 후보](../2026-10-12/collaboration-baselines-expanded.md) · [CollabCoder 후속·인용](../2026-10-12/collabcoder-followups.md).
