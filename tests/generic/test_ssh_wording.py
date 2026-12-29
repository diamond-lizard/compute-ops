#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_ssh_wording.py
"""Addresses are removed and times are not; banners and stray bytes do no harm."""

import subprocess
import sys
from pathlib import Path

from fake_ssh import target

from compute_ops.core.command_runner import CommandResult, run_command
from compute_ops.core.ssh_diagnosis import diagnose
from compute_ops.core.ssh_transport import Reachability
from compute_ops.core.ssh_wording import shown_detail

SOURCE = Path(__file__).resolve().parents[2] / "src"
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


# In the C locale with UTF-8 mode off, the interpreter's own encoding is ASCII.
C_LOCALE = """
import locale, sys
sys.path.insert(0, sys.argv[1])
from compute_ops.core.command_runner import run_command
program = "import sys; sys.stdout.buffer.write(bytes((0xc3, 0xa9, 0x20, 0xff)))"
done = run_command([sys.executable, "-I", "-B", "-c", program])
print(locale.getencoding() != "UTF-8", ascii(done.stdout))
"""


def test_output_is_read_as_utf_8_whatever_the_locale() -> None:
    command = [sys.executable, "-I", "-B", "-X", "utf8=0", "-c", C_LOCALE, str(SOURCE)]
    done = subprocess.run(  # noqa: S603
        command, env={"LC_ALL": "C"}, capture_output=True, text=True, check=True
    )
    assert done.stdout == "True '\\xe9 \\ufffd'\n"
