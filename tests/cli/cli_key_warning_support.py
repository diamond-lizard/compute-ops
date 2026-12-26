#!/usr/bin/env python3
# Imported by the CLI tests of what a text says about the API key.
"""Destroy scenarios; ``sighted`` is what the key was shown to see."""

from dataclasses import replace
from typing import TYPE_CHECKING

from cli_resource_action_destroy_support import DESTROY, desk
from destroy_answers import DELETED, EMPTY, GONE, LISTING, LIVE
from destroy_gone_support import interrupted
from destroy_records import instance
from destroy_support import site

from compute_ops.providers.base.verified_account import (
    RESTRICTED_KEY_WARNING,
    UNSEEN_INSTANCES_WARNING,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    import click
    from cli_resource_action_support import Desk
    from destroy_support import Site
    from fake_transport import Answer

    from compute_ops.cli.resource_action_host import ResourceHost

    type Build = Callable[[Callable[[], ResourceHost]], click.Command]
    type Leave = Callable[[Site, Path], None]


def told(text: str) -> tuple[int, int]:
    """Count the restricted-key sentence, then the unseen-instances one."""
    return text.count(RESTRICTED_KEY_WARNING), text.count(UNSEEN_INSTANCES_WARNING)


def keyed(place: Site, folder: Path, *answers: Answer, sighted: bool) -> Desk:
    """Return an operator of this site whose key is or is not shown to see all."""
    at = desk(place, folder, *answers)
    at.proof = replace(place.bound.account, sees_every_instance=sighted)
    return at


def declined(at: Desk, phrase: str, build: Build, *args: str) -> str:
    """Answer no, so that only the question can be the source of a warning."""
    at.replies = ["no"]
    done = at.invoke(build, *args)
    assert done.exit_code == 1, done.output
    assert len(at.prompts) == 1
    assert phrase in done.stderr
    return done.stderr


def acknowledged(place: Site, folder: Path) -> None:
    """Leave instance 9 with an acknowledged delete which is still listed."""
    instance(place)
    at = desk(place, folder, LIVE, LIVE, DELETED, LISTING, LISTING)
    assert at.invoke(DESTROY, "vast:9", "--yes").exit_code == 1


CLOSINGS: list[tuple[Leave, str]] = [
    (lambda place, _: interrupted(place), "closes the deletion left pending"),
    (acknowledged, "acknowledged an earlier delete"),
]


def closing_question(folder: Path, left: Leave, phrase: str, *, sighted: bool) -> str:
    """Decline the offer to close a deletion of an unlisted instance."""
    place = site(folder / "s")
    left(place, folder)
    at = keyed(place, folder, GONE, EMPTY, sighted=sighted)
    return declined(at, phrase, DESTROY, "vast:9")


def closed_deletion(folder: Path, *, sighted: bool) -> str:
    """Agree to close a pending deletion, which reports the instance gone."""
    place = site(folder / "s")
    interrupted(place)
    at = keyed(place, folder, GONE, EMPTY, sighted=sighted)
    at.replies = ["yes"]
    done = at.invoke(DESTROY, "vast:9")
    assert done.exit_code == 1, done.output
    assert "pending deletion is now closed" in done.stderr
    return done.stderr


def unlisted_refusal(folder: Path, *, sighted: bool) -> str:
    """Try to destroy a recorded instance which is not listed."""
    place = site(folder / "s")
    instance(place)
    at = keyed(place, folder, GONE, sighted=sighted)
    done = at.invoke(DESTROY, "vast:9")
    assert (done.exit_code, at.prompts) == (1, [])
    assert "nothing was sent and nothing changed" in done.stderr
    return done.stderr
