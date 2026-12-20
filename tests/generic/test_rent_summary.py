from dataclasses import replace
from decimal import Decimal

from fake_rental import terms

from compute_ops.core.volume_plan import VolumeIntent, VolumePlan
from compute_ops.providers.vast.offers import Offer
from compute_ops.providers.vast.rent_summary import summarise_rental

OFFER = Offer(
    offer_id=77,
    price_per_hour=Decimal("0.4"),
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
FRESH = VolumePlan(VolumeIntent.CREATE_VOLUME)


def shown(plan: VolumePlan, offer: Offer = OFFER, *, volume: bool = True) -> str:
    """Return the summary of renting an offer under accepted terms."""
    return summarise_rental(offer, plan, terms(volume=volume))


def test_the_summary_shows_the_hardware_the_machine_and_the_price() -> None:
    summary = shown(FRESH)
    assert "2 x RTX 4090" in summary
    assert "24GB per GPU" in summary
    assert "machine 20 in Utah, US" in summary
    assert "$0.4/hour for 64GB disk" in summary
    assert "no automatic shutdown" in summary


def test_a_fresh_volume_rental_shows_the_accepted_instance_and_volume_terms() -> None:
    lines = shown(FRESH).splitlines()
    assert "Accepted terms, recorded as agreed:" in lines
    assert "  bandwidth in: $0.01/GB" in lines
    assert "  bandwidth out: not applicable" in lines
    assert "  volume capacity 333: allocation 128GB" in lines
    assert "  volume unit rate: $0.045/GB/month" in lines
    (hourly,) = [line for line in lines if "quoted hourly equivalent" in line]
    assert "$0.008/hour" in hourly
    assert "not additional to the monthly rate" in hourly


def test_live_provider_fields_are_shown_apart_from_the_accepted_terms() -> None:
    priced = replace(
        OFFER, inet_down_cost=Decimal("0.0025"), inet_up_cost=Decimal("0.0015625")
    )
    (live,) = [x for x in shown(FRESH, priced).splitlines() if "Live offer" in x]
    assert "vast.dph_total: 0.4;" in live
    assert "vast.inet_down_cost: 0.0025; vast.inet_up_cost: 0.0015625" in live
    assert "vast.inet_down_cost: n/p" in shown(FRESH)


def test_no_volume_terms_are_shown_when_no_volume_is_made() -> None:
    plan = VolumePlan(VolumeIntent.DO_NOT_CREATE_VOLUME)
    assert "volume unit rate" not in shown(plan, volume=False)
    assert "volume unit rate" not in shown(plan)


def test_reusing_a_volume_is_stated_before_the_rental() -> None:
    plan = VolumePlan(VolumeIntent.REUSE, existing_volume_id=9, existing_machine_id=20)
    assert "volume 9 is on this machine and will be attached" in shown(plan)


def test_a_fresh_volume_elsewhere_says_the_old_one_keeps_costing() -> None:
    plan = VolumePlan(
        VolumeIntent.FRESH_ELSEWHERE,
        existing_volume_id=9,
        existing_machine_id=11,
    )
    summary = shown(plan)
    assert "different machine" in summary
    assert "goes on costing storage" in summary


def test_a_fresh_volume_by_request_says_why_and_keeps_the_old_one() -> None:
    plan = VolumePlan(
        VolumeIntent.FRESH_BY_REQUEST,
        existing_volume_id=9,
        existing_machine_id=20,
    )
    summary = shown(plan)
    assert "you asked for a fresh one" in summary
    assert "goes on costing storage" in summary


def test_a_rental_with_no_cache_says_nothing_will_survive_the_instance() -> None:
    summary = shown(VolumePlan(VolumeIntent.DO_NOT_CREATE_VOLUME))
    assert "Volume: none" in summary
    assert "No persistent volume will be attached" in summary
