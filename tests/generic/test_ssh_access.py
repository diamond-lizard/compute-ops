"""Tests for the SSH key checks that happen before anything is rented."""

import json
from typing import TYPE_CHECKING

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok

from compute_ops.providers.vast.ssh_access import (
    SshKeyUnusableError,
    check_private_key,
    prepare_ssh_access,
    read_public_key,
)

if TYPE_CHECKING:
    from pathlib import Path

REGISTERED = '{"success": true, "key": {"id": 123}}'


def key_pair(directory: Path) -> Path:
    """Write a private and public key pair, returning the private key's path."""
    private = directory / "vast-ai"
    private.write_text("PRIVATE KEY\n", encoding="utf-8")
    public = private.with_name("vast-ai.pub")
    public.write_text("ssh-ed25519 AAAA me\n", encoding="utf-8")
    return private


def test_a_readable_configured_key_is_accepted(tmp_path: Path) -> None:
    assert check_private_key(key_pair(tmp_path)) == tmp_path / "vast-ai"


def test_a_missing_key_is_refused_before_anything_is_rented(tmp_path: Path) -> None:
    with pytest.raises(SshKeyUnusableError, match="does not exist"):
        check_private_key(tmp_path / "absent")


def test_a_directory_where_a_key_should_be_is_refused(tmp_path: Path) -> None:
    with pytest.raises(SshKeyUnusableError, match="is not a file"):
        check_private_key(tmp_path)


def test_an_unreadable_key_is_refused_rather_than_swapped_for_another(
    tmp_path: Path,
) -> None:
    private = key_pair(tmp_path)
    private.chmod(0o000)
    try:
        with pytest.raises(SshKeyUnusableError, match="could not be read"):
            check_private_key(private)
    finally:
        private.chmod(0o600)


def test_only_the_public_half_is_ever_read_for_registering(tmp_path: Path) -> None:
    assert read_public_key(key_pair(tmp_path)) == "ssh-ed25519 AAAA me"


def test_a_missing_public_half_is_reported_against_its_own_path(tmp_path: Path) -> None:
    private = tmp_path / "vast-ai"
    private.write_text("PRIVATE KEY\n", encoding="utf-8")
    with pytest.raises(SshKeyUnusableError, match=r"vast-ai\.pub"):
        read_public_key(private)


def test_preparing_access_registers_only_the_public_half(tmp_path: Path) -> None:
    transport = ScriptedTransport([ok("[]"), ok(REGISTERED)])
    prepare_ssh_access(scripted_client(transport), key_pair(tmp_path))
    body = transport.requests[1].body
    assert body is not None
    assert json.loads(body) == {"ssh_key": "ssh-ed25519 AAAA me"}
    assert transport.requests[1].url.endswith("/api/v0/ssh/")


def test_an_unusable_key_stops_registration_happening_at_all(tmp_path: Path) -> None:
    transport = ScriptedTransport([])
    with pytest.raises(SshKeyUnusableError):
        prepare_ssh_access(scripted_client(transport), tmp_path / "absent")
    assert transport.requests == []
