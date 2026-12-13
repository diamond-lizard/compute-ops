"""Tests for trusting a host key once, and checking it every time after."""

from pathlib import Path

import pytest
from fake_client import scripted_client
from fake_ssh import ScriptedSsh, ready, target
from fake_transport import ScriptedTransport, ok

from vast_engine.confirmation import Confirmation
from vast_engine.destroy_preview import instance_preview
from vast_engine.destruction import destroy_instance_deliberately
from vast_engine.host_keys import forget, known_hosts_dir, trust_or_verify
from vast_engine.instance_access import Access
from vast_engine.readiness_checks import check_once
from vast_engine.record_store import read_record
from vast_engine.ssh_errors import HostKeyChangedError
from vast_engine.state_records import HostKeyRecord


def test_the_first_key_an_instance_presents_is_trusted(tmp_path: Path) -> None:
    record = trust_or_verify(tmp_path, 4242, "SHA256:first")
    assert record.fingerprint == "SHA256:first"
    assert read_record(tmp_path, HostKeyRecord, "4242") == record


def test_the_same_key_again_is_simply_the_same_instance(tmp_path: Path) -> None:
    first = trust_or_verify(tmp_path, 4242, "SHA256:first")
    assert trust_or_verify(tmp_path, 4242, "SHA256:first") == first


def test_a_changed_key_during_one_instance_s_life_is_reported(tmp_path: Path) -> None:
    trust_or_verify(tmp_path, 4242, "SHA256:first")
    with pytest.raises(HostKeyChangedError) as raised:
        trust_or_verify(tmp_path, 4242, "SHA256:different")
    assert "SHA256:different" in str(raised.value)
    assert "SHA256:first" in str(raised.value)


def test_a_key_that_could_not_be_read_is_not_a_mismatch(tmp_path: Path) -> None:
    trust_or_verify(tmp_path, 4242, "SHA256:first")
    assert trust_or_verify(tmp_path, 4242, "").fingerprint == "SHA256:first"


def test_another_instance_at_the_same_address_is_a_first_connection(
    tmp_path: Path,
) -> None:
    trust_or_verify(tmp_path, 4242, "SHA256:first")
    later = trust_or_verify(tmp_path, 5555, "SHA256:quite-different")
    assert later.fingerprint == "SHA256:quite-different"


def test_connecting_records_the_key_the_instance_presented(tmp_path: Path) -> None:
    transport = ScriptedSsh([ready("SHA256:presented")])
    access = Access(transport=transport, target=target(), state_dir=tmp_path)
    fingerprint, _ = check_once(access, has_been_running=True)
    assert fingerprint == "SHA256:presented"
    assert read_record(tmp_path, HostKeyRecord, "4242") is not None


def test_destroying_an_instance_forgets_its_key_and_its_known_hosts(
    tmp_path: Path,
) -> None:
    trust_or_verify(tmp_path, 4242, "SHA256:first")
    known = known_hosts_dir(tmp_path) / "4242"
    known.parent.mkdir(parents=True, exist_ok=True)
    known.write_text("ssh5.vast.ai ssh-ed25519 AAAA\n", encoding="utf-8")
    destroy_instance_deliberately(
        scripted_client(ScriptedTransport([ok()])),

        [tmp_path],
        4242,
        instance_preview(4242, "speakjump_ops_abc", 0.4, 1.0, tmp_path),
        Confirmation(given_in_advance=True),
    )
    assert read_record(tmp_path, HostKeyRecord, "4242") is None
    assert not known.exists()


def test_forgetting_an_instance_never_recorded_is_harmless(tmp_path: Path) -> None:
    forget(tmp_path, 9999)
    assert read_record(tmp_path, HostKeyRecord, "9999") is None
