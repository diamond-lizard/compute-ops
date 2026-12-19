"""Partition an observed offline inventory without splitting fixture consumers."""

from collections import defaultdict
from typing import TYPE_CHECKING

from xfs_parallel_lanes import LANES

if TYPE_CHECKING:
    from collections.abc import Sequence

# These session fixtures are private to the worker in which they are opened.
SEEDS = frozenset({"installed_seed", "carried_seed"})
type Inventory = dict[str, list[str]]


def _module(node: str) -> str:
    return node.partition("::")[0]


def _reviewed(lanes: Sequence[Sequence[str]]) -> dict[str, int]:
    pairs = [
        (f"tests/generic/test_{name}.py", index)
        for index, names in enumerate(lanes, 1)
        for name in names
    ]
    reviewed = dict(pairs)
    if len(reviewed) != len(pairs):
        message = "Duplicate parallel module"
        raise ValueError(message)
    return reviewed


def partition(
    inventory: Inventory,
    lanes: Sequence[Sequence[str]] = LANES,
) -> tuple[list[str], list[str], list[str]]:
    """Unreviewed modules and groups crossing worker boundaries stay serial."""
    reviewed = _reviewed(lanes)
    modules = {_module(node) for node in inventory}
    assignments = {module: reviewed.get(module, 0) for module in modules}
    consumers: dict[str, set[str]] = defaultdict(set)
    for node, fixtures in inventory.items():
        for fixture in SEEDS.intersection(fixtures):
            consumers[fixture].add(_module(node))
    serial = {module for module, lane in assignments.items() if not lane}
    for group in consumers.values():
        if len({assignments[module] for module in group}) > 1:
            serial.update(group)
    for group in consumers.values():
        if serial.intersection(group):
            serial.update(group)
    planned: tuple[list[str], list[str], list[str]] = ([], [], [])
    for node in inventory:
        module = _module(node)
        index = 0 if module in serial else assignments[module]
        planned[index].append(node)
    return planned


def modules_for(nodes: Sequence[str]) -> list[str]:
    """Preserve the relative collection order of whole assigned modules."""
    return list(dict.fromkeys(map(_module, nodes)))
