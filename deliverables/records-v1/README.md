# 팀 배포용 records v1

Python 3.11 이상의 프로젝트 가상환경에서 이 폴더를 열고 실행한다.

```bash
python -m pip install './evidence_bounded_team_memory-0.2.1+records.1-py3-none-any.whl[contracts]'
python records_argument_roundtrip.py
```

예제는 원문에 연결된 두 역할을 저장하고 DB를 새로 열어 Petr와 questions가 각기 어떤 역할인지 출력한다. 제공된 모델 출력이 없으면 기존 source만 append할 수 있다. 사용하는 팀의 기존 승인·인증 경로는 그대로 적용된다.

기본값은 기존 records다. 선택 필드 `record_arguments`를 쓰는 클라이언트와 서버는 함께 갱신한다. 출처·문자 위치·인용·재시작 후 보존이 보장된다. 모델이 고른 주체·대상·조건은 `model_extracted_unverified`로 취급한다. 미승인 값을 승인 상태로 바꾸는 기능은 추출기에 없다. `skipped`는 잘못된 입력 또는 원문에 유일하게 연결할 수 없어 저장하지 않은 입력 수다.

로컬 배포 번호는 0.2.1+records.1이다. Git 커밋 1869521의 패키지를 기반으로 records 저장·표 구조 및 근거 전달에 필요한 변경만 포함했다. 팀원의 개발 중인 retrieval 재설계는 이 wheel에 포함하지 않았다. 배포 wheel을 별도 경로에 설치하고 48문서 재조회와 사용 예제를 실행했다.
