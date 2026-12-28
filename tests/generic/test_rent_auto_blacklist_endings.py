#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_auto_blacklist_endings.py
"""Endings which are no fault of the machine only name the command."""

from typing import TYPE_CHECKING

import pytest
from auto_blacklist_support import entries
from auto_blacklist_text import OPTION
from rent_delivery_support import Site
from rent_lifecycle_support import Voices, rent_at
from rental_selection_terms_support import ASK

from compute_ops.api_outcomes import Blacklisting
from compute_ops.core.rent_delivery_types import Status
from compute_ops.providers.base.provider_failures import (
    FailureCause,
    ProviderFailure,
    RejectionCertainty,
)
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

REFUSED = ProviderFailure(FailureCause.OTHER, RejectionCertainty.PROVEN_REJECTED)
GONE = ProviderFailure(FailureCause.OTHER, offer_gone=True)


def _refused_create(site: Site) -> None:
    site.instances = [ProviderCallError(REFUSED, "refused")]


def _gone_offer(site: Site) -> None:
    site.instances = [ProviderCallError(GONE, "gone")]


def _interrupt() -> None:
    raise KeyboardInterrupt


def _interrupted(site: Site) -> None:
    site.world.fake.during = _interrupt


def _no_ssh(site: Site) -> None:
    site.world.fake.missing = {"ssh"}


@pytest.mark.parametrize(
    ("arrange", "status"),
    [
        (_refused_create, Status.REFUSED),
        (_gone_offer, Status.UNRESOLVED_INSTANCE),
        (_interrupted, Status.INTERRUPTED),
        (_no_ssh, Status.FAILED),
    ],
    ids=["refused-create", "gone-offer", "interrupt", "local-error"],
)
def test_other_endings_add_nothing_and_name_the_command(
    tmp_path: Path, arrange: Callable[[Site], None], status: Status
) -> None:
    site = Site(parent=tmp_path, port=None)
    arrange(site)
    result = rent_at(site, Voices(site.access.root), selection=ASK)
    assert result.delivery is not None
    assert (result.delivery.status, result.delivery.blacklisting) == (
        status,
        Blacklisting.NOT_APPLICABLE,
    )
    assert OPTION in result.detail
    assert entries(site.access.root) == ()
