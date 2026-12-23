#!/usr/bin/env python3
# Imported by compute_ops.cli.report_run to compose one source per provider.
"""A provider that cannot be opened stays in the report as unavailable."""

from contextlib import ExitStack, contextmanager
from dataclasses import replace
from functools import partial
from typing import TYPE_CHECKING

import click

from compute_ops.core.credential_errors import CredentialError
from compute_ops.core.reports.inventory_results import Unavailable
from compute_ops.core.reports.report_text import line_safe
from compute_ops.core.retry_recovery import Recovery
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.vast.charge_ledger import read_contract_charges
from compute_ops.providers.vast.report_inventory import report_inventory
from compute_ops.providers.vast.vast_client import VastClient

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.cli.report_scope_ports import ScopeHost
    from compute_ops.config.provider_reads import ProviderReads
    from compute_ops.config.read_access import ReadAccess
    from compute_ops.core.reports.inventory_results import Scope
    from compute_ops.providers.base.identity import ResourceId, ResourceKind
    from compute_ops.providers.base.provider_ledger import ChargeLedger, ChargeWindow


def _ledger(
    client: VastClient, ref: ResourceId, kind: ResourceKind, window: ChargeWindow
) -> ChargeLedger:
    return read_contract_charges(client, ref, kind, window=window)


def _unavailable(name: str, cause: FailureCause, reason: str) -> Unavailable:
    """Explain on stderr what the report can only classify."""
    click.echo(line_safe(f"{name}: {reason}"), err=True)
    return Unavailable(name, ProviderFailure(cause))


def _source(
    stack: ExitStack,
    machine: ScopeHost,
    name: str,
    access: ReadAccess,
    *,
    charges: bool,
) -> Scope:
    """Open one provider; failure text from outside the tool is never repeated."""
    services = machine.market.services
    try:
        key = services.read_key(access.pass_entry)
    except CredentialError, OSError:
        reason = f"could not read the credential configured under providers.{name}"
        return _unavailable(name, FailureCause.AUTH, reason)
    try:
        transport = stack.enter_context(services.transport())
    except OSError:
        reason = "could not open a connection to the provider"
        return _unavailable(name, FailureCause.OTHER, reason)
    client = VastClient(transport, key, Recovery(access.retry))
    source = report_inventory(client, machine.verify)
    if not charges:
        return source
    return replace(source, read_charges=partial(_ledger, client))


@contextmanager
def opened_scopes(
    machine: ScopeHost, reads: ProviderReads, *, charges: bool
) -> Iterator[tuple[Scope, ...]]:
    """Yield every configured provider's scope and close what was opened."""
    with ExitStack() as stack:
        unusable = [
            _unavailable(name, FailureCause.OTHER, str(error))
            for name, error in reads.failures.items()
        ]
        usable = [
            _source(stack, machine, name, access, charges=charges)
            for name, access in reads.access.items()
        ]
        yield (*usable, *unusable)
