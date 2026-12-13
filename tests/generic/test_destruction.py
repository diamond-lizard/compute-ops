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
from vast_engine.state_records import HostKeyRecord


def preview_of() -> DestructionPreview:
    """Return the preview of destroying one instance that has run three hours."""
    return instance_preview(4242, "speakjump_ops_abc", 0.4, 3.0)


def test_advance_consent_still_shows_work_at_risk(tmp_path: Path) -> None:
    output = io.StringIO()
    preview = instance_preview(
        4242, "worker", 0.4, 3.0, running_work=lambda _: ("batch-7",)
    )
    transport = ScriptedTransport([ok()])
    destroy_instance_deliberately(
        scripted_client(transport),
        [tmp_path],
        4242,
        preview,
        Confirmation(given_in_advance=True, output=output),
    )
    assert "batch-7" in output.getvalue()
    assert transport.requests[0].method == "DELETE"


def test_destroying_an_instance_forgets_its_recorded_host_key(tmp_path: Path) -> None:
    save_record(tmp_path, HostKeyRecord(4242, "SHA256:abc", "2026-08-17T10:00Z"))
    transport = ScriptedTransport([ok()])
    destroy_instance_deliberately(
        scripted_client(transport),
        [tmp_path],
        4242,
        preview_of(),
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
            preview_of(),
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
            preview_of(),
            Confirmation(),
        )
    assert transport.requests == []
