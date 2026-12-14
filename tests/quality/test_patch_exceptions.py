#!/usr/bin/env python3
# Verify exact substitution approval scope with make pytest.
"""No whole-file exemption or silent renewal when a reviewed site changes."""

from dataclasses import replace
from pathlib import Path
from typing import Final

import pytest
from patch_exceptions import APPROVED, Approval
from patch_policy import PatchPolicy
from patch_sites import sites

_SOURCE: Final = b"""from engine import a, b
import pytest
def crash(flag):
    with pytest.MonkeyPatch.context() as m:
        target = a if flag else b
        m.setattr(target, 'write', pause)
"""
_PATH: Final = Path("test_write.py")


def _example() -> Approval:
    """Build an isolated example; never modify the real inventory."""
    ((_, site, _),) = sites(_PATH, _SOURCE)
    return replace(APPROVED[0], site=site)


def _errors(code: bytes, path: Path = _PATH) -> list[str]:
    policy = PatchPolicy([_example()])
    return [*policy.check(path, code), *policy.finish()]


def test_approval_ignores_line_numbers_formatting_and_other_functions() -> None:
    code = _SOURCE.replace(b"'write'", b'"write"').replace(b", pause", b",  pause")
    assert not _errors(b"# comment\n" + code + b"\ndef unrelated(): pass\n")


@pytest.mark.parametrize(
    ("old", "new"),
    [
        (b"crash", b"other"),
        (b"pause", b"ignore"),
        (b"write", b"read"),
        (b"if flag", b"if not flag"),
        (b"from engine", b"from another"),
        (b"else b", b"else lookup()"),
        (b"setattr", b"delattr"),
    ],
)
def test_changed_site_cannot_use_original_approval(old: bytes, new: bytes) -> None:
    issue, stale = _errors(_SOURCE.replace(old, new))
    assert "request site review" in issue
    assert "stale" in stale


def test_moving_file_or_removing_patch_expires_approval() -> None:
    issue, stale = _errors(_SOURCE, Path("other.py"))
    assert "other.py:6:" in issue
    assert "stale" in stale
    assert _errors(b"") == [stale]


def test_duplicate_function_cannot_consume_one_approval_twice() -> None:
    (issue,) = _errors(_SOURCE + _SOURCE)
    assert "unapproved" in issue


def test_second_patch_in_approved_function_is_not_covered() -> None:
    first, second, stale = _errors(_SOURCE + b"        m.setenv('KEY', value)\n")
    assert "unapproved" in first
    assert "setenv" in second
    assert "stale" in stale


def test_duplicate_or_incomplete_approval_cannot_exempt_a_site() -> None:
    approval = _example()
    policy = PatchPolicy([approval, approval])
    assert not list(policy.check(_PATH, _SOURCE))
    assert any("duplicate" in error for error in policy.finish())
    invalid = PatchPolicy([replace(approval, alternatives=" ")])
    assert list(invalid.check(_PATH, _SOURCE))
    assert any("incomplete" in error for error in invalid.finish())
