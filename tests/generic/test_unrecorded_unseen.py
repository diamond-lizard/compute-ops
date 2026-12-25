#!/usr/bin/env python3
# Check that unseen stops and the restore advice name commands which work.
"""Real state; the listing is scripted."""

from typing import TYPE_CHECKING

from destroy_records import instance
from rent_preview_support import Scene
from test_rent_admission import Talk, run

from compute_ops.cli.restore_step_text import step_lines
from compute_ops.core.recovery.preflight_step_types import Step, StepKind
from compute_ops.core.rent_types import Status

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site


def test_the_unseen_stop_names_the_instance_and_both_commands(
    installed_site: Site,
) -> None:
    scene = Scene(installed_site.access, installed_site.bound.account)
    labels: list[str] = []

    def record() -> None:
        labels.append(instance(installed_site, unseen=True).target.label)

    found = run(Talk(scene, hooks={"consent": record}))
    assert found.status is Status.BLOCKED
    for phrase in (
        f"instance vast:9 (label {labels[0]}, accepted ",
        "'compute-ops destroy-instance vast:9'",
        "'compute-ops forget --instance vast:9'",
    ):
        assert phrase in found.detail


def test_the_restore_step_does_not_call_forgetting_useless() -> None:
    step = Step(kind=StepKind.RESOLVE_INSTANCE, argument="vast:9")
    assert "forget --instance vast:9" in "\n".join(step_lines(step))
