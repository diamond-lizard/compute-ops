#!/usr/bin/env python3
# Check that an operator's words are kept and a provider's are masked.
"""Both are written to a real installation and read back."""

from dataclasses import replace
from typing import TYPE_CHECKING

from blacklist_support import added, by_program
from state_fixtures import bind, viewed

from compute_ops.core.state.blacklist_reads import listed

if TYPE_CHECKING:
    from pathlib import Path

_SAID = "driver 535.183.01.1, port 8080"


def test_only_the_provider_message_loses_addresses_and_ports(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    entry = replace(by_program(said=_SAID), reason=_SAID)
    added(bound, entry)
    with viewed(bound.root) as db:
        stored = listed(db, entry.machine)
    assert stored is not None
    assert stored.report is not None
    assert stored.reason == _SAID
    assert stored.report.provider_message == "driver <address>, port <port>"
