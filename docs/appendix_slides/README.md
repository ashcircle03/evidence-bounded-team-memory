# Appendix Slides (A1–A6) · 구성 및 Q&A 대응 가이드

본문 **1~20페이지**(`DAHc1pCvAE8`)를 전수 점검해, 본문에 들어있지 않으면서 발표 Q&A에서 심사위원이 반드시 물을 핵심 실험 설정·세부 분해·통계 검증·오류 분석·한계점을 **총 6장의 16:9 슬라이드(`2560 × 1440` PNG + 벡터 SVG)**로 제작했습니다. (기존 Canva 21~24페이지 Appendix는 무시하고 새로 설계)

---

## 슬라이드 목록 및 Q&A 매핑

| 장표 | 파일명 (PNG / SVG) | 본문에서 빠진 내용 | 어떤 질문이 나오면 띄울까? |
|---|---|---|---|
| **A1** | `A1_experimental_setup.png` | 모델·임베더·하드웨어 사양, 7개 비교군 정의, `Mem0`/`Graphiti` 공정성 설정, 블라인드 이중 심판 $\kappa$, `SpeakerMem-R1` 제외 사유 | *"Mem0/Graphiti 비교가 공정했나요? 리뷰 이벤트는 어떻게 넣었나요? 채점은 신뢰할 수 있나요?"* |
| **A2** | `A2_external_memory_breakdown.png` | 8개 시나리오별 `Ours vs Mem0 vs Graphiti` `/15` 전체표, 20문서 Regime B 비용 폭증(`75.8× / 80.9×`, `59` 타임아웃), `bc7e7ee7` Mem0 방향 역전 환각 실제 로그 | *"Graphiti는 왜 41/120밖에 안 나왔나요? Mem0는 정확도가 비슷한데 왜 우리 걸 써야 하죠?"* |
| **A3** | `A3_claims_only_and_ci.png` | 본문에 빠진 **`user_v2_claims`** (`97.5%` vs `B1 60.8% = +36.7 pp`), 전체 평가군 **5,000-resample paired bootstrap 95% CI**, 심판 합의도 | *"Full-Context RAG(111/120)랑 차이가 통계적으로 유의한가요? 패킷 자체가 좋은 건지 호스트가 잘한 건지 어떻게 아나요?"* |
| **A4** | `A4_error_attribution_oracle.png` | 백엔드 오답 `15/120` 전수 귀인(`60%` `_select` 과잉 인용 → 호스트에서 `15/15` 복구, `26.7%` `SCREEN` 누락), **Oracle 상한 `98.1%` (`103/105`)**, 통제 이력 `hist4` (`+33.3 pp`) | *"틀린 15개는 왜 틀렸나요? 어느 모듈을 고치면 성능이 더 오르나요?"* |
| **A5** | `A5_v1_to_v2_and_mcp_contract.png` | `v1 → v2` 백엔드 비용 역전(`6.6× → 0.89×`), `seed=0` / Read 토큰 `-22.7%`, MCP 도구 권한(`--manager` RBAC, idempotency), 실제 `get_evidence` JSON 패킷(`179 tok`) | *"왜 RAG보다도 백엔드 토큰이 적게 드나요? 실제 MCP 패킷이 어떻게 생겼고 권한 제어는 어떻게 하나요?"* |
| **A6** | `A6_limitations_future_work.png` | 본문 20페이지에 없는 **한계점 4가지 + 구체적 향후 계획** (단일 `Qwen3-8B`, 합성 영어 코퍼스, 1문장 `SELECT_SENT` 과보수성, 40건 인간 감사 시트) | *"실제 사내 데이터나 한국어/다른 모델에서도 잘 되나요? 한계점은 무엇인가요?"* |

---

## Canva 적용 방법
1. Canva에서 기존 21~24페이지(구 Appendix)를 삭제하거나 숨깁니다.
2. 빈 16:9 페이지 6장을 추가한 뒤, `A1_experimental_setup.png` ~ `A6_limitations_future_work.png`를 각 페이지에 풀사이즈(`1920 × 1080` 꽉 채움)로 배치하면 됩니다.
3. 모든 이미지는 본문(4p·7p·8p·10p)과 동일한 브랜드 팔레트(`#405333`, `#5F7547`, `#8EA47B`, `#F0F4EC`, `#F3F2E9`, `#B65D47`, `#C69A4B`)와 `Inter` 폰트로 통일되어 있습니다.
