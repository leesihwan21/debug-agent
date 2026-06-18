"""
같은 디버깅 작업을 N번 반복 실행해서 성공률 / 평균 반복횟수를 측정하는 벤치마크.

사용법:
    python run_benchmark.py        # 기본 5회
    python run_benchmark.py 10     # 10회
"""

import os
import sys
import shutil
import tempfile
import json
import statistics

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from agent.loop import DebugAgent
from run_demo import TASK, SAMPLE_REPO

HERE = os.path.dirname(os.path.abspath(__file__))


def run_trial(trial_num: int) -> dict:
    tmp = tempfile.mkdtemp()
    work_dir = os.path.join(tmp, "sample_repo")
    shutil.copytree(SAMPLE_REPO, work_dir, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    try:
        agent = DebugAgent(work_dir, max_iterations=8)
        result = agent.run(TASK)
        return {"trial": trial_num, "success": result["success"], "iterations": result["iterations"]}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    n_trials = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    print(f"{n_trials}회 벤치마크 시작 (1회당 API 호출 몇 번 발생, 비용 약간 소모됨)\n")

    results = []
    for i in range(1, n_trials + 1):
        print(f"--- trial {i}/{n_trials} 실행 중 ---")
        r = run_trial(i)
        status = "성공" if r["success"] else "실패"
        print(f"  -> {status}, {r['iterations']}회 반복")
        results.append(r)

    successes = [r for r in results if r["success"]]
    iters = [r["iterations"] for r in results]

    summary = {
        "n_trials": n_trials,
        "success_rate_pct": round(len(successes) / len(results) * 100, 1),
        "avg_iterations": round(statistics.mean(iters), 2),
        "min_iterations": min(iters),
        "max_iterations": max(iters),
        "results": results,
    }

    print("\n" + "=" * 40)
    print(f"성공률: {summary['success_rate_pct']}% ({len(successes)}/{n_trials})")
    print(f"평균 반복 횟수: {summary['avg_iterations']}회 (최소 {summary['min_iterations']} / 최대 {summary['max_iterations']})")

    out_path = os.path.join(HERE, "benchmark_results.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    print(f"\n결과 저장됨: {out_path}")


if __name__ == "__main__":
    main()
