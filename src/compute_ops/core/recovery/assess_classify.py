#!/usr/bin/env python3
# Combine every finding of one installed snapshot into a comparable result.
"""Pure: it reads no state, contacts no provider and ignores report exit codes."""

from dataclasses import dataclass, replace
from enum import StrEnum
from itertools import chain
from typing import TYPE_CHECKING

from compute_ops.core.recovery.assess_coverage import Observed, coverage_findings
from compute_ops.core.recovery.assess_exposure import (
    exposure_findings,
    readiness_findings,
)
from compute_ops.core.recovery.assess_history import history_findings
from compute_ops.core.recovery.assess_issues import (
    claim_findings,
    described,
    issue_findings,
)
from compute_ops.core.recovery.assess_types import ACKNOWLEDGEABLE
from compute_ops.core.recovery.assess_unseen import unseen_findings
from compute_ops.core.reports.operation_issues import operation_issues
from compute_ops.core.reports.resource_issues import resource_issues
from compute_ops.core.reports.resource_keys import key_of

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from compute_ops.core.recovery.assess_types import Finding, Installed
    from compute_ops.core.state.snapshots import ReportEvidence


class Verdict(StrEnum):
    """Blockers take precedence over anything that could be acknowledged."""

    BLOCKED = "blocked"
    ACKNOWLEDGE = "acknowledge"
    CLEAN = "clean"


@dataclass(frozen=True, slots=True)
class Classification:
    """Comparable findings of one installation under its verified accounts."""

    installation_id: str
    accounts: tuple[tuple[str, str], ...]
    blockers: tuple[Finding, ...]
    acknowledgements: tuple[Finding, ...]

    @property
    def verdict(self) -> Verdict:
        """Never offer acknowledgement while anything blocks."""
        if self.blockers:
            return Verdict.BLOCKED
        return Verdict.ACKNOWLEDGE if self.acknowledgements else Verdict.CLEAN


def _termed(found: Iterable[Finding], evidence: ReportEvidence) -> Iterator[Finding]:
    """Attach accepted terms by attempt, or by the record that names the target."""
    attempts = (a for item in evidence.operations for a in item.work.attempts)
    terms = {a.attempt_id: a.quote for a in attempts}
    owners = {
        key_of(r.target.identity, r.target.kind): r.attempt_id
        for r in evidence.inventory.resources
    }
    for item in found:
        attempt_id = item.attempt_id
        if attempt_id is None and item.ref is not None and item.kind is not None:
            attempt_id = owners.get(key_of(item.ref, item.kind))
        quote = None if attempt_id is None else terms.get(attempt_id)
        yield replace(item, attempt_id=attempt_id, terms=quote)


def classify(snapshot: Installed) -> Classification:
    """Classify one fresh listing; unchanged evidence gives an equal result."""
    inventory = snapshot.inventory
    evidence = inventory.evidence
    observed = Observed.of(inventory)
    reported = resource_issues(inventory, snapshot.prefix)
    found = chain(
        coverage_findings(snapshot),
        history_findings(evidence),
        unseen_findings(evidence),
        readiness_findings(evidence),
        exposure_findings(snapshot, observed),
        claim_findings(evidence, observed),
        issue_findings((*reported, *operation_issues(evidence))),
    )
    ordered = sorted(
        (described(f, observed) for f in _termed(found, evidence)), key=repr
    )
    accounts = (p.account for p in inventory.providers if p.account is not None)
    return Classification(
        evidence.observed.installation_id,
        tuple(sorted((a.provider, a.account_id) for a in accounts)),
        tuple(f for f in ordered if f.code not in ACKNOWLEDGEABLE),
        tuple(f for f in ordered if f.code in ACKNOWLEDGEABLE),
    )
