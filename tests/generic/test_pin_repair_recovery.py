#!/usr/bin/env python3
# Check that a later rent settles an interrupted first-use pin from its own file.
"""Only a verified original file completes it; an unsafe one stays pending."""

from typing import TYPE_CHECKING

import pytest
from create_attempt_support import Lookup
from rental_later_recovery_support import bootstrapped, recover, rows

from compute_ops.core.rental_repair_pin import PinRepair
from compute_ops.core.state.pin_paths import KNOWN_HOSTS
from compute_ops.providers.base.provider_observation import CompleteNegative

if TYPE_CHECKING:
    from pathlib import Path


def nothing() -> Lookup:
    """Answer any label read with a negative; nothing here should need one."""
    return Lookup([CompleteNegative()])


def test_verified_file_completes_the_interrupted_rental(tmp_path: Path) -> None:
    bound = bootstrapped(tmp_path, "SHA256:first\n")
    found, port = recover(bound, nothing())
    (item,) = found.handled
    assert item.pin.outcome is PinRepair.RECORDED
    assert item.completed
    assert not found.unresolved
    assert not found.outstanding
    assert not found.adopted
    assert rows(bound, "SELECT disposition FROM operation") == [("successful",)]
    assert rows(bound, "SELECT completed_at IS NOT NULL FROM readiness") == [(1,)]
    assert rows(bound, "SELECT fingerprint FROM host_key") == [("SHA256:first",)]
    assert rows(bound, "SELECT count(*) FROM pin_write") == [(0,)]
    assert port.looked == []


def test_absent_file_closes_the_intent_and_starts_cleanup(tmp_path: Path) -> None:
    bound = bootstrapped(tmp_path, "")
    found, _ = recover(bound, nothing())
    (item,) = found.handled
    assert item.pin.outcome is PinRepair.ABSENT
    assert not item.completed
    assert rows(bound, "SELECT cleanup_policy FROM rental") == [("required",)]
    assert rows(bound, "SELECT count(*) FROM pin_write") == [(0,)]
    assert rows(bound, "SELECT count(*) FROM host_key") == [(0,)]


@pytest.mark.parametrize("damage", ["unsafe", "several"])
def test_unsafe_or_malformed_file_stays_pending_and_blocks(
    tmp_path: Path, damage: str
) -> None:
    text = "SHA256:one SHA256:two\n" if damage == "several" else "SHA256:first\n"
    bound = bootstrapped(tmp_path, text)
    if damage == "unsafe":
        files = [p for p in bound.root.rglob("*") if p.parent.name == KNOWN_HOSTS]
        files[0].chmod(0o666)
    found, port = recover(bound, nothing())
    (item,) = found.handled
    assert item.pin.outcome is PinRepair.REFUSED
    assert item.pin.detail
    assert item.unresolved
    assert not item.completed
    assert rows(bound, "SELECT cleanup_policy FROM rental") == [("eligible",)]
    assert rows(bound, "SELECT count(*) FROM pin_write") == [(1,)]
    assert rows(bound, "SELECT count(*) FROM host_key") == [(0,)]
    assert port.looked == []


def test_complete_readiness_is_kept_and_bookkeeping_finished(tmp_path: Path) -> None:
    bound = bootstrapped(tmp_path, "SHA256:first\n", settled=True)
    found, port = recover(bound, nothing())
    (item,) = found.handled
    assert item.pin.outcome is PinRepair.NONE
    assert item.completed
    assert rows(bound, "SELECT disposition FROM operation") == [("successful",)]
    assert rows(bound, "SELECT cleanup_policy FROM rental") == [("settled",)]
    assert port.looked == []
