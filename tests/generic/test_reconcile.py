"""Tests for comparing vast.ai's account against both workflows' records."""

import json
from pathlib import Path

from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok

from vast_engine.labels import build_label
from vast_engine.reconcile import reconcile
from vast_engine.reconcile_types import is_settled
from vast_engine.record_store import save_record
from vast_engine.state_records import (
    InstanceRecord,
)
from vast_engine.vast_client import VastClient

Records = list[dict[str, object]]

OURS = build_label("abc123")
THEIRS = "someone_elses_tool_zzz"


def client_for(instances: Records, volumes: Records | None = None) -> VastClient:
    """Return a client answering with one whole account state."""
    page = json.dumps({"instances": instances, "next_token": None})
    listing = json.dumps({"volumes": volumes or []})
    return scripted_client(ScriptedTransport([ok(page), ok(listing)]))


def tracked_instance(state_dir: Path, vast_id: int | None = 4242) -> None:
    """Record an instance as one workflow's own."""
    save_record(state_dir, InstanceRecord("abc123", OURS, 77, 0.4, vast_id))


def test_a_tracked_instance_that_still_exists_is_settled(tmp_path: Path) -> None:
    tracked_instance(tmp_path)
    client = client_for([{"id": 4242, "label": OURS, "machine_id": 20}], [])
    result = reconcile(client, [tmp_path])
    assert is_settled(result)
    assert [view.vast_id for view in result.live] == [4242]


def test_a_labelled_resource_no_workflow_accounts_for_is_unattributable(
    tmp_path: Path,
) -> None:
    client = client_for([{"id": 4242, "label": OURS, "machine_id": 20}], [])
    result = reconcile(client, [tmp_path])
    assert [view.label for view in result.unattributable] == [OURS]
    assert result.vanished == ()


def test_the_other_workflow_s_records_stop_it_looking_unaccounted_for(
    tmp_path: Path,
) -> None:
    development = tmp_path / "development"
    production = tmp_path / "production"
    tracked_instance(development)
    client = client_for([{"id": 4242, "label": OURS, "machine_id": 20}], [])
    result = reconcile(client, [development, production])
    assert result.unattributable == ()


def test_a_record_for_something_the_account_no_longer_has_is_vanished(
    tmp_path: Path,
) -> None:
    tracked_instance(tmp_path)
    result = reconcile(client_for([]), [tmp_path])
    assert [view.label for view in result.vanished] == [OURS]


def test_somebody_else_s_resources_are_left_entirely_alone(tmp_path: Path) -> None:
    client = client_for([{"id": 1, "label": THEIRS, "machine_id": 3}], [])
    result = reconcile(client, [tmp_path])
    assert is_settled(result)
    assert result.live == ()
