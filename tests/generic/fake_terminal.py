"""A stream that claims somebody is at a terminal to answer a question.

Confirmation refuses to prompt when nothing is attached to standard input,
which is exactly right and exactly what a test run looks like --- so a test that
wants to exercise the asking has to say somebody is there.
"""

import io


class FakeTerminal(io.StringIO):
    """A stream that claims to be a terminal, and remembers what was written."""

    def isatty(self) -> bool:
        """Claim to be a terminal, so that asking is not suppressed."""
        return True
