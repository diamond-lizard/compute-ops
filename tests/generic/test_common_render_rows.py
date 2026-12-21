#!/usr/bin/env python3
# Check what each JSON row says about cost, ownership, connection and extras.
"""Null means unknown, zero means a genuine zero, and neither is invented."""

import json
from dataclasses import replace
from decimal import Decimal

from common_render_facts import instance_quote, link, volume_quote
from common_render_rows import foreign, instance_row, unrecorded, volume_row
from common_render_support import Parts, decoded, report

from compute_ops.core.reports.report_types import ForeignRows


def test_rows_distinguish_zero_from_unknown_and_never_invent_charges() -> None:
    rows = (
        instance_row("1", quote=instance_quote("0")),
        instance_row("2", quote=instance_quote("0.5")),
        instance_row("3"),
        instance_row("6", quote=instance_quote("0.0000001")),
        volume_row("4", quote=volume_quote(), size=10),
        volume_row("5", quote=volume_quote()),
    )
    found = decoded(report(Parts(resources=rows)))["resources"]
    zero, half, bare, tiny, sized, unsized = found
    assert zero["terms"]["hourly_rate"] == "0"
    assert Decimal(zero["estimate"]["amount"]) == 0
    assert Decimal(half["estimate"]["amount"]) == 1
    assert Decimal(tiny["estimate"]["amount"]) == Decimal("0.0000002")
    assert (bare["terms"], bare["estimate"]) == (None, None)
    assert sized["projection"]["amount"] == "2.0"
    assert (sized["size_gb"], unsized["size_gb"]) == (10, None)
    assert unsized["projection"] is None
    assert all(row["charges"] is None for row in found)


def test_foreign_unrecorded_and_recorded_rows_carry_their_own_facts() -> None:
    recorded = replace(instance_row("1", quote=instance_quote()), connection=link())
    shown = ForeignRows("vast", 3, partial=False, rows=(foreign(instance_row("9")),))
    bare = ForeignRows("other", 2, partial=True, rows=())
    rows = (recorded, unrecorded(instance_row("2")))
    found = decoded(report(Parts(resources=rows, other=(shown, bare))))
    first, second = found["resources"]
    assert (first["recorded"], first["reach"]) == (True, "ssh -p 22 root@h.example")
    assert (first["ssh"]["kind"], first["kind"]) == ("proxy", "instance")
    assert (second["recorded"], second["owned"]) == (False, True)
    assert (second["ssh"], second["reach"], second["terms"]) == (None, None, None)
    one, two = found["other_resources"]
    assert (one["count"], len(one["rows"]), two["count"], two["rows"]) == (3, 1, 2, [])
    assert two["partial"] is True
    assert (one["rows"][0]["owned"], one["rows"][0]["ssh"]) == (False, None)


def test_unpinned_endpoint_has_no_reach_and_keeps_its_known_fields() -> None:
    row = replace(instance_row(), connection=link(pinned=False))
    (found,) = decoded(report(Parts(resources=(row,))))["resources"]
    assert found["reach"] is None
    assert found["ssh"]["host_key_recorded"] is False
    assert found["ssh"]["options"] is None
    assert found["ssh"]["record_command"] == "compute-ops record-host-key vast:1"
    assert "fetch" not in json.dumps(found)


def test_provider_extras_stay_nested_and_ids_stay_qualified() -> None:
    extras = {"vast": {"machine_id": 7, "nested": {"a": [1, 2]}}}
    rows = (instance_row("1", extras=extras), instance_row("1", "other"))
    first, second = decoded(report(Parts(resources=rows)))["resources"]
    assert first["extras"] == extras
    assert (first["qualified_id"], second["qualified_id"]) == ("vast:1", "other:1")
    assert second["extras"] == {}
