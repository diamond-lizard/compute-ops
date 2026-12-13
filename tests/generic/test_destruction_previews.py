"""Workload warnings and ownership in instance destruction previews."""

from pathlib import Path

import pytest
from fake_client import scripted_client
from fake_preview import NO_START_ANSWER, NOW, areas, record_instance
from fake_transport import ScriptedTransport

from vast_engine.destroy_preview import UNCLAIMED, describe_preview
from vast_engine.http_types import HttpResponse
from vast_engine.instance_preview import instance_preview_for
from vast_engine.instance_states import InstanceAbsentError

GONE_ANSWER = '{"instances": null}'


def test_a_claimed_instance_warns_about_its_work(tmp_path: Path) -> None:
    record_instance(areas(tmp_path)[1], 9)
    preview = instance_preview_for(
        scripted_client(ScriptedTransport([HttpResponse(200, NO_START_ANSWER)])),
        areas(tmp_path),
        9,
        NOW,
        running_work=lambda instance_id: (f"task on {instance_id}",),
    )
    assert preview.label == "instance-9"
    assert "may be interrupted: task on 9" in describe_preview(preview)


def test_empty_workload_does_not_warn(tmp_path: Path) -> None:
    record_instance(areas(tmp_path)[0], 9)
    preview = instance_preview_for(
        scripted_client(ScriptedTransport([HttpResponse(200, NO_START_ANSWER)])),
        areas(tmp_path),
        9,
        NOW,
        running_work=lambda _: (),
    )
    assert "may be interrupted" not in describe_preview(preview)


def test_unclaimed_instance_warns_about_known_work_without_guessing_a_price(
    tmp_path: Path,
) -> None:
    preview = instance_preview_for(
        scripted_client(ScriptedTransport([HttpResponse(200, NO_START_ANSWER)])),
        areas(tmp_path),
        9,
        NOW,
        running_work=lambda instance_id: (f"batch on {instance_id}",),
    )
    assert preview.label == UNCLAIMED
    assert "cannot be estimated" in preview.detail
    assert "may be interrupted: batch on 9" in describe_preview(preview)


def test_an_instance_gone_from_the_account_is_refused_before_any_prompt(
    tmp_path: Path,
) -> None:
    record_instance(areas(tmp_path)[0], 9)
    with pytest.raises(InstanceAbsentError, match="nothing to destroy"):
        instance_preview_for(
            scripted_client(ScriptedTransport([HttpResponse(200, GONE_ANSWER)])),
            areas(tmp_path),
            9,
            NOW,
            running_work=lambda _: pytest.fail("absent instance queried for work"),
        )
