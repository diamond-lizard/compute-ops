#!/usr/bin/env python3
# Check manifest encoding and JSON-level refusals with make pytest.
"""A manifest round-trips canonically and malformed documents never validate."""

import json

import pytest

from compute_ops.core.state.backup_manifest_codec import (
    decode_manifest,
    encode_manifest,
)
from compute_ops.core.state.backup_manifest_records import Discrepancy, PinRecord
from compute_ops.core.state.schema import StateError

DIGEST = "ab" * 32
SLOT = "00000000000000a1"


def document() -> dict[str, object]:
    """Return a fresh valid manifest document."""
    return {
        "format_version": 1,
        "application_id": 0x434F5053,
        "schema_version": 1,
        "installation_id": "c" * 32,
        "revision": 7,
        "bindings": DIGEST,
        "tables": [{"name": "binding", "digest": DIGEST}],
        "database_size": 4096,
        "database_digest": DIGEST,
        "pins": [{"slot": SLOT, "size": 12, "digest": DIGEST}],
        "discrepancies": [{"slot": SLOT, "kind": "fingerprint_mismatch"}],
    }


def raw(doc: object) -> bytes:
    """Serialise a document the way an untrusted file might be."""
    return json.dumps(doc).encode()


def test_round_trip_is_canonical_one_line_ascii() -> None:
    manifest = decode_manifest(raw(document()))
    data = encode_manifest(manifest)
    assert decode_manifest(data) == manifest
    assert encode_manifest(decode_manifest(data)) == data
    assert data.endswith(b"}\n")
    assert data.count(b"\n") == 1
    assert data.isascii()


@pytest.mark.parametrize(
    "data",
    [
        b'{"format_version":1,"format_version":1}',
        b'{"tables":[{"name":"a","name":"b"}]}',
        b"[NaN]",
        b'{"revision":Infinity}',
        b"\xff\xfe",
        b"\xef\xbb\xbf{}",
        b"",
        b"[" * 100_000,
        b"[]",
        b" " * (16 * 2**20 + 1),
    ],
)
def test_malformed_json_is_refused_without_a_traceback_chain(data: bytes) -> None:
    with pytest.raises(StateError) as caught:
        decode_manifest(data)
    error = caught.value
    assert error.__cause__ is None
    assert error.__context__ is None or error.__suppress_context__


def test_errors_never_echo_values_or_unknown_field_names() -> None:
    doc = document()
    doc["token=hunter2"] = "vast-api-key-123"
    doc["bindings"] = "/home/user/.config/secret-account"
    with pytest.raises(StateError) as caught:
        decode_manifest(raw(doc))
    text = str(caught.value)
    assert "bindings" in text
    for leak in ("hunter2", "vast-api-key", "/home", "secret-account"):
        assert leak not in text


def test_encoding_refuses_a_manifest_changed_without_validation() -> None:
    manifest = decode_manifest(raw(document()))
    pins = [PinRecord(slot="00000000000000b2", size=1, digest=DIGEST), manifest.pins[0]]
    with pytest.raises(StateError, match=r"pins: pins_unsorted"):
        encode_manifest(manifest.model_copy(update={"pins": pins}))
    twice = [Discrepancy(slot=SLOT, kind="missing_file")] * 2
    with pytest.raises(StateError, match=r"discrepancies_duplicate"):
        encode_manifest(manifest.model_copy(update={"discrepancies": twice}))
