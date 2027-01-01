#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_standing_refused.py
"""A refused host-key file which could prove nothing keeps the delete commands."""

from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH, POLICY
from bootstrap_support import ENDPOINT, run_of
from create_attempt_support import Lookup
from rental_fixtures import running
from rental_later_recovery_support import recover
from state_fixtures import bind

from compute_ops.core import pin_bootstrap
from compute_ops.core.rent_prior_report import prior_lines
from compute_ops.core.rent_report import Prior
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.providers.base.provider_observation import CompleteNegative

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound

LEFT = (
    "  {0} vast:{1} is not confirmed gone; it may still exist and be billing; "
    "to delete: compute-ops destroy-{0} vast:{1}"
)


def refused(parent: Path, *, volume: bool) -> Bound:
    """Crash with a refused host-key file whose key alone could prove nothing.

    A rental with a volume records its SSH login; one without records none.
    """
    bound = bind(parent)
    with running(bound, FRESH if volume else POLICY) as ex:
        if volume:
            ex.confirm("0011")
            ex.dispatch_instance()
        run = run_of(ex)
        boot = pin_bootstrap.begin_bootstrap(run, ex.confirm("0009"), ENDPOINT)
        if volume:
            pin_bootstrap.record_connection(run, boot)
        boot.known_hosts.write_text("SHA256:one SHA256:two\n")
    return bound


@pytest.mark.parametrize("volume", [False, True], ids=["no-login", "volume"])
def test_a_refused_pin_which_proves_nothing_keeps_the_delete_commands(
    tmp_path: Path, *, volume: bool
) -> None:
    bound = refused(tmp_path, volume=volume)
    found, _ = recover(bound, Lookup([CompleteNegative()]))
    said = prior_lines(Prior((), found, DEFAULT_TOOL_IDENTITY))
    assert any(line.startswith("  pin refused: ") for line in said)
    expected = [LEFT.format("instance", "0009")]
    if volume:
        order = ", only after instance vast:0009 is gone"
        expected.append(LEFT.format("volume", "0011") + order)
    assert said[-len(expected) :] == expected
