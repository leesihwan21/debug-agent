"""
디버깅 에이전트 데모 실행 스크립트.

사용법:
    export ANTHROPIC_API_KEY=sk-ant-...
    python run_demo.py

매번 sample_repo를 임시 작업 디렉토리(runs/run_<timestamp>/)로 복사해서
거기서 에이전트를 돌린다. 그래야 원본 sample_repo는 항상 버그가 있는
초기 상태로 남아있고, 재실행할 때마다 깨끗하게 다시 테스트할 수 있다.
"""

import os
import sys
import shutil
import json
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from agent.loop import DebugAgent

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLE_REPO = os.path.join(HERE, "sample_repo")
RUNS_DIR = os.path.join(HERE, "runs")

TASK = (
    "이 레포의 tests/ 안에 있는 테스트들이 일부 실패하고 있어. "
    "원인을 찾아서 소스 코드를 직접 고치고, 모든 테스트가 통과할 때까지 반복해줘."
)


def print_step(entry):
    if entry["type"] == "assistant_turn":
        print(f"\n--- iteration {entry['iteration']} : Claude의 판단 ---")
        if entry["text"]:
            print(entry["text"])
        for call in entry["tool_calls"]:
            print(f"  -> tool_use: {call['name']}({json.dumps(call['input'], ensure_ascii=False)})")
    elif entry["type"] == "tool_result":
        result = entry["result"]
        if entry["tool_name"] == "run_tests":
            status = "PASS" if result.get("passed") else "FAIL"
            print(f"  <- run_tests 결과: {status}")
        else:
            preview = json.dumps(result, ensure_ascii=False)
            if len(preview) > 200:
                preview = preview[:200] + "...(생략)"
            print(f"  <- {entry['tool_name']} 결과: {preview}")


def main():
    os.makedirs(RUNS_DIR, exist_ok=True)
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    work_dir = os.path.join(RUNS_DIR, f"run_{run_id}", "sample_repo")
    shutil.copytree(SAMPLE_REPO, work_dir, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))

    print(f"작업 디렉토리: {work_dir}")
    print("=" * 60)

    agent = DebugAgent(work_dir, max_iterations=8)
    result = agent.run(TASK, on_step=print_step)

    print("\n" + "=" * 60)
    print(f"성공 여부: {result['success']}")
    print(f"반복 횟수: {result['iterations']}")
    print(f"최종 메시지:\n{result['final_message']}")

    trace_path = os.path.join(os.path.dirname(work_dir), "trace.json")
    with open(trace_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"\n전체 트레이스 저장됨: {trace_path}")


if __name__ == "__main__":
    main()
