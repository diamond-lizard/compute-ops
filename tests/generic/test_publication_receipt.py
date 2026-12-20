#!/usr/bin/env python3
# Exercise canonical installation metadata with make pytest.
"""Prior loss and an absent destination must remain distinguishable on disk."""

from dataclasses import replace
from typing import Final

import pytest

from compute_ops.core.state.publication_receipt import (
    LIMIT,
    Phase,
    Stable,
    Switch,
    marker,
    parse_marker,
    parse_receipt,
)
from compute_ops.core.state.schema import StateError

_A: Final = "11111111111141118111111111111111"
_B: Final = "22222222222242229222222222222222"
_STAGE_ID: Final = "3333333333334333a333333333333333"
_SEAL: Final = "ef" * 32


def test_marker_and_receipt_have_distinct_exact_formats() -> None:
    active = marker(_A)
    witness = Stable(_A).encode()
    assert active == f"compute-ops active 1 {_A}\n".encode()
    assert witness == f"compute-ops publication 1 stable {_A}\n".encode()
    assert parse_marker(active) == _A
    assert parse_receipt(witness) == Stable(_A)
    with pytest.raises(StateError, match="metadata"):
        parse_marker(witness)
    with pytest.raises(StateError, match="metadata"):
        parse_receipt(active)


@pytest.mark.parametrize("phase", list(Phase))
@pytest.mark.parametrize(("prior", "old"), [(None, None), (_A, None), (_A, _A)])
def test_switch_preserves_prior_loss_and_seal(
    phase: Phase,
    prior: str | None,
    old: str | None,
) -> None:
    receipt = Switch(phase, prior, old, _B, _STAGE_ID, _SEAL)
    encoded = receipt.encode()
    assert len(encoded) <= LIMIT
    assert parse_receipt(encoded) == receipt
    assert (b" never " in encoded) is (prior is None)
    assert (b" absent " in encoded) is (old is None)


@pytest.mark.parametrize(
    "corrupt",
    [
        b"",
        marker(_A)[:-1],
        marker(_A) + b"\n",
        marker(_A).replace(b"active 1", b"active 2"),
        marker(_A).replace(b" 1 ", b"  1 "),
        marker(_A).replace(b"4", b"5"),
        marker(_A).replace(b"8", b"d"),
        marker(_A).replace(b"8", b"\xff"),
        marker(_A).replace(b"8", b"A"),
        b"compute-ops active 1 " + b"a" * LIMIT + b"\n",
    ],
)
def test_reject_bad_marker(corrupt: bytes) -> None:
    with pytest.raises(StateError, match=r"metadata|identity"):
        parse_marker(corrupt)


def test_reject_incoherent_switch_evidence() -> None:
    valid = Switch(Phase.PREPARED, _A, _A, _B, _STAGE_ID, _SEAL)
    for invalid in (
        replace(valid, incoming=_A),
        replace(valid, prior=None),
        replace(valid, outgoing=_STAGE_ID),
        replace(valid, token="../active"),
        replace(valid, seal="ff"),
    ):
        with pytest.raises(StateError, match=r"identity|publication"):
            invalid.encode()
    for text in (b"extra ", b"invalid", b"switched  "):
        with pytest.raises(StateError, match="publication"):
            parse_receipt(valid.encode().replace(b"prepared", text))
