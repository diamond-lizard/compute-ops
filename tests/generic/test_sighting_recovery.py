#!/usr/bin/env python3
# Check that an unseen instance blocks recovery until it has been seen.
"""Real gated state; the listing and the operator's answers are scripted."""

from typing import TYPE_CHECKING

import pytest
from adoption_fixtures import Operator as Asked
from adoption_fixtures import named, run
from adoption_support import FakePort
from assessment_run_support import Operator, ports, shown
from destroy_records import instance
from destroy_recovery_support import restore
from destroy_support import site
from recovery_site_checks import complete, require_settled_site
from sighting_support import seen

from compute_ops.cli.restore_recovery_text import recovery_lines
from compute_ops.core.recovery.assess_results import RecoveryPending
from compute_ops.core.recovery.assess_types import Code
from compute_ops.core.recovery.resume_run import resume_recovery
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site


def _blockers(place: Site) -> dict[Code, tuple[ResourceId | None, str | None]]:
    used = ports(Operator(place.bound.root), shown())
    result = resume_recovery(place.bound.root, used)
    assert isinstance(result, RecoveryPending)
    return {f.code: (f.ref, f.label) for f in result.blockers}


@pytest.mark.parametrize("sighted", [False, True])
def test_forgetting_is_offered_only_for_a_seen_unlisted_instance(
    tmp_path: Path, *, sighted: bool
) -> None:
    place = site(tmp_path)
    found = instance(place, unseen=True)
    if sighted:
        seen(place, found)
    restore(place)
    operator = Operator(place.bound.root, answer=False)
    result = resume_recovery(place.bound.root, ports(operator, shown()))
    assert isinstance(result, RecoveryPending)
    offered = [command[1:] for command in result.forget_commands]
    assert offered == ([("forget", "--instance", "vast:9")] if sighted else [])
    assert ("forget --instance" in "\n".join(recovery_lines(result))) is sighted


def test_recovery_is_blocked_until_the_instance_is_seen(tmp_path: Path) -> None:
    place = site(tmp_path)
    found = instance(place, unseen=True)
    restore(place)
    label = found.target.label
    with pytest.raises(StateError, match="may still be billing") as refused:
        require_settled_site(place)
    assert f"instance vast:9 (label {label})" in str(refused.value)
    assert _blockers(place)[Code.UNSEEN_INSTANCE] == (found.target.identity, label)
    port = FakePort({(ResourceKind.INSTANCE, "9"): label})
    request = named(ResourceKind.INSTANCE, "9")
    run(place, port, request, Asked().confirmation())
    require_settled_site(place)
    complete(place)
