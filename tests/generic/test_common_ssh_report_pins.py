"""Unsafe endpoints give no connection, and quoted hints stay one shell word."""

import shlex
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from common_ssh_report_support import ENDPOINT, connection, info, unrecorded
from pin_support import never
from retrieval_support import KEY_PATH, pinned

from compute_ops.core.reports.report_connection import connect
from compute_ops.core.tool_identity import ToolIdentity
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.provider_inventory import SshEndpoint

TOOL = ToolIdentity(
    name="t",
    label_prefix="t",
    config_dir_name="t",
    state_dir_name="t",
    command_name="my tool",
)


@pytest.mark.parametrize(
    "endpoint",
    [
        replace(ENDPOINT, user="-oProxyCommand=x"),
        replace(ENDPOINT, user="Root"),
        replace(ENDPOINT, host="bad host"),
    ],
)
def test_an_endpoint_strict_ssh_cannot_spell_gives_no_connection(
    tmp_path: Path, endpoint: SshEndpoint
) -> None:
    held = pinned(tmp_path)
    row = info(held.identity, endpoint)
    assert connect(row, KEY_PATH, replace(held.lookup, reader=never), TOOL) is None


def test_no_endpoint_gives_no_connection(tmp_path: Path) -> None:
    assert connection(pinned(tmp_path), None) is None


def test_the_record_hint_quotes_the_tool_and_an_opaque_identifier(
    tmp_path: Path,
) -> None:
    held = pinned(tmp_path, "none")
    ref = ResourceId("vast", "9; rm -rf $HOME")
    row = info(ref)
    found = unrecorded(connect(row, KEY_PATH, held.lookup, TOOL))
    words = shlex.split(found.record_command or "")
    assert words == ["my tool", "record-host-key", "vast:9; rm -rf $HOME"]
