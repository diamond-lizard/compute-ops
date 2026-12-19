"""Collect, partition, and run offline tests with private worker evidence."""

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from time import monotonic
from typing import TYPE_CHECKING, cast

from xfs_parallel_evidence import Phases, summarize
from xfs_parallel_plan import Inventory, partition
from xfs_parallel_processes import supervise

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

_WORKER = Path(__file__).with_name("xfs_parallel_worker.py")


@dataclass(frozen=True, slots=True)
class Lane:
    """An owned directory and the whole-module collection it must execute."""

    parent: Path
    expected: list[str] | None = None

    def prepare(self, placement: tuple[int, int]) -> list[str]:
        """Write the plan once before starting a fresh interpreter."""
        self.parent.mkdir(mode=0o700)
        with (self.parent / "plan.json").open("x", encoding="utf-8") as sink:
            json.dump(self.expected, sink)
        mount, device = map(str, placement)
        return [sys.executable, "-B", str(_WORKER), str(self.parent), mount, device]

    def inventory(self) -> Inventory:
        """Read the worker's collected IDs and fixture affinities."""
        return cast("Inventory", self._result()["inventory"])

    def count(self) -> dict[str, int]:
        """Check that the result covers each assigned case."""
        if self.expected is None:
            message = "No execution plan for collection worker"
            raise ValueError(message)
        phases = cast("dict[str, Phases]", self._result()["phases"])
        return summarize(self.expected, phases)

    def _result(self) -> dict[str, object]:
        result: object = json.loads(
            (self.parent / "result.json").read_text(encoding="utf-8")
        )
        if not isinstance(result, dict):
            message = f"Invalid result for {self.parent.name}"
            raise TypeError(message)
        return result


def _batch(
    lanes: Sequence[Lane], placement: tuple[int, int], check: Callable[[], None]
) -> None:
    if lanes:
        supervise([lane.prepare(placement) for lane in lanes], check)


def execute(root: Path, placement: tuple[int, int], check: Callable[[], None]) -> None:
    """Run the serial lane alone, then overlap at most the two reviewed lanes."""
    collector = Lane(root / "collection")
    _batch((collector,), placement, check)
    inventory = collector.inventory()
    if not inventory:
        message = "No offline cases collected"
        raise ValueError(message)
    serial, first, second = partition(inventory)
    counts = tuple(map(len, (serial, first, second)))
    sys.stderr.write(
        f"XFS plan: serial / workers = {counts}; {len(inventory)} offline\n"
    )
    serial_lanes = [Lane(root / "serial", serial)] if serial else []
    workers = [
        Lane(root / f"worker-{i}", nodes)
        for i, nodes in enumerate((first, second))
        if nodes
    ]
    started = monotonic()
    _batch(serial_lanes, placement, check)
    overlap_started = monotonic()
    _batch(workers, placement, check)
    sys.stderr.write(
        f"XFS schedule: serial {overlap_started - started:.2f}s; "
        f"worker batch {monotonic() - overlap_started:.2f}s\n"
    )
    totals = dict.fromkeys(("passed", "skipped", "xfail"), 0)
    for lane in (*serial_lanes, *workers):
        for status, count in lane.count().items():
            totals[status] += count
    sys.stderr.write(f"XFS parallel diagnostic (not acceptance): {totals}\n")
