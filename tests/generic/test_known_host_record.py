#!/usr/bin/env python3
# Check the strict one-record line is rebuilt only from an exact saved match.
"""Plain and salted-hash names are accepted; nothing looser ever is."""

import base64
import hmac

import pytest

from compute_ops.core.endpoint_syntax import split_endpoint
from compute_ops.core.known_host_record import exact_record
from compute_ops.core.unverified_pin import UnverifiedPinError


def hashed(token: str) -> str:
    """Spell a token the way ssh does with HashKnownHosts."""
    salt = b"0123456789abcdefghij"
    digest = hmac.new(salt, token.encode(), digestmod="sha1").digest()
    return f"|1|{base64.b64encode(salt).decode()}|{base64.b64encode(digest).decode()}"


def test_an_exact_name_is_rebuilt_without_the_comment() -> None:
    saved = b"\t[proxy]:100\tssh-ed25519 \tAAAAC3+/== operator comment\n"
    assert exact_record(saved, "proxy", 100) == "[proxy]:100 ssh-ed25519 AAAAC3+/==\n"


def test_the_default_port_is_spelled_bare_as_ssh_looks_it_up() -> None:
    assert exact_record(b"proxy ssh-ed25519 AAAA\n", "proxy", 22) == (
        "proxy ssh-ed25519 AAAA\n"
    )


def test_a_salted_hash_of_exactly_this_endpoint_is_accepted() -> None:
    saved = f"{hashed('[proxy]:100')} ssh-ed25519 AAAA\n".encode()
    assert exact_record(saved, "proxy", 100) == "[proxy]:100 ssh-ed25519 AAAA\n"
    with pytest.raises(UnverifiedPinError):
        exact_record(saved, "proxy", 101)


@pytest.mark.parametrize(
    "saved",
    [
        b"",
        b"\n\n",
        b"# comment\n",
        b"[proxy]:100 ssh-ed25519\n",
        b"[proxy]:100 ssh-ed25519 AAAA\n[proxy]:100 ssh-rsa BBBB\n",
        b"[proxy]:100,[other]:1 ssh-ed25519 AAAA\n",
        b"[prox?]:100 ssh-ed25519 AAAA\n",
        b"!proxy ssh-ed25519 AAAA\n",
        b"@revoked [proxy]:100 ssh-ed25519 AAAA\n",
        b"[proxy]:100 ssh-ed25519 AA AA\xff\n",
        b"[proxy]:100 ssh-ed25519 not*base64\n",
    ],
)
def test_anything_but_one_exact_record_is_refused(saved: bytes) -> None:
    with pytest.raises(UnverifiedPinError):
        exact_record(saved, "proxy", 100)


@pytest.mark.parametrize("control", [b"\0", b"\x0b", b"\x1f", b"\x7f"])
def test_nonprinting_record_bytes_are_refused(control: bytes) -> None:
    saved = b"[proxy]:100 ssh-ed25519 AAAA comment" + control + b"\n"
    with pytest.raises(UnverifiedPinError, match="not plain text"):
        exact_record(saved, "proxy", 100)


@pytest.mark.parametrize(
    "endpoint", ["proxy", "proxy:", ":100", "proxy:0", "proxy:65536", "a:b:100"]
)
def test_an_ambiguous_endpoint_is_refused(endpoint: str) -> None:
    with pytest.raises(UnverifiedPinError):
        split_endpoint(endpoint)


def test_a_literal_endpoint_splits_exactly_once() -> None:
    assert split_endpoint("proxy.example:65535") == ("proxy.example", 65535)
