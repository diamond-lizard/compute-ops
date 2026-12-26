#!/usr/bin/env python3
# Imported by the CLI tests of what forget and release say about the API key.
"""Record scenarios; ``sighted`` is what the key was shown to see."""

from dataclasses import replace
from typing import TYPE_CHECKING

from candidate_release_support import with_candidate
from cli_key_warning_support import declined, keyed
from cli_resource_action_destroy_support import DESTROY_VOLUME
from cli_resource_action_support import Desk
from destroy_answers import EMPTY, UNLISTED
from destroy_records import instance
from destroy_resume_support import VOLUME, strand
from destroy_support import site
from fake_transport import ScriptedTransport, ok
from port_support import at as goal
from settle_attempt_support import pending
from state_support import ACCOUNT

from compute_ops.cli.resource_action_forget import forget_command

if TYPE_CHECKING:
    from pathlib import Path

FOREIGN = ok('{"instances": {"id": 77, "label": "foreign_label"}}')


def forget_question(folder: Path, *, unseen: bool, sighted: bool) -> str:
    """Decline to forget a recorded instance which is not listed."""
    place = site(folder / "s")
    instance(place, unseen=unseen)
    phrase = "has never shown" if unseen else "reconcile stops reporting them"
    at = keyed(place, folder, EMPTY, sighted=sighted)
    return declined(at, phrase, forget_command, "--instance", "vast:9")


def release_question(folder: Path, *, dismissing: bool, sighted: bool) -> str:
    """Decline to release an instance attempt, with or without a candidate."""
    phrase, answers = "lists no such instance now", [EMPTY, EMPTY]
    if dismissing:
        phrase, answers = "does not belong to this rental", [EMPTY, FOREIGN, EMPTY]
    bound, attempt = (with_candidate if dismissing else pending)(folder)
    proof = replace(ACCOUNT, sees_every_instance=sighted)
    at = Desk(folder, bound.root, ScriptedTransport(answers), proof)
    return declined(at, phrase, forget_command, "--rental-attempt", attempt.attempt_id)


def closing_volume_question(folder: Path, *, sighted: bool) -> str:
    """Decline to close the pending deletion of an unlisted volume."""
    place = site(folder / "s")
    strand(place, goal("11", VOLUME), tries=3)
    at = keyed(place, folder, UNLISTED, sighted=sighted)
    phrase = "closes the deletion left pending"
    return declined(at, phrase, DESTROY_VOLUME, "vast:11")
