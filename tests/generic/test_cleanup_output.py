#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_cleanup_output.py
"""A closed or broken output must neither stop cleanup nor lose a result."""

import io
from dataclasses import replace
from errno import EPIPE
from typing import TYPE_CHECKING

import pytest
from local_failure_support import Raising, delivered
from readiness_fakes import World
from rent_delivery_support import Site, plan_of, ports_of
from test_rent_delivery import deleter

from compute_ops.core.progress import waiting_progress
from compute_ops.core.progress_preference import ProgressPreference
from compute_ops.core.rent_delivery_types import Status

if TYPE_CHECKING:
    from pathlib import Path


class Broken(io.StringIO):
    """A terminal whose other end has gone."""

    def isatty(self) -> bool:
        """Claim to be watched, so that a bar is drawn."""
        return True

    def write(self, _: str) -> int:
        """Fail every write."""
        raise BrokenPipeError(EPIPE, "Broken pipe")


def closed() -> io.StringIO:
    """Return a stream which was already closed."""
    stream = io.StringIO()
    stream.close()
    return stream


@pytest.mark.parametrize("stream", [closed, Broken])
def test_progress_never_fails_and_never_hides_the_body_error(
    stream: type[io.StringIO],
) -> None:
    shown = ProgressPreference(stream=stream())

    def body() -> None:
        with waiting_progress("waiting", shown, 5) as advance:
            advance(1)
            message = "body"
            raise OSError(message)

    with pytest.raises(OSError, match="body"):
        body()


@pytest.mark.parametrize("stream", [closed, Broken])
def test_the_wait_after_an_acknowledged_delete_completes_the_cleanup(
    tmp_path: Path, stream: type[io.StringIO]
) -> None:
    port, ssh = deleter(), Raising(OSError("no ssh"), at="ssh")
    site = Site(parent=tmp_path, port=port, world=World(fake=ssh))
    ports = ports_of(site)
    shown = ProgressPreference(stream=stream())
    ports = replace(ports, waiting=replace(ports.waiting, progress=shown))
    done = delivered(site, plan_of(site), ports)
    assert done.status is Status.FAILED
    assert port.sends == [("instance", "4242"), ("volume", "0011")]
    assert "cleanup failed" not in done.detail
