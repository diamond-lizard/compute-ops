"""Tests for selecting the volume attachment for a named instance offer."""

from fake_rental import terms
from test_rent_summary import OFFER

from compute_ops.core.volume_plan import VolumeIntent
from compute_ops.core.volume_planning import plan_for, volume_on_machine, without_volume
from compute_ops.core.volume_view import ExistingVolume
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.vast.rent_summary import summarise_rental

ON_TWENTY = ExistingVolume(ResourceId("vast", "9"), 20)
ELSEWHERE = ExistingVolume(ResourceId("vast", "8"), 11)


def test_a_workflow_with_no_volume_yet_has_its_first_one_made() -> None:
    plan = plan_for(None, 20, fresh_requested=False)
    assert plan.intent is VolumeIntent.CREATE_VOLUME


def test_a_rental_can_deliberately_involve_no_volume_at_all() -> None:
    assert without_volume().intent is VolumeIntent.DO_NOT_CREATE_VOLUME


def test_renting_on_the_volume_s_own_machine_reuses_it() -> None:
    plan = plan_for(ON_TWENTY, 20, fresh_requested=False)
    assert plan.intent is VolumeIntent.REUSE
    assert plan.existing_volume_id == 9


def test_renting_elsewhere_makes_a_fresh_one_because_a_volume_cannot_follow() -> None:
    plan = plan_for(ON_TWENTY, 30, fresh_requested=False)
    assert plan.intent is VolumeIntent.FRESH_ELSEWHERE
    assert plan.existing_machine_id == 20


def test_a_fresh_volume_can_be_asked_for_on_the_volume_s_own_machine() -> None:
    plan = plan_for(ON_TWENTY, 20, fresh_requested=True)
    assert plan.intent is VolumeIntent.FRESH_BY_REQUEST


def test_every_case_is_stated_before_the_rental_is_confirmed() -> None:
    accepted = terms(volume=True)
    same = plan_for(ON_TWENTY, 20, fresh_requested=False)
    other = plan_for(ON_TWENTY, 30, fresh_requested=False)
    fresh = plan_for(ON_TWENTY, 20, fresh_requested=True)
    reuse = summarise_rental(OFFER, same, accepted)
    elsewhere = summarise_rental(OFFER, other, accepted)
    asked = summarise_rental(OFFER, fresh, accepted)
    assert "will be attached and reused" in reuse
    assert "different machine" in elsewhere
    assert "you asked for a fresh one" in asked


def test_keeping_the_old_volume_and_its_cost_is_said_out_loud() -> None:
    for machine, fresh in ((30, False), (20, True)):
        plan = plan_for(ON_TWENTY, machine, fresh_requested=fresh)
        summary = summarise_rental(OFFER, plan, terms(volume=True))
        assert "is kept" in summary
        assert "goes on costing storage" in summary


def test_the_volume_on_a_machine_is_the_one_that_can_be_reused_there() -> None:
    volumes = [ELSEWHERE, ON_TWENTY]
    assert volume_on_machine(volumes, 20) == ON_TWENTY
    assert volume_on_machine(volumes, 99) is None
