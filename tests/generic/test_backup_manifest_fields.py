#!/usr/bin/env python3
# Check manifest field validation with make pytest.
"""Every wrong type, digest, slot, order or extra field is refused at its field."""

from typing import TYPE_CHECKING

import pytest
from test_backup_manifest import DIGEST, SLOT, document, raw

from compute_ops.core.state.backup_manifest_codec import decode_manifest
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Callable

OTHER = "00000000000000b2"
FLAG: object = True


def _top(field: str, value: object) -> Callable[[dict[str, object]], None]:
    def change(doc: dict[str, object]) -> None:
        doc[field] = value

    return change


def _pin(field: str, value: object) -> Callable[[dict[str, object]], None]:
    def change(doc: dict[str, object]) -> None:
        doc["pins"] = [{"slot": SLOT, "size": 1, "digest": DIGEST, field: value}]

    return change


def _drop(field: str) -> Callable[[dict[str, object]], None]:
    def change(doc: dict[str, object]) -> None:
        del doc[field]

    return change


def _pins(*slots: str) -> Callable[[dict[str, object]], None]:
    def change(doc: dict[str, object]) -> None:
        doc["pins"] = [{"slot": s, "size": 1, "digest": DIGEST} for s in slots]

    return change


def _found(*pairs: tuple[str, str]) -> Callable[[dict[str, object]], None]:
    def change(doc: dict[str, object]) -> None:
        doc["discrepancies"] = [{"slot": s, "kind": k} for s, k in pairs]

    return change


CASES = [
    (_top("format_version", 2), "format_version: unsupported_version"),
    (_top("format_version", FLAG), "format_version: int_type"),
    (_top("format_version", "1"), "format_version: int_type"),
    (_top("revision", 0), "revision: greater_than_equal"),
    (_top("database_size", -1), "database_size: greater_than_equal"),
    (_top("installation_id", "/home/user/state"), "installation_id: string_pattern"),
    (_top("bindings", DIGEST.upper()), "bindings: string_pattern"),
    (_top("database_digest", DIGEST + "\n"), "database_digest: string_pattern"),
    (_top("tables", [{"name": "Binding", "digest": DIGEST}]), "tables.0.name"),
    (_top("path", "/abs"), "document: extra_forbidden"),
    (_pin("account", "x"), "pins.0: extra_forbidden"),
    (_pin("size", FLAG), "pins.0.size: int_type"),
    (_pin("slot", "0" * 16), "pins.0.slot: slot_zero"),
    (_pin("slot", "A" * 16), "pins.0.slot: string_pattern"),
    (_pin("slot", "1" * 15), "pins.0.slot: string_pattern"),
    (_pins(SLOT, SLOT), "pins: pins_duplicate"),
    (_pins(OTHER, SLOT), "pins: pins_unsorted"),
    (_found(("x" * 16, "missing_file")), "discrepancies.0.slot"),
    (_found((SLOT, "fine")), "discrepancies.0.kind: literal_error"),
    (_found((SLOT, "missing_file"), (SLOT, "missing_file")), "discrepancies_dup"),
    (_found((SLOT, "unreadable_file"), (SLOT, "missing_file")), "discrepancies_uns"),
    (_drop("bindings"), "bindings: missing"),
    (_top("tables", [{"name": "a", "digest": DIGEST}] * 2), "tables_duplicate"),
]


@pytest.mark.parametrize(("change", "expected"), CASES)
def test_invalid_field_is_refused_at_its_location(
    change: Callable[[dict[str, object]], None], expected: str
) -> None:
    doc = document()
    change(doc)
    with pytest.raises(StateError, match=expected):
        decode_manifest(raw(doc))


def test_contradictory_pin_evidence_and_absent_file_stay_representable() -> None:
    doc = document()
    _found((SLOT, "fingerprint_mismatch"), (OTHER, "missing_file"))(doc)
    manifest = decode_manifest(raw(doc))
    assert [p.slot for p in manifest.pins] == [SLOT]
    assert [d.slot for d in manifest.discrepancies] == [SLOT, OTHER]
