"""Tests for destroying deliberately, and for never destroying by accident."""

import io
from pathlib import Path

import pytest
from fake_client import scripted_client
from fake_terminal import FakeTerminal
from fake_transport import ScriptedTransport, ok

from vast_engine.confirmation import Confirmation, ConfirmationRequiredError
from vast_engine.destroy_preview import DestructionPreview, instance_preview
from vast_engine.destruction import (
    DestructionDeclinedError,
    destroy_instance_deliberately,
)
from vast_engine.record_store import read_record, save_record
from vast_engine.state_records import HostKeyRecord, RunRecord


def preview_of(state_dir: Path) -> DestructionPreview:
    """Return the preview of destroying one instance that has run three hours."""
    return instance_preview(4242, "speakjump_ops_abc", 0.4, 3.0, state_dir)


def test_a_confirmed_destruction_goes_ahead_even_with_a_run_in_progress(
    tmp_path: Path,
) -> None:
    save_record(tmp_path, RunRecord("run-1", 4242, "2026-08-17T10:00:00+00:00"))
    transport = ScriptedTransport([ok()])
    destroy_instance_deliberately(
        scripted_client(transport),
        [tmp_path],
        4242,
        preview_of(tmp_path),
        Confirmation(given_in_advance=True),
    )
    assert transport.requests[0].method == "DELETE"


def test_destroying_an_instance_forgets_its_recorded_host_key(tmp_path: Path) -> None:
    save_record(tmp_path, HostKeyRecord(4242, "SHA256:abc", "2026-08-17T10:00Z"))
    transport = ScriptedTransport([ok()])
    destroy_instance_deliberately(
        scripted_client(transport),
        [tmp_path],
        4242,
        preview_of(tmp_path),
        Confirmation(given_in_advance=True),
    )
    assert read_record(tmp_path, HostKeyRecord, "4242") is None


def test_a_declined_destruction_destroys_nothing(tmp_path: Path) -> None:
    transport = ScriptedTransport([])
    with pytest.raises(DestructionDeclinedError):
        destroy_instance_deliberately(
            scripted_client(transport),
            [tmp_path],
            4242,
            preview_of(tmp_path),
            Confirmation(ask=lambda _: "no", input_stream=FakeTerminal()),
        )
    assert transport.requests == []


def test_a_non_interactive_caller_is_refused_rather_than_prompted(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO())
    transport = ScriptedTransport([])
    with pytest.raises(ConfirmationRequiredError):
        destroy_instance_deliberately(
            scripted_client(transport),
            [tmp_path],
            4242,
            preview_of(tmp_path),
            Confirmation(),
        )
    assert transport.requests == []
