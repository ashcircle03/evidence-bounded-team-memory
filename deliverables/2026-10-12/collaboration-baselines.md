# 협업 구조에서 재현 가능한 baseline 검토

2026-10-12 · AI-mediated collaborative knowledge formation

> 추가 조사에서 CollabCoder의 공식 구현과 협업 비교 실험을 확인했다. 개인 AI 해석을 공동 결정으로 통합하는 작업의 최신 우선 검토는 [추가 조사](collaboration-baselines-expanded.md)를 따른다. 아래는 CHOIR/CHAP 중심의 1차 조사 기록이다.

## 현재 선정 판단

**CHOIR를 협업 지식 형성의 주 비교 후보로, CHAP을 명시적인 승인·인계 상태를 갖춘 강한 보조 비교 후보로 권한다.** Envisioning Sensemaking은 개념적으로 가까운 선행연구로 유지한다. Hindsight·MemTX는 기억·검증 기능의 부분 비교 대상으로 둔다.

CHOIR는 개인 질의응답 → 동료와 공유 → 대화에서 지식 추출 → 관리자 검토 → 공유 문서 갱신 → 다른 구성원의 재사용이라는 흐름을 실제 구현했다. CHAP은 사람·에이전트의 작업, 수정, 승인, 그룹 의사결정, 인계를 구조화하며, 개인 승인과 규칙에 따른 집단 승인을 이미 구별한다. 추천은 문제 적합성과 재현 자산에 근거한 판단이며, 우리 평가에서 성능 우위를 측정한 결과가 아니다.

**현재 조사에서는 ‘여러 인간–AI 쌍의 해석·팀 수용·후속 재사용’을 모두 평가하면서 코드·원 데이터·채점·비교 점수를 완비한 단일 조합은 확인하지 못했다.** 구현의 재현 가능성, 원 논문 실험의 재현 가능성, 우리 과제의 강한 성능 기준선은 각각 확인해야 한다.

## 확인 기준과 범위

- 협업 단위: 여러 인간 또는 사용자, AI와의 개별 상호작용, 공유 결과와 후속 재사용이 있는가?
- 기능: 개인 내용과 공유 내용, 제안과 승인, 수정과 재사용을 다루는가?
- 구현: 저자와 연결된 공개 코드, 실제 구현 경로, 실행 명령과 환경이 있는가?
- 평가: 원 연구의 과제·지표·데이터·채점 코드가 어느 정도 공개되어 있는가?

논문 원문, 공식 프로젝트, 저장소의 파일 트리와 핵심 파일을 확인했다. CHAP의 승인 관련 원본 테스트 5개는 실제 실행했다. CHOIR 서버 배포, Slack/GitHub 연결, LLM 추론, 실제 인간 팀 실험, 논문 성능의 재현은 수행하지 않았다.

## 후보 비교

| 후보 | 협업 구조와 문제 적합성 | 공개 재현 자산과 원 평가 | 판단 |
| --- | --- | --- | --- |
| **CHOIR · CHI 2026** | 여러 연구실 구성원의 개인 Q&A, 동료 공유, 지식 추출, 관리자 검토, 공유 문서 갱신과 재사용. 중앙 챗봇을 공동 사용하며 개인별 독립 모델은 원 설계의 필수 요소가 아님 | MIT 코드, 설치·배포 지침, 전체 프롬프트. 4개 연구실·21명·1개월 현장 연구. 공개 오류율 benchmark와 대조군 성능표는 확인하지 못함 | **협업 작업 흐름의 주 비교 후보** |
| **CHAP · 기술 보고서** | 다중 인간·에이전트, 제안·승인·거절·수정·인계·그룹 의사결정. 명시적 승인 규칙을 구현 | Apache-2.0 Python/TypeScript 구현, conformance harness, 원본 테스트. Python 승인 테스트 5개 통과 | **승인 상태 보존을 비교할 강한 후보**. 자연어 재사용 성능은 별도 평가 필요 |
| **Human-Agent Collab · CHI 2026** | 인간·에이전트 참가자를 구성할 수 있는 실험 플랫폼. Hidden Profile로 분산 정보 통합을 평가 | Flask/Vue/Postgres, Docker, 실험 설정, Hidden Profile 프롬프트. 원 Hidden Profile 실험은 인간 1명+에이전트 2명 | **평가 환경·과제 후보**. 지식 형성 알고리즘 자체의 baseline은 아님 |
| **GateMem · 사전 공개 논문** | 여러 사용자·역할·권한이 하나의 공유 기억을 사용하는 합성 환경 | 데이터·7개 baseline·runner·채점·재현 지침. 유용성, 접근 위반, 삭제 후 재노출, MGS | **공유 기억의 권한·삭제 평가에 한정한 보조 경로**. 인간의 검토와 팀 합의를 직접 평가하지 않음 |

