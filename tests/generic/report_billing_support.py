#!/usr/bin/env python3
# Build explicit charge reports over disposable state with a second provider.
"""Nothing here reaches a network, credential or provider account."""

from dataclasses import replace
from typing import TYPE_CHECKING

from common_report_support import TOOL, seen
from report_billing_ledgers import INSTANCE, REQUEST
from resource_fixtures import adopted
from state_fixtures import committed
from state_support import SECOND

from compute_ops.core.reports.report_service import build_report
from compute_ops.core.state.bindings import bind
from compute_ops.core.state.locks import writer

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound

    from compute_ops.core.reports.inventory_results import Scope
    from compute_ops.core.reports.report_billing_types import ChargeRequest
    from compute_ops.core.reports.report_types import Report
    from compute_ops.core.state.resources import Resource
    from compute_ops.providers.base.provider_inventory import InstanceInfo
    from compute_ops.providers.base.provider_ledger import Charge


def explicit(
    root: Path,
    *scopes: Scope,
    show_all: bool = False,
    request: ChargeRequest = REQUEST,
) -> Report:
    """Build one report that explicitly asks for the rolling window."""
    return build_report(root, scopes, TOOL, show_all=show_all, charges=request)


def listing(item: Resource, *charges: Charge) -> InstanceInfo:
    """List a recorded instance, with the charges its listing itself returned."""
    found = seen(item.target.identity.native_id, item.target.label)
    return replace(found, incidental_charges=charges)


def adopt_second(bound: Bound, native_id: str) -> Resource:
    """Bind the second provider's account, then adopt one of its instances."""
    with writer(bound.root) as owner, committed(owner, bound.account) as db:
        bind(db, SECOND)
    return adopted(replace(bound, account=SECOND), native_id, INSTANCE)


def states(report: Report) -> list[tuple[str, str | None, str]]:
    """Summarize billing entries as provider, native ID and state, in any order."""
    out = [
        (i.provider, None if i.ref is None else i.ref.native_id, i.state.value)
        for i in report.billing_coverage
    ]
    return sorted(out, key=repr)
