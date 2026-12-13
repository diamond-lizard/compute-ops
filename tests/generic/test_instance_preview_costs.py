#!/usr/bin/env python3
# Check instance costs and bandwidth in destruction previews with make pytest.
"""Cost and bandwidth evidence in instance destruction previews."""

from pathlib import Path

from fake_client import scripted_client
from fake_preview import NO_START_ANSWER, NOW, areas, record_instance
from fake_transport import ScriptedTransport

from vast_engine.http_types import HttpResponse
from vast_engine.instance_preview import instance_preview_for

INSTANCE_ANSWER = (
    '{"instances": {"id": 9, "ssh_host": "proxy", "ssh_port": 100, '
    '"start_date": 1787000000.0, "inet_down_cost": 0.0025, '
    '"inet_up_cost": 0.0015625}}'
)
BILLED_ANSWER = (
    '{"results": ['
    '{"source": "instance-9", "items": ['
    '{"type": "bwd", "amount": 0.512}, {"type": "bwu", "amount": 0.128}, '
    '{"type": "gpu", "amount": 5.0}]},'
    ' {"source": "volume-42", "items": [{"type": "bwd", "amount": 99.0}]}],'
    ' "next_token": null}'
)
UNBILLED_ANSWER = '{"results": [], "next_token": null}'


def test_vast_ais_own_bandwidth_ledger_is_quoted_beside_the_estimate(
    tmp_path: Path,
) -> None:
    area = areas(tmp_path)[0]
    record_instance(area, 9)
    preview = instance_preview_for(
        scripted_client(
            ScriptedTransport(
                [HttpResponse(200, INSTANCE_ANSWER), HttpResponse(200, BILLED_ANSWER)]
            )
        ),
        areas(tmp_path),
        9,
        NOW,
    )
    assert "2.0h" in preview.detail
    assert "$0.60 so far" in preview.detail
    assert "bandwidth at $2.56/TB down and $1.60/TB up" in preview.detail
    assert (
        "; vast.ai has billed $0.51 downloading and $0.13 uploading so far"
        in preview.detail
    )
    assert "$99.00" not in preview.detail


def test_a_record_publishing_no_rates_keeps_the_original_terms(tmp_path: Path) -> None:
    legacy = (
        '{"instances": {"id": 9, "ssh_host": "proxy", "ssh_port": 100, '
        '"start_date": 1787000000.0}}'
    )
    record_instance(areas(tmp_path)[0], 9)
    preview = instance_preview_for(
        scripted_client(
            ScriptedTransport(
                [HttpResponse(200, legacy), HttpResponse(200, UNBILLED_ANSWER)]
            )
        ),
        areas(tmp_path),
        9,
        NOW,
    )
    assert "(instance only; volume storage is charged separately)" in preview.detail
    assert "bandwidth at" not in preview.detail


def test_a_price_without_a_start_time_is_shown_without_an_estimate(
    tmp_path: Path,
) -> None:
    record_instance(areas(tmp_path)[1], 9)
    transport = ScriptedTransport([HttpResponse(200, NO_START_ANSWER)])
    preview = instance_preview_for(
        scripted_client(transport),
        areas(tmp_path),
        9,
        NOW,
    )
    assert "$0.300/hour" in preview.detail
    assert "so far" not in preview.detail
    assert len(transport.requests) == 1