출처: [CHOIR 원문](https://arxiv.org/html/2509.20512), [CHOIR 공식 프로젝트](https://choir.cs.vt.edu/), [CHAP 원문](https://arxiv.org/html/2606.09751), [협업 실험 플랫폼 원문](https://arxiv.org/html/2509.18008), [GateMem 코드·데이터·평가](https://github.com/rzhub/GateMem).

## 1. CHOIR: 협업 지식 형성의 주 비교 후보

[공식 구현](https://github.com/wooogler/choir) · 확인 commit: `51e25dfffb943ba71a24729f630f70fc9763caa5`

개인의 AI 질의응답을 공유하고, 동료가 보완한 대화를 문서 갱신 후보로 추출한다. 관리자가 내용을 편집·적용하면 GitHub Markdown 문서가 갱신된다. 권한 있는 관리자의 문서 승인과 구성원 전체의 내용 합의는 구별해야 한다.

원 논문은 GPT-4o, temperature 0, max_tokens 1000, text-embedding-3-small을 사용한다. 현재 구현은 TypeScript, Slack Bolt, OpenAI, GitHub API, FAISS/QMD를 결합하며 계속 확장되고 있다. 현재 commit의 실행과 원 논문 당시 조건의 재현을 같은 것으로 보고하지 않는다. API 기반 경로는 로컬 GPU 없이 구성 가능하다.

확인한 실행 경로는 `pnpm install`, `pnpm build`, `pnpm test`, `pnpm verify`다. 실제 사용에는 자체 Slack 앱과 GitHub 문서 저장소 연결, 모델 API 설정이 필요하다. 이 조사에서는 외부 워크스페이스에 설치하거나 메시지를 보내지 않았다.

구현 경로도 확인했다. `send-update-suggestion-to-manager-action.ts`는 원 대화의 링크와 추출 내용을 관리자에게 전달한다. `document-update/`에는 추출, 제안 검토, GitHub 반영 핸들러가 있다. 이미 사람의 검토와 원 대화 연결을 제공하므로 비교에서 이 기능을 생략하면 안 된다.

원 연구는 현장 로그와 인터뷰를 분석한 탐색적 배포 연구다. 107개 질문과 38회 문서 갱신은 사용량이며 정확도나 오류 감소율이 아니다. 논문도 통제된 기준선의 어려움과 인과 효과를 확정할 수 없는 평가 범위를 설명한다. 원 필드 데이터·동일 팀의 재실험까지 현재 확보했다고 주장하지 않는다.

근거: [원문 §4–5](https://arxiv.org/html/2509.20512), [확인한 README](https://github.com/wooogler/choir/blob/51e25dfffb943ba71a24729f630f70fc9763caa5/README.md), [구현 구조](https://github.com/wooogler/choir/blob/51e25dfffb943ba71a24729f630f70fc9763caa5/docs/architecture.md).

## 2. CHAP: 승인·인계 상태의 강한 비교 후보

[공식 구현](https://github.com/BrightbeamAI/chap) · 확인 commit: `470b5ba95849dc9b6be65bd220a5d3799b393bcc`

Core는 작업과 참여자, 감사 로그를 관리하고 Review는 승인·거절·수정을 관리한다. Handoff, Deliberation 등의 profile이 인계와 집단 의사결정을 추가한다. 실제 Python Review 구현은 지정된 검토자 전원의 승인인 `all_approve`와 서로 다른 승인자의 정족수인 `quorum:n`을 지원한다. 반복된 동일인의 승인은 정족수를 추가로 충족하지 않는다.

Python 패키지는 3.10 이상을 요구하며 Core는 런타임 의존성이 없다. 이번 실행은 Python 3.14.5, CPU, 모델/API 호출 0회로 진행했다. 원문 설명은 v0.2, 확인한 Python 패키지는 0.3.1이므로 버전을 고정한다.

원본 `tests/test_review.py`에서 fixture 없이 실행 가능한 다음 5개 테스트의 함수 본문을 AST로 추출해 실행했다. pytest가 설치되지 않아 표준 unittest runner를 사용했으며 테스트의 assert와 로직은 변경하지 않았다.

| 원본 테스트 | 확인한 동작 | 결과 |
| --- | --- | --- |
| 전원 승인 | 마지막 지정 검토자가 승인하기 전에는 검토 중 상태 유지 | PASS |
| 중복 승인 | 동일인의 두 번째 승인으로 집단 승인 완성 불가 | PASS |
| 정족수 승인 | 서로 다른 2명 승인 시 `quorum:2` 완료 | PASS |
| 지원하지 않는 승인 규칙 | 해당 Review profile이 처리할 수 없는 규칙 거절 | PASS |
| 검토자 없는 필수 검토 | 완료 요청 거절, 기존 작업 상태·산출물 유지 | PASS |

소스 패키지 파일 23개의 Git blob SHA-1을 공식 commit의 트리와 대조했다. 모두 일치한다. [원본 테스트](https://github.com/BrightbeamAI/chap/blob/470b5ba95849dc9b6be65bd220a5d3799b393bcc/packages/coordinator-py/tests/test_review.py#L146).

**이 결과는 승인 상태 처리의 실행 증거다.** 전체 conformance harness 통과, LLM이 상태를 올바르게 설명하는지, 다른 인간–AI 쌍이 주장과 조건을 재사용하는지의 성능 결과는 아니다.

자연어 재사용 비교에 넣으려면 동일한 LLM reader가 CHAP 기록을 읽는 연결부가 필요하다. 이를 우리가 작성한 어댑터라고 표시하고, 공식 CHAP의 QA benchmark나 원 논문 재현이라고 부르지 않는다. 비교 시 우리 방법에만 승인 정보가 주어지지 않도록 동일한 이벤트·원문·예산을 제공한다.

## 3. Hidden Profile: 기존 협업 과제와 지표를 얻는 경로

[공개 플랫폼](https://github.com/neuhai/human-agent-collab) · 확인 commit: `b6c99535f57f2bf36f8bf568ccc3e3bfc14da930`

개별 참가자에게 분산된 고유 정보를 토론에서 통합해야 최선의 선택지를 찾는 과제다. 원 논문의 지표는 팀 의사결정 정확도, 고유 정보 언급 비율·첫 언급 시간·주장에 반영된 여부, 메시지량, 대화 균형과 설문이다.

원 Hidden Profile 실험은 참가자 16명, 각 세션 인간 1명과 GPT-4o 에이전트 2명이다. 여러 인간이 각각 개인 AI를 두는 조건으로 변경하면 확장 실험이다. 원 실험의 직접 재현으로 표시하지 않는다.

저장소의 실제 실험 등록과 `hiddenprofile_agent_prompt.txt`를 확인했다. 원 실험의 배정 PDF, 완전한 세션 데이터와 분석 스크립트는 현재 확보하지 못했다. README의 실행 설명은 충분히 구체적이지만 이것만으로 원 논문 수치 재현 준비가 완료된 것은 아니다. 공개 트리에서는 별도 LICENSE 파일도 확인하지 못했다.

[원문 §4.2](https://arxiv.org/html/2509.18008), [구현](https://github.com/neuhai/human-agent-collab/blob/b6c99535f57f2bf36f8bf568ccc3e3bfc14da930/backend/config/experiments.py), [프롬프트](https://github.com/neuhai/human-agent-collab/blob/b6c99535f57f2bf36f8bf568ccc3e3bfc14da930/backend/agent/prompts/hiddenprofile_agent_prompt.txt).

## 즉시 실행 후보에서 보류한 자료

- **Collaborative Memory**: 사용자–에이전트–자원, 사적/공유 기억과 동적 권한을 직접 다룬다. 원문에서 GPT-4o 기반 구현과 정확도·자원 사용 평가를 확인했다. 이번 검색에서는 저자 공식 코드와 전체 실행 패키지를 확보하지 못했다. 논문 기반 재구현과 공식 구현 재현은 구별한다. [원문](https://arxiv.org/html/2505.18279).
- **AIM + MUMBench**: 다중 사용자 기억의 생성·조회·수정·삭제와 공개 범위 분류를 평가한다. 원문과 Microsoft Research 페이지는 확인했지만 공식 코드·672개 상호작용 데이터·채점 패키지의 다운로드 경로는 확보하지 못했다. [원문](https://arxiv.org/html/2609.12320), [저자 기관 페이지](https://www.microsoft.com/en-us/research/publication/aim-a-privacy-aware-interoperable-memory-framework-for-multi-agent-multi-user-llm-systems/).
- **CoNode**: 팀–AI의 공유 작업 흐름과 지식 재사용을 다룬다는 출판 기관 초록을 확인했다. 공식 코드 확보는 미완료이므로 실행 가능 후보로 확정하지 않았다. [저자 기관 페이지](https://scholars.cityu.edu.hk/en/publications/conode-visualizing-workflows-for-knowledge-reuse-and-recombinatio/).

미확보는 비공개 또는 부재의 증명이 아니다.

## 멘토 피드백과 연결하는 선정 방법

멘토가 요구한 ‘강한 baseline → 기존 평가 → 개선 폭 → 우리 시나리오 적용’을 유지하되, 기존 평가가 무엇을 입증하는지 맞춰야 한다.

1. **협업 지식 형성 자체를 유지한다면** CHOIR와 CHAP을 동일 자료에서 비교할 수 있도록 구성한다. 재사용 답변의 정확도·조건 보존, 승인 주체·팀 규칙 구분, 정상 수용의 과잉 보류, 토큰·시간을 평가한다. 이는 새로 정하는 공통 평가이며 기존 공개 benchmark를 그대로 재현하는 경로라고 주장하지 않는다.
2. **기존 협업 과제·지표를 출발점으로 삼으려면** Hidden Profile의 자료·설정 공개 상태를 먼저 완성하고, 분산 정보 통합과 팀 의사결정 정확도를 사용한다. 승인·근거 상태 보존은 별도 세부 평가로 추가한다. 실제 인간 평가와 LLM 대리 사용자 실험도 구별한다.
3. **공개 데이터·runner·채점이 바로 필요한 경우** GateMem은 구현 자산이 잘 갖춰진 보조 경로다. 연구의 주제가 권한·삭제 후 재사용으로 이동하는 범위를 명시해야 한다. 접근 허용을 팀의 내용 수용으로 해석하지 않는다.

현재 가장 설득력 있는 비교 질문은 **이미 관리자 검토를 갖춘 CHOIR, 이미 전원/정족수 승인을 갖춘 CHAP에서도, 다른 인간–AI가 해석·조건·승인 상태를 재사용할 때 오류가 남는가**다. 그 실패를 측정하기 전에는 우리 개입의 추가 효과나 어느 방법이 최강인지 확정하지 않는다.

## 확인한 산출물

- `chap-review-smoke.py`: 원본 승인 테스트 5개의 AST 추출 runner.
- `chap-review-smoke-result.txt`: 실행 결과와 범위.
- `chap-source-manifest.json`: commit과 소스 파일 blob 해시.
- 원본 코드 검사본은 `/private/tmp/collab-baseline-audit/chap`에 있다. 영구 vendor 복제본으로 취급하지 않는다.
