#!/usr/bin/env python3
# Take one fresh assessment of the installed snapshot under the caller's writer.
"""Provider reads hold no SQL or installation guard; nothing is written."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.recovery.assess_classify import Verdict, classify
from compute_ops.core.recovery.assess_types import Installed
from compute_ops.core.reports.inventory_service import collect_inventory
from compute_ops.core.state.recovery_assessment import Assessment
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.recovery.assess_ports import AssessPorts
    from compute_ops.core.recovery.assess_types import Finding
    from compute_ops.core.state.recovery import Recovery


@dataclass(frozen=True, slots=True)
class Reading:
    """One assessment: the installed recovery, typed findings and gate evidence."""

    recovery: Recovery
    blockers: tuple[Finding, ...]
    findings: tuple[Finding, ...]
    evidence: Assessment

    def matches(self, other: Reading) -> bool:
        """Compare every material fact, ignoring account check times and order."""
        mine, theirs = self.evidence, other.evidence
        return (
            self.recovery == other.recovery
            and mine.configured == theirs.configured
            and mine.identities() == theirs.identities()
            and mine.blockers == theirs.blockers
            and mine.findings == theirs.findings
        )


def collect(root: Path, ports: AssessPorts) -> Reading:
    """List every configured provider and classify against the same local stamp."""
    inventory = collect_inventory(root, ports.scopes, probe_lock=ports.probe_lock)
    observed = inventory.evidence.observed
    recovery = inventory.evidence.recovery
    if recovery is None:
        message = "No incomplete restoration to resume"
        raise StateError(message)
    configured = frozenset(scope.name for scope in ports.scopes)
    prefix = ports.tool.label_prefix
    found = classify(
        Installed(inventory=inventory, configured=configured, prefix=prefix)
    )
    accounts = (p.account for p in inventory.providers if p.account is not None)
    evidence = Assessment(
        observed=observed,
        configured=configured,
        accounts=tuple(accounts),
        complete=found.verdict is not Verdict.BLOCKED,
        blockers=frozenset(found.blockers),
        findings=frozenset(found.acknowledgements),
    )
    return Reading(recovery, found.blockers, found.acknowledgements, evidence)
