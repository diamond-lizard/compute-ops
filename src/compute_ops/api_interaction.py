#!/usr/bin/env python3
# Import compute_ops.api_interaction for consent, askers, prompts and streams.
"""Public types through which a caller is asked and told things.

Consent to spend (``Askers.consent``), acknowledgement of outstanding charges
(``Askers.charges``) and the retry-or-quit choice (``Askers.retry``) are three
separate questions. No answer stands in for another, and advance consent never
answers the last two. Streams default to the process terminal for input and to
standard error for output; with nobody to ask, the operation refuses.

A restoration asks through ``RestoreAnswers``; its ``confirm`` must return
exactly ``True`` to each question it accepts.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.confirmation import Asker, Confirmation
from compute_ops.core.progress_preference import ProgressPreference
from compute_ops.core.recovery.install_prompts import (
    AccountPrompt,
    ProgressPrompt,
    Prompter,
    RestorePrompt,
    UncertaintyPrompt,
)
from compute_ops.core.rent_types import Askers
from compute_ops.core.retry_quit_choice import Terminal
from compute_ops.core.waiting import Waiting

if TYPE_CHECKING:
    from compute_ops.core.recovery.assess_ports import FindingsPrompter
    from compute_ops.core.state.pin_files import Reader


@dataclass(frozen=True, slots=True)
class RestoreAnswers:
    """Who decides the installation and the findings, and how pins are read."""

    confirm: Prompter
    findings: FindingsPrompter
    pins: Reader


__all__ = [
    "AccountPrompt",
    "Asker",
    "Askers",
    "Confirmation",
    "ProgressPreference",
    "ProgressPrompt",
    "Prompter",
    "RestoreAnswers",
    "RestorePrompt",
    "Terminal",
    "UncertaintyPrompt",
    "Waiting",
]
