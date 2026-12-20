"""Workload warnings and ownership in instance destruction previews."""

from typing import TYPE_CHECKING

import pytest
from destroy_answers import GONE, NOW
from destroy_records import instance
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from resource_fixtures import adopted

from compute_ops.core.destroy_preview import UNCLAIMED, describe_preview
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.vast.instance_preview import instance_preview_for
from compute_ops.providers.vast.instance_states import InstanceAbsentError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

NO_START = ok('{"instances": {"id": 9, "ssh_host": "proxy", "ssh_port": 100}}')


def test_a_claimed_instance_warns_about_its_work(installed_site: Site) -> None:
    place = installed_site
    found = instance(place)
    preview = instance_preview_for(
        scripted_client(ScriptedTransport([NO_START])),
        place.access,
        9,
        NOW,
        running_work=lambda instance_id: (f"task on {instance_id}",),
    )
    assert preview.label == found.target.label
    assert "may be interrupted: task on 9" in describe_preview(preview)


def test_empty_workload_does_not_warn(installed_site: Site) -> None:
    place = installed_site
    instance(place)
    preview = instance_preview_for(
        scripted_client(ScriptedTransport([NO_START])),
        place.access,
        9,
        NOW,
        running_work=lambda _: (),
    )
    assert "may be interrupted" not in describe_preview(preview)


def test_unclaimed_instance_warns_about_known_work_without_guessing_a_price(
    installed_site: Site,
) -> None:
    place = installed_site
    preview = instance_preview_for(
        scripted_client(ScriptedTransport([NO_START])),
        place.access,
        9,
        NOW,
        running_work=lambda instance_id: (f"batch on {instance_id}",),
    )
    assert preview.label == UNCLAIMED
    assert "cannot be estimated" in preview.detail
    assert "may be interrupted: batch on 9" in describe_preview(preview)


def test_a_manually_recorded_instance_has_a_label_but_no_accepted_price(
    installed_site: Site,
) -> None:
    place = installed_site
    manual = adopted(place.bound, "9", ResourceKind.INSTANCE)
    preview = instance_preview_for(
        scripted_client(ScriptedTransport([NO_START])), place.access, 9, NOW
    )
    assert preview.label == manual.target.label
    assert "accepted price is not recorded" in preview.detail


def test_an_instance_gone_from_the_account_is_refused_before_any_prompt(
    installed_site: Site,
) -> None:
    place = installed_site
    instance(place)
    with pytest.raises(InstanceAbsentError, match="nothing to destroy"):
        instance_preview_for(
            scripted_client(ScriptedTransport([GONE])),
            place.access,
            9,
            NOW,
            running_work=lambda _: pytest.fail("absent instance queried for work"),
        )
