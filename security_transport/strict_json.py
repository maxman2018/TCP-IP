"""TDR-001-C2: bounded JSON primitives shared by QA and future transport adapters.

Standard library only. No file or network access, framing, schema validation,
authentication, or error mapping for any particular caller.
"""
import json
import math

# Supported policy envelope. Callers must choose each bound explicitly.
# Raising a ceiling requires separate compatibility and resource review.
MAX_SUPPORTED_BYTES = 131072
MAX_SUPPORTED_DEPTH = 64
MAX_SUPPORTED_NUMBER_CHARS = 256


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


def bounded_int(token, max_number_chars):
    if len(token) > max_number_chars:
        raise ValueError("number limit")
    return int(token)


def finite_float(token, max_number_chars):
    if len(token) > max_number_chars:
        raise ValueError("number limit")
    number = float(token)
    if not math.isfinite(number):
        raise ValueError("nonfinite number")
    return number


def check_depth(source, max_depth):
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
            if depth > max_depth:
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


def parse_json(data, *, max_bytes, max_depth, max_number_chars):
    """Decode one bounded UTF-8 JSON byte snapshot, with explicit caller policy.

    Bytes include any surrounding JSON whitespace. This is not a framing
    parser; root shape, request/response limits and error codes belong to
    the caller. Finite binary64 rounding and underflow are unchanged.
    """
    for limit, ceiling in ((max_bytes, MAX_SUPPORTED_BYTES),
                           (max_depth, MAX_SUPPORTED_DEPTH),
                           (max_number_chars, MAX_SUPPORTED_NUMBER_CHARS)):
        if type(limit) is not int or not 1 <= limit <= ceiling:
            raise ValueError("invalid JSON policy")
    if not isinstance(data, bytes) or not data or len(data) > max_bytes:
        raise ValueError("invalid size or input type")
    try:
        source = data.decode("utf-8", errors="strict")
        check_depth(source, max_depth)
        result = json.loads(source, object_pairs_hook=unique_object,
                            parse_constant=reject_constant,
                            parse_int=lambda token: bounded_int(token, max_number_chars),
                            parse_float=lambda token: finite_float(token, max_number_chars))
        check_unicode(result)
        return result
    except (ValueError, OverflowError, RecursionError):
        raise ValueError("invalid bounded JSON") from None
