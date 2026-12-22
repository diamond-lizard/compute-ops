#!/usr/bin/env python3
# Imported by compute_ops.cli.restore_run before any state lock is taken.
"""Missing provider access is carried as evidence; it never stops a restoration."""

from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

import click

from compute_ops.core.credential_errors import CredentialError
from compute_ops.core.reports.inventory_results import Unavailable
from compute_ops.core.reports.report_text import line_safe
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.vast.report_inventory import PROVIDER

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.api import LocalState, VastSession
    from compute_ops.cli.restore_host import RestoreHost
    from compute_ops.config.provider_reads import ProviderReads


@dataclass(frozen=True, slots=True)
class Access:
    """The Vast session, or why there is none, and other unusable providers."""

    local: LocalState
    session: VastSession | ProviderFailure
    others: tuple[Unavailable, ...]


def _warn(text: object) -> None:
    click.echo(line_safe(text), err=True)


def _refused(cause: FailureCause, reason: str) -> ProviderFailure:
    """Explain without repeating text from the credential store or network."""
    _warn(f"{PROVIDER}: {reason}")
    return ProviderFailure(cause)


def _session(
    stack: ExitStack, host: RestoreHost, reads: ProviderReads, local: LocalState
) -> VastSession | ProviderFailure:
    access = reads.access.get(PROVIDER)
    if access is None:
        return ProviderFailure(FailureCause.OTHER)
    try:
        key = host.read_key(access.pass_entry)
    except CredentialError, OSError:
        reason = "could not read the configured credential"
        return _refused(FailureCause.AUTH, reason)
    try:
        opened = host.open_session(key, host.verify, local, access.retry)
        return stack.enter_context(opened)
    except OSError:
        reason = "could not open a connection to the provider"
        return _refused(FailureCause.OTHER, reason)


@contextmanager
def opened_access(
    host: RestoreHost, reads: ProviderReads, local: LocalState
) -> Iterator[Access]:
    """Yield the access that could be had and close what was opened.

    Opening reads the credential now, so that nothing can prompt for it while
    the writer lock is held. No provider is contacted here.
    """
    if reads.discovery_error is not None:
        _warn(reads.discovery_error)
    for error in reads.failures.values():
        _warn(error)
    others = tuple(
        Unavailable(name, ProviderFailure(FailureCause.OTHER))
        for name in reads.failures
        if name != PROVIDER
    )
    with ExitStack() as stack:
        yield Access(local, _session(stack, host, reads, local), others)
