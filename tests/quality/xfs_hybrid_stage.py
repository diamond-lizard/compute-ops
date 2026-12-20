"""Run one hybrid lane in a verified, privately owned directory."""

import json
import shutil
import sys
from dataclasses import dataclass
from time import monotonic
from typing import TYPE_CHECKING, cast

from temp_storage import choices, workspace
from xfs_hybrid_evidence import Phases, require_passed
from xfs_hybrid_launch import command
from xfs_hybrid_place import where
from xfs_hybrid_selection import validate_inventory
from xfs_parallel_processes import UnsafeCleanupError, supervise

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class Outcome:
    """Validated worker evidence: collected IDs, phases, and wall time."""

    ids: list[str]
    phases: dict[str, Phases]
    seconds: float


def _lane(
    root: Path,
    kind: str,
    expected: Sequence[str] | None,
    selectors: Sequence[str],
    check: Callable[[], None],
) -> Outcome:
    before = where(root, kind)
    sys.stderr.write(
        f"XFS hybrid {kind} placement: mount {before[0]} device {before[1]}\n"
    )
    with (root / "plan.json").open("x", encoding="utf-8") as sink:
        json.dump({"expected": expected, "selectors": list(selectors)}, sink)
    started = monotonic()
    supervise([command(root, kind, before)], check)
    seconds = monotonic() - started
    check()
    if where(root, kind) != before:
        message = f"{kind} mount or device changed while the worker ran"
        raise ValueError(message)
    sys.stderr.write(f"XFS hybrid {kind} placement unchanged after the worker\n")
    raw: object = json.loads((root / "result.json").read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        message = "Invalid hybrid worker result"
        raise TypeError(message)
    ids = cast("list[str]", raw["ids"])
    phases = cast("dict[str, Phases]", raw["phases"])
    validate_inventory(ids)
    require_passed(ids, phases)
    if expected is not None and sorted(ids) != sorted(expected):
        message = "XFS worker ran IDs other than the derived subset"
        raise ValueError(message)
    return Outcome(ids, phases, seconds)


def stage(
    kind: str,
    expected: Sequence[str] | None,
    selectors: Sequence[str],
    env: Mapping[str, str],
    check: Callable[[], None],
) -> Outcome:
    """Run tmpfs or xfs; never remove a directory a worker group may still use."""
    persistent = kind == "xfs"
    with workspace(choices(env, persistent=persistent), persistent=persistent) as ws:
        base, storage, reason = ws
        sys.stderr.write(f"XFS hybrid {kind} storage: {storage.kind} ({reason})\n")
        root = base.parent.with_name(base.parent.name + "-hybrid")
        root.mkdir(mode=0o700)
        try:
            outcome = _lane(root, kind, expected, selectors, check)
        except UnsafeCleanupError:
            sys.stderr.write(f"Retaining unverified hybrid workspace: {root}\n")
            raise
        except BaseException:
            shutil.rmtree(root)
            raise
        shutil.rmtree(root)
        return outcome
