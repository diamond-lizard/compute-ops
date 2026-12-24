#!/usr/bin/env python3
# Check consent under recovery is bound to the preview the operator was shown.
"""Both kinds, end to end, with real previews and a restore at the prompt."""

from typing import TYPE_CHECKING

import pytest
from destroy_answers import DELETED, EMPTY, LISTED, LIVE, NOW, deletes
from destroy_ledger import deletions
from destroy_recovery_support import asked, restore, restored_site
from destroy_support import destroy_instance, destroy_volume, site
from fake_client import scripted_client
from fake_transport import ScriptedTransport
from recovery_execution_support import actions
from recovery_site_checks import complete
from resource_fixtures import adopted

from compute_ops.core.recovery_permissions import recovery_pending
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.vast.instance_preview import instance_preview_for
from compute_ops.providers.vast.volume_preview import volume_preview_for

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

    from compute_ops.core.destroy_preview import DestructionPreview


def shown_instance(place: Site) -> DestructionPreview:
    """Preview instance 9 from the real local state and a listed instance."""
    client = scripted_client(ScriptedTransport([LIVE]))
    return instance_preview_for(client, place.access, 9, NOW)


@pytest.mark.parametrize("completing", [False, True])
def test_a_restore_or_completion_while_the_prompt_waits_is_refused_unsent(
    tmp_path: Path, *, completing: bool
) -> None:
    place = site(tmp_path)
    adopted(place.bound, "9", ResourceKind.INSTANCE)
    if completing:
        restore(place)
    preview = shown_instance(place)
    transport = ScriptedTransport([LIVE])
    during = (lambda: complete(place)) if completing else (lambda: restore(place))
    with pytest.raises(StateError, match="Local state changed"):
        destroy_instance(place, transport, asked(place, during), preview=preview)
    assert recovery_pending(place.bound.root) is not completing
    assert transport.requests == []
    assert deletions(place) == ()
    assert not {"authorize", "charge"} & set(actions(place.bound.root))


def test_a_preview_read_under_recovery_binds_an_interactive_destroy(
    tmp_path: Path,
) -> None:
    place, _ = restored_site(tmp_path)
    preview = shown_instance(place)
    transport = ScriptedTransport([LIVE, DELETED, EMPTY])
    destroy_instance(place, transport, asked(place), preview=preview)
    assert deletes(transport.requests) == ["/api/v0/instances/9/"]
    assert deletions(place) == (("instance", "9", "deleted"),)


def test_a_volume_is_destroyed_under_recovery_only_with_interactive_consent(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    adopted(place.bound, "11", ResourceKind.VOLUME)
    restore(place)
    client = scripted_client(ScriptedTransport([LISTED]))
    preview = volume_preview_for(client, place.access, 11)
    advance = ScriptedTransport([])
    with pytest.raises(StateError, match="omit advance consent"):
        destroy_volume(place, advance, preview=preview)
    assert advance.requests == []
    assert deletions(place) == ()
    transport = ScriptedTransport([LISTED, DELETED])
    destroy_volume(place, transport, plan=asked(place), preview=preview)
    assert deletions(place) == (("volume", "11", "deleted"),)
    assert actions(place.bound.root) == ["authorize", "charge", "outcome"]


def test_advance_consent_works_again_once_recovery_has_completed(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    adopted(place.bound, "11", ResourceKind.VOLUME)
    restore(place)
    complete(place)
    transport = ScriptedTransport([LISTED, DELETED])
    destroy_volume(place, transport)
    assert deletes(transport.requests) == ["/api/v0/volumes/"]
    assert deletions(place) == (("volume", "11", "deleted"),)
