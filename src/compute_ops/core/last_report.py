#!/usr/bin/env python3
# Imported by the startup errors: what was last learned of a starting instance.
"""The text is as the provider sent it: mask it before it is shown or stored."""

from dataclasses import dataclass, field
from typing import Final


@dataclass(frozen=True, slots=True)
class LastReport:
    """The last status and message read; both empty where nothing was reported.

    ``login_refused`` says that the last login attempt made was refused. The two
    texts are left out of the repr, which a result may show.
    """

    status: str = field(default="", repr=False)
    message: str = field(default="", repr=False)
    login_refused: bool = False

    def words(self) -> str:
        """Join both into one unmasked text, empty where nothing was reported."""
        if not self.status and not self.message:
            return ""
        head = f"status {self.status or 'not given'}"
        return f"{head}: {self.message}" if self.message else head


NOTHING_SAID: Final = LastReport()
