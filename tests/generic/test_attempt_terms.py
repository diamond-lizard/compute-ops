#!/usr/bin/env python3
# Verify accepted allocation, retry settings and price fidelity with make pytest.
"""Reopening a completed dispatch must not require a current price or config."""

from dataclasses import replace
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
from attempt_support import COMPUTE, FRESH, INSTANCE, MOUNT, POLICY, VOLUME, prepared
from state_support import ACCOUNT, new_id, observed, staged

from compute_ops.core.state.attempts import AttemptStatus, read_attempt
from compute_ops.core.state.database import change, snapshot
from compute_ops.core.state.dispatch import start_rental
from compute_ops.core.state.rejections import Rejection, reject
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.terms import Applicability, Bandwidth, Quote
from compute_ops.core.state.unresolved_attempts import unresolved
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.rental import Rental


def test_existing_attachment_and_terms_survive_reopen(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    disk = ResourceId(ACCOUNT.provider, "0001:store")
    policy = replace(POLICY, attachment=replace(MOUNT, existing=disk))
    with change(path, owner, first, ACCOUNT) as db:
        created = start_rental(new_id(db), ACCOUNT, policy, prepared(INSTANCE), 10)
    with snapshot(path) as db:
        restored = read_attempt(db, created.attempt_id)
        assert restored.quote == INSTANCE
        row = db.execute(
            "SELECT attached_volume_id, fresh_attempt_id, inbound_rate, outbound_rate "
            "FROM instance_terms",
        ).fetchone()
        assert row == (disk.native_id, None, "0", None)
        assert db.execute("SELECT attachment FROM rental").fetchone() == ("existing",)


def test_volume_preserves_requested_not_observed_size(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    with change(path, owner, first, ACCOUNT) as db:
        volume = start_rental(new_id(db), ACCOUNT, FRESH, prepared(VOLUME), 10)
    with snapshot(path) as db:
        assert read_attempt(db, volume.attempt_id).quote == VOLUME
        row = db.execute(
            "SELECT attachment, mount_path, required_level, mount_timeout_s, "
            "readiness_timeout_s, cleanup_limit, cleanup_wait_s, volume_cleanup "
            "FROM rental",
        ).fetchone()
        assert row == ("fresh", MOUNT.path, "exact", 120, 600, 3, 30, "conditional")


def test_existing_volume_cannot_cross_providers(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    attachment = replace(MOUNT, existing=ResourceId("another", "0001"))
    policy = replace(POLICY, attachment=attachment)
    with (
        pytest.raises(StateError, match="another provider"),
        change(path, owner, first, ACCOUNT) as db,
    ):
        start_rental(new_id(db), ACCOUNT, policy, prepared(INSTANCE), 10)


def test_bandwidth_requires_a_rate_and_unit_or_explicit_exemption() -> None:
    with pytest.raises(ValueError, match="Missing"):
        Bandwidth(Applicability.PUBLISHED, unit="GB")
    with pytest.raises(TypeError, match="unit"):
        Bandwidth(Applicability.PUBLISHED, Decimal(0))
    with pytest.raises(ValueError, match="unexpected"):
        Bandwidth(Applicability.NOT_APPLICABLE, Decimal(0), "GB")


def test_no_negative_rate_or_boolean_allocation() -> None:
    with pytest.raises(ValueError, match="nonnegative"):
        replace(COMPUTE, hourly_rate=Decimal("-0.01"))
    with pytest.raises(TypeError, match="integer"):
        replace(COMPUTE, disk_gb=True)
    with pytest.raises(ValueError, match="integer"):
        replace(POLICY, create_limit=0)


@pytest.mark.parametrize(("policy", "quote"), [(POLICY, INSTANCE), (FRESH, VOLUME)])
def test_definite_refusal_is_terminal(
    tmp_path: Path, policy: Rental, quote: Quote
) -> None:
    path, owner, first = staged(tmp_path)
    with change(path, owner, first, ACCOUNT) as db:
        sent = start_rental(new_id(db), ACCOUNT, policy, prepared(quote), 1)
    with change(path, owner, observed(path), ACCOUNT) as db:
        assert reject(db, ACCOUNT, sent.attempt_id, Rejection.REFUSED, 2) is None
    with snapshot(path) as db:
        assert read_attempt(db, sent.attempt_id).status is AttemptStatus.ABANDONED
        assert not unresolved(db)
