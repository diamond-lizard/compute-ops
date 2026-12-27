#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_readiness_failure_reasons.py
"""A failed login says why, in ssh's words, without endpoint, key or raw bytes."""

import pytest
from fake_ssh import ScriptedSsh, target
from fake_waiting import FakeClock, instant_waiting
from readiness_support import access_to, account
from unheeded_support import unheeded

from compute_ops.core.command_runner import CommandResult
from compute_ops.core.rent_delivery_reasons import reason
from compute_ops.core.ssh_diagnosis import diagnose
from compute_ops.core.ssh_errors import SshError
from compute_ops.core.ssh_wording import shown_detail
from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.providers.vast.readiness import wait_until_ready

NOTICE = (
    "Warning: Permanently added '[ssh5.vast.ai]:10600' (ED25519) "
    "to the list of known hosts.\r\n"
)
RULE = "@" * 59 + "\r\n"
FAILED = "the instance did not become ready"


def said_after(stderr: str, timeout: float) -> str:
    """Return the reason shown for a login which always says ``stderr``."""
    ssh = ScriptedSsh([diagnose(CommandResult(255, "", stderr))])
    waiting = instant_waiting(FakeClock(), timeout)
    with pytest.raises(SshError) as raised:
        wait_until_ready(
            account("running", answers=70), access_to(ssh), waiting, unheeded
        )
    return reason(raised.value)


@pytest.mark.parametrize(
    ("stderr", "timeout", "expected"),
    [
        (
            NOTICE + "root@ssh5.vast.ai: Permission denied (publickey).\r\n",
            1200.0,
            (
                f"SshAuthenticationError: {FAILED}; the configured SSH key was "
                "refused; ssh said: root@<host>: Permission denied (publickey)."
            ),
        ),
        (
            (
                f"{RULE}@ WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED! @\r\n{RULE}"
                "Host key for [ssh5.vast.ai]:10600 has changed.\r\n"
            ),
            600.0,
            (
                f"HostKeyChangedError: {FAILED}; the host key is not the recorded one; "
                "ssh said: WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!"
            ),
        ),
        (
            NOTICE + "ssh: connect to host ssh5.vast.ai port 10600: "
            "Connection refused\r\n",
            30.0,
            (
                f"InstanceNeverReadyError: {FAILED}; last seen: ssh: connect to host "
                "<host> port <port>: Connection refused"
            ),
        ),
        (
            "Connection closed by 203.0.113.9 port 4022\r\n" + NOTICE,
            30.0,
            (
                f"InstanceNeverReadyError: {FAILED}; last seen: Connection closed by "
                "<address> port <port>"
            ),
        ),
    ],
    ids=["refused", "changed", "never-ready", "resolved-address"],
)
def test_each_failed_login_names_its_cause(
    stderr: str, timeout: float, expected: str
) -> None:
    assert said_after(stderr, timeout) == expected


def test_what_a_server_says_is_escaped_bounded_and_stripped_of_names() -> None:
    hostile = "\x1b[2J\x07 /home/operator/.ssh/vast-ai SSH5.vast.ai 2001:db8::7 "
    shown = shown_detail(hostile + "x" * 500, target())
    assert shown.startswith("\\x1b[2J\\x07 <key> <host> <address> xxx")
    assert shown.isprintable()
    assert (len(shown), shown[-3:]) == (203, "...")


def test_other_failures_show_only_their_class() -> None:
    error = UnverifiedPinError("ssh5.vast.ai and more")
    assert reason(error) == f"UnverifiedPinError: {FAILED}"
