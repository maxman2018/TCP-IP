"""C1/C2: offline file snapshot and QA-specific JSON policy.

Shared parsing has no dependency on QA. File paths, bounds and report
handling remain owned by offline tools; no runtime admission.
"""
from pathlib import Path

from security_transport.strict_json import parse_json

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


def parse_snapshot(data):
    """Preserve C1's existing offline limits and error categories."""
    return parse_json(data, max_bytes=MAX_BYTES, max_depth=MAX_DEPTH,
                      max_number_chars=MAX_NUMBER_CHARS)
