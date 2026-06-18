# debug-agent

실패하는 테스트가 있는 파이썬 레포를 주면, Claude가 직접 "테스트 실행 → 원인 분석
→ 코드 수정 → 재검증"을 반복하면서 스스로 버그를 고치는 에이전트.

## 왜 만들었나

2025~2026년 개발자 채용 트렌드는 "코드를 얼마나 잘 짜는가"보다 "AI를 도구로 다뤄서
실제 문제를 해결할 수 있는가"를 더 중요하게 본다. 단순 RAG(검색+생성)는 정해진 질문에
답하는 수준이지만, 에이전트는 도구를 골라 쓰고 중간 결과를 보고 다음 행동을 스스로
정한다는 점에서 한 단계 다른 역량이다. 이 프로젝트는 그 역량을 보여주기 위해
Anthropic Messages API의 tool use를 처음부터 직접 구현했다 (프레임워크 없이).

## 아키텍처

```
sample_repo/        에이전트가 고칠 대상. 함수 4개에 버그 1개씩 심어둠.
agent/tools.py       에이전트가 쓸 도구: list_files, read_file, write_file, run_tests
agent/loop.py         핵심 루프: Claude에게 도구를 주고 tool_use <-> tool_result를 반복
run_demo.py           실제 API로 한 번 돌려보는 CLI 데모 (단계별 로그 + trace.json 저장)
run_benchmark.py       같은 작업을 N번 반복해서 성공률/평균 반복횟수 측정
app.py + templates/    저장된 트레이스를 단계별로 보여주는 Flask 대시보드
tests/                도구 함수 + 루프 제어 흐름에 대한 자체 테스트
```

동작 순서:
1. `run("테스트를 통과시켜줘")` 호출
2. Claude가 `run_tests`를 호출해서 무엇이 왜 깨졌는지 확인
3. `read_file`로 관련 코드를 읽고 원인 분석
4. `write_file`로 수정 (부분 패치가 아니라 파일 전체를 다시 씀 — 단순하지만 확실한 방식)
5. 다시 `run_tests`로 검증, 통과 못 하면 3~4 반복
6. 더 이상 도구를 안 부르면(텍스트만 응답) 종료

## 핵심 엔지니어링 포인트

- **자기 보고를 믿지 않음**: 에이전트가 "다 고쳤습니다"라고 말해도, 루프가 끝나면
  하네스가 직접 `run_tests`를 한 번 더 돌려서 진짜 통과했는지 독립적으로 확인한다.
  (`test_agent_reports_failure_if_claims_done_but_bugs_remain` 테스트로 검증)
- **경로 탈출 방지**: 모든 파일 도구는 repo_root 밖으로 못 나가게 차단한다
  (`PathEscapeError`). 에이전트가 실수로든 의도적으로든 다른 디렉토리를 건드릴 수 없음.
- **LLM 호출 없이 루프를 테스트**: 실제 Claude API를 부르는 대신, 정해진 응답을
  순서대로 돌려주는 가짜 client(`FakeClient`)를 넣어서 제어 흐름(반복, 종료 조건,
  max_iterations 처리)을 검증한다. API 비용/네트워크 없이도 회귀 테스트가 가능하다.
- **토큰 절약**: 테스트 출력이 길어질 수 있어서 stdout/stderr를 끝부분 위주로 잘라서
  넘긴다.

## 실행

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python run_demo.py
```

실행마다 `sample_repo`를 `runs/run_<timestamp>/`로 복사해서 그 안에서 작업하기
때문에, 원본은 항상 버그가 있는 초기 상태로 남고 몇 번을 돌려도 같은 조건에서
재현할 수 있다.

### 여러 번 돌려서 지표 뽑기

```bash
python run_benchmark.py 5    # 5회 반복, 기본값도 5
```

성공률 / 평균 반복 횟수 / 최소·최대 반복 횟수를 `benchmark_results.json`에 저장한다.

### 대시보드로 트레이스 보기

```bash
python app.py
```

`http://localhost:5050` 접속하면 `run_demo.py`로 쌓인 실행 기록들을 목록으로 보고,
하나씩 클릭해서 "Claude의 판단 → 도구 호출 → 결과"를 단계별로 펼쳐볼 수 있다.
벤치마크를 돌린 적이 있으면 메인 화면 위쪽에 성공률 통계도 같이 보인다.

## 테스트

```bash
pytest tests/ -v
```

LLM을 부르지 않는 9개 테스트(도구 6개 + 루프 3개)로 하네스 자체의 정확성을 검증한다.

## 다음 단계

- 더 복잡한 버그(여러 파일에 걸친 버그, import 에러 등) 추가
- 벤치마크에 버그 종류별 성공률도 따로 집계
