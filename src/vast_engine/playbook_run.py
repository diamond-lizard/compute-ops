"""Running one Ansible playbook as a subprocess, output untouched.

Ansible streams its own task output, and a progress display redrawing the
same stream would corrupt both, so none is applied here. The playbook's
exit status is returned unchanged: preparation failed exactly when this
number is nonzero, and nothing downstream reinterprets it.
"""

import json
import subprocess
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path


def run_playbook(
    playbook_path: Path,
    extra_vars: Mapping[str, object],
    *,
    project_root: Path,
    playbook_executable: Path,
) -> int:
    """Run one playbook and return its exit status without interpretation."""
    command = [
        str(playbook_executable),
        str(playbook_path),
        # No inventory file exists to parse: the bridge play targets
        # localhost and the instance plays reach the host the bridge adds
        # to the in-memory inventory, so that one-host inventory is
        # declared here instead of letting ansible warn about its absence.
        "-i",
        "localhost,",
        "--extra-vars",
        json.dumps(dict(extra_vars), sort_keys=True),
    ]
    completed = subprocess.run(  # noqa: S603
        command,
        cwd=str(project_root),
        check=False,
    )
    return completed.returncode
