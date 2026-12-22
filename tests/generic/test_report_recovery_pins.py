#!/usr/bin/env python3
# Check pin origin is told apart and only proven evidence yields ordinary reach.
"""Missing, bootstrap, independent and carried pins, through the real record flow."""

import shlex
from dataclasses import replace
from typing import TYPE_CHECKING

from checked_support import kept_pin
from common_ssh_report_support import ENDPOINT
from host_key_scene import NEW, OLD, Pin, scene
from record_host_key_fixtures import bare
from record_host_key_support import record, want
from recovery_report_support import carried_pin, listing, live
from report_recovery_support import build, markdown, part, row_of
from retrieval_support import KEY_PATH

if TYPE_CHECKING:
    from pathlib import Path


def test_a_missing_pin_offers_the_exact_record_command_then_strict_reach(
    tmp_path: Path,
) -> None:
    this = bare(tmp_path)
    reader = this.held.lookup.reader
    script = listing(this.account, (live(this.held.instance.target.label),))
    before = row_of(build(this.root, script, reader))
    assert before["ssh"]["pin"]["state"] == "missing"
    assert before["ssh"]["record_command"] == "compute-ops record-host-key vast:9"
    assert before["reach"] is None
    record(this)
    after = row_of(build(this.root, script, reader))
    pin = after["ssh"]["pin"]
    assert (pin["state"], pin["source"]) == ("ordinary", "independent")
    assert after["ssh"]["record_command"] is None
    words = shlex.split(after["reach"])
    assert "StrictHostKeyChecking=yes" in words
    assert words[words.index("-i") + 1] == str(KEY_PATH)


def test_a_bootstrap_pin_is_not_called_independent(tmp_path: Path) -> None:
    held = kept_pin(tmp_path, carried=False)
    script = listing(held.bound.account, (live(held.instance.target.label),))
    report = build(held.bound.root, script, held.lookup.reader)
    pin = row_of(report)["ssh"]["pin"]
    assert (pin["state"], pin["source"]) == ("ordinary", "bootstrap")
    notes = part(markdown(report), "Host keys")
    assert "when the rental first connected" in notes
    assert "not historical readiness" in notes


def test_a_verified_replacement_makes_a_carried_pin_ordinary(tmp_path: Path) -> None:
    this = scene(tmp_path, Pin(carried=True))
    reader = this.held.lookup.reader
    script = listing(this.account, (live(this.held.instance.target.label),))
    carried = row_of(build(this.root, script, reader))
    assert (carried["ssh"]["pin"]["state"], carried["reach"]) == ("carried", None)
    assert carried["ssh"]["record_command"] is None
    assert carried["saved_endpoint"]["assignment"] == "matches"
    record(this, request=want(this, NEW, OLD))
    ordinary = row_of(build(this.root, script, reader))
    pin = ordinary["ssh"]["pin"]
    assert (pin["state"], pin["source"]) == ("ordinary", "independent")
    assert pin["fingerprint"] == NEW
    assert "StrictHostKeyChecking=yes" in ordinary["reach"]
    assert ordinary["saved_endpoint"] is None


def test_a_known_but_unspellable_login_is_not_called_unknown_and_is_escaped(
    tmp_path: Path,
) -> None:
    held = carried_pin(tmp_path)
    odd = replace(ENDPOINT, host="evil\nhost", user="Root")
    script = listing(held.bound.account, (live(held.instance.target.label, odd),))
    report = build(held.bound.root, script, held.lookup.reader)
    saved = row_of(report)["saved_endpoint"]
    assert (saved["user"], saved["reach"]) == ("Root", None)
    assert saved["live_endpoint"] == "evil\nhost:100"
    text = markdown(report)
    block = part(text, "Saved endpoints")
    assert "cannot be spelled safely" in block
    assert "not established" not in block
    assert "evil\\nhost:100" in block
    assert "evil\nhost" not in text
