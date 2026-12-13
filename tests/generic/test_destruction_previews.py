"""Tests for destruction previews built from records and the account."""

from pathlib import Path

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport

from vast_engine.destroy_preview import (
    UNCLAIMED,
    DestructionPreview,
    describe_preview,
)
from vast_engine.http_types import HttpResponse
from vast_engine.instance_preview import instance_preview_for
from vast_engine.instance_states import InstanceAbsentError
from vast_engine.record_store import save_record
from vast_engine.state_records import InstanceRecord, RunRecord, VolumeRecord
from vast_engine.volume_preview import volume_preview_for

INSTANCE_ANSWER = (
    '{"instances": {"id": 9, "ssh_host": "proxy", "ssh_port": 100, '
    '"start_date": 1787000000.0, "inet_down_cost": 0.0025, '
    '"inet_up_cost": 0.0015625}}'
)
NO_START_ANSWER = (
    '{"instances": {"id": 9, "ssh_host": "proxy", "ssh_port": 100}}'
)
GONE_ANSWER = '{"instances": null}'
NOW = 1_787_007_200.0
BILLED_ANSWER = (
    '{"results": ['
    '{"source": "instance-9", "items": ['
    '{"type": "bwd", "amount": 0.512}, {"type": "bwu", "amount": 0.128}, '
    '{"type": "gpu", "amount": 5.0}]},'
    ' {"source": "volume-42", "items": [{"type": "bwd", "amount": 99.0}]}],'
    ' "next_token": null}'
)
UNBILLED_ANSWER = '{"results": [], "next_token": null}'


def areas(tmp_path: Path) -> list[Path]:
    """Return both workflows' state directories under one temporary root."""
    return [tmp_path / "development", tmp_path / "production"]


def record_instance(area: Path, vast_id: int) -> None:
    """Record one claimed instance in one workflow's own area."""
    save_record(
        area,
        InstanceRecord(
            attempt_id=f"attempt-{vast_id}",
            label=f"speakjump_ops_a{vast_id}",
            offer_id=5,
            price_per_hour=0.3,
            vast_id=vast_id,
        ),
    )


def record_run(area: Path, instance_vast_id: int) -> None:
    """Record one launched run nothing has reported finishing."""
    save_record(
        area,
        RunRecord(
            run_id="run-1",
            instance_vast_id=instance_vast_id,
            launched_at="2026-08-22T00:00:00",
        ),
    )


def record_volume(area: Path, vast_id: int) -> None:
    """Record one claimed volume in one workflow's own area."""
    save_record(
        area,
        VolumeRecord(
            attempt_id=f"attempt-v{vast_id}",
            label=f"speakjump_ops_v{vast_id}",
            offer_id=6,
            price_per_hour=0.0,
            machine_id=20,
            vast_id=vast_id,
        ),
    )


def test_a_claimed_instance_shows_price_runtime_and_open_runs(
    tmp_path: Path,
) -> None:
    area = areas(tmp_path)[0]
    record_instance(area, 9)
    record_run(area, 9)
    preview = instance_preview_for(
        scripted_client(
            ScriptedTransport(
                [HttpResponse(200, INSTANCE_ANSWER), HttpResponse(200, BILLED_ANSWER)]
            )
        ),
        areas(tmp_path),
        9,
        NOW,
    )
    assert preview.label == "speakjump_ops_a9"
    assert "2.0h" in preview.detail
    assert "$0.60 so far" in preview.detail
    assert "bandwidth at $2.56/TB down and $1.60/TB up" in preview.detail
    assert any("run-1" in run for run in preview.runs_in_progress)


def test_vast_ais_own_bandwidth_ledger_is_quoted_beside_the_estimate(
    tmp_path: Path,
) -> None:
    area = areas(tmp_path)[0]
    record_instance(area, 9)
    preview = instance_preview_for(
        scripted_client(
            ScriptedTransport(
                [HttpResponse(200, INSTANCE_ANSWER), HttpResponse(200, BILLED_ANSWER)]
            )
        ),
        areas(tmp_path),
        9,
        NOW,
    )
    assert (
        "; vast.ai has billed $0.51 downloading and $0.13 uploading so far"
        in preview.detail
    )
    assert "$99.00" not in preview.detail


def test_a_record_publishing_no_rates_keeps_the_original_terms(tmp_path: Path) -> None:
    legacy = (
        '{"instances": {"id": 9, "ssh_host": "proxy", "ssh_port": 100, '
        '"start_date": 1787000000.0}}'
    )
    record_instance(areas(tmp_path)[0], 9)
    preview = instance_preview_for(
        scripted_client(
            ScriptedTransport(
                [HttpResponse(200, legacy), HttpResponse(200, UNBILLED_ANSWER)]
            )
        ),
        areas(tmp_path),
        9,
        NOW,
    )
    assert "(instance only; volume storage is charged separately)" in preview.detail
    assert "bandwidth at" not in preview.detail


def test_an_unclaimed_instance_says_so_instead_of_guessing_a_price(
    tmp_path: Path,
) -> None:
    preview = instance_preview_for(
        scripted_client(ScriptedTransport([HttpResponse(200, NO_START_ANSWER)])),
        areas(tmp_path),
        9,
        NOW,
    )
    assert preview.label == UNCLAIMED
    assert "cannot be estimated" in preview.detail
    assert preview.runs_in_progress == ()


def test_an_instance_gone_from_the_account_is_refused_before_any_prompt(
    tmp_path: Path,
) -> None:
    record_instance(areas(tmp_path)[0], 9)
    with pytest.raises(InstanceAbsentError, match="nothing to destroy"):
        instance_preview_for(
            scripted_client(ScriptedTransport([HttpResponse(200, GONE_ANSWER)])),
            areas(tmp_path),
            9,
            NOW,
        )


def test_an_unclaimed_heading_does_not_nest_parentheses() -> None:
    preview = DestructionPreview(what="volume 5", label=UNCLAIMED, detail="d")
    assert describe_preview(preview).startswith("About to destroy volume 5.\n")


def test_a_known_label_is_shown_exactly_once() -> None:
    preview = DestructionPreview(
        what="volume 5",
        label="speakjump_ops_v5",
        detail="d",
    )
    shown = describe_preview(preview)
    assert "(label speakjump_ops_v5)" in shown
    assert shown.count("label") == 1


def test_a_price_without_a_start_time_is_shown_without_an_estimate(
    tmp_path: Path,
) -> None:
    record_instance(areas(tmp_path)[1], 9)
    transport = ScriptedTransport([HttpResponse(200, NO_START_ANSWER)])
    preview = instance_preview_for(
        scripted_client(transport),
        areas(tmp_path),
        9,
        NOW,
    )
    assert "$0.300/hour" in preview.detail
    assert "so far" not in preview.detail
    assert len(transport.requests) == 1


def test_an_unclaimed_volume_does_not_invent_contents(tmp_path: Path) -> None:
    preview = volume_preview_for(areas(tmp_path), 66)
    assert preview.label == UNCLAIMED
    assert "not known here" in preview.detail


def test_a_claimed_volume_names_its_machine(tmp_path: Path) -> None:
    record_volume(areas(tmp_path)[0], 55)
    preview = volume_preview_for(areas(tmp_path), 55)
    assert preview.label == "speakjump_ops_v55"
    assert "machine 20" in preview.detail

