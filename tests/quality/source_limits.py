#!/usr/bin/env python3
# Physical size and suite checks for make structure.
"""Keep source files small without counting visual alignment as nesting."""

import hashlib
import io
import re
import tokenize
from collections.abc import Iterable, Iterator, Mapping, Sequence
from pathlib import Path
from types import MappingProxyType

from patch_exceptions import Approval
from patch_policy import PatchPolicy

MAX_PYTHON_LINES = 99
MAX_OTHER_LINES = 100
MAX_DEPTH = 3

# Remove each entry when its file changes. Never refresh a digest to hide a change.
INHERITED: Mapping[str, str] = MappingProxyType(
    {
        "src/vast_engine/rent.py": (
            "b568fc9344763138633a16e5a2ae3a4e4a4d63f93a23637159798cd6407f3b1e"
        ),
        "src/vast_engine/vast_charges.py": (
            "66f3146360ad0d4586c70278927bbcb3f2cad85ed15926c56681497211337a80"
        ),
        "tests/generic/test_instance_creation.py": (
            "23167c2f967bb0916249b8fea937f4f696f4a53d6494286beb848ebb0251632b"
        ),
        "tests/generic/test_offer_search.py": (
            "a18208e00d512c72d56d2873a8e65920ad21b4a1fe695dfe9e5f3bf5e388a46c"
        ),
        "tests/generic/test_readiness_failures.py": (
            "27cbacf016a555f83c4f666e55b9c6f1848369fdbc11890ceb6a8e16440a476c"
        ),
        "tests/generic/test_rent.py": (
            "d13e7d4fc27ea3541c9f43506fe89a57054aaaad845b4d267f0f3c5fb5f54433"
        ),
    },
)


def excessive_depth(source: bytes) -> int | None:
    """Return the first over-nested line, ignoring comments and continuations."""
    depth = 0
    for token in tokenize.tokenize(io.BytesIO(source).readline):
        if token.type == tokenize.INDENT:
            depth += 1
        elif token.type == tokenize.DEDENT:
            depth -= 1
        if depth > MAX_DEPTH:
            return token.start[0]
    return None


def violations(path: Path, source: bytes) -> Iterator[str]:
    """Identify size and indentation violations for one complete file."""
    python = path.suffix == ".py"
    limit = MAX_PYTHON_LINES if python else MAX_OTHER_LINES
    lines = len(source.splitlines())
    if lines > limit:
        yield f"{path}: {lines} physical lines (maximum {limit})"
    if python and (line := excessive_depth(source)) is not None:
        yield f"{path}:{line}: more than {MAX_DEPTH} levels of indentation"


def _checks(
    path: Path, source: bytes, policy: PatchPolicy, *, exempt: bool
) -> Iterator[str]:
    if path.suffix == ".py" or re.match(rb"#![^\r\n]*\bpython", source):
        yield from policy.check(path, source)
    if not exempt:
        yield from violations(path, source)


def check_structure(
    paths: Iterable[Path],
    exceptions: Mapping[str, str],
    approvals: Sequence[Approval] = (),
) -> Iterator[str]:
    """Reject new violations, changed exceptions and stale inventory entries."""
    policy = PatchPolicy(approvals)
    unused = set(exceptions)
    for path in paths:
        source = path.read_bytes()
        key = path.as_posix()
        exempt = key in unused and hashlib.sha256(source).hexdigest() == exceptions[key]
        if exempt:
            unused.remove(key)
        try:
            yield from _checks(path, source, policy, exempt=exempt)
        except (SyntaxError, tokenize.TokenError, UnicodeError):
            yield f"{key}: cannot parse Python source; fix syntax or encoding"
    yield from policy.finish()
    for key in sorted(unused):
        yield f"{key}: remove stale exception from {Path(__file__).name}"
