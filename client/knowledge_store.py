"""KB-001-A: create-only SQLite knowledge assets, independent of account data.

Trusted local paths only. No database is opened on import; no Flask, MySQL,
network, or formal service integration. The caller owns directory permissions.
"""
from contextlib import closing
import json
import os
from pathlib import Path
import re
import sqlite3
import unicodedata
from urllib.parse import urlsplit

SCHEMA_VERSION = 1
MAX_RECORDS = 10000
MAX_QUERY = 128
MAX_RESULTS = 50
_FIELDS = {"id", "category", "question", "answer", "keywords", "sources", "review_status"}
_CATEGORIES = {"tcpip", "python"}


def _text(value, limit, *, multiline=False):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError("invalid knowledge text")
    if any(unicodedata.category(c) in ("Cc", "Cs") and
           not (multiline and c in "\n\t") for c in value):
        raise ValueError("invalid knowledge text")
    return value


def _normalize(value):
    return unicodedata.normalize("NFKC", value).casefold()


def _validate(record):
    if not isinstance(record, dict) or set(record) != _FIELDS:
        raise ValueError("invalid knowledge record fields")
    ident = _text(record["id"], 64)
    if re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", ident) is None:
        raise ValueError("invalid knowledge id")
    category = _text(record["category"], 32)
    status = _text(record["review_status"], 16)
    if category not in _CATEGORIES or status not in ("draft", "reviewed"):
        raise ValueError("invalid knowledge classification")
    question = _text(record["question"], 256)
    answer = _text(record["answer"], 8192, multiline=True)
    keywords = record["keywords"]
    sources = record["sources"]
    if (not isinstance(keywords, list) or not 1 <= len(keywords) <= 16
            or not isinstance(sources, list) or not 1 <= len(sources) <= 8):
        raise ValueError("invalid knowledge keywords or sources")
    keywords = [_text(k, 64) for k in keywords]
    sources = [_text(s, 1024) for s in sources]
    for source in sources:
        try:
            u = urlsplit(source)
            if (u.scheme not in ("https", "http") or not u.hostname
                    or u.username is not None or u.password is not None
                    or any(c.isspace() for c in source)):
                raise ValueError("invalid knowledge source")
        except ValueError:
            raise ValueError("invalid knowledge source") from None
    if len({_normalize(k) for k in keywords}) != len(keywords) or len(set(sources)) != len(sources):
        raise ValueError("duplicate keywords or sources")
    return (ident, category, question, answer,
            json.dumps(keywords, ensure_ascii=False), json.dumps(sources, ensure_ascii=False),
            status, _normalize("\n".join([category, question, answer, *keywords])))


def _validated_rows(records):
    if not isinstance(records, (list, tuple)) or not 1 <= len(records) <= MAX_RECORDS:
        raise ValueError("invalid knowledge record count")
    rows = [_validate(record) for record in records]
    if len({row[0] for row in rows}) != len(rows):
        raise ValueError("duplicate knowledge id")
    return rows


def validate_records(records):
    """Check structure and unique IDs, without publishing or approving content."""
    rows = _validated_rows(records)
    categories = dict.fromkeys(sorted(_CATEGORIES), 0)
    reviewed = 0
    for row in rows:
        categories[row[1]] += 1
        reviewed += row[6] == "reviewed"
    return {"records": len(rows), "reviewed": reviewed,
            "draft": len(rows) - reviewed, "categories": categories}


