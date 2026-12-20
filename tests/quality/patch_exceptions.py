#!/usr/bin/env python3
# Reviewed exceptions to the make structure test substitution check.
"""Never refresh a fingerprint to silence a failure; review the site first."""

from dataclasses import dataclass
from typing import Final

from patch_sites import Site


@dataclass(frozen=True, slots=True)
class Approval:
    """Require a complete, site-specific explanation, not a file exemption."""

    site: Site
    category: str
    behaviour: str
    alternatives: str
    isolation: str
    cleanup: str
    reconsider: str

    def documented(self) -> bool:
        """Reject blank or incomplete justifications."""
        fields = (
            self.category,
            self.behaviour,
            self.alternatives,
            self.isolation,
            self.cleanup,
            self.reconsider,
        )
        return all(value.strip() for value in fields)


APPROVED: Final = (
    Approval(
        site=Site(
            path="tests/generic/test_operation_crashes.py",
            scope="_stop",
            mechanism="pytest.MonkeyPatch.setattr",
            targets=(
                "compute_ops.core.state.operation_handoff.write",
                "compute_ops.core.state.operations.write",
            ),
            digest="ee92866f5bcaab8159392fc1da86a5133b809d8112ac16fa96ba3959e519557a",
        ),
        category="Transaction crash instrumentation",
        behaviour=(
            "Pause around real first-write and linked cleanup commits under their "
            "locks. Require the barrier, SIGKILL, release and durable outcomes."
        ),
        alternatives=(
            "Sleeps cannot select a commit boundary. An interchangeable executor "
            "solely for testing could bypass account, revision and audit checks."
        ),
        isolation=(
            "One spawned child with disposable state. The handoff_barrier.boundary "
            "decorator delegates to the real write and changes only timing."
        ),
        cleanup=(
            "The context restores bindings on unwind. On forced exit the parent "
            "joins the child and checks all execution locks were released."
        ),
        reconsider=(
            "Review on target, decorator, process isolation or transaction ownership "
            "changes, or when a safe production decorator becomes available."
        ),
    ),
)
