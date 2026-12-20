"""Use an opaque, region-placed provider without borrowing Vast's wire model."""

from dataclasses import replace
from decimal import Decimal
from pathlib import Path

from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_contract import Capabilities
from compute_ops.providers.base.provider_inventory import (
    InstanceInfo,
    InstanceState,
    SshEndpoint,
    VolumeInfo,
)
from compute_ops.providers.base.provider_quotes import Quote, VolumeQuote
from compute_ops.providers.base.provider_rates import (
    BandwidthRates,
    PublishedRate,
    RateAvailability,
)


class RegionPlacement:
    """Synthetic provider rule: storage attaches anywhere within one zone."""

    capabilities = Capabilities(supports_volumes=True, supports_charge_ledger=False)

    def volume_fits(self, volume: VolumeInfo, quote: Quote) -> bool:
        """Use zone affinity rather than attachment to a particular machine."""
        return volume.extras["testcloud"]["zone"] == quote.extras["testcloud"]["zone"]


def test_same_native_id_and_zone_placement_need_no_machine_id() -> None:
    rule = RegionPlacement()
    ref = ResourceId("testcloud", "gpu/alpha")
    instance = InstanceInfo(
        ref=ref,
        label=None,
        state=InstanceState.STARTING,
        raw_state="Warming",
        message="Preparing",
        started_at=None,
        endpoint=SshEndpoint(host="instance.invalid", port=22, user="operator"),
        bandwidth=BandwidthRates(),
        extras={"testcloud": {"zone": "a"}},
    )
    volume = VolumeInfo(
        ref=ref,
        label=None,
        state="available",
        size_gb=None,
        attached_instances=None,
        extras={"testcloud": {"zone": "a"}},
    )
    quote = Quote(
        provider=ref.provider,
        handle="gpu:sku@a",
        gpu_model="example",
        gpu_count=1,
        vram_per_gpu_gb=8,
        hourly_price=PublishedRate(amount=Decimal(0), currency="USD", unit="hour"),
        interruptible=False,
        bandwidth=BandwidthRates(inbound=RateAvailability.NOT_APPLICABLE),
        extras={"testcloud": {"zone": "a"}},
    )
    other_zone = replace(
        volume, attached_instances=(), extras={"testcloud": {"zone": "b"}}
    )
    assert instance.ref == volume.ref
    assert instance.endpoint is not None
    assert (
        instance.endpoint.with_key(ref, Path("operator-key")).destination
        == "operator@instance.invalid"
    )
    assert rule.volume_fits(volume, quote)
    assert not rule.volume_fits(other_zone, quote)
    assert volume.attached_instances is None
    assert other_zone.attached_instances == ()
    assert quote.bandwidth.inbound is RateAvailability.NOT_APPLICABLE
    assert quote.bandwidth.outbound is RateAvailability.UNKNOWN
    assert isinstance(quote.hourly_price, PublishedRate)
    assert quote.hourly_price.amount == 0


def test_unpublished_capacity_pricing_is_not_recast_as_an_hourly_zero() -> None:
    quote = VolumeQuote(
        provider="testcloud",
        handle="capacity/opaque",
        capacity_gb=400,
        requested_gb=50,
        storage_rate=RateAvailability.UNKNOWN,
        extras={},
        ineligible_reason="No storage rate published",
    )
    assert quote.storage_rate is RateAvailability.UNKNOWN
    assert quote.quoted_hourly is None
