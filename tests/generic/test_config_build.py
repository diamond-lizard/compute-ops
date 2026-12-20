"""Configuration errors and individual read-only checks remain independent."""

import json
from base64 import b64encode
from contextlib import nullcontext
from typing import TYPE_CHECKING

import pytest
from fake_transport import ScriptedTransport, ok, refused
from yaml import safe_dump

from compute_ops.config.generation import generate_config
from compute_ops.config.yaml_input import read_config_file
from compute_ops.core.check_results import (
    CONFIGURATION,
    CheckStatus,
)
from compute_ops.providers.vast.setup_check import run_checks
from compute_ops.providers.vast.setup_provider_probe import SetupServices

if TYPE_CHECKING:
    from pathlib import Path


_PUBLIC_BLOB = b"\0\0\0\x0bssh-ed25519\0\0\0\x20" + b"a" * 32
_PUBLIC = "ssh-ed25519 " + b64encode(_PUBLIC_BLOB).decode("ascii")
_ENTRY = "private-reference"


def _configured(tmp_path: Path) -> Path:
    path = generate_config({}, home=tmp_path, selected=tmp_path / "setup.yml")
    private = tmp_path / "key"
    private.write_bytes(b"not a real key: synthetic test material")
    private.with_suffix(".pub").write_text(_PUBLIC + " local", encoding="utf-8")
    config = dict(read_config_file(path))
    config.update(
        ssh_private_key_path=str(private),
        providers={"vast": {"api_key_pass_entry": _ENTRY}},
    )
    path.write_text(safe_dump(config), encoding="utf-8")
    return path


def _key(entry: str) -> str:
    assert entry == _ENTRY
    return "injected-test-key"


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
        [{"user_id": 42, "key": _PUBLIC + " provider"}]
        if registration == "present"
        else []
    )
    keys = (
        refused(403, "scope", _ENTRY)
        if registration == "denied"
        else ok(json.dumps(rows))
    )
    offers = ok('{"offers":[]}') if search_ok else refused(403, "scope", _ENTRY)
    transport = ScriptedTransport([offers, ok('{"id":42}'), keys])
    services = SetupServices(_key, lambda: nullcontext(transport))
    reply = run_checks({}, selected=_configured(tmp_path), services=services)
    report = {result.name: result for result in reply}
    assert report[CONFIGURATION].status is CheckStatus.FAILED
    assert "gpu_count" in report[CONFIGURATION].detail
    assert report["vast account owner"].status is CheckStatus.FAILED
    assert "not supported yet" in report["vast account owner"].detail
    assert report["vast instance search"].status is (
        CheckStatus.OK if search_ok else CheckStatus.FAILED
    )
    assert report["vast SSH key registration"].status is (
        CheckStatus.OK if registration == "present" else CheckStatus.FAILED
    )
    assert detail in report["vast SSH key registration"].detail
    assert _ENTRY not in repr(reply)
    assert [
        (request.method, request.url.rsplit("/api/", 1)[1])
        for request in transport.requests
    ] == [
        ("POST", "v0/bundles/"),
        ("GET", "v0/users/current/"),
        ("GET", "v0/ssh/"),
    ]
