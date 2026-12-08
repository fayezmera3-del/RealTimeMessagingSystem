from collections import deque
from threading import Lock
from time import monotonic

_lock = Lock()
_active = 0
_total = 0
_recent = deque()


def _expire(now):
    while _recent and _recent[0] <= now - 1:
        _recent.popleft()


def connection_change(delta):
    global _active
    with _lock:
        _active += delta


def message_accepted():
    global _total
    with _lock:
        now = monotonic()
        _expire(now)
        _recent.append(now)
        _total += 1


def get_stats():
    with _lock:
        _expire(monotonic())
        return dict(active_connections=_active, messages_per_second=len(_recent),
                    total_messages=_total)
