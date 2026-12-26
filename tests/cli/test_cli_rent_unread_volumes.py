#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_rent_unread_volumes.py
"""A volume listing that cannot be read does not stop an instance-only rental."""

from typing import TYPE_CHECKING
from urllib.parse import urlsplit

import pytest
from cli_rent_support import Machine
from fake_transport import refused
from vast_rental_wire_support import answer

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.vast.http_types import HttpResponse

UNREAD = {
    "malformed": answer({"volumes": "unreadable"}),
    "403": refused(403, "forbidden", "denied"),
}


@pytest.mark.parametrize("reply", UNREAD.values(), ids=UNREAD)
def test_an_unreadable_volume_list_does_not_stop_the_rental(
    tmp_path: Path, reply: HttpResponse
) -> None:
    machine = Machine(tmp_path)
    machine.wire.volumes = reply
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 0, done.stderr
    sent = [urlsplit(item.url).path for item in machine.wire.requests]
    assert "/api/v0/volumes/" in sent
    assert machine.creates() == 1
