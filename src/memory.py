import time
from collections import OrderedDict

_MAX_HISTORY = 10
_MAX_SESSIONS = 400
_MAX_IDLE_SECONDS = 7200

_sessions: "OrderedDict[str, list[dict]]" = OrderedDict()
_touched: dict[str, float] = {}
_emails: dict[str, str] = {}
_pending: dict[str, str] = {}


def _evict(session_id: str):
    _sessions.pop(session_id, None)
    _touched.pop(session_id, None)
    _emails.pop(session_id, None)
    _pending.pop(session_id, None)


def _touch(session_id: str):
    """Create/refresh a session so it counts as most recently used."""
    if session_id in _sessions:
        _sessions.move_to_end(session_id)
    else:
        _sessions[session_id] = []
    _touched[session_id] = time.monotonic()


def prune(max_sessions: int = _MAX_SESSIONS, max_idle_seconds: int = _MAX_IDLE_SECONDS):
    """Drop idle sessions, then the least-recently-touched ones over the cap.

    Every widget load mints a new session_id, so without eviction these dicts
    grow for the life of the process. Bounding both age and count keeps memory
    flat on a small instance.
    """
    now = time.monotonic()
    idle = [sid for sid, seen in _touched.items() if now - seen > max_idle_seconds]
    for session_id in idle:
        _evict(session_id)
    while len(_sessions) >= max_sessions:
        # Leave room for the session add_message is about to create.
        session_id, _ = _sessions.popitem(last=False)
        _touched.pop(session_id, None)
        _emails.pop(session_id, None)
        _pending.pop(session_id, None)


def add_message(session_id: str, role: str, content: str):
    prune()
    _touch(session_id)
    _sessions[session_id].append({"role": role, "content": content})
    if len(_sessions[session_id]) > _MAX_HISTORY:
        _sessions[session_id] = _sessions[session_id][-_MAX_HISTORY:]


def get_history(session_id: str) -> list[dict]:
    return _sessions.get(session_id, [])


def clear(session_id: str):
    _evict(session_id)


def get_email(session_id: str) -> str | None:
    return _emails.get(session_id)


def set_email(session_id: str, email: str):
    _touch(session_id)
    _emails[session_id] = email


def set_pending(session_id: str, question: str):
    """Remember a NEEDS_HUMAN question while we wait for the customer's email."""
    _touch(session_id)
    _pending[session_id] = question


def get_pending(session_id: str) -> str | None:
    return _pending.get(session_id)


def clear_pending(session_id: str):
    _pending.pop(session_id, None)
