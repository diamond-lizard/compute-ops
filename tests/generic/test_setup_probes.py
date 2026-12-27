#!/usr/bin/env python3
# Check that a setup problem stays scoped and read-only checks still continue.
"""Exercise the setup boundary with independent neutral provider observations."""

from contextlib import nullcontext
from typing import TYPE_CHECKING

import pytest
from setup_market_fake import PUBLIC_KEY, SetupMarket

from compute_ops.config.read_access import ReadAccess
from compute_ops.config.setup_inputs import SetupInputs
from compute_ops.core.check_results import CheckStatus
from compute_ops.core.config_schema import RetryConfig
from compute_ops.core.setup import SetupDependencies, run_setup

if TYPE_CHECKING:
    from pathlib import Path


_ACCESS = ReadAccess(RetryConfig(1, 1, 1), "synthetic-entry")


def test_scope_failures_do_not_hide_an_independent_provider(tmp_path: Path) -> None:
    reads: list[str] = []
    bad = SetupMarket("bad", "other", reads, unavailable=True)
    good = SetupMarket("good", "good", reads)
    providers = ("held", "bad", "good")
    accesses = {"bad": _ACCESS, "good": _ACCESS}
    config = SetupInputs(providers, tmp_path / "key", tmp_path, accesses, ())
    services = SetupDependencies(
        lambda _: PUBLIC_KEY + " local",
        {
            "held": lambda _: nullcontext(SetupMarket("held", "held", reads)),
            "bad": lambda _: nullcontext(bad),
            "good": lambda _: nullcontext(good),
        },
    )
    results = run_setup(config, services, command="compute-ops setup-check")
    report = {result.name: result.status for result in results}
    assert report["held credentials"] is CheckStatus.NOT_ATTEMPTED
    assert (
        report["bad account owner"]
        is report["bad instance search"]
        is CheckStatus.FAILED
    )
    assert report["bad SSH key registration"] is CheckStatus.OK
    assert "different provider" in next(
        item.detail for item in results if item.name == "bad account owner"
    )
    assert all(
        report[f"good {name}"] is CheckStatus.OK
        for name in ("account owner", "instance search", "SSH key registration")
    )
    assert reads == [
        "bad:owner",
        "bad:search",
        "bad:keys",
        "good:owner",
        "good:search",
        "good:keys",
    ]
    assert "private-marker" not in repr(results)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("contents", [None, "malformed-key"])
def test_unusable_local_key_does_not_hide_marketplace(
    tmp_path: Path, contents: str | None
) -> None:
    reads: list[str] = []
    market = SetupMarket("good", "good", reads)
    key_path = tmp_path / "key.pub"
    if contents is not None:
        key_path.write_text(contents, encoding="utf-8")
    config = SetupInputs(("good",), key_path, tmp_path, {"good": _ACCESS}, ())
    services = SetupDependencies(
        lambda path: path.read_text(encoding="utf-8"),
        {
            "good": lambda _: nullcontext(market),
        },
    )
    report = {
        item.name: item.status
        for item in run_setup(config, services, command="setup-check")
    }
    assert "state directory" not in report
    assert report["SSH private key"] is CheckStatus.FAILED
    assert report["good SSH key registration"] is CheckStatus.NOT_ATTEMPTED
    assert reads == ["good:owner", "good:search"]
