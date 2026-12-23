"""Configuration errors and individual read-only checks remain independent."""

import json
from contextlib import nullcontext
from typing import TYPE_CHECKING

import pytest
from fake_transport import ScriptedTransport, ok, refused
from ownership_wire import Owned, verifier
from setup_config_support import ENTRY, PUBLIC, configured, read_key

from compute_ops.core.check_results import (
    CONFIGURATION,
    CheckStatus,
)
from compute_ops.providers.vast.setup_check import run_checks
from compute_ops.providers.vast.setup_provider_probe import SetupServices

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    ("registration", "search_ok", "detail"),
    [
        ("present", True, "is registered"),
        ("missing", True, "key not registered"),
        ("denied", True, "could not be verified"),
        ("present", False, "is registered"),
    ],
)
def test_setup_keeps_viable_provider_checks(
    tmp_path: Path,
    registration: str,
    *,
    search_ok: bool,
    detail: str,
) -> None:
    rows = (
        [{"user_id": 42, "public_key": PUBLIC + " provider"}]
        if registration == "present"
        else []
    )
    keys = (
        refused(403, "scope", ENTRY)
        if registration == "denied"
        else ok(json.dumps(rows))
    )
    offers = ok('{"offers":[]}') if search_ok else refused(403, "scope", ENTRY)
    transport = Owned(ScriptedTransport([offers, keys]))
    services = SetupServices(read_key, lambda: nullcontext(transport), verifier())
    reply = run_checks({}, selected=configured(tmp_path), services=services)
    report = {result.name: result for result in reply}
    assert report[CONFIGURATION].status is CheckStatus.FAILED
    assert "gpu_count" in report[CONFIGURATION].detail
    assert report["vast account owner"].status is CheckStatus.OK
    assert report["vast instance search"].status is (
        CheckStatus.OK if search_ok else CheckStatus.FAILED
    )
    assert report["vast SSH key registration"].status is (
        CheckStatus.OK if registration == "present" else CheckStatus.FAILED
    )
    assert detail in report["vast SSH key registration"].detail
    assert ENTRY not in repr(reply)
    assert [
        (request.method, request.url.rsplit("/api/", 1)[1])
        for request in transport.requests
    ] == [
        ("GET", "v0/users/current/"),
        ("GET", "v0/auth/apikeys/"),
        ("POST", "v0/bundles/"),
        ("GET", "v0/users/current/"),
        ("GET", "v0/ssh/"),
    ]
