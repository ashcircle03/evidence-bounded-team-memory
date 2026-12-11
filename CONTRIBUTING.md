# 기여 안내 (v2.0.0)

먼저 [README.md](README.md)와 [시스템 아키텍처](docs/assets/yushiness-architecture-v2.png)에서 전체 구조를 확인하세요. v2는 **4개 핵심 모듈**(`records` · `review` · `retrieval` · `answering`)과 **실행·전달 계층**(`adapters` · `mcp_gateway` · `contracts` · `storage`)으로 구성됩니다.

- 운영 조립 경로: `mcp_gateway/server.py` → `mcp_gateway/managed.py` + `adapters/runtime.py(connect_managed)` → `adapters/gateway.py`
- `team_memory/store.py`는 기존 해시 기준 파일이므로 시그니처를 임의로 깨뜨리지 마세요.
- `_vendor/` 하위 외부 참조 구현의 `LICENSE` 및 `NOTICE`와 출처/변형 범위를 유지하세요.

## 개발 환경

Python 3.11+ 환경을 사용합니다. 실제 GPU 모델 가중치나 외부 API 키 없이 Mock 모드로 전체 테스트를 실행할 수 있습니다.

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -e '.[reference,mcp,dev]'
python -m nltk.downloader -d ~/nltk_data punkt_tab stopwords
```

> **macOS / NLTK 참고**: NLTK 3.10+에서 타 계정 소유의 `nltk_data` 접근이 거부될 경우 본인 소유 디렉터리(`export NLTK_DATA=~/nltk_data`)를 지정하세요.

## 로컬 및 CI 검증

CI([.github/workflows/tests.yml](.github/workflows/tests.yml))와 동일한 검사를 로컬에서 실행합니다.

```sh
# 1) 전체 단위/통합/MCP 전달 테스트
PYTHONPATH=. .venv/bin/python -m pytest -v

# 2) 평가 데이터셋 체크섬 검증
cd evaluation/final_mcp_v2 && shasum -a 256 -c data_v2.sha256 && cd ../..

# 3) MCP 서버 CLI 진입점 확인
PYTHONPATH=. .venv/bin/python -m team_memory.mcp_gateway.server --help

# 4) 패키지 빌드 확인 (선택)
.venv/bin/python -m pip wheel --no-deps --no-build-isolation . -w .cache/wheels
```

모델 다운로드·추론·대규모 평가는 위 단위 테스트와 분리하며, Aurora 클러스터에서는 Slurm 계산 노드 규칙을 준수합니다.

## 변경 제출 원칙

- **문제:** 실제 입력, 관측된 원문과 기대 결과·실패 양상을 공개 가능한 최소 사례로 기록합니다.
- **책임:** `records` / `review` / `retrieval` / `answering` / `mcp_gateway` 중 어느 모듈의 계약을 바꾸는지 명시합니다.
- **근거:** 원형 구현 재사용과 v2 변경 범위를 구분해 적습니다.
- **검증:** 바뀐 실패 사례와 기존 성공 회귀를 함께 확인합니다. 단순 `status=ok`가 아닌 원문 스팬 일치·상태 전이 정확성을 검증합니다.
- **비용:** 새 모델 호출 단계나 프롬프트 변경 시 호출 횟수·입력 토큰·지연 시간 영향을 함께 보고합니다.
- **호환:** 저장 ID, 원문 스팬, `pending`/`approved`/`rejected` 상태 전이, MCP 도구 시그니처를 유지하는지 확인합니다.

## 실험 및 재현

입력 데이터셋·프롬프트·채점 루브릭·판정 기준은 실험 전에 고정합니다. v2 공식 벤치마크와 모듈 분해 평가 기준은 [evaluation/final_mcp_v2/REPORT_V2.md](evaluation/final_mcp_v2/REPORT_V2.md)에 정의되어 있습니다.

## 라이선스

팀 코드의 외부 재사용 라이선스는 확정 전입니다. 임의로 라이선스 파일을 추가하지 마세요. `_vendor/` 원본의 `LICENSE`·`NOTICE`는 그대로 유지합니다.
