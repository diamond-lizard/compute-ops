#!/usr/bin/env python3
# Give the interactive answer to a host-key replacement, optionally acting first.
"""The action runs while the answer is pending, as another process could."""

import io
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from compute_ops.core.confirmation import Confirmation

if TYPE_CHECKING:
    from collections.abc import Callable


class Tty(io.StringIO):
    """An input stream that claims to be a terminal."""

    def isatty(self) -> bool:
        """Report an interactive answer."""
        return True


@dataclass(slots=True)
class Approval:
    """One answer, the questions it was asked and everything shown with them."""

    answer: str = "yes"
    during: Callable[[], None] | None = None
    prompts: list[str] = field(default_factory=list)
    shown: io.StringIO = field(default_factory=io.StringIO)

    def ask(self, prompt: str) -> str:
        """Record the question, run the side effect and answer."""
        self.prompts.append(prompt)
        if self.during is not None:
            self.during()
        return self.answer

    def confirmation(self) -> Confirmation:
        """Build the confirmation this answer stands behind."""
        return Confirmation(ask=self.ask, output=self.shown, input_stream=Tty())
