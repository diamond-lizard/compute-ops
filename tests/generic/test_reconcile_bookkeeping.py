"""Tests for what reconciliation says about this tool's own bookkeeping."""

import json
from pathlib import Path

from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok

from vast_engine.labels import build_label
from vast_engine.reconcile import reconcile
from vast_engine.reconcile_types import describe
from vast_engine.record_store import save_record
from vast_engine.state_records import (
    AttemptRecord,
    AttemptStatus,
    HostKeyRecord,
    InstanceRecord,
    VolumeRecord,
)
from vast_engine.vast_client import VastClient

OURS = build_label("abc123")
Records = list[dict[str, object]]


def client_for(instances: Records, volumes: Records | None = None) -> VastClient:
    """Return a client answering with one whole account state."""
    page = json.dumps({"instances": instances, "next_token": None})
    listing = json.dumps({"volumes": volumes or []})
    return scripted_client(ScriptedTransport([ok(page), ok(listing)]))


def tracked_instance(state_dir: Path, vast_id: int | None = 4242) -> None:
    """Record an instance as one workflow's own."""
    save_record(state_dir, InstanceRecord("abc123", OURS, 77, 0.4, vast_id))


def test_an_attempt_this_tool_cannot_vouch_for_is_reported(tmp_path: Path) -> None:
    save_record(
        tmp_path,
        AttemptRecord("abc123", "volume", OURS, AttemptStatus.UNCLEAR.value, "now"),
    )
    result = reconcile(client_for([]), [tmp_path])
    assert [a.attempt_id for a in result.unclear_attempts] == ["abc123"]


def test_a_host_key_whose_instance_is_gone_is_reported_not_ignored(
    tmp_path: Path,
) -> None:
    save_record(tmp_path, HostKeyRecord(4242, "SHA256:abc", "now"))
    result = reconcile(client_for([]), [tmp_path])
    assert [key.instance_vast_id for key in result.orphaned_host_keys] == [4242]


def test_a_volume_is_reported_with_the_machine_it_cannot_leave(tmp_path: Path) -> None:
    save_record(tmp_path, VolumeRecord("abc123", OURS, 333, 0.0, 20, 9))
    result = reconcile(client_for([]), [tmp_path])
    assert describe(result.vanished[0]) == f"volume 9 (label {OURS}, machine 20)"


def test_reconciliation_writes_nothing_to_either_workflow(tmp_path: Path) -> None:
    tracked_instance(tmp_path)
    before = sorted(path.name for path in tmp_path.iterdir())
    reconcile(client_for([]), [tmp_path])
    assert sorted(path.name for path in tmp_path.iterdir()) == before


def test_a_volume_left_behind_stays_visible_rather_than_disappearing(
    tmp_path: Path,
) -> None:
    save_record(tmp_path, VolumeRecord("abc123", OURS, 333, 0.0, 11, 9))
    client = client_for([], [{"id": 9, "machine_id": 11, "name": OURS}])
    result = reconcile(client, [tmp_path])
    assert [view.vast_id for view in result.live] == [9]
    assert result.vanished == ()
    assert result.unattributable == ()
