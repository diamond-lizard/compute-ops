#!/usr/bin/env python3
# Run: COMPUTE_OPS_LIVE_VAST=1 COMPUTE_OPS_LIVE_VAST_PASS_ENTRY=<entry>
# uv run pytest -m live
"""One read-only Vast instance search, checked for its mapping to a quote."""

import os
from typing import TYPE_CHECKING

import pytest

from compute_ops.core.config_schema import RetryConfig
from compute_ops.core.retry_recovery import Recovery
from compute_ops.core.search import InstanceQuery, search_instances
from compute_ops.providers.base.provider_filters import Requirement
from compute_ops.providers.base.provider_rates import PublishedRate
from compute_ops.providers.vast.credentials import read_api_key
from compute_ops.providers.vast.httpx_transport import open_transport
from compute_ops.providers.vast.marketplace import VastMarketplace
from compute_ops.providers.vast.vast_client import VastClient

if TYPE_CHECKING:
    from compute_ops.providers.base.provider_quotes import Quote
    from compute_ops.providers.vast.http_transport import HttpTransport
    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

OPT_IN = "COMPUTE_OPS_LIVE_VAST"
PASS_ENTRY = "COMPUTE_OPS_LIVE_VAST_PASS_ENTRY"
# A search only reads, although vast.ai takes its query in a POST body.
SEARCH = ("POST", "https://console.vast.ai/api/v0/bundles/")
NEED = Requirement(gpu_count=1, vram_per_gpu_gb=8, disk_gb=10)


class _SearchOnce:
    """Let one instance search through to the borrowed transport, nothing else."""

    def __init__(self, transport: HttpTransport) -> None:
        """Borrow the transport; nothing has been forwarded yet."""
        self._transport = transport
        self.sends = 0

    def send(self, request: HttpRequest) -> HttpResponse:
        """Refuse a repeat or any other method or URL before it is sent."""
        if self.sends or (request.method, request.url) != SEARCH:
            raise PermissionError
        self.sends += 1
        return self._transport.send(request)


def _unmapped(quote: Quote) -> list[str]:
    """Return the names of the quote fields not mapped, never their values."""
    checks = {
        "provider": quote.provider == "vast",
        "handle": quote.handle.isdecimal(),
        "gpu_model": bool(quote.gpu_model.strip()),
        "gpu_count": quote.gpu_count > 0,
        "vram_per_gpu_gb": quote.vram_per_gpu_gb > 0,
        "hourly_price": isinstance(quote.hourly_price, PublishedRate),
        "inbound_price": isinstance(quote.bandwidth.inbound, PublishedRate),
        "outbound_price": isinstance(quote.bandwidth.outbound, PublishedRate),
        "machine_id": type(quote.extras.get("vast", {}).get("machine_id")) is int,
    }
    return [name for name, mapped in checks.items() if not mapped]


def _findings(entry: str) -> list[str] | None:
    """Search once with the key at `entry`; return what is wrong, by name only.

    None means no offer came back. Pytest prints the arguments of failing
    frames, which here would include the key and the authorization header, so
    no ordinary exception may leave this function, not even as a cause.
    """
    try:
        key = read_api_key(entry)
        with open_transport() as transport:
            once = _SearchOnce(transport)
            retry = RetryConfig(0, 0, max_attempts=1)
            market = VastMarketplace(VastClient(once, key, Recovery(retry)))
            quotes = search_instances(market, InstanceQuery(NEED, limit=1))
        unmapped = [name for quote in quotes for name in _unmapped(quote)]
    except Exception as error:  # noqa: BLE001
        return [f"{type(error).__name__} (details withheld)"]
    if once.sends != 1:
        return ["send count"]
    return unmapped if quotes else None


@pytest.mark.live
def test_live_search_maps_to_a_quote(request: pytest.FixtureRequest) -> None:
    """Require both opt-ins before reading the key or opening a connection."""
    if request.config.getoption("markexpr") != "live" or os.environ.get(OPT_IN) != "1":
        pytest.skip(f"needs exactly -m live and {OPT_IN}=1")
    entry = os.environ.get(PASS_ENTRY)
    if not entry or entry.startswith("-"):
        pytest.fail(f"{PASS_ENTRY} must name a pass entry", pytrace=False)
    findings = _findings(entry)
    if findings is None:
        pytest.skip("the search returned no offer, so the mapping is unchecked")
    if findings:
        pytest.fail(f"live search: {', '.join(findings)}", pytrace=False)
