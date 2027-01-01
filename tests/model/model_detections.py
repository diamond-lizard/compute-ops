#!/usr/bin/env python3
# Show that each invariant fails on a deliberate violation, with make check-model.
"""Violations are made at the provider boundary or in the model, never in the code."""

from typing import TYPE_CHECKING

import pytest
from model_refusals import refused
from model_violations import (
    act_in_advance,
    clean_retired_rental,
    delete_pre_existing,
    recovery_unnoticed,
    repeat_while_uncertain,
    restore_drops,
    send_twice,
    too_many_tries,
    tries_given_back,
    use_retired_consent,
)
from model_walk_support import held

from compute_ops.core.state.damaged_record import DamagedRecordError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from model_machine import Lifecycle


@pytest.mark.parametrize(
    ("violate", "found"),
    [
        (repeat_while_uncertain, "earlier one is uncertain"),
        (send_twice, "sent twice"),
        (delete_pre_existing, "a pre-existing resource"),
        (too_many_tries, "more delete tries than consented"),
        (tries_given_back, "consumed delete tries were reset"),
        (use_retired_consent, "resume sent without live consent"),
        (act_in_advance, "advance consent acted during recovery"),
        (clean_retired_rental, "without live consent"),
        (restore_drops, "restore discarded an uncertain create"),
        (recovery_unnoticed, "recovery state differs"),
    ],
)
def test_each_invariant_detects_its_violation(
    tmp_path: Path, violate: Callable[[Lifecycle], None], found: str
) -> None:
    with held(tmp_path) as machine:
        violate(machine)
        with pytest.raises(AssertionError, match=found):
            machine.safe()


def test_damage_is_not_counted_as_a_refusal(tmp_path: Path) -> None:
    with held(tmp_path) as machine, pytest.raises(DamagedRecordError):
        refused(machine.site, "destroy", DamagedRecordError("damaged"))
