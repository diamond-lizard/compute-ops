#!/usr/bin/env python3
# Collect what one rental's startup reads report, and warn of a difference at once.
"""The first readable value of each field settles it; nothing is stored."""

import sys
from contextlib import suppress
from dataclasses import dataclass, replace
from io import BufferedWriter
from typing import TYPE_CHECKING, cast

from compute_ops.core.reported_terms import ReportedTerms
from compute_ops.core.terms_comparison import TermsComparison

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.state.terms import InstanceTerms, Quote
    from compute_ops.providers.base.identity import ResourceId


def warn_on_stderr(text: str) -> None:
    """Show a warning on standard error, whether or not progress is wanted.

    A closed or unwritable stream is ignored: a lost warning must not fail a
    rental. The line bypasses the stream's buffer, because bytes left there by a
    failed write would make the interpreter exit with its own error status. A
    write cut short loses its rest; the final result repeats the difference.
    """
    stream = sys.stderr
    if stream is None:
        return
    line = f"{text}\n"
    with suppress(OSError, ValueError):
        stream.flush()
        binary = getattr(stream, "buffer", None)
        if isinstance(binary, BufferedWriter):
            binary.raw.write(line.encode())
        else:
            stream.write(line)
            stream.flush()


@dataclass(slots=True)
class TermsCheck:
    """The comparison of one new instance, filled in as its reads arrive."""

    comparison: TermsComparison
    warn: Callable[[str], None]

    def __call__(self, reported: ReportedTerms) -> None:
        """Settle what was still unknown and warn of each new difference."""
        before = self.comparison
        held = before.reported
        settled = ReportedTerms(
            reported.hourly if held.hourly is None else held.hourly,
            reported.disk_gb if held.disk_gb is None else held.disk_gb,
        )
        self.comparison = after = replace(before, reported=settled)
        known = before.differences()
        for found in [x for x in after.differences() if x not in known]:
            self.warn(after.warning(found, destroyable=True))


def terms_check(
    accepted: Quote, instance: ResourceId, command: str, warn: Callable[[str], None]
) -> TermsCheck:
    """Start the check of a created instance against its attempt's accepted quote."""
    terms = cast("InstanceTerms", accepted.terms)  # an instance attempt's quote
    start = TermsComparison(
        instance=instance,
        command=command,
        currency=accepted.currency,
        hourly=terms.hourly_rate,
        disk_gb=terms.disk_gb,
    )
    return TermsCheck(start, warn)
