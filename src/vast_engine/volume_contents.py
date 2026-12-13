"""Checking that a workspace volume holds what runs and development need.

A volume outlives the instance that wrote to it, so what it holds must be
verified on the instance itself rather than assumed from any local record of
what was written --- a remembered belief about a volume's contents is exactly
the thing that drifts.

The workspace is sync-derived: the checkout and its environment exist because
preparation fetched and synced them. Verification therefore lists three
directories and judges their contents here, where a mistake is easier to
read than buried in instance-side shell logic.
"""

import shlex

from vast_engine.instance_access import Access
from vast_engine.volume_layout import (
    CHECKOUT_DIR,
    VENV_DIR,
    WEIGHTS_DIR,
    checkout_path,
    venv_path,
)

CHECKOUT_MARKER = f"{CHECKOUT_DIR}/.git"
VENV_MARKER = f"{CHECKOUT_DIR}/{VENV_DIR}/pyvenv.cfg"
WEIGHTS_MARKER = WEIGHTS_DIR
MARKERS = (CHECKOUT_MARKER, VENV_MARKER, WEIGHTS_MARKER)


class WorkspaceIncompleteError(Exception):
    """Raised when a workspace lacks part of what preparation puts there."""

    def __init__(self, mount_path: str, missing: tuple[str, ...]) -> None:
        """Record where the volume is mounted and which markers were absent."""
        self.mount_path = mount_path
        self.missing = missing
        found = ", ".join(missing)
        super().__init__(
            f"the workspace at {mount_path} is incomplete: no sign of "
            f"{found}. Preparation fetches the checkout, syncs its "
            f"environment, and points the weight download here; run it "
            f"again rather than debugging by hand"
        )


def listing_command(directory: str) -> str:
    """Return the command that lists one directory on the instance."""
    return f"ls -A {shlex.quote(directory)}"


def missing_markers(
    top: str, checkout: str, venv: str
) -> tuple[str, ...]:
    """Judge three listings, naming every expected marker that is absent."""
    missing: list[str] = []
    if CHECKOUT_DIR not in _entries(top) or ".git" not in _entries(checkout):
        missing.append(CHECKOUT_MARKER)
    if "pyvenv.cfg" not in _entries(venv):
        missing.append(VENV_MARKER)
    if WEIGHTS_DIR not in _entries(top):
        missing.append(WEIGHTS_MARKER)
    return tuple(missing)


def check_contents(access: Access, mount_path: str) -> None:
    """List the workspace on the instance, and object to anything absent."""
    listed_top = access.transport.run(
        access.target, listing_command(mount_path)
    )
    listed_checkout = access.transport.run(
        access.target, listing_command(checkout_path(mount_path))
    )
    listed_venv = access.transport.run(
        access.target, listing_command(venv_path(mount_path))
    )
    missing = missing_markers(
        listed_top.stdout, listed_checkout.stdout, listed_venv.stdout
    )
    if missing:
        raise WorkspaceIncompleteError(mount_path, missing)


def _entries(listing: str) -> set[str]:
    """Return the entries one listing names, stripped and non-empty."""
    return {entry.strip() for entry in listing.splitlines() if entry.strip()}
