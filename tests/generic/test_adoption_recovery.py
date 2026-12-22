#!/usr/bin/env python3
# Check manual adoption during restoration recovery: audited, disclosed, never lifting.
"""Both kinds on a restored root; the gate and restored work stay as they were."""

from typing import TYPE_CHECKING

import pytest
from adoption_fixtures import Operator, named, run
from adoption_recovery_support import facts, restored_incomplete, restored_unresolved
from adoption_support import LABEL, FakePort
from destroy_recovery_support import restore
from destroy_support import site
from recovery_execution_support import actions

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.recovery_permissions import recovery_pending
from compute_ops.core.state.adoption_lookup import Disposition
from compute_ops.core.state.resources import Provenance
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

KINDS = [(ResourceKind.INSTANCE, "9"), (ResourceKind.VOLUME, "11")]
OTHER = "compute_ops_" + "b" * 32


@pytest.mark.parametrize(("kind", "native"), KINDS)
def test_a_manual_adoption_is_audited_disclosed_and_leaves_recovery_pending(
    tmp_path: Path, kind: ResourceKind, native: str
) -> None:
    place = site(tmp_path)
    restore(place)
    operator = Operator()
    port = FakePort({(kind, native): LABEL})
    done = run(place, port, named(kind, native), operator.confirmation())
    assert done.disposition is Disposition.MANUAL
    assert done.resource.provenance is Provenance.MANUAL
    assert actions(place.bound.root) == ["adopt"]
    assert done.recovery_pending
    assert recovery_pending(place.bound.root)
    text = operator.shown.getvalue()
    assert "Restoration recovery is active" in text
    assert "restore-state --resume" in text


@pytest.mark.parametrize("recovering", [False, True])
def test_an_injected_asker_without_a_terminal_counts_only_during_recovery(
    tmp_path: Path, *, recovering: bool
) -> None:
    place = site(tmp_path)
    if recovering:
        restore(place)
    port = FakePort({(ResourceKind.VOLUME, "11"): LABEL})
    ask = Operator().confirmation(terminal=False)
    request = named(ResourceKind.VOLUME, "11")
    if not recovering:
        with pytest.raises(StateError, match="interactive answer"):
            run(place, port, request, ask)
        assert port.calls == []
    else:
        assert run(place, port, request, ask).recovery_pending


def test_advance_consent_is_refused_in_recovery_before_the_provider_is_read(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    restore(place)
    port, operator = FakePort({(ResourceKind.VOLUME, "11"): LABEL}), Operator()
    advance = Confirmation(given_in_advance=True, output=operator.shown)
    with pytest.raises(StateError, match="interactive answer"):
        run(place, port, named(ResourceKind.VOLUME, "11"), advance)
    assert (port.calls, actions(place.bound.root), operator.asked) == ([], [], 0)


def test_restored_readiness_and_trust_are_untouched_by_another_adoption(
    tmp_path: Path,
) -> None:
    place, _ = restored_incomplete(tmp_path)
    before = facts(place)
    port = FakePort({(ResourceKind.INSTANCE, "10"): OTHER})
    run(place, port, named(ResourceKind.INSTANCE, "10"), Operator().confirmation())
    after = facts(place)
    assert after[2:4] == before[2:4]
    assert set(before[0]) <= set(after[0])


def test_a_restored_unresolved_attempt_stays_unresolved_beside_an_adoption(
    tmp_path: Path,
) -> None:
    place, attempt = restored_unresolved(tmp_path, ResourceKind.VOLUME)
    before = facts(place)
    port = FakePort({(ResourceKind.VOLUME, "12"): OTHER})
    run(place, port, named(ResourceKind.VOLUME, "12"), Operator().confirmation())
    assert facts(place)[1] == before[1]
    assert (attempt.attempt_id, "unclear", None) in facts(place)[1]
