#!/usr/bin/env python3
# Check the supported resume call on state with no restoration pending.
"""It answers with a typed outcome, asks nobody and contacts no provider."""

from typing import TYPE_CHECKING, Never

from library_api_support import session_at

from compute_ops.core.state.snapshots import local_evidence
from compute_ops.maintenance import FindingsPrompt, NoRecovery, resume_recovery

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site


class Unasked:
    """Fail the test if any finding is put to anybody."""

    def findings(self, prompt: FindingsPrompt) -> Never:
        """Refuse to answer: nothing should have been found."""
        message = f"Unexpected acknowledgement: {prompt}"
        raise AssertionError(message)


def test_resume_without_a_pending_recovery_is_a_refused_outcome(
    installed_site: Site,
) -> None:
    root = installed_site.access.root
    before = local_evidence(root).observed
    session, wire = session_at(installed_site)
    result = resume_recovery(session, Unasked())
    assert isinstance(result, NoRecovery)
    assert result.determined
    assert result.exit_status == NoRecovery.exit_status != 0
    assert wire.requests == []
    assert local_evidence(root).observed == before
