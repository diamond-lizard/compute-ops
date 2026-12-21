#!/usr/bin/env python3
# Build report callers over scripted provider sources and disposable roots.
"""Nothing here reaches a network, credential or provider account."""

from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Final

from report_inventory_rows import inst, vol

from compute_ops.core.reports.report_service import build_report
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.provider_inventory import SshEndpoint
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from report_inventory_support import Script

    from compute_ops.core.reports.report_connection import ReportConnection
    from compute_ops.core.reports.report_links import ConnectionSetup
    from compute_ops.core.reports.report_types import Report
    from compute_ops.providers.base.provider_inventory import InstanceInfo, VolumeInfo

TOOL: Final = DEFAULT_TOOL_IDENTITY
OURS: Final = f"{TOOL.label_prefix}_" + "ab" * 16
THEIRS: Final = "someone_else_" + "ab" * 16
ENDPOINT: Final = SshEndpoint(host="203.0.113.9", port=2222, user="root")


def broken() -> ProviderCallError:
    """Return a classified listing failure without provider text."""
    return ProviderCallError(ProviderFailure(FailureCause.NETWORK), "refused")


def seen(
    native: str, label: str | None, *, provider: str = "vast", endpoint: bool = False
) -> InstanceInfo:
    """List an instance with a label and, optionally, a reported endpoint."""
    found = replace(inst(provider, native), label=label)
    return replace(found, endpoint=ENDPOINT) if endpoint else found


def volume(native: str, label: str | None, provider: str = "vast") -> VolumeInfo:
    """List a volume carrying a label."""
    return replace(vol(provider, native), label=label)


def report_of(
    root: Path,
    *scripts: Script,
    show_all: bool = False,
    connections: ConnectionSetup | None = None,
) -> Report:
    """Build one report from scripted sources, under the default tool identity."""
    sources = tuple(script.source() for script in scripts)
    return build_report(root, sources, TOOL, show_all=show_all, connections=connections)


@dataclass(slots=True)
class Offers:
    """Record which instances were offered for connection data, answering none."""

    refs: list[str] = field(default_factory=list)
    during: Callable[[], object] | None = None

    def __call__(self, row: InstanceInfo, *_: object) -> ReportConnection | None:
        """Note the offered instance; optionally change state while outside."""
        self.refs.append(row.ref.native_id)
        if self.during is not None:
            self.during()
        return None
