"""
디버깅 에이전트의 핵심 루프.

Claude에게 list_files / read_file / write_file / run_tests 네 가지 도구를 주고,
"테스트를 통과시켜라"는 목표만 던진 뒤, Claude가 스스로
'테스트 실행 -> 원인 분석 -> 코드 수정 -> 재실행'을 반복하게 만든다.

client를 생성자에서 주입받게 해서, 실제 Anthropic API 없이도
(mock client로) 루프 자체의 제어 흐름을 테스트할 수 있게 했다.
"""

from __future__ import annotations
import json
from .tools import AgentTools, PathEscapeError

DEFAULT_MODEL = "claude-sonnet-4-6"

SYSTEM_PROMPT = """당신은 소프트웨어 디버깅 에이전트입니다.
주어진 파이썬 레포지토리에는 실패하는 테스트가 있고,
당신의 목표는 코드를 직접 읽고 고쳐서 모든 테스트를 통과시키는 것입니다.

권장 작업 순서:
1. run_tests로 어떤 테스트가 왜 실패하는지 확인한다.
2. 관련 소스 파일을 read_file로 읽어서 원인을 분석한다.
3. write_file로 버그를 수정한다 (파일 전체 내용을 다시 써야 한다. 부분 패치 불가).
4. run_tests로 다시 확인하고, 여전히 실패하면 2~3단계를 반복한다.

모든 테스트가 통과하면 무엇을 고쳤는지 간단히 요약하고, 더 이상 도구를 호출하지 말고 텍스트로만 답하세요.
그 응답을 받으면 작업이 끝난 것으로 처리합니다."""

TOOLS = [
    {
        "name": "list_files",
        "description": (
            "레포지토리 안의 파일 목록을 상대경로로 반환합니다. 코드를 고치기 전에 "
            "어떤 파일들이 있는지 파악할 때 사용하세요. sub_path를 지정하면 그 하위 "
            "디렉토리만 봅니다. __pycache__, .git 같은 건 자동으로 제외됩니다."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "sub_path": {"type": "string", "description": "탐색할 하위 경로. 기본값 '.' (레포 전체)."}
            },
        },
    },
    {
        "name": "read_file",
        "description": (
            "지정한 파일의 전체 내용을 텍스트로 읽어옵니다. 코드를 수정하기 전에 "
            "반드시 현재 내용을 먼저 읽어서 정확한 구조를 확인하세요."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "레포 루트 기준 상대 파일 경로, 예: 'utils.py'"}
            },
            "required": ["path"],
        },
    },
    {
        "name": "write_file",
        "description": (
            "지정한 파일의 전체 내용을 새 내용으로 덮어씁니다. 일부분만 바꾸고 싶어도 "
            "파일 전체 내용을 다시 작성해서 넘겨야 합니다 (부분 패치 아님). 파일을 고친 "
            "다음에는 반드시 run_tests로 결과를 확인하세요."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "수정할 파일의 상대 경로"},
                "content": {"type": "string", "description": "파일에 쓸 전체 내용"},
            },
            "required": ["path", "content"],
        },
    },
    {
        "name": "run_tests",
        "description": (
            "pytest로 테스트를 실행하고 통과 여부와 출력(stdout/stderr)을 반환합니다. "
            "어떤 테스트가 왜 실패하는지 확인하거나, 코드를 수정한 뒤 고쳐졌는지 "
            "검증할 때 사용하세요."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "test_path": {"type": "string", "description": "실행할 테스트 경로. 기본값 'tests'."}
            },
        },
    },
]


class DebugAgent:
    def __init__(self, repo_root: str, client=None, model: str = DEFAULT_MODEL, max_iterations: int = 8):
        self.tools = AgentTools(repo_root)
        self.model = model
        self.max_iterations = max_iterations
        if client is None:
            import anthropic
            client = anthropic.Anthropic()
        self.client = client

    def _dispatch(self, name: str, tool_input: dict) -> dict:
        try:
            if name == "list_files":
                return {"files": self.tools.list_files(tool_input.get("sub_path", "."))}
            if name == "read_file":
                return {"content": self.tools.read_file(tool_input["path"])}
            if name == "write_file":
                return self.tools.write_file(tool_input["path"], tool_input["content"])
            if name == "run_tests":
                return self.tools.run_tests(tool_input.get("test_path", "tests"))
            return {"error": f"알 수 없는 도구: {name}"}
        except PathEscapeError as e:
            return {"error": str(e)}
        except FileNotFoundError as e:
            return {"error": f"파일을 찾을 수 없습니다: {e}"}

    def run(self, task: str, on_step=None) -> dict:
        messages = [{"role": "user", "content": task}]
        trace = []

        def emit(entry):
            trace.append(entry)
            if on_step:
                on_step(entry)

        for iteration in range(1, self.max_iterations + 1):
            response = self.client.messages.create(
                model=self.model,
                max_tokens=4096,
                system=SYSTEM_PROMPT,
                tools=TOOLS,
                messages=messages,
            )

            text_parts = [b.text for b in response.content if getattr(b, "type", None) == "text"]
            tool_use_blocks = [b for b in response.content if getattr(b, "type", None) == "tool_use"]

            emit({
                "iteration": iteration,
                "type": "assistant_turn",
                "text": "\n".join(text_parts),
                "tool_calls": [{"name": b.name, "input": b.input} for b in tool_use_blocks],
            })

            messages.append({"role": "assistant", "content": response.content})

            if response.stop_reason != "tool_use" or not tool_use_blocks:
                final_check = self.tools.run_tests()
                return {
                    "success": final_check["passed"],
                    "iterations": iteration,
                    "final_message": "\n".join(text_parts),
                    "trace": trace,
                }

            tool_result_blocks = []
            for block in tool_use_blocks:
                result = self._dispatch(block.name, block.input)
                emit({
                    "iteration": iteration,
                    "type": "tool_result",
                    "tool_name": block.name,
                    "result": result,
                })
                tool_result_blocks.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": json.dumps(result, ensure_ascii=False)[:6000],
                })

            messages.append({"role": "user", "content": tool_result_blocks})

        final_check = self.tools.run_tests()
        return {
            "success": final_check["passed"],
            "iterations": self.max_iterations,
            "final_message": "최대 반복 횟수에 도달했습니다.",
            "trace": trace,
        }
