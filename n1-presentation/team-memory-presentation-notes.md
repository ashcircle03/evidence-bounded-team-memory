# 팀 메모리 발표자 메모

표지에서 팀 이름을 소개하고 “검토자가 충돌을 승인했으면 15분을 쓰기로 한 걸까요?”로 시작한다.

1. 두 보고값, 검토 조치, 시행 결정을 구분한다. 이 예시는 설명용이다.
2. 등록은 Records가 원문과 위치를 보존하고 Retrieval이 과거 후보를 찾는다. Relation이 주장 쌍을 비교해 제안하고 검토자가 공식 조치를 남긴다. 질문 시점의 원문과 이력만 답변에 사용한다.
3. 검토 이벤트는 누가 무엇을 검토했는지 입증한다. 업무값 채택에는 해당 대상과 시행 내용을 담은 근거가 따로 필요하다.
4. 두 세트는 각각 20개 합성 사건으로 구성했다. 같은 사건의 다섯 질문은 서로 연관되므로 신뢰구간도 사건 단위로 계산했다. RAG에도 공개 검토 이력을 줬다.
5. 두 세트의 점수는 동일한 P4다. 개발 최고 단독 후보는 P3 69점이다. 개발 69와 대조 82를 한 버전의 점수로 합치지 않는다.
6. 대조에서 업무 결정 17건 차이가 전체 23건 차이의 가장 큰 부분이다. 일반 사실과 기록 쌍에서는 총 6건 뒤졌다.
7. 개발에서는 P4만 맞힌 24건과 RAG만 맞힌 7건 외에 미합의가 9건이다. 미합의는 각 시스템의 통과 수와 짝비교에서 처리 방식이 다르다.
8. Records의 61개는 기존 연결 전달 여부, Relation은 주어진 주장 쌍의 분류, Answering은 과거 별도 평가다. 전체 서비스 점수와 직접 비교하지 않는다.
9. P3는 검토할 쌍과 주제를 고르고, P4는 업무 결정을 뒷받침하는 문장을 찾는다. 단독 개선 수를 합산해 통합 성능을 예측하지 않는다.
10. P6는 RAG에 13승 1패, 둘 다 통과 12건, 둘 다 실패 5건, 미합의 4건이다. 완료된 7사건에 한정한다.
11. 실제 결제액이나 지연은 측정하지 않았다. 질문 단계의 논리적 호출량과 토큰을 비교했다.
12. 성능 우위의 근거는 특정 합성 사건에서의 이력 질의다. 독립 검증과 같은 계산 예산에서의 비교는 남아 있다.

## 근거 파일

- host-model-answering/evaluation/team_e2e/retrieval_round12_revision/TABLES.md 및 measures.log
- host-model-answering/evaluation/team_e2e/retrieval_round12/TABLES.md
- host-model-answering/evaluation/team_e2e/retrieval_round12_full/partial_axes.log
- deliverables/records-v1/EVALUATION.md
- host-model-answering/evaluation/relation/README.md
- host-model-answering/README.md

## 전체 시스템

```mermaid
%%{init: {"theme":"base","themeVariables":{"fontFamily":"Apple SD Gothic Neo, Pretendard, sans-serif","fontSize":"18px","lineColor":"#526B80","primaryTextColor":"#112F49","clusterBkg":"#F4F7FA","clusterBorder":"#C7D6DF"},"flowchart":{"curve":"linear","nodeSpacing":22,"rankSpacing":26,"wrappingWidth":340,"padding":12,"htmlLabels":true}}}%%
flowchart LR
  subgraph A["A　원문 등록"]
    direction TB
    D["팀 문서 · 작성자 · 시각<br/>출처 ID와 등록 요청 키"] --> I["Gateway · ingest<br/>쓰기 권한과 중복 요청 확인"]
    I --> R["Records · record.append<br/>원문 보존과 주장 구절 연결"]
    R --> S[("기록 버전 Sᵣ<br/>원문 · 출처 · 구절 위치")]
    S --> X["Retrieval · evidence.prepare<br/>버전별 검색 색인 준비"]
  end
  subgraph B["B　관계 제안과 공식 검토"]
    direction TB
    K["Retrieval · history.search<br/>과거 후보 구절 최대 5개"] --> L["Relation · relations.compare<br/>대상 · 속성 · 적용 조건 비교"]
    L --> P["상충 / 공존 / 관계없음<br/>주장 쌍별 판정과 양쪽 근거"]
    P -->|상충 · 공존| V["Records · proposal.submit<br/>검토할 관계 제안 저장"]
    V -. 검토 시 .-> H["검토자 · 승인 또는 반려<br/>기록 쌍 · 주제 · 조치 시각"] --> E["공식 검토 이벤트<br/>권한 확인 후 이력에 추가"]
  end
  subgraph C["C　질문 시점의 근거 검색"]
    direction TB
    Q["자연어 질문 · 조건<br/>선택한 모델과 기록 버전"] --> G["Gateway · ask<br/>조회 권한과 기록 버전 확인"]
    G --> T[("Records · snapshot.get<br/>질문 시점의 원문과 검토 이력")]
    T --> F["Retrieval · evidence.retrieve<br/>질문에 맞는 원문과 조치 검색"]
    F --> U["근거 묶음<br/>구절 · 이벤트 · 범위 · 충족 여부"]
  end
  subgraph Z["D　답변 생성과 검증"]
    direction TB
    J{"필수 근거가 예산에서<br/>누락되었는가?"}
    J -->|아니요| N["Answering · answer.generate<br/>Qwen3-8B 또는 사용자 모델"]
    N --> Y["주장별 인용 검증<br/>검토 조치와 채택 근거 구분"]
    Y --> O["최종 응답<br/>답변 유형 · 주장 · 인용 · 오류"]
    J -->|예| W["생성 전 기권<br/>누락 사유 반환"]
  end
  A --> B
  B -.-> C
  C --> Z
  classDef core fill:#153650,color:#FFFFFF,stroke:#153650
  classDef store fill:#DEF3EE,color:#075A51,stroke:#218574
  classDef io fill:#FFFFFF,color:#112F49,stroke:#8BA0B2
  classDef gate fill:#FFF3DB,color:#784713,stroke:#C18A39
  class I,R,K,L,G,F,N,X core
  class S,T,U,E,V store
  class D,Q,O,Y,P io
  class J,H,W gate
```
