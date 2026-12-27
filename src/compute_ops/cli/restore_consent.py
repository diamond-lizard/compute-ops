#!/usr/bin/env python3
# Imported by compute_ops.cli.restore_run to put each question at a terminal.
"""Show exactly what a question covers; there is no advance consent."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from compute_ops.cli.restore_preview_text import (
    account_lines,
    gap_lines,
    progress_lines,
    scope_lines,
)
from compute_ops.cli.restore_recovery_text import command_lines, finding_lines
from compute_ops.core.confirmation import AFFIRMATIVE, PROMPT, is_interactive, show
from compute_ops.core.reports.report_text import line_safe

if TYPE_CHECKING:
    from compute_ops.api_interaction import (
        AccountPrompt,
        ProgressPrompt,
        RestorePrompt,
        UncertaintyPrompt,
    )
    from compute_ops.cli.shown_storage import ShownStorage
    from compute_ops.core.confirmation import Confirmation
    from compute_ops.maintenance import FindingsPrompt

_SYNC = (
    "If you answer yes, this program will sync to disk any unwritten changes in the",
    "state directory and in each directory above it, up to and including the",
    "storage named above, to help the restored records survive a crash.",
)


@dataclass(slots=True)
class TerminalAnswers:
    """Answer restoration questions; ``unasked`` records that nobody could be."""

    confirmation: Confirmation
    unasked: bool = False

    def _ask(self, lines: list[str]) -> bool | None:
        show("\n".join(map(line_safe, lines)), self.confirmation.output)
        if not is_interactive(self.confirmation.input_stream):
            self.unasked = True
            return None
        try:
            reply = self.confirmation.ask(PROMPT)
        except EOFError:
            return None
        return reply.strip().lower() in AFFIRMATIVE

    def uncertainty(self, prompt: UncertaintyPrompt) -> bool | None:
        """Ask about outgoing state that could not be read."""
        return self._ask([*gap_lines(prompt.preview.uncertainty), prompt.message])

    def account_change(self, prompt: AccountPrompt) -> bool | None:
        """Ask about leaving the outgoing account."""
        return self._ask([*account_lines(prompt.preview), prompt.message])

    def progress_loss(self, prompt: ProgressPrompt) -> bool | None:
        """Ask about discarding an incomplete recovery."""
        return self._ask([*progress_lines(prompt.preview), prompt.message])

    def findings(self, prompt: FindingsPrompt) -> bool | None:
        """Ask to complete recovery despite exactly these findings."""
        limit = prompt.recovery.inspection_gap
        noted = [] if limit is None else [f"Outgoing state was not fully read: {limit}"]
        shown = [*finding_lines(prompt.findings), *noted]
        commands = command_lines(prompt.forget_commands)
        return self._ask([*shown, *commands, prompt.message])


@dataclass(slots=True)
class InstallAnswers(TerminalAnswers):
    """Also answer the installation question, which shows ``storage``."""

    storage: ShownStorage = field(kw_only=True)

    def restore(self, prompt: RestorePrompt) -> bool | None:
        """Ask the one installation question, then hold the location to it."""
        scope = [*scope_lines(prompt.preview), prompt.message]
        shown = [*self.storage.linked(), "", *self.storage.notice(), "", *_SYNC]
        agreed = self._ask([*scope, *shown])
        if agreed:
            self.storage.require_unchanged()
        return agreed
