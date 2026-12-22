#!/usr/bin/env python3
# Check an outdated endpoint moves only by naming its key; resolving needs an intent.
"""The explicit previous key moves a pin; with nothing interrupted, nothing resolves."""

from typing import TYPE_CHECKING

import pytest
from adoption_fixtures import Operator
from host_key_scene import NEW, OLD, line, scene
from pin_support import slot_file
from record_host_key_fixtures import bare
from record_host_key_support import record, refuses, want

from compute_ops.core.host_key_record_types import Recorded
from compute_ops.core.host_key_recording import resolve_host_key_recording
from compute_ops.core.state.schema import StateError
from compute_ops.providers.vast.host_key_recording import vast_recording

if TYPE_CHECKING:
    from pathlib import Path

MOVED = '{"instances": {"id": 9, "ssh_host": "moved", "ssh_port": 101}}'


def test_an_outdated_endpoint_is_moved_only_by_naming_its_previous_key(
    tmp_path: Path,
) -> None:
    observed = line("second", "[moved]:101")
    this = scene(tmp_path, observed=(observed,), replies=(MOVED,) * 4)
    refuses(this, "name its fingerprint", request=want(this, NEW))
    done = record(this, Operator(), want(this, NEW, OLD))
    assert (done.kind, done.endpoint, done.replaced) == (
        Recorded.MOVED,
        "moved:101",
        OLD,
    )
    assert slot_file(this.root).read_bytes() == observed


def test_resolving_without_an_interrupted_recording_refuses(tmp_path: Path) -> None:
    this = bare(tmp_path)
    ask = Operator().confirmation()
    with pytest.raises(StateError, match="No interrupted"):
        resolve_host_key_recording(vast_recording(this.access, ask), this.held.identity)
