import time
from collections import defaultdict, deque
from threading import Lock

MAX_FAILURES = 5
WINDOW_SECONDS = 15 * 60

_failures: dict[str, deque[float]] = defaultdict(deque)
_lock = Lock()


def _prune(key: str, now: float) -> deque[float]:
    attempts = _failures[key]
    while attempts and now - attempts[0] > WINDOW_SECONDS:
        attempts.popleft()
    return attempts


def seconds_until_allowed(key: str) -> int:
    now = time.monotonic()
    with _lock:
        attempts = _prune(key, now)
        if len(attempts) < MAX_FAILURES:
            return 0
        return int(WINDOW_SECONDS - (now - attempts[0])) + 1


def record_failure(key: str) -> None:
    now = time.monotonic()
    with _lock:
        _prune(key, now).append(now)


def reset(key: str) -> None:
    with _lock:
        _failures.pop(key, None)