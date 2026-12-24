#!/usr/bin/env python3
# Report why an unsupported backup cannot be restored directly.
"""The detected and supported versions and the guidance survive the refusal."""

import json
from typing import TYPE_CHECKING

import pytest
from restore_install_script import Script
from restore_install_support import run
from restore_stage_fixtures import consistent
from restore_verify_support import MANIFEST

from compute_ops.core.recovery.install_kinds import RefusalKind
from compute_ops.core.recovery.install_results import Refused
from compute_ops.core.state.restore_verify import verify_backup
from compute_ops.core.state.restore_verify_errors import IncompatibleBackupError

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    ("update", "guidance"),
    [
        ({"format_version": 2, "future_field": [1]}, "newer release"),
        ({"format_version": 0}, "the release that made it"),
    ],
)
def test_refusal_keeps_the_versions_guidance_and_path(
    tmp_path: Path, update: dict[str, object], guidance: str
) -> None:
    fx = consistent(tmp_path)
    document = json.loads((fx.backup / MANIFEST).read_bytes())
    (fx.backup / MANIFEST).write_text(json.dumps({**document, **update}) + "\n")
    with pytest.raises(IncompatibleBackupError) as caught:
        verify_backup(fx.backup, fx.scratch)
    script = Script(tmp_path / "state")
    result = run(tmp_path, fx, script)
    assert isinstance(result, Refused)
    assert result.kind is RefusalKind.INCOMPATIBLE_BACKUP
    assert result.reason == str(caught.value)
    assert f"detected {caught.value.detected}" in result.reason
    assert guidance in result.reason
    assert result.path == fx.backup
    assert not (tmp_path / "state").exists()
    assert script.asked == []
