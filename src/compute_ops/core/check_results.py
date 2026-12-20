"""The vocabulary of setup-check results, shared by every probe.

Each check is reported on its own terms rather than folded into one
verdict: which of three ways it came out, and a detail naming what an
operator should look at. Separating the vocabulary from the probes keeps
the reporting shape stable while checks differ underneath.
"""

from dataclasses import dataclass
from enum import Enum

CONFIGURATION = "configuration"
API_KEY = "vast.ai API key"
SSH_KEY = "SSH private key"
VAST_AI = "vast.ai"
KEY_REGISTRATION = "vast.ai user SSH key registration"


class CheckStatus(Enum):
    """One of the three ways any single check can come out."""

    OK = "ok"
    FAILED = "failed"
    NOT_ATTEMPTED = "not attempted"


@dataclass(frozen=True)
class CheckResult:
    """The outcome of one check, ready to be reported exactly as it is."""

    name: str
    status: CheckStatus
    detail: str


def passed(name: str, detail: str) -> CheckResult:
    """Return one check's passing report."""
    return CheckResult(name, CheckStatus.OK, detail)


def failed(name: str, detail: str) -> CheckResult:
    """Return one check's failing report."""
    return CheckResult(name, CheckStatus.FAILED, detail)


def not_attempted(name: str, reason: str) -> CheckResult:
    """Return a report for a check whose inputs were never available."""
    return CheckResult(name, CheckStatus.NOT_ATTEMPTED, reason)


def held_provider_checks(reason: str) -> list[CheckResult]:
    """Report all provider checks as held back when access is not available."""
    return [
        not_attempted(check, reason) for check in (API_KEY, VAST_AI, KEY_REGISTRATION)
    ]
