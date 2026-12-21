#!/usr/bin/env python3
# Script the decisions and the account read of end-to-end restoration tests.
"""Only the answers and the provider read are scripted; state is always real."""

import itertools
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from state_support import ACCOUNT

from compute_ops.core.recovery.install_kinds import Decision
from compute_ops.core.state.layout_entries import WRITER
from compute_ops.core.state.locks import writer
from compute_ops.providers.base.verified_account import VerifiedAccount

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.recovery.install_disclosure import InstallPreview
    from compute_ops.core.recovery.install_prompts import (
        AccountPrompt,
        ProgressPrompt,
        RestorePrompt,
        UncertaintyPrompt,
    )
    from compute_ops.providers.base.provider_failures import ProviderFailure

YES: Final = dict.fromkeys(Decision, True)
OTHER: Final = VerifiedAccount("vast", "0002:other", ACCOUNT.verified_at)
type Reply = VerifiedAccount | ProviderFailure | None


def require_free(root: Path) -> None:
    """Fail unless the writer can be taken: no prompt may run under it."""
    if (root / WRITER).exists():
        with writer(root):
            return


@dataclass(slots=True)
class Script:
    """Answer each decision, run an optional hook inside it, and prove no writer."""

    root: Path
    answers: dict[Decision, bool | None] = field(default_factory=lambda: dict(YES))
    hooks: dict[Decision, Callable[[], None]] = field(default_factory=dict)
    asked: list[Decision] = field(default_factory=list)
    previews: list[InstallPreview] = field(default_factory=list)

    def _ask(self, decision: Decision, preview: InstallPreview) -> bool | None:
        self.asked.append(decision)
        self.previews.append(preview)
        require_free(self.root)
        if decision in self.hooks:
            self.hooks[decision]()
        return self.answers[decision]

    def restore(self, prompt: RestorePrompt) -> bool | None:
        """Answer the final installation question."""
        return self._ask(Decision.RESTORE, prompt.preview)

    def uncertainty(self, prompt: UncertaintyPrompt) -> bool | None:
        """Answer the unknown-exposure acknowledgement."""
        return self._ask(Decision.UNCERTAINTY, prompt.preview)

    def account_change(self, prompt: AccountPrompt) -> bool | None:
        """Answer the account transition question."""
        return self._ask(Decision.ACCOUNT_CHANGE, prompt.preview)

    def progress_loss(self, prompt: ProgressPrompt) -> bool | None:
        """Answer the lost recovery progress question."""
        return self._ask(Decision.PROGRESS_LOSS, prompt.preview)


@dataclass(slots=True)
class Accounts:
    """Return scripted identity reads, repeating the last, and count the calls."""

    replies: list[Reply] = field(default_factory=list)
    calls: list[tuple[str, str]] = field(default_factory=list)

    def verify(self, provider: str, expected: str) -> Reply:
        """Record the read; an unscripted call is a test failure."""
        self.calls.append((provider, expected))
        if not self.replies:
            message = "No incoming account read was expected"
            raise AssertionError(message)
        return self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]


def clock(start: int = 1000) -> Callable[[], int]:
    """Return an integer clock that advances by one on every reading."""
    ticks = itertools.count(start)
    return lambda: next(ticks)
