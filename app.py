"""
디버깅 에이전트가 남긴 트레이스(runs/*/trace.json)를 단계별로 보여주는 대시보드.

run_demo.py 를 여러 번 실행하면 runs/ 아래에 트레이스가 쌓이는데,
이 페이지에서 목록을 보고 하나씩 클릭해서 어떤 판단 -> 도구 호출 -> 결과로
이어졌는지 단계별로 확인할 수 있다.
"""

import os
import json
from flask import Flask, render_template, abort

app = Flask(__name__)

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS_DIR = os.path.join(HERE, "runs")
BENCHMARK_PATH = os.path.join(HERE, "benchmark_results.json")


def list_runs():
    if not os.path.isdir(RUNS_DIR):
        return []
    runs = []
    for name in sorted(os.listdir(RUNS_DIR), reverse=True):
        trace_path = os.path.join(RUNS_DIR, name, "trace.json")
        if os.path.isfile(trace_path):
            with open(trace_path, encoding="utf-8") as f:
                data = json.load(f)
            runs.append({
                "id": name,
                "success": data.get("success"),
                "iterations": data.get("iterations"),
            })
    return runs


def group_by_iteration(trace):
    grouped = {}
    for entry in trace:
        it = entry["iteration"]
        bucket = grouped.setdefault(it, {"iteration": it, "assistant_text": "", "tool_calls": [], "tool_results": []})
        if entry["type"] == "assistant_turn":
            bucket["assistant_text"] = entry["text"]
            bucket["tool_calls"] = [
                {"name": c["name"], "input_json": json.dumps(c["input"], ensure_ascii=False)}
                for c in entry["tool_calls"]
            ]
        elif entry["type"] == "tool_result":
            bucket["tool_results"].append({
                "tool_name": entry["tool_name"],
                "result": entry["result"],
                "result_json": json.dumps(entry["result"], ensure_ascii=False, indent=2),
            })
    return [grouped[k] for k in sorted(grouped.keys())]


def load_benchmark():
    if os.path.isfile(BENCHMARK_PATH):
        with open(BENCHMARK_PATH, encoding="utf-8") as f:
            return json.load(f)
    return None


@app.route("/")
def index():
    return render_template("index.html", runs=list_runs(), benchmark=load_benchmark())


@app.route("/runs/<run_id>")
def run_detail(run_id):
    # run_id는 폴더명으로만 쓰이므로 경로 탈출 문자를 막는다
    if "/" in run_id or "\\" in run_id or ".." in run_id:
        abort(400)
    trace_path = os.path.join(RUNS_DIR, run_id, "trace.json")
    if not os.path.isfile(trace_path):
        abort(404)
    with open(trace_path, encoding="utf-8") as f:
        data = json.load(f)
    iterations = group_by_iteration(data.get("trace", []))
    return render_template(
        "trace.html",
        run_id=run_id,
        success=data.get("success"),
        total_iterations=data.get("iterations"),
        final_message=data.get("final_message", ""),
        iterations=iterations,
    )


if __name__ == "__main__":
    app.run(debug=True, port=5050, use_reloader=False)
