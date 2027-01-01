#!/usr/bin/env python3
# Check recording refuses an instance the installation has no record of.
"""Whatever label the provider lists for it, nothing is asked or recorded."""

from typing import TYPE_CHECKING

from adoption_fixtures import Operator
from record_host_key_fixtures import bare
from record_host_key_support import refuses

from compute_ops.core.host_key_record_types import RecordRequest
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from pathlib import Path

OTHER = (
    '{"instances": {"id": 10, "ssh_host": "proxy", "ssh_port": 100, "label": "other"}}'
)


def test_an_unrecorded_instance_is_refused_without_a_question(tmp_path: Path) -> None:
    this, operator = bare(tmp_path, replies=(OTHER,)), Operator()
    request = RecordRequest(ResourceId("vast", "10"), "SHA256:first")
    refuses(this, "No recorded instance with a pin slot", operator, request)
    assert (operator.asked, operator.shown.getvalue()) == (0, "")
    assert (len(this.transport.requests), this.observer.calls) == (1, [])
