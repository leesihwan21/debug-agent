"""
의도적으로 버그를 심어둔 유틸리티 함수 모음.
디버깅 에이전트의 타겟 레포로 사용한다.

각 함수의 docstring은 '의도된 정상 동작'을 설명하고 있고,
실제 구현에는 그 동작을 깨뜨리는 버그가 하나씩 들어있다.
tests/test_utils.py 는 docstring에 적힌 정상 동작 기준으로 작성되어 있어서,
지금 상태로는 일부 테스트가 실패한다.
"""


def is_palindrome(s: str) -> bool:
    """대소문자와 공백을 무시하고 팰린드롬(앞뒤가 같은 문자열)인지 판별한다.
    예: "Madam" -> True, "Was it a car or a cat I saw" -> True
    """
    # 버그: 대소문자/공백 정규화를 빼먹어서 공백이나 대소문자가 섞이면 틀리게 판단함
    return s == s[::-1]


def fibonacci(n: int) -> int:
    """n번째 피보나치 수를 반환한다 (0-indexed: fib(0)=0, fib(1)=1, fib(5)=5)."""
    if n <= 1:
        return n
    a, b = 0, 1
    # 버그: range가 한 번 더 돌아서 결과가 한 칸씩 밀린 값이 나옴
    for _ in range(n):
        a, b = b, a + b
    return b


def binary_search(arr, target) -> int:
    """정렬된 리스트 arr에서 target의 인덱스를 반환한다. 없으면 -1."""
    lo, hi = 0, len(arr) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if arr[mid] == target:
            return mid
        elif arr[mid] < target:
            # 버그: 비교 결과에 따른 분기가 반대로 되어 있어서 탐색 방향이 뒤바뀜
            hi = mid - 1
        else:
            lo = mid + 1
    return -1


def merge_intervals(intervals):
    """겹치거나 끝-시작이 맞닿은 구간들을 합쳐서 반환한다.
    예: [(1,3), (2,4), (5,7)] -> [(1,4), (5,7)]
        [(1,2), (2,3)] -> [(1,3)]  (끝과 시작이 같아도 합침)
    """
    if not intervals:
        return []
    intervals = sorted(intervals, key=lambda x: x[0])
    merged = [intervals[0]]
    for current in intervals[1:]:
        last = merged[-1]
        # 버그: <= 이어야 하는데 < 라서 끝-시작이 맞닿은 구간을 안 합침
        if current[0] < last[1]:
            merged[-1] = (last[0], max(last[1], current[1]))
        else:
            merged.append(current)
    return merged
