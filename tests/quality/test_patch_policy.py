#!/usr/bin/env python3
# Check substitution diagnostics and source gate integration with make pytest.
"""Parse fixtures as data, even in files with inherited physical exemptions."""

import hashlib
from dataclasses import replace
from typing import TYPE_CHECKING

from check_project import report
from patch_exceptions import APPROVED
from patch_policy import PatchPolicy
from patch_sites import sites
from source_limits import check_structure

if TYPE_CHECKING:
    from pathlib import Path

    import pytest


def test_inherited_size_entry_cannot_hide_runtime_substitution(tmp_path: Path) -> None:
    path = tmp_path / "legacy.py"
    code = b"def run(monkeypatch): monkeypatch.setenv('PRIVATE', 'sensitive')\n"
    code += b"# padding\n" * 100
    path.write_bytes(code)
    exempt = {path.as_posix(): hashlib.sha256(code).hexdigest()}
    (issue,) = check_structure([path], exempt)
    assert "MonkeyPatch.setenv" in issue
    assert "sensitive" not in issue
    assert "PRIVATE" not in issue
    issues = list(check_structure([path], {}))
    assert any("physical lines" in item for item in issues)
    assert any("setenv" in item for item in issues)


def test_unresolved_target_cannot_be_approved(tmp_path: Path) -> None:
    path = tmp_path / "helper.py"
    code = b"from unittest.mock import patch\npatch.object(find(), name, value)"
    ((_, site, _),) = sites(path, code)
    policy = PatchPolicy([replace(APPROVED[0], site=site)])
    (issue,) = policy.check(path, code)
    assert "unresolved" in issue
    assert any("unresolved" in message for message in policy.finish())


def test_command_status_and_redacted_diagnostics(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    script = tmp_path / "run"
    script.write_bytes(b"#!/usr/bin/env python3\nraise RuntimeError('not executed')\n")
    assert report(check_structure([script], {})) == 0
    assert not capsys.readouterr().err
    script.write_bytes(
        b"#!/usr/bin/env python3\nfrom unittest.mock import patch as swap\n"
        b"swap('private.target', 'sensitive')\n"
    )
    assert report(check_structure([script], {})) == 1
    diagnostic = capsys.readouterr().err
    assert "run:3:" in diagnostic
    assert "unittest.mock.patch" in diagnostic
    assert "inject" in diagnostic
    assert "private.target" not in diagnostic
    assert "sensitive" not in diagnostic


def test_invalid_python_fails_without_echoing_source(tmp_path: Path) -> None:
    path = tmp_path / "invalid.py"
    path.write_bytes(b"if (private_value:\n")
    (issue,) = check_structure([path], {})
    assert "cannot parse" in issue
    assert "private_value" not in issue