def build_store(path, records):
    """Validate a bounded snapshot, exclusively create and transactionally load.

    Never overwrite an existing file. A failed creation removes its own file;
    interrupted processes may leave an invalid placeholder (search rejects it).
    Caller explicitly provides reviewed/draft status; this validates structure,
    not factual accuracy or reviewer identity.
    """
    rows = _validated_rows(records)
    path = Path(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    os.close(fd)
    try:
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("""CREATE TABLE knowledge (
                id TEXT PRIMARY KEY NOT NULL,
                category TEXT NOT NULL CHECK(category IN ('tcpip','python')),
                question TEXT NOT NULL,
                answer TEXT NOT NULL,
                keywords TEXT NOT NULL,
                sources TEXT NOT NULL,
                review_status TEXT NOT NULL CHECK(review_status IN ('draft','reviewed')),
                search_text TEXT NOT NULL)""")
            db.execute("CREATE INDEX knowledge_review_id ON knowledge(review_status, id)")
            db.executemany("INSERT INTO knowledge VALUES (?, ?, ?, ?, ?, ?, ?, ?)", rows)
            db.execute("PRAGMA user_version=1")
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return len(rows)


def validate_search_query(query):
    """Validate and normalize a literal search independently of storage I/O."""
    needle = _normalize(_text(query, MAX_QUERY)).strip()
    if not needle or len(needle) > MAX_QUERY * 4:
        raise ValueError("invalid knowledge query")
    return needle


def search_store(path, query, *, limit=20):
    """Read reviewed records only; literal normalized substring, stable ID order.

    No FTS extension or SQL wildcard interpolation; query is a bound value.
    No result auto-execution, source fetching or mutation.
    """
    needle = validate_search_query(query)
    if type(limit) is not int or not 1 <= limit <= MAX_RESULTS:
        raise ValueError("invalid knowledge result limit")
    path = Path(path).resolve()
    if not path.is_file():
        raise FileNotFoundError("knowledge database missing")
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        if db.execute("PRAGMA user_version").fetchone() != (SCHEMA_VERSION,):
            raise ValueError("unsupported knowledge schema")
        rows = db.execute("""SELECT id, category, question, answer, keywords,
                            sources, review_status FROM knowledge
                            WHERE review_status='reviewed' AND instr(search_text, ?) > 0
                            ORDER BY id LIMIT ?""", (needle, limit)).fetchall()
    return [{"id": row[0], "category": row[1], "question": row[2], "answer": row[3],
             "keywords": json.loads(row[4]), "sources": json.loads(row[5]),
             "review_status": row[6]} for row in rows]


def _catalog_connection(path):
    path = Path(path).resolve()
    if not path.is_file():
        raise FileNotFoundError("knowledge database missing")
    db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    try:
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        if db.execute("PRAGMA user_version").fetchone() != (SCHEMA_VERSION,):
            raise ValueError("unsupported knowledge schema")
    except BaseException:
        db.close()
        raise
    return db


def _page(offset, limit, *, maximum=MAX_RECORDS):
    if (type(offset) is not int or not 0 <= offset <= maximum
            or type(limit) is not int or not 1 <= limit <= MAX_RESULTS):
        raise ValueError("invalid knowledge page")


def _catalog_rows(db, category=None, query=None):
    if category is not None and (not isinstance(category, str) or category not in _CATEGORIES):
        raise ValueError("invalid knowledge category")
    needle = None if query is None else _normalize(_text(query, MAX_QUERY)).strip()
    if needle is not None and (not needle or len(needle) > MAX_QUERY * 4):
        raise ValueError("invalid knowledge query")
    rows = db.execute(
        """SELECT id, category, question, keywords FROM knowledge
           WHERE review_status='reviewed'
             AND (? IS NULL OR category=?)
             AND (? IS NULL OR instr(search_text, ?) > 0)
           ORDER BY question COLLATE NOCASE, id LIMIT ?""",
        (category, category, needle, needle, MAX_RECORDS + 1)).fetchall()
    if len(rows) > MAX_RECORDS:
        raise ValueError("knowledge catalog exceeds record limit")
    result = []
    for ident, group, title, raw in rows:
        keywords = json.loads(raw)
        if not isinstance(keywords, list) or not 1 <= len(keywords) <= 16:
            raise ValueError("invalid catalog keywords")
        result.append({"id": ident, "category": group, "question": title,
                       "keywords": [_text(k, 64) for k in keywords]})
    return result


def _read_entry(db, ident):
    row = db.execute(
        """SELECT id, category, question, answer, keywords, sources, review_status
           FROM knowledge WHERE id=? AND review_status='reviewed'""",
        (ident,)).fetchone()
    if row is None:
        return None
    record = {"id": row[0], "category": row[1], "question": row[2], "answer": row[3],
              "keywords": json.loads(row[4]), "sources": json.loads(row[5]),
              "review_status": row[6]}
    _validate(record)  # In particular, never render unvalidated source URLs.
    return record


def get_entry(path, ident):
    """Read one reviewed topic by stable ID; drafts look identical to absence."""
    if not isinstance(ident, str) or re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", ident) is None:
        raise ValueError("invalid knowledge id")
    with closing(_catalog_connection(path)) as db:
        return _read_entry(db, ident)


def browse_catalog(path, *, category=None, query=None, keyword=None, offset=0, limit=20):
    """Page through reviewed topics, optionally filtering by category or search."""
    _page(offset, limit)
    term = None if keyword is None else _normalize(_text(keyword, 64))
    with closing(_catalog_connection(path)) as db:
        records = _catalog_rows(db, category, query)
        if term is not None:
            records = [r for r in records if term in {_normalize(k) for k in r["keywords"]}]
        return {"total": len(records), "entries": [
            _read_entry(db, r["id"]) for r in records[offset:offset + limit]]}


def keyword_index(path, *, category=None, offset=0, limit=30):
    """Page through normalized, distinct keywords with matching topic counts."""
    _page(offset, limit, maximum=MAX_RECORDS * 16)
    terms = {}
    with closing(_catalog_connection(path)) as db:
        for article in _catalog_rows(db, category):
            seen = set()
            for keyword in article["keywords"]:
                key = _normalize(keyword)
                if key not in seen:
                    item = terms.setdefault(key, {"term": keyword, "count": 0})
                    item["count"] += 1
                    seen.add(key)
    ordered = [terms[key] for key in sorted(terms)]
    return {"total": len(ordered), "terms": ordered[offset:offset + limit]}


def related_entries(path, ident, *, limit=6):
    """Suggest reviewed topics by shared normalized keywords, strongest first."""
    _page(0, limit)
    if not isinstance(ident, str) or re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", ident) is None:
        raise ValueError("invalid knowledge id")
    with closing(_catalog_connection(path)) as db:
        article = _read_entry(db, ident)
        if article is None:
            return None
        # Language/category labels alone are not evidence of a technical relation.
        generic = {"python", "程式設計", "網路技術"}
        terms = {_normalize(k) for k in article["keywords"]} - generic
        matches = []
        for row in _catalog_rows(db):
            if row["id"] != ident:
                overlap = len(terms & {_normalize(k) for k in row["keywords"]})
                if overlap:
                    matches.append((-overlap, row["id"], row))
        return [row for _, _, row in sorted(matches)[:limit]]
