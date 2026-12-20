"""INT-001-PRE-F: proposed server-side Type 2 read-only dispatch seam.

Only trusted routing code supplies the fixed snapshot and authentication result.
Not registered in Flask, the formal service registry, or the peer Server.
"""
from pathlib import Path
import sqlite3

from security_transport.strict_json import encode_json_line

from .knowledge_store import search_store
from .transport import MAX_RESPONSE, MAX_RESPONSE_DEPTH, MAX_RESPONSE_NUMBER_CHARS


def _failure(code):
    return {"type": 2, "action": "search", "ok": False, "code": code}


class KnowledgeSearchCandidate:
    """Bounded reviewed snapshot search; proposed response, not agreed wire."""

    def __init__(self, snapshot, *, page_metadata=False):
        self._snapshot = Path(snapshot).resolve()
        self._page_metadata = page_metadata is True

    def search(self, payload, *, authenticated):
        if authenticated is not True:
            return _failure("AUTH_REQUIRED")
        if (not isinstance(payload, dict) or set(payload) != {"type", "action", "query"}
                or type(payload["type"]) is not int or payload["type"] != 2
                or payload["action"] != "search"):
            return _failure("SERVICE_INPUT")
        try:
            items = search_store(self._snapshot, payload["query"], limit=21 if self._page_metadata else 20)
        except ValueError:
            return _failure("SERVICE_INPUT")
        except (OSError, sqlite3.Error):
            return _failure("KB_UNAVAILABLE")
        data = {"items": items[:20]}
        if self._page_metadata:
            data["has_more"] = len(items) > 20
        result = {"type": 2, "action": "search", "ok": True, "data": data}
        try:
            encode_json_line(result, max_bytes=MAX_RESPONSE, max_depth=MAX_RESPONSE_DEPTH,
                             max_number_chars=MAX_RESPONSE_NUMBER_CHARS)
        except ValueError:
            return _failure("KB_RESPONSE_LIMIT")
        return result
