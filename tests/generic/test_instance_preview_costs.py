#!/usr/bin/env python3
# Check instance costs and bandwidth in destruction previews with make pytest.
"""Cost and bandwidth evidence in instance destruction previews."""

from typing import TYPE_CHECKING

from destroy_answers import NOW
from destroy_records import instance
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok

from compute_ops.providers.vast.instance_preview import instance_preview_for

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

INSTANCE_ANSWER = ok(
    '{"instances": {"id": 9, "ssh_host": "proxy", "ssh_port": 100, '
    '"start_date": 1787000000.0, "inet_down_cost": 0.0025, '
    '"inet_up_cost": 0.0015625}}'
)
LEGACY_ANSWER = ok(
    '{"instances": {"id": 9, "ssh_host": "proxy", "ssh_port": 100, '
    '"start_date": 1787000000.0}}'
)
NO_START_ANSWER = ok('{"instances": {"id": 9, "ssh_host": "proxy", "ssh_port": 100}}')
BILLED_ANSWER = ok(
    '{"results": ['
    '{"source": "instance-9", "items": ['
    '{"type": "bwd", "amount": 0.512}, {"type": "bwu", "amount": 0.128}, '
    '{"type": "gpu", "amount": 5.0}]},'
    ' {"source": "volume-42", "items": [{"type": "bwd", "amount": 99.0}]}],'
    ' "total": 2, "next_token": null}'
)
UNBILLED_ANSWER = ok('{"results": [], "total": 0, "next_token": null}')


def test_vast_ais_own_bandwidth_ledger_is_quoted_beside_the_estimate(
    installed_site: Site,
) -> None:
    place = installed_site
    instance(place)
    preview = instance_preview_for(
        scripted_client(ScriptedTransport([INSTANCE_ANSWER, BILLED_ANSWER])),
        place.access,
        9,
        NOW,
    )
    assert "2.0h at $0.012/hour" in preview.detail
    assert "about $0.02 so far" in preview.detail
    assert "bandwidth at $2.56/TB down and $1.60/TB up" in preview.detail
    assert (
        "; vast.ai has billed $0.51 downloading and $0.13 uploading so far"
        in preview.detail
    )
    assert "$99.00" not in preview.detail


def test_a_record_publishing_no_rates_keeps_the_original_terms(
    installed_site: Site,
) -> None:
    place = installed_site
    instance(place)
    preview = instance_preview_for(
        scripted_client(ScriptedTransport([LEGACY_ANSWER, UNBILLED_ANSWER])),
        place.access,
        9,
        NOW,
    )
    assert "(instance only; volume storage is charged separately)" in preview.detail
    assert "bandwidth at" not in preview.detail
    assert "billed" not in preview.detail
    assert "unavailable" not in preview.detail


def test_a_price_without_a_start_time_is_shown_without_an_estimate(
    installed_site: Site,
) -> None:
    place = installed_site
    instance(place)
    transport = ScriptedTransport([NO_START_ANSWER])
    preview = instance_preview_for(scripted_client(transport), place.access, 9, NOW)
    assert "$0.012/hour" in preview.detail
    assert "so far" not in preview.detail
    assert len(transport.requests) == 1


def test_a_billed_half_cent_is_shown_rounded_up(installed_site: Site) -> None:
    place = installed_site
    instance(place)
    row = '{"source": "instance-9", "items": [{"type": "bwd", "amount": 2.675}]}'
    billed = ok(f'{{"results": [{row}], "total": 1, "next_token": null}}')
    wire = ScriptedTransport([INSTANCE_ANSWER, billed])
    preview = instance_preview_for(scripted_client(wire), place.access, 9, NOW)
    assert "has billed $2.68 downloading and $0.00 uploading" in preview.detail
