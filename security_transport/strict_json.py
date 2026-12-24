"""TDR-001-C2/C3-D: bounded JSON primitives shared by QA and transport adapters.

Standard library only. No file or network access, frame receiving, schema
validation, authentication, or error mapping for any particular caller.
"""
import json
import math

# Supported policy envelope. Callers must choose each bound explicitly.
# Raising a ceiling requires separate compatibility and resource review.
MAX_SUPPORTED_BYTES = 131072
MAX_SUPPORTED_DEPTH = 64
MAX_SUPPORTED_NUMBER_CHARS = 256


def validate_policy(max_bytes, max_depth, max_number_chars):
    for limit, ceiling in ((max_bytes, MAX_SUPPORTED_BYTES),
                           (max_depth, MAX_SUPPORTED_DEPTH),
                           (max_number_chars, MAX_SUPPORTED_NUMBER_CHARS)):
        if type(limit) is not int or not 1 <= limit <= ceiling:
            raise ValueError("invalid JSON policy")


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
    validate_policy(max_bytes, max_depth, max_number_chars)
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

class JsonSizeError(ValueError):
    """Encoded data exceeds the caller's byte budget."""


def encode_json_line(value, *, max_bytes, max_depth, max_number_chars):
    """Encode existing JSON + LF format with bounded preflight validation.

    Built-in JSON values only; tuples retain their existing array semantics.
    The byte budget includes LF. Shared acyclic containers are allowed but
    charged per occurrence. The caller owns schema and input synchronization.
    """
    validate_policy(max_bytes, max_depth, max_number_chars)
    budget = max_bytes - 1  # Reserve LF; conservative lower bound before dumps.
    active = set()

    def charge(size):
        nonlocal budget
        budget -= size
        if budget < 0:
            raise JsonSizeError("JSON output too large")

    def visit(item, depth):
        kind = type(item)
        if kind is str:
            charge(len(item) + 2)
        elif item is None:
            charge(4)
        elif kind is bool:
            charge(4 if item else 5)
        elif kind is int:
            # Bound decimal conversion even for arbitrarily large Python ints.
            if item.bit_length() > max_number_chars * 4:
                raise ValueError("number limit")
            size = len(str(item))
            if size > max_number_chars:
                raise ValueError("number limit")
            charge(size)
        elif kind is float:
            if not math.isfinite(item) or len(repr(item)) > max_number_chars:
                raise ValueError("number limit")
            charge(len(repr(item)))
        elif kind in (dict, list, tuple):
            if depth >= max_depth or id(item) in active:
                raise ValueError("invalid container")
            charge(2)
            active.add(id(item))
            try:
                if kind is dict:
                    for key, child in item.items():
                        if type(key) is not str:
                            raise ValueError("invalid object key")
                        visit(key, depth + 1)
                        visit(child, depth + 1)
                else:
                    for child in item:
                        visit(child, depth + 1)
            finally:
                active.remove(id(item))
        else:
            raise ValueError("invalid JSON value type")

    try:
        visit(value, 0)
        data = (json.dumps(value, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
        if len(data) > max_bytes:
            raise JsonSizeError("JSON output too large")
        return data
    except JsonSizeError:
        raise JsonSizeError("JSON output too large") from None
    except (TypeError, ValueError, OverflowError, RecursionError, RuntimeError):
        raise ValueError("invalid JSON output") from None
