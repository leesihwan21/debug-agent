import sys
import os
import shutil
import tempfile
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent.tools import AgentTools, PathEscapeError


@pytest.fixture
def sample_repo_copy():
    """sample_repo를 임시 디렉토리로 복사해서, 테스트가 원본을 건드리지 않게 한다."""
    src = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sample_repo")
    tmp = tempfile.mkdtemp()
    dst = os.path.join(tmp, "sample_repo")
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    yield dst
    shutil.rmtree(tmp)


def test_list_files_returns_expected_files(sample_repo_copy):
    tools = AgentTools(sample_repo_copy)
    files = tools.list_files()
    assert "utils.py" in files
    assert "tests/test_utils.py" in files


def test_read_file_returns_content(sample_repo_copy):
    tools = AgentTools(sample_repo_copy)
    content = tools.read_file("utils.py")
    assert "def is_palindrome" in content


def test_write_file_then_read_back(sample_repo_copy):
    tools = AgentTools(sample_repo_copy)
    tools.write_file("scratch.txt", "hello agent")
    assert tools.read_file("scratch.txt") == "hello agent"


def test_path_escape_blocked(sample_repo_copy):
    tools = AgentTools(sample_repo_copy)
    with pytest.raises(PathEscapeError):
        tools.read_file("../../etc/passwd")
    with pytest.raises(PathEscapeError):
        tools.write_file("../outside.txt", "nope")


def test_run_tests_reports_failures_before_fix(sample_repo_copy):
    tools = AgentTools(sample_repo_copy)
    result = tools.run_tests()
    assert result["passed"] is False
    assert "failed" in result["stdout"].lower()


def test_run_tests_passes_after_fixing_all_bugs(sample_repo_copy):
    tools = AgentTools(sample_repo_copy)
    fixed_utils = '''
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
    tools.write_file("utils.py", fixed_utils)
    result = tools.run_tests()
    assert result["passed"] is True
