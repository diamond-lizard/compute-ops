"""Tests for making a workflow a volume, and attaching it to what is rented."""

import json
from pathlib import Path

from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok

from vast_engine.instance_shape import VolumeAttachment, build_instance_shape
from vast_engine.volume_provisioning import provision_volume

CAPACITY = '{"offers": [{"id": 333, "machine_id": 20, "disk_space": 4096.0}]}'
MADE = '{"success": true, "volume_name": "V.1"}'
LISTING = '{"volumes": []}'


def test_a_volume_is_made_on_the_machine_about_to_be_rented_on(
    tmp_path: Path,
) -> None:
    transport = ScriptedTransport([ok(CAPACITY), ok(MADE), ok(LISTING)])
    record = provision_volume(scripted_client(transport), tmp_path, 20, 128)
    assert record.machine_id == 20
    assert record.offer_id == 333
    asked = json.loads(transport.requests[0].body or b"{}")
    assert asked == {"machine_id": {"eq": 20}}


def test_a_volume_is_created_in_its_own_right_so_it_can_carry_a_label(
    tmp_path: Path,
) -> None:
    transport = ScriptedTransport([ok(CAPACITY), ok(MADE), ok(LISTING)])
    record = provision_volume(scripted_client(transport), tmp_path, 20, 128)
    made = json.loads(transport.requests[1].body or b"{}")
    assert made == {"id": 333, "size": 128, "name": record.label}


def test_an_instance_comes_up_with_a_volume_that_already_exists() -> None:
    attachment = VolumeAttachment(mount_path="/volume", volume_id=99)
    shape = build_instance_shape("ubuntu:22.04", 64, "speakjump_ops_a", attachment)
    assert shape["volume_info"] == {
        "create_new": False,
        "volume_id": 99,
        "mount_path": "/volume",
    }


def test_an_instance_disables_the_auto_tmux_wrapper_at_first_boot() -> None:
    shape = build_instance_shape("python:3.13.7-slim-bookworm", 64, "speakjump_ops_a")
    assert shape["onstart"] == "touch /root/.no_auto_tmux"
