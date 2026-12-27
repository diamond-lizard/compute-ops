#!/usr/bin/env python3
# Imported by the readiness checks: ssh's own words, made fit to show.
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


def shown_detail(said: str, target: SshTarget) -> str:
    """Return one bounded, printable line without the endpoint or key path.

    Addresses and ``port N`` go too, since ssh may name the address a host
    resolved to. Replacing comes before shortening, so no part of a name is left.
    """
    text = said.replace(str(target.private_key_path), "<key>")
    host = rf"(?<![\w.-]){re.escape(target.host)}(?![\w-])"
    text = re.sub(host, "<host>", text, flags=re.IGNORECASE)
    text = re.sub(r"\bport \d+", "port <port>", text)
    text = re.sub(rf":{target.port}(?!\d)", ":<port>", text)
    text = re.sub(IPV6, "<address>", re.sub(IPV4, "<address>", text))
    safe = line_safe(text)
    return safe if len(safe) <= LONGEST else f"{safe[:LONGEST]}..."
