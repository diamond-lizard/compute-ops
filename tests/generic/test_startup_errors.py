#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_startup_errors.py
"""A reported startup failure is shown escaped and without addresses."""

from compute_ops.core.startup_errors import InstanceStartupFailedError
from compute_ops.providers.base.identity import ResourceId

ONE = ResourceId("vast", "4242")


def test_what_is_shown_is_escaped_and_names_no_address() -> None:
    said = "error \x1b[2J\n dial 203.0.113.9 port 4022 at 2001:db8::7"
    assert InstanceStartupFailedError(ONE, "exited", said).cause == (
        "; the provider reports that startup failed (status exited: error "
        "\\x1b[2J\\n dial <address> port <port> at <address>); "
        "try an offer on another machine"
    )


def test_a_port_directly_after_a_replaced_address_is_replaced_too() -> None:
    said = "dial 203.0.113.9:443, [2001:db8::7]:22 from host.example:443"
    assert InstanceStartupFailedError(ONE, "exited", said).cause.split(": ", 1)[1] == (
        "dial <address>:<port>, [<address>]:<port> from host.example:443); "
        "try an offer on another machine"
    )


def test_a_long_message_is_cut_short() -> None:
    cause = InstanceStartupFailedError(ONE, "exited", "x" * 500).cause
    assert "(status exited: " + "x" * 200 + "...)" in cause


def test_an_absent_status_is_said_to_be_so() -> None:
    error = InstanceStartupFailedError(ONE, "", "error")
    assert "status not given: error" in str(error)
