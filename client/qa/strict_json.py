"""TDR-001-C1: bounded offline JSON, not a runtime or authorization policy.

Local QA input only. Limits apply to bytes before parsing, lexical container
depth, numeric token size, duplicate keys and Unicode scalar values.
"""
import json
import math
from pathlib import Path

MAX_BYTES = 131072
MAX_DEPTH = 64
MAX_NUMBER_CHARS = 256


def read_snapshot(path):
    """Read one bounded snapshot; caller must use a trusted local file path."""
    path = Path(path)
    if not path.is_file():
        raise ValueError("not a regular file")
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if not data or len(data) > MAX_BYTES:
        raise ValueError("invalid size")
    return data


def unique_object(pairs):
    """Reject duplicate decoded keys at every object level."""
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate key")
        obj[key] = value
    return obj


def reject_constant(_value):
    raise ValueError("nonstandard JSON constant")


def bounded_int(token):
    if len(token) > MAX_NUMBER_CHARS:
        raise ValueError("number limit")
    return int(token)


def finite_float(token):
    if len(token) > MAX_NUMBER_CHARS:
        raise ValueError("number limit")
    number = float(token)
    if not math.isfinite(number):
        raise ValueError("nonfinite number")
    return number


def check_depth(source):
    """Bound container nesting before json.loads; strings do not count.

    This is a lexical guard, not a JSON parser. Full syntax and matching
    delimiters are checked by the standard decoder.
    """
    depth = 0
    quoted = False
    escaped = False
    for char in source:
        if quoted:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
        elif char == '"':
            quoted = True
        elif char in "[{":
            depth += 1
            if depth > MAX_DEPTH:
                raise ValueError("nesting limit")
        elif char in "]}":
            depth -= 1
            if depth < 0:
                raise ValueError("invalid nesting")


def check_unicode(value):
    """Iterative validation of decoded string values AND object keys."""
    pending = [value]
    while pending:
        item = pending.pop()
        if isinstance(item, str):
            item.encode("utf-8", errors="strict")
        elif isinstance(item, dict):
            pending.extend(item.keys())
            pending.extend(item.values())
        elif isinstance(item, list):
            pending.extend(item)


def parse_snapshot(data):
    """Parse exact input bytes; reject invalid input with a fixed message.

    Binary64 rounding and finite underflow remain standard float semantics.
    No schema verification, signature check, I/O or runtime admission.
    """
    if not isinstance(data, bytes) or not data or len(data) > MAX_BYTES:
        raise ValueError("invalid size or input type")
    try:
        source = data.decode("utf-8", errors="strict")
        check_depth(source)
        result = json.loads(source, object_pairs_hook=unique_object,
                            parse_constant=reject_constant, parse_int=bounded_int,
                            parse_float=finite_float)
        check_unicode(result)
        return result
    except (ValueError, OverflowError, RecursionError):
        raise ValueError("invalid bounded JSON") from None
