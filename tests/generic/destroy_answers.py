#!/usr/bin/env python3
# Script the provider's answers to destruction, lookup and listing calls.
"""Each answer is what vast.ai sends in that situation, and nothing else."""

from typing import TYPE_CHECKING

from fake_transport import ok, refused

if TYPE_CHECKING:
    from compute_ops.providers.vast.http_types import HttpRequest

NOW = 1_787_007_200.0
LIVE = ok('{"instances": {"id": 9, "ssh_host": "proxy", "ssh_port": 100}}')
GONE = ok('{"instances": null}')
LISTED = ok('{"volumes": [{"id": 11, "machine_id": 20}]}')
UNLISTED = ok('{"volumes": []}')
LISTING = ok(
    '{"instances": [{"id": 9, "label": "x"}], "total_instances": 1, "next_token": null}'
)
EMPTY = ok('{"instances": [], "total_instances": 0, "next_token": null}')
DELETED = ok()
MISSING = refused(404, "not_found", "no such resource")
BUSY = refused(400, "in_use", "the volume is attached to an instance")


def deletes(requests: list[HttpRequest]) -> list[str]:
    """Return the path of every DELETE sent, in order."""
    return [
        item.url.split("vast.ai")[-1] for item in requests if item.method == "DELETE"
    ]
