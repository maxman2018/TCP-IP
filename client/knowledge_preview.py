"""Project the reviewed SQLite snapshot into the isolated Preview search API.

This does not install or authorize a formal Type 2 wire operation.
"""
import sqlite3

from security_transport.strict_json import JsonSizeError, encode_json_line
from .knowledge_store import search_store, validate_search_query
from .transport import MAX_RESPONSE, MAX_RESPONSE_DEPTH, MAX_RESPONSE_NUMBER_CHARS

PAGE_SIZE = 20
# Leave ample space for the fixed simulation envelope and its framing.
RESULT_BUDGET = MAX_RESPONSE - 1024


class SnapshotUnavailable(Exception):
    """Fixed classification for missing, invalid or inaccessible data."""


def search_preview(path, query):
    """Return complete entries with stable IDs and an explicit truncation flag."""
    validate_search_query(query)
    try:
        rows = search_store(path, query, limit=PAGE_SIZE + 1)
        items = []
        for row in rows[:PAGE_SIZE]:
            item = {"id": row["id"], "title": row["question"], "content": row["answer"]}
            try:
                # Include the prospective item; do not truncate article text.
                encode_json_line({"items": [*items, item], "has_more": True},
                                 max_bytes=RESULT_BUDGET, max_depth=MAX_RESPONSE_DEPTH,
                                 max_number_chars=MAX_RESPONSE_NUMBER_CHARS)
            except JsonSizeError:
                if not items:
                    raise SnapshotUnavailable() from None
                break
            items.append(item)
        return {"items": items, "has_more": len(rows) > len(items)}
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError):
        raise SnapshotUnavailable() from None
