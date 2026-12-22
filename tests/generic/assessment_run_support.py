#!/usr/bin/env python3
# Resume real gated installations against scripted listings and answers.
"""State, locks and the gate are real; providers and the operator are scripted."""

from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

from attempt_support import FRESH
from destroy_recovery_support import restore
from destroy_support import site
from recovery_report_support import listing
from rental_fixtures import running
from report_inventory_rows import vol
from restore_install_script import clock, require_free
from state_support import ACCOUNT

from compute_ops.core.recovery.assess_ports import AssessPorts
from compute_ops.core.state.report_resolution import RecoveryFacts
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from destroy_support import Site
    from report_inventory_support import Script

    from compute_ops.core.recovery.assess_prompt import FindingsPrompt
    from compute_ops.core.recovery.assess_types import Code, Finding, Installed
    from compute_ops.core.state.resources import Resource
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_inventory import InstanceInfo, VolumeInfo


@dataclass(slots=True)
class Operator:
    """Answer the findings question, running ``during`` while it is open."""

    root: Path
    answer: bool | None = True
    during: Callable[[], object] | None = None
    prompts: list[FindingsPrompt] = field(default_factory=list)

    def findings(self, prompt: FindingsPrompt) -> bool | None:
        """Prove the writer is free, then answer."""
        self.prompts.append(prompt)
        require_free(self.root)
        if self.during is not None:
            self.during()
        return self.answer


def ports(
    operator: Operator, *scripts: Script, config: Path | None = None
) -> AssessPorts:
    """Compose one scope per scripted provider."""
    return AssessPorts(
        scopes=tuple(script.source() for script in scripts),
        confirm=operator,
        clock=clock(),
        tool=DEFAULT_TOOL_IDENTITY,
        config_file=config,
    )


def shown(*rows: InstanceInfo, disks: tuple[VolumeInfo, ...] = ()) -> Script:
    """List the bound account completely."""
    return listing(ACCOUNT, rows, disks)


def disk(label: str) -> VolumeInfo:
    """Show volume 11 with its size."""
    return replace(vol(ACCOUNT.provider, "11"), label=label, size_gb=8)


def stranded(parent: Path) -> tuple[Site, Resource]:
    """Confirm a rental's fresh volume, then restore before any instance attempt."""
    place = site(parent)
    with running(place.bound, FRESH) as execution:
        stored = execution.confirm("11")
    restore(place)
    return place, stored


def codes(findings: tuple[Finding, ...]) -> list[Code]:
    """Name the condition of each finding in order."""
    return [found.code for found in findings]


def retiring(snapshot: Installed, *volumes: ResourceId) -> Installed:
    """Record left-over fresh volumes in a built snapshot's own evidence."""
    inventory = snapshot.inventory
    facts = RecoveryFacts(retired_volumes=frozenset(volumes))
    local = replace(inventory.evidence.inventory, facts=facts)
    evidence = replace(inventory.evidence, inventory=local)
    return replace(snapshot, inventory=replace(inventory, evidence=evidence))
