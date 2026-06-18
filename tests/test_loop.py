import sys
import os
import shutil
import tempfile
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent.loop import DebugAgent

FIXED_UTILS = '''
def is_palindrome(s):
    cleaned = s.lower().replace(" ", "")
    return cleaned == cleaned[::-1]


def fibonacci(n):
    if n <= 1:
        return n
    a, b = 0, 1
    for _ in range(n - 1):
        a, b = b, a + b
    return b


def binary_search(arr, target):
    lo, hi = 0, len(arr) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if arr[mid] == target:
            return mid
        elif arr[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return -1


def merge_intervals(intervals):
    if not intervals:
        return []
    intervals = sorted(intervals, key=lambda x: x[0])
    merged = [intervals[0]]
    for current in intervals[1:]:
        last = merged[-1]
        if current[0] <= last[1]:
            merged[-1] = (last[0], max(last[1], current[1]))
        else:
            merged.append(current)
    return merged
'''


class FakeBlock:
    def __init__(self, type_, text=None, name=None, input_=None, id_=None):
        self.type = type_
        self.text = text
        self.name = name
        self.input = input_
        self.id = id_


class FakeResponse:
    def __init__(self, content, stop_reason):
        self.content = content
        self.stop_reason = stop_reason


class FakeMessages:
    def __init__(self, responses):
        self._responses = list(responses)
        self.call_count = 0

    def create(self, **kwargs):
        self.call_count += 1
        if not self._responses:
            # max_iterations를 넘어서도 계속 도구를 부르는 상황을 흉내냄
            return FakeResponse(
                [FakeBlock("tool_use", name="run_tests", input_={}, id_=f"call_{self.call_count}")],
                "tool_use",
            )
        return self._responses.pop(0)


class FakeClient:
    def __init__(self, responses):
        self.messages = FakeMessages(responses)


@pytest.fixture
def sample_repo_copy():
    src = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sample_repo")
    tmp = tempfile.mkdtemp()
    dst = os.path.join(tmp, "sample_repo")
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    yield dst
    shutil.rmtree(tmp)


def test_agent_fixes_bugs_over_multiple_iterations(sample_repo_copy):
    scripted = [
        FakeResponse([FakeBlock("tool_use", name="run_tests", input_={}, id_="c1")], "tool_use"),
        FakeResponse([FakeBlock("tool_use", name="read_file", input_={"path": "utils.py"}, id_="c2")], "tool_use"),
        FakeResponse([FakeBlock("tool_use", name="write_file",
                                 input_={"path": "utils.py", "content": FIXED_UTILS}, id_="c3")], "tool_use"),
        FakeResponse([FakeBlock("tool_use", name="run_tests", input_={}, id_="c4")], "tool_use"),
        FakeResponse([FakeBlock("text", text="모든 테스트를 통과했습니다. 버그 4개를 수정했어요.")], "end_turn"),
    ]
    client = FakeClient(scripted)
    agent = DebugAgent(sample_repo_copy, client=client, max_iterations=8)

    result = agent.run("tests/ 의 실패하는 테스트를 모두 통과시켜줘.")

    assert result["success"] is True
    assert result["iterations"] == 5
    assert len(result["trace"]) > 0
    # 실제로 파일이 고쳐졌는지 직접 확인 (에이전트 자기보고만 믿지 않음)
    with open(os.path.join(sample_repo_copy, "utils.py")) as f:
        assert "cleaned" in f.read()


def test_agent_reports_failure_if_claims_done_but_bugs_remain(sample_repo_copy):
    # 에이전트가 아무것도 안 고치고 바로 "끝났다"고만 말하는 상황
    scripted = [
        FakeResponse([FakeBlock("text", text="다 됐습니다!")], "end_turn"),
    ]
    client = FakeClient(scripted)
    agent = DebugAgent(sample_repo_copy, client=client, max_iterations=8)

    result = agent.run("tests/ 의 실패하는 테스트를 모두 통과시켜줘.")

    # 자기 보고와 무관하게 실제 테스트 결과로 판정해야 함
    assert result["success"] is False


def test_agent_stops_at_max_iterations(sample_repo_copy):
    client = FakeClient([])  # 항상 run_tests만 무한 반복 호출
    agent = DebugAgent(sample_repo_copy, client=client, max_iterations=3)

    result = agent.run("고쳐줘.")

    assert result["iterations"] == 3
    assert client.messages.call_count == 3
    assert result["success"] is False
