#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rented_terms_identity.py
"""A readiness poll answered for another instance says nothing about this one."""

from typing import TYPE_CHECKING

from rented_terms_support import (
    DIFFERING,
    NO_DISK,
    NO_PRICE,
    Reporting,
    warnings,
)
from vast_rental_adapter_support import Rig
from vast_rental_wire_support import NEW

from compute_ops.core.rent_delivery_types import Status

if TYPE_CHECKING:
    from pathlib import Path

    import pytest


def test_a_poll_record_naming_another_instance_is_not_compared(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    wire = Reporting({}, {}, {**DIFFERING, "id": NEW + 1})
    done = Rig(tmp_path, wire=wire).rent().delivery
    assert done is not None
    assert done.status is Status.READY
    assert wire.reads == 3
    assert done.terms_lines() == [NO_PRICE, NO_DISK]
    assert warnings(capsys.readouterr().err) == []
