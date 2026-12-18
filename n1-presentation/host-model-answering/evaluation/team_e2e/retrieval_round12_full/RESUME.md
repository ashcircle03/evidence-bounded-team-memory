# 12차 재개 지점

2026-12-04 연결 중단 대비. 이 폴더 retrieval_round12_full 기준. 신규 제출 금지. Aurora 작업 132465는 마지막 조회 RUNNING, 00:29:40, 개발 N1 shard 3에 사건 2개 저장 확인. Slurm이 독립 실행한다. 132464는 vLLM 초기화 실패, 재사용하지 않는다. jobs.txt 마지막 행이 현재 작업이다.

    ssh aurora 'sacct -X -j 132465 -o JobID,State,ExitCode,Elapsed; cd /ceph_data/pjw031003/capstone-shared-knowledge/results/retrieval-r12full-CbDvST && tail -n 3 shard-*.log'
    bash monitor.sh

RUNNING 또는 PENDING이면 대기. SSH 오류는 작업 실패가 아니다. FAILED/TIMEOUT이면 먼저 부분 결과를 bash sync.sh로 보존하고 로그 확인. 기존 디렉터리에 그대로 재제출 금지(mkdir current). 새 경로에서 검증한 캐시와 완결 사건만 재사용하고 새 job ID와 경로를 jobs.txt에 추가. Aurora AGENTS.md 준수. 로그인 노드 Python 금지. COMPLETED 및 0:0 확인 후 로컬에서 실행한다.

    bash sync.sh
    shasum -a 256 -c output.sha256 contrast.sha256 input.sha256 > verify.log && python3 verify_full.py > audit.log && python3 score7.py

각 split 140파일, 7경로 각 100문항. N1 재현, 시점, HTTP, 인용 확인. 새 review/packets/*.json만 서로 독립인 두 서브에이전트에게 rubric.txt와 함께 제공해 review/a 및 b에 각각 같은 파일명으로 판정. 기존 판정은 score7.py가 재사용. 이후 로컬에서 실행한다.

    python3 score7.py report && python3 analysis7.py > paired.log && python3 measure.py > measures.log

기준 N1 개발 60 대조 69, RAG 48/59. 이전 retrieval_round12 및 retrieval_round12_revision에 결과 보존. 수정 P2 60/69 제외, P3 69/74 P4 68/82 각각 기존 정답 손실 0. P5 최초 61/70. 1300 tests passed. P6=P1+P3+P4+P5. P1 단독과 하나씩 제거한 후보 비교. 등록/질문 논리 호출과 실제 호출 구분. RAG 대비 승패, 미합의, 무근거 채택, 실패 원인 보고. PLAN.md 기준 양쪽 86 이상, 각 손실 3 이하(미합의 포함), 무근거 채택 2/9 이하만 신규 validation12 개봉 가능. 최소점, 합계, 적은 호출 순 1개만 동결 후 신규 100에서 80 이상 및 N1 초과 필요. holdout10 계속 봉인. 미달 시 추가 튜닝 없이 보고. 운영 기본값 변경하지 않음.

## 12월 4일 재접속 확인

132465는 17:12부터 네 shard 로그 정지. 18:40~19:10 계산 프로세스 4개 모두 D 상태 rpc_wait_bit_killable, /data NFS 송수신 카운터 변화 없음. /ceph_data 결과 41개를 로컬에 복사. 재접속 시 sacct와 로그 갱신부터 점검. /data 복구 전 중복 제출 금지.
partial.py는 기존 블라인드 표가 있는 개발 결과만 집계한다. partial.log 각 행은 후보, 문항 수, [후보 통과, 같은 문항 RAG 통과, 같은 문항 N1 통과], (후보, RAG) 교차표다. P6 개발 7사건 35문항에서 27/13/22, 승13 패1 미합의4. 205응답 검증, 인용 위치 오류 0/2639. 최종 결과 아님. 전체 결과 동기화 뒤 기존 본 절차 사용.

## 20:03 재확인

132465 RUNNING 03:03:54, 마지막 shard 갱신 17:12. 기존 할당 내 /data/jsc66519075/models/Qwen3-8B/config.json 읽기 timeout 124, 네 작업 D 상태. /local_datasets 입력 및 /ceph_data 결과 읽기 정상. 신규 제출 없음. partial-41.sha256은 로컬에서 audit을 통과한 41개 사건 파일의 체크섬이며 원격 복구 시 새 작업 폴더에 복사한 뒤 계산 노드에서 검증 가능. partial_axes.py와 partial_axes.log는 35개 개발 문항에 대한 [P6,RAG,N1] 유형별 중간 비교. 전체 결과 도착 후 반드시 본 채점 절차 사용.
