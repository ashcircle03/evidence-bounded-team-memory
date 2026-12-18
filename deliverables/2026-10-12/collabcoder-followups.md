# CollabCoder 후속 및 인용 연구 확인

확인일: 2026-10-12. 대상은 Gao 등의 CHI 2024 정성분석 CollabCoder, DOI `10.1145/3613904.3642002`다. 2026년 동명의 프로그래밍 코드 생성 논문과 구분한다.

> 후속 재선정: [2026-10-13 협업 baseline 조사](../2026-10-13/collaboration-baselines-second-pass.md). 실제 다인·AI 협업 비교 목적에서는 PiSAs와 Scaffolded-DR이 더 직접적이며, 아래 Agent-as-Peer-Debriefer 우선 판단은 자동 정성분석 비교에 한정한다.

## 선정에 주는 결론

최근 같은 연구진의 **Agent-as-Peer-Debriefer(2026)**는 실행 스크립트, 프롬프트, 데이터, 정답 코드북, 기존 생성 결과를 공개해 최신 자동 분석 비교 후보로 우선 검토할 만하다. 그러나 동료 검토를 AI 에이전트로 시뮬레이션하며, 여러 인간–AI 쌍의 합의·인계 실험을 수행한 것은 아니다.

실제 인간 팀의 해석 비교·공동 산출물에는 CollabCoder의 구조적 관련성이 여전히 있다. 최근 인용 연구 **CollaCode(2025)**는 공동 해석과 변경 이력의 공개 구현을 추가하지만, LLM 보조 및 통제된 성능 비교는 제공하지 않는다. 따라서 최신 자동 분석 후보와 인간 협업 후보를 서로 다른 평가 단위로 다룬다. 우리 데이터에서 강한 성능을 입증한 시스템은 아직 없다.

이번 작업은 원문·참고문헌·공개 저장소의 정적 확인이다. 설치, 모델 호출, 원 논문 수치 재현, 참가자 실험은 수행하지 않았다.

## 같은 연구진의 후속 연구

### Agent-as-Peer-Debriefer · 2026

