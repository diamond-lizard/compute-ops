#!/usr/bin/env python3
# Check that failures over sound records keep their own words and advice.
"""A refused, unconfirmed or unreadable delete is not a damaged record."""

from typing import TYPE_CHECKING

from cli_damaged_sent_support import (
    NAME,
    TARGET,
    cleanup_pending,
    destroy,
    destroy_pending,
    refusal_of,
    spoil,
)
from cli_damaged_sent_wire import Provider, acknowledging
from fake_transport import ScriptedTransport, ok, refused
from test_cli_damaged_identity_pending import PRESENT

if TYPE_CHECKING:
    from pathlib import Path

REPEAT = f"compute-ops destroy-instance {TARGET}"


def test_a_refused_delete_keeps_the_advice_to_repeat(tmp_path: Path) -> None:
    machine = destroy_pending(tmp_path)
    provider = Provider(refused(400, "no", "not now"), removes=False)
    done, sent = destroy(machine, provider)
    said = refusal_of(done)
    assert sent == 1
    assert f"{NAME} is not confirmed destroyed" in said
    assert f"run `{REPEAT}` if it remains" in said
    assert "damaged" not in said


def test_an_acknowledged_but_listed_delete_keeps_its_advice(tmp_path: Path) -> None:
    machine = cleanup_pending(tmp_path)
    provider = Provider(ok('{"success": true}'), removes=False)
    done, sent = destroy(machine, provider)
    said = refusal_of(done)
    assert sent == 1
    assert f"the deletion of {NAME} was acknowledged, but it is still listed" in said
    assert f"run '{REPEAT}'" in said
    assert "damaged" not in said


def test_an_unreadable_provider_keeps_the_advice_and_sends_nothing(
    tmp_path: Path,
) -> None:
    machine = destroy_pending(tmp_path)
    other = ok('{"instances": {"id": 1}}')
    done, sent = destroy(machine, ScriptedTransport([PRESENT, other]))
    said = refusal_of(done)
    assert sent == 0
    assert f"could not establish whether {NAME} is on the account" in said
    assert f"run `{REPEAT}` if it remains" in said
    assert "damaged" not in said


def test_damage_the_destruction_never_reads_does_not_stop_it(tmp_path: Path) -> None:
    machine = destroy_pending(tmp_path)
    spoil(machine, "DELETE FROM readiness")
    spoil(machine, "DELETE FROM rental")
    done, sent = destroy(machine, acknowledging())
    assert (done.exit_code, sent) == (0, 1), done.stderr
    assert f"Destroyed {NAME}." in done.stdout
