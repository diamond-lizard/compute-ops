#!/usr/bin/env python3
# Encode and decode the backup manifest; imported, never run.
"""Canonical one-line ASCII JSON out; duplicate-key-safe strict JSON in."""

import json
from typing import Final

from pydantic import ValidationError

from compute_ops.core.state.backup_manifest import BackupManifest
from compute_ops.core.state.schema import StateError

MAX_BYTES: Final = 16 * 2**20
SHOWN: Final = 5


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    keys = [key for key, _ in pairs]
    if len(set(keys)) != len(keys):
        message = "duplicate key"
        raise ValueError(message)
    return dict(pairs)


def _no_constant(_: str) -> object:
    message = "non-finite number"
    raise ValueError(message)


def _where(error: ValidationError) -> str:
    """Name each failing field and error type; never the offending value."""
    shown = []
    for item in error.errors(include_input=False, include_context=False)[:SHOWN]:
        loc = item["loc"][:-1] if item["type"] == "extra_forbidden" else item["loc"]
        shown.append(f"{'.'.join(map(str, loc)) or 'document'}: {item['type']}")
    return "; ".join(shown)


def validate_manifest(document: object) -> BackupManifest:
    """Validate a parsed document, raising ``StateError`` on any field defect."""
    try:
        return BackupManifest.model_validate(document)
    except ValidationError as error:
        message = f"Invalid backup manifest ({_where(error)})"
        raise StateError(message) from None


def parse_document(data: bytes) -> object:
    """Parse manifest bytes as strict JSON, raising ``StateError`` on any defect."""
    if len(data) > MAX_BYTES:
        message = "Backup manifest is too large"
        raise StateError(message)
    try:
        return json.loads(
            data.decode("utf-8"),
            object_pairs_hook=_unique,
            parse_constant=_no_constant,
        )
    except ValueError, RecursionError:
        message = "Backup manifest is not strict JSON without duplicate keys"
        raise StateError(message) from None


def decode_manifest(data: bytes) -> BackupManifest:
    """Parse and validate manifest bytes, raising ``StateError`` on any defect."""
    return validate_manifest(parse_document(data))


def encode_manifest(manifest: BackupManifest) -> bytes:
    """Return canonical bytes, revalidating so an unchecked copy is refused."""
    document = validate_manifest(manifest.model_dump(mode="json"))
    text = json.dumps(document.model_dump(mode="json"), separators=(",", ":"))
    data = f"{text}\n".encode("ascii")
    if len(data) > MAX_BYTES:
        message = "Backup manifest is too large"
        raise StateError(message)
    return data
