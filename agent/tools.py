"""
에이전트가 호출하는 도구(tool) 구현.

모든 경로는 repo_root를 기준으로 한 상대경로로만 다루고,
repo_root 밖으로 나가는 경로는 차단한다(에이전트가 실수로든 의도적으로든
다른 디렉토리를 건드리지 못하게 하는 안전장치).
"""

from __future__ import annotations
import os
import subprocess


class PathEscapeError(Exception):
    pass


class AgentTools:
    def __init__(self, repo_root: str):
        self.repo_root = os.path.abspath(repo_root)

    def _safe_path(self, rel_path: str) -> str:
        full = os.path.abspath(os.path.join(self.repo_root, rel_path))
        if not (full == self.repo_root or full.startswith(self.repo_root + os.sep)):
            raise PathEscapeError(f"repo_root 밖의 경로는 접근할 수 없습니다: {rel_path}")
        return full

    def list_files(self, sub_path: str = ".") -> list[str]:
        """sub_path 아래의 모든 파일을 repo_root 기준 상대경로 리스트로 반환.
        .pyc, __pycache__, .git 등은 제외한다."""
        base = self._safe_path(sub_path)
        results = []
        for root, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if d not in ("__pycache__", ".git", ".pytest_cache", "venv")]
            for f in files:
                if f.endswith(".pyc"):
                    continue
                full = os.path.join(root, f)
                rel = os.path.relpath(full, self.repo_root)
                results.append(rel.replace(os.sep, "/"))
        return sorted(results)

    def read_file(self, path: str) -> str:
        full = self._safe_path(path)
        with open(full, "r", encoding="utf-8") as f:
            return f.read()

    def write_file(self, path: str, content: str) -> dict:
        full = self._safe_path(path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
        return {"path": path, "bytes_written": len(content.encode("utf-8"))}

    def run_tests(self, test_path: str = "tests", timeout: int = 30) -> dict:
        """pytest를 repo_root 안에서 실행하고 결과를 구조화해서 반환."""
        target = self._safe_path(test_path)
        cmd = ["python", "-m", "pytest", target, "-v", "--tb=short"]
        try:
            result = subprocess.run(
                cmd, cwd=self.repo_root, capture_output=True, text=True, timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            return {"passed": False, "stdout": "", "stderr": "테스트 실행이 시간 초과되었습니다.", "returncode": -1}
        return {
            "passed": result.returncode == 0,
            "returncode": result.returncode,
            "stdout": result.stdout[-4000:],   # 너무 길면 끝부분만 (토큰 절약)
            "stderr": result.stderr[-2000:],
        }
