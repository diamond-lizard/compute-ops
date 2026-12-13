"""Tests for what the operator is shown before a rental happens."""

from dataclasses import replace

from vast_engine.offers import Offer
from vast_engine.rent_summary import summarise_rental
from vast_engine.volume_plan import VolumeIntent, VolumePlan

OFFER = Offer(
    offer_id=77,
    price_per_hour=0.4,
    gpu_name="RTX 4090",
    gpu_count=2,
    gpu_ram_gb=24.0,
    disk_space_gb=500.0,
    machine_id=20,
    reliability=0.995,
    verified=True,
    location="Utah, US",
    interruptible=False,
)


def test_the_summary_shows_the_hardware_the_machine_and_the_price() -> None:
    summary = summarise_rental(OFFER, VolumePlan(VolumeIntent.CREATE_VOLUME))
    assert "2 x RTX 4090" in summary
    assert "24GB per GPU" in summary
    assert "machine 20 in Utah, US" in summary
    assert "$0.400/hour" in summary
    assert "no automatic shutdown" in summary
    assert "bandwidth at n/p down and n/p up" in summary


def test_reusing_a_volume_is_stated_before_the_rental() -> None:
    plan = VolumePlan(VolumeIntent.REUSE, existing_volume_id=9, existing_machine_id=20)
    assert "volume 9 is on this machine and will be attached" in summarise_rental(
        OFFER,
        plan,
    )


def test_a_fresh_volume_elsewhere_says_the_old_one_keeps_costing() -> None:
    plan = VolumePlan(
        VolumeIntent.FRESH_ELSEWHERE,
        existing_volume_id=9,
        existing_machine_id=11,
    )
    summary = summarise_rental(OFFER, plan)
    assert "different machine" in summary
    assert "goes on costing storage" in summary


def test_a_fresh_volume_by_request_says_why_and_keeps_the_old_one() -> None:
    plan = VolumePlan(
        VolumeIntent.FRESH_BY_REQUEST,
        existing_volume_id=9,
        existing_machine_id=20,
    )
    summary = summarise_rental(OFFER, plan)
    assert "you asked for a fresh one" in summary
    assert "goes on costing storage" in summary


def test_a_rental_with_no_cache_says_nothing_will_survive_the_instance() -> None:
    summary = summarise_rental(OFFER, VolumePlan(VolumeIntent.DO_NOT_CREATE_VOLUME))
    assert "Cache: none" in summary
    assert "nothing survives this instance" in summary


def test_the_summary_quotes_the_host_bandwidth_terms_when_published() -> None:
    priced = replace(
        OFFER,
        inet_down_cost=0.0025,
        inet_up_cost=0.0015625,
    )
    summary = summarise_rental(priced, VolumePlan(VolumeIntent.CREATE_VOLUME))
    assert "bandwidth at $2.56/TB down and $1.60/TB up" in summary
