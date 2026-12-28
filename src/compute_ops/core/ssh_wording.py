#!/usr/bin/env python3
# Imported by readiness reporting: outside words, made fit to show.
"""Reports name no endpoint or key, and what a server says is not trusted."""

import re
from typing import TYPE_CHECKING, Final

from compute_ops.core.reports.report_text import line_safe

if TYPE_CHECKING:
    from compute_ops.providers.base.ssh_target import SshTarget

LONGEST: Final = 200
IPV4: Final = r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?!\w)"
_HEX: Final = r"[0-9A-Fa-f]{1,4}"
_GROUPS: Final = rf"(?:{_HEX}(?::{_HEX}){{0,6}})?"
# Eight groups, or a "::" shortening; a time such as 12:34:56 is neither.
IPV6: Final = (
    rf"(?<![\w:])(?:(?:{_HEX}:){{7}}{_HEX}|{_GROUPS}::{_GROUPS})(?:%\w+)?(?!\w|:\w)"
)


def bounded_line(said: str) -> str:
    """Return one printable line, cut after ``LONGEST`` characters with a mark."""
    safe = line_safe(said)
    return safe if len(safe) <= LONGEST else f"{safe[:LONGEST]}..."


def shown_line(said: str) -> str:
    """Return one bounded, printable line without addresses and port numbers.

    Replaced: IP addresses, the number in ``port N`` and a port written directly
    after a replaced address. Host names are not detected. Replacing comes before
    shortening, so no part of a name is left.
    """
    text = re.sub(r"\bport \d+", "port <port>", said)
    text = re.sub(IPV6, "<address>", re.sub(IPV4, "<address>", text))
    return bounded_line(re.sub(r"(<address>\]?):\d+", r"\1:<port>", text))


def shown_detail(said: str, target: SshTarget) -> str:
    """Return one bounded, printable line without the endpoint or key path.

    Addresses and ports go too, as ``shown_line`` says, since ssh may name the
    address a host resolved to.
    """
    text = said.replace(str(target.private_key_path), "<key>")
    host = rf"(?<![\w.-]){re.escape(target.host)}(?![\w-])"
    text = re.sub(host, "<host>", text, flags=re.IGNORECASE)
    text = re.sub(rf":{target.port}(?!\d)", ":<port>", text)
    return shown_line(text)
