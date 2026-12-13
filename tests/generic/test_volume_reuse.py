"""Tests for which volumes a workflow has, and for keeping the two apart."""

import json
from pathlib import Path

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, lost_connection, ok

from vast_engine.record_store import save_record
from vast_engine.state_records import VolumeRecord
from vast_engine.vast_client import VastClient
from vast_engine.volume_reuse import ReuseUndeterminedError, existing_volumes

DEVELOPMENT = VolumeRecord("abc", "speakjump_ops_abc", 333, 0.0, 20, vast_id=9)
PRODUCTION = VolumeRecord("def", "speakjump_ops_def", 333, 0.0, 20, vast_id=8)


def account_with(*volume_ids: int) -> VastClient:
    """Return a client whose account holds exactly these volumes."""
    volumes = [{"id": volume_id, "machine_id": 20} for volume_id in volume_ids]
    return scripted_client(ScriptedTransport([ok(json.dumps({"volumes": volumes}))]))


def test_a_volume_the_account_still_has_is_usable(tmp_path: Path) -> None:
    save_record(tmp_path, DEVELOPMENT)
    assert existing_volumes(account_with(9), tmp_path) == [DEVELOPMENT]


def test_a_volume_the_account_no_longer_has_is_not_reused(tmp_path: Path) -> None:
    save_record(tmp_path, DEVELOPMENT)
    assert existing_volumes(account_with(1234), tmp_path) == []


def test_a_workflow_never_sees_the_other_workflow_s_volume(tmp_path: Path) -> None:
    development = tmp_path / "development"
    production = tmp_path / "production"
    save_record(development, DEVELOPMENT)
    save_record(production, PRODUCTION)
    assert existing_volumes(account_with(9, 8), development) == [DEVELOPMENT]
    assert existing_volumes(account_with(9, 8), production) == [PRODUCTION]


def test_an_account_that_cannot_be_reached_is_undetermined_not_a_guess(
    tmp_path: Path,
) -> None:
    save_record(tmp_path, DEVELOPMENT)
    answers = [lost_connection() for _ in range(6)]
    client = scripted_client(ScriptedTransport(answers))
    with pytest.raises(ReuseUndeterminedError, match="cannot tell"):
        existing_volumes(client, tmp_path)


def test_a_workflow_with_no_records_asks_the_account_nothing(tmp_path: Path) -> None:
    transport = ScriptedTransport([])
    assert existing_volumes(scripted_client(transport), tmp_path) == []
    assert transport.requests == []
