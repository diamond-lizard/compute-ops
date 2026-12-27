#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_ssh_wording.py
"""Addresses are removed and times are not; banners and stray bytes do no harm."""

import sys

from fake_ssh import target

from compute_ops.core.command_runner import CommandResult, run_command
from compute_ops.core.ssh_diagnosis import diagnose
from compute_ops.core.ssh_transport import Reachability
from compute_ops.core.ssh_wording import shown_detail

STRAY = (
    "import sys; sys.stderr.buffer.write(b'\\xff banner\\n'); "
    "sys.stdout.buffer.write(b'ok \\xfe'); sys.exit(255)"
)


def test_addresses_are_removed_and_a_time_is_left_alone() -> None:
    said = (
        "at 12:34:56 from 2001:db8::7 and 2001:db8:0:0:0:0:0:1, "
        "fe80::1%eth0: closed by ::1"
    )
    assert shown_detail(said, target()) == (
        "at 12:34:56 from <address> and <address>, <address>: closed by <address>"
    )


def test_a_banner_before_the_refusal_is_not_taken_for_the_cause() -> None:
    said = (
        "Unauthorised use is prosecuted.\r\n"
        "root@ssh5.vast.ai: Permission denied (publickey).\r\n"
    )
    found = diagnose(CommandResult(255, "", said))
    assert found.outcome is Reachability.REFUSED
    assert found.detail == "root@ssh5.vast.ai: Permission denied (publickey)."


def test_output_which_is_not_text_is_replaced_and_never_raises() -> None:
    done = run_command([sys.executable, "-I", "-B", "-c", STRAY])
    assert done.status == 255
    assert done.stderr.endswith(" banner\n")
    assert done.stdout.startswith("ok ")
    assert not (done.stderr + done.stdout).isascii()
