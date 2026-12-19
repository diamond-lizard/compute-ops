"""Run the reviewed offline XFS diagnostic, not full persistent acceptance."""

import os
import signal
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from temp_storage import choices, workspace
from xfs_contract_evidence import ContractEvidence
from xfs_contract_manifest import EXACT_CASES, MODULES
from xfs_contract_selection import contract_selectors

if TYPE_CHECKING:
    from collections.abc import Sequence
    from types import FrameType


def _interrupt(_signal: int, _frame: FrameType | None) -> None:
    raise KeyboardInterrupt


def run() -> int:
    """Require XFS, ordinary offline collection, and a complete pass."""
    if Path.cwd().resolve() != Path(__file__).resolve().parents[2]:
        message = "Run the XFS contract check from the checkout root"
        raise ValueError(message)
    if os.environ.get("PYTEST_ADDOPTS"):
        message = "Unset PYTEST_ADDOPTS; the XFS contract check uses a fixed selection"
        raise ValueError(message)
    selectors = contract_selectors(MODULES, EXACT_CASES)
    candidates = choices(os.environ, persistent=True)
    with workspace(candidates, persistent=True) as (base, storage, reason):
        sys.stderr.write(f"XFS contract storage: {storage.kind} ({reason})\n")
        if not storage.persistent or storage.kind != "xfs":
            message = "XFS contracts require a verified XFS temporary parent"
            raise ValueError(message)
        evidence = ContractEvidence(frozenset(MODULES), frozenset(EXACT_CASES))
        args = [*selectors, "-o", "addopts=", "-m", "not live", "--basetemp", str(base)]
        status = pytest.main(args, plugins=[evidence])
    gaps = evidence.gaps()
    for node, reason in sorted(gaps.items()):
        sys.stderr.write(f"XFS contract not satisfied: {node}: {reason}\n")
    if status != pytest.ExitCode.OK or gaps:
        return 1
    added = len(EXACT_CASES)
    base_count = len(evidence.expected) - added
    sys.stderr.write(f"XFS contracts: {base_count} base + {added} exact passed\n")
    sys.stderr.write("XFS contract check is diagnostic only\n")
    return 0


def main(args: Sequence[str]) -> int:
    """Use a fixed selection, without user-supplied pytest options."""
    if args:
        sys.stderr.write("Usage: run_xfs_contracts.py (no arguments)\n")
        return 2
    try:
        return run()
    except (OSError, ValueError) as error:
        sys.stderr.write(f"Cannot run XFS contracts: {error}\n")
        return 1
    except KeyboardInterrupt:
        return 1


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, _interrupt)
    sys.exit(main(sys.argv[1:]))
