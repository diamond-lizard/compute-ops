#!/usr/bin/env python3
# Select a private pytest parent for make check and make check-persistent.
"""Never let pytest clear an existing directory, including an override path."""

import tempfile
from collections.abc import Callable, Iterator, Mapping
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from storage_probe import Storage, inspect_storage

ROUTINE_ROOT: Final = "COMPUTE_OPS_TEST_TMPDIR"
PERSISTENT_ROOT: Final = "COMPUTE_OPS_PERSISTENT_TMPDIR"
_RAM: Final = (Path("/tmp"), Path("/dev/shm"))  # noqa: S108 -- parents only

type Probe = Callable[[Path], Storage]
type Workspace = tuple[Path, Storage, str]


@dataclass(frozen=True, slots=True)
class Choice:
    """Parent directory and its selection policy, not a pytest deletion target."""

    parent: Path
    reason: str
    ram_only: bool = False

    def prepare(self, stack: ExitStack, probe: Probe, *, persistent: bool) -> Workspace:
        """Register cleanup before checking the actual private directory."""
        root = self.parent.resolve(strict=True)
        storage = probe(root)
        if persistent and not storage.persistent:
            message = f"Cannot verify persistent storage ({storage.kind})"
            raise OSError(message)
        if self.ram_only and storage.kind != "tmpfs":
            message = "Not tmpfs"
            raise OSError(message)
        temp = tempfile.TemporaryDirectory(prefix="compute-ops-", dir=root)
        directory = Path(stack.enter_context(temp))
        if probe(directory) != storage:
            message = "Storage changed during setup"
            raise OSError(message)
        return directory / "pytest", storage, self.reason


def choices(env: Mapping[str, str], *, persistent: bool) -> Iterator[Choice]:
    """Honor a mode-specific override exclusively; otherwise try safe defaults."""
    key = PERSISTENT_ROOT if persistent else ROUTINE_ROOT
    if key in env:
        path = Path(env[key])
        if not path.is_absolute():
            message = f"{key} must name an absolute directory"
            raise ValueError(message)
        yield Choice(path, key)
        return
    if not persistent:
        yield from (Choice(path, "automatic tmpfs", ram_only=True) for path in _RAM)
    try:
        default = env.get("PYTEST_DEBUG_TEMPROOT") or tempfile.gettempdir()
        yield Choice(Path(default), "pytest default")
    except FileNotFoundError:
        if not persistent:
            raise
    if persistent:
        yield Choice(Path.cwd(), "checkout filesystem")


@contextmanager
def workspace(
    candidates: Iterator[Choice],
    *,
    persistent: bool,
    inspect: Probe = inspect_storage,
) -> Iterator[Workspace]:
    """Only retry selection failures, never exceptions from the test run itself."""
    with ExitStack() as stack:
        yield _select(stack, candidates, inspect, persistent=persistent)


def _select(
    stack: ExitStack,
    candidates: Iterator[Choice],
    inspect: Probe,
    *,
    persistent: bool,
) -> Workspace:
    """Release each rejected directory before inspecting the next parent."""
    failures = []
    for choice in candidates:
        try:
            return choice.prepare(stack, inspect, persistent=persistent)
        except OSError as error:
            stack.close()
            failures.append(f"{choice.reason}: {error}")
    key = PERSISTENT_ROOT if persistent else ROUTINE_ROOT
    message = f"No suitable test directory. Set {key}. " + "; ".join(failures)
    raise OSError(message)