[원문 v3](https://arxiv.org/html/2605.24600v3) · [게재 상태](https://arxiv.org/abs/2605.24600) · [공식 코드](https://github.com/NenRinCake/Agent-as-Peer-Debriefer)

- CollabCoder 저자 Jie Gao가 교신저자이며, 참고문헌에 해당 CHI 2024 논문이 있다. arXiv와 저자 홈페이지는 **EMNLP 2026 Main 채택**으로 표기한다. 최초 공개는 2026-05-23, 확인한 v3는 2026-08-31이다.
- 계층형 분석 에이전트가 코드·하위 주제·주제를 만들고, 이론·자료·실용 관점의 검토 에이전트가 유지·이름 변경·재배치·병합·분할한다. 각 관점을 독립 비교하며, 실제 인간 팀의 동시 협업을 평가하지 않는다.
- Scrum 39개 인터뷰의 두 RQ와 UCSB 10개 인터뷰로 평가한다. GPT-5, DeepSeek-V3.2, Qwen3.5-Plus를 사용하고, 무검토 생성 및 관점 없는 재검토와 비교한다.
- 원 논문의 ScrumRQ1/GPT-5 예: Match Rate **23.6% → 46.9%, +23.3%p**. 이 수치는 해당 조건에서 가장 높은 Applied 관점의 결과다. 모든 관점·데이터의 일률적 개선치로 일반화하지 않는다.
- 지표는 인간 코드북에 대한 Recall·Match Rate와 Code Diversity다. Match Rate는 인간 참조와의 정렬이며 사실 정확도와 다르다. all-MiniLM-L6-v2의 cosine을 `(s+1)/2`로 변환한 후 0.7로 매칭하므로 raw cosine 임계값 0.7과 혼동하지 않는다.

확인 commit: `be627265167cb4dc45f5c4faad04df46ac87738d`.

저장소에 `scripts/run_gpt.py`, `run_deepseek.py`, `run_qwen.py`, `prompt.py`, 데이터 4개와 기존 출력 JSON 1,920개가 있다. 생성은 모델 API를 쓰고 임베딩 평가는 CPU가 기본이므로 로컬 GPU는 필수 조건이 아니다. 공개 requirements는 CUDA 11.8용 torch를 고정하고 데이터 경로는 Windows 형식이며, 기본 실행 관점은 `refine`다. macOS에서는 의존성·경로를 맞추고 평가 관점을 명시해야 한다. 파일 공개를 무수정 실행 또는 성능 재현 성공으로 표시하지 않는다.

출처: [고정 버전 코드](https://github.com/NenRinCake/Agent-as-Peer-Debriefer/tree/be627265167cb4dc45f5c4faad04df46ac87738d), [실행·평가 구현](https://github.com/NenRinCake/Agent-as-Peer-Debriefer/blob/be627265167cb4dc45f5c4faad04df46ac87738d/scripts/run_gpt.py).

### MindCoder · 2025 preprint

[원문](https://arxiv.org/html/2501.00775) · [공식 코드](https://github.com/gaojie058/MindCoder)

현재 원문 제목은 *Efficiency with Rigor! A Trustworthy LLM-powered Workflow for Qualitative Data Analysis*다. 이전 제목에도 MindCoder가 사용됐으며, 같은 arXiv ID의 버전들을 별개 논문으로 세지 않는다. Gao 등이 작성했고 CollabCoder를 직접 인용한다.

원문 → 코드 → 하위 주제 → 주제의 분석 과정에 원문 검증, 메모, 프롬프트 수정·이력과 인간 개입을 넣는다. 12명 분석자의 Atlas.ti AI Coding 비교와 외부 전문가 2명의 산출물 평가가 있다. 사용자 설문의 도구 간 차이는 통계적으로 유의하지 않았다고 명시한다. 기술 평가의 Consistency는 단계 간 단어 보존 중심 지표이므로 의미적 근거 충족과 동일하게 해석하지 않는다.

확인 commit: `613d08d5bfd846adae39115ad705f294850e7ecf`. React/Vite/TypeScript frontend, Node/TypeScript backend와 모델 API 연결을 공개한다. 현재 앱 저장소와 원 논문 실험 당시 구현의 완전한 일치는 검증하지 않았다. 원 연구는 개별 분석자의 해석·통제 평가이며 여러 인간–AI 쌍의 팀 승인을 평가한 것은 아니다.

### From Noise to Nuance · HCI+NLP 2025

[정식 출판물](https://aclanthology.org/2025.hcinlp-1.20/) · [참고문헌 포함 원문](https://aclanthology.org/2025.hcinlp-1.20.pdf)

같은 연구진의 position paper이며 CollabCoder를 인용한다. 주관적 annotation의 불일치를 잡음으로 제거하기보다 사람의 서로 다른 해석으로 다루자고 제안한다. 팀의 합의를 사실 정확도로 대체하지 않아야 한다는 평가 설계에 참고할 만하다. 실행 가능한 새 baseline이나 통제된 성능 비교 결과로 사용하지 않는다.

## 다른 연구진이 CollabCoder를 인용한 최근 연구

### CentaurTA · ACL 2026 Findings

[정식 출판물](https://aclanthology.org/2026.findings-acl.778/) · [원문](https://aclanthology.org/2026.findings-acl.778.pdf) · [논문이 연결한 저장소](https://github.com/Tom-Owl/CentaurTA)

서론과 참고문헌에 CollabCoder가 있다. Actor가 분석하고 Critic이 검토하며, 전문가가 수정·확정한 피드백으로 역할별 프롬프트를 개선한다. 모의 전문가 GPT-5.2는 검토 초안을 만들고 실제 전문가가 최종 감독한다. 여러 인간–AI 쌍의 공동 지식 인계와는 다르다.

MindCoder와 Atlas.ti를 비교하고, 코드 18개·주제 12개 rubric의 제약 충족률 및 전문가–Critic 일치도를 측정한다. 근거의 충분성·과도한 추상화·지원되지 않는 인과 해석 등의 평가 요소는 유용하다. ‘20회 이후 90% 이상’은 특정 문서 조각에서 전문가 판단과의 일치도이며 보편적인 정답률이 아니다.

**논문의 공개 주장과 실제 제공 범위에 차이가 있다.** 확인 commit `4ab7f36ba378d3b0574b1ac00add787a2c1eed89`의 전체 tree는 README, 프롬프트 5개, 연구 배경 3개, Dreaddit 자료뿐이다. 실행 코드·rubric 라이브러리·USRS/ASP 전체 데이터는 확인되지 않았다. README도 전체 자료를 acceptance 이후 공개하겠다고 적는다. 현재 상태에서는 즉시 실행할 baseline으로 확정하지 않는다.

### Co-Refine · 2026 preprint

[원문](https://arxiv.org/html/2604.19309)

CollabCoder를 관련 연구와 기능 비교표에서 직접 인용한다. 임베딩 기반 일관성·시간에 따른 코드 의미 변화 탐지, 제한된 LLM 피드백, 코드 정의 갱신, 협업 불일치 해결 패널과 변경 이력을 설계한다. 개인 해석의 변화와 팀 해석 조율에 가까운 후속 방향이다.

요구사항 인터뷰 3명, 초기 사용자 연구 5명, 합성 segment를 이용한 파이프라인 검증이 있다. SUS 77.77은 초기 사용성 결과이며 협업 오류 감소의 대조 실험 결과가 아니다. 원문은 소스·프롬프트·평가 데이터가 **저자에게 요청 시 제공**된다고 명시한다. 공개 실행 저장소는 확보하지 못했으며 저자에게 메시지를 보내지 않았다.

### CollaCode · EuroVis 2025 Short Papers

[정식 출판물](https://diglib.eg.org/items/645e27d1-4f62-43f1-872a-740e10e9f211) · [원문](https://diglib.eg.org/server/api/core/bitstreams/f91f8196-2324-4c09-b774-515b2e0cb57c/content) · [공식 코드](https://github.com/ArielMant0/collacode)

논문 제목은 *Seamless Collaborative Coding with Visualization*. 참고문헌의 `[GGL*24]`가 대상 CollabCoder DOI와 일치한다. 별도 연구진의 인간 협업 시스템이며 LLM 보조를 주된 방법으로 제공하지 않는다.

여러 사람이 공동 태그 계층을 만들고 개인 태그를 비교하며 불일치를 해결한다. 분석 iteration 사이의 태그 병합·분할·연결을 보존하고 시각화한다. 3명이 388개 게임을 9개월 분석하며 개발했지만 공식적인 시스템 평가를 아직 하지 않았다고 원문에 명시한다. 협업 결정의 메모·논의·결정 provenance는 시스템 밖에서 이루어졌다는 한계도 있다.

확인 commit: `9be53abf7ed35d8dea55931d2a598e30cfbfc45c`. Vue/Vite frontend, Flask/SQL backend, Dockerfiles와 MIT 라이선스, 데모 CSV를 확인했다. `evidence.csv`, `code_transitions.csv`, `tag_assignments.csv`, `objections.csv`, IRR 관련 CSV가 있다. AI 추론이 없는 이 시스템 자체에는 GPU가 필요하지 않다. 실험 수치는 제공되지 않으므로 협업 UI·변경 이력 통제군으로 검토한다.

### GATOS · Humanities and Social Sciences Communications 2026

[정식 출판물](https://www.nature.com/articles/s41599-026-06508-5)

2026-01-21 발표. CollabCoder를 참고문헌에서 직접 인용한다. 공개 가중치 모델과 NLP 기법으로 합성 자료 3종의 theme·sub-theme를 복원하는 자동 분석 방법이다. 팀이 함께 분석하는 협업 시스템이 아니다. 자료 공개 문장은 저자 GitHub 계정으로만 연결하며, 이번 조사에서 해당 연구의 완전한 코드·자료 묶음은 확보하지 않았다. 최신성만으로 우리 협업 주 baseline에 올리지 않는다.

## 인용으로 확정하지 않은 항목

- **SCALE · ACL 2025**, **LLMCode · 2025**: 관련 방법이지만 확인한 원문에서 대상 CollabCoder의 직접 인용은 찾지 못했다. 검색 서비스의 ‘비슷한 논문’ 목록을 citation 관계로 취급하지 않는다.
- **CollabCoder: Plan-Code Co-Evolution ... · ACL 2026 Findings**: 다른 저자들의 프로그래밍 코드 생성 연구다. CHI 2024 시스템의 후속으로 분류하지 않는다.
- 현재 `collabcoder.ai` 서비스도 원 CHI 논문의 저자·프로젝트와 연결된 동일 서비스로 확인되지 않았다.

## 다음 비교 설계를 위한 판단

1. 자동 해석 품질을 정량 비교한다면 **Agent-as-Peer-Debriefer**의 공개 데이터·코드와 no-refinement/self-refinement 대조군이 유용하다. 평가 관점을 사전에 고정하고 Recall·Match Rate·다양성·비용을 함께 비교한다. 이 논문을 이겼다는 것만으로 인간 팀의 인계 효과를 입증할 수는 없다.
2. 실제 인간들의 해석 공유·공동 산출물·재사용을 연구한다면 **CollabCoder**, 최근 provenance 대조군 **CollaCode**, 앞서 확인한 **CHOIR**를 작업 구조에 따라 고른다. 각 시스템의 원 과제와 우리 적용 과제를 명시한다.
3. ‘근거·조건·개인 검토·팀 승인 상태가 후속 재사용에서 보존되는가’에는 참조 코드북 정렬 외의 오류 라벨이 필요하다. baseline의 원 평가를 유지하면서, 우리 과제에서 무엇을 추가로 측정하는지 분명히 한다. 합의도나 의미 유사도만으로 사실성·팀 승인 보존을 주장하지 않는다.

앞선 비교: [협업 baseline 추가 조사](./collaboration-baselines-expanded.md).
