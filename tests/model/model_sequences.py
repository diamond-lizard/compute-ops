#!/usr/bin/env python3
# Run new random lifecycle sequences on every run, with make check-model.
"""A failure prints the shortest sequence found; keep it as a regression test."""

from typing import TYPE_CHECKING

from hypothesis import HealthCheck, settings
from hypothesis.stateful import run_state_machine_as_test
from model_machine import placed
from model_tally import Tally

if TYPE_CHECKING:
    from pathlib import Path

    import pytest

# Nothing is replayed or derandomized, also where CI is set.
SETTINGS = settings(
    max_examples=200,
    stateful_step_count=25,
    derandomize=False,
    database=None,
    deadline=None,
    print_blob=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much],
)


def test_random_sequences_keep_the_invariants(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    tally = Tally()
    try:
        run_state_machine_as_test(placed(tmp_path, tally), settings=SETTINGS)
    finally:
        with capsys.disabled():
            tally.show()
