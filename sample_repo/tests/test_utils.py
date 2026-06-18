import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils import is_palindrome, fibonacci, binary_search, merge_intervals


def test_is_palindrome_simple():
    assert is_palindrome("madam") is True
    assert is_palindrome("hello") is False


def test_is_palindrome_ignores_case_and_spaces():
    assert is_palindrome("Madam") is True
    assert is_palindrome("Was it a car or a cat I saw") is True


def test_fibonacci_known_values():
    assert fibonacci(0) == 0
    assert fibonacci(1) == 1
    assert fibonacci(2) == 1
    assert fibonacci(5) == 5
    assert fibonacci(10) == 55


def test_binary_search_found():
    arr = [1, 3, 5, 7, 9, 11]
    assert binary_search(arr, 7) == 3
    assert binary_search(arr, 1) == 0
    assert binary_search(arr, 11) == 5


def test_binary_search_not_found():
    arr = [1, 3, 5, 7, 9, 11]
    assert binary_search(arr, 4) == -1
    assert binary_search(arr, 100) == -1


def test_merge_intervals_overlapping():
    assert merge_intervals([(1, 3), (2, 4), (5, 7)]) == [(1, 4), (5, 7)]


def test_merge_intervals_touching_ends_merge():
    assert merge_intervals([(1, 2), (2, 3)]) == [(1, 3)]


def test_merge_intervals_empty():
    assert merge_intervals([]) == []
