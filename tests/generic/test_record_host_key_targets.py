#!/usr/bin/env python3
# Refuse to record a key where the provider record names no endpoint.
"""The provider is scripted; state, slot file and writer are real."""

from typing import TYPE_CHECKING

import pytest
from adoption_fixtures import Operator
from host_key_state import recovering
from record_host_key_fixtures import bare
from record_host_key_support import refuses, want

from compute_ops.core.unverified_pin import UnverifiedPinError

if TYPE_CHECKING:
    from pathlib import Path

NO_ENDPOINT = '{"instances": {"id": 9}}'


@pytest.mark.parametrize("restored", [False, True])
def test_an_instance_without_an_endpoint_is_refused_unasked(
    tmp_path: Path, *, restored: bool
) -> None:
    this, operator = bare(tmp_path, replies=(NO_ENDPOINT,)), Operator()
    if restored:
        recovering(this.root, this.account)
    refuses(this, "not an exact one", operator, want(this), UnverifiedPinError)
    assert (operator.asked, this.observer.calls) == (0, [])
