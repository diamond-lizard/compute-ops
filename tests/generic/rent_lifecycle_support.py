#!/usr/bin/env python3
# Drive the locked rent coordinator over the neutral delivery site on real state.
"""Providers and people are scripted; the writer, locks, stamps and state are real."""

import io
from dataclasses import dataclass, field, replace
from functools import partial
from typing import TYPE_CHECKING

from destroy_resume_support import KindPort
from fake_terminal import FakeTerminal
from fake_waiting import instant_waiting
from rent_delivery_support import FRESH, Site, ports_of
from rent_preview_support import Scene, held
from rental_later_recovery_support import lines
from rental_selection_support import volume
from state_fixtures import viewed

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.destroy_resume_results import Resolved
from compute_ops.core.rent import rent
from compute_ops.core.rent_types import Askers, RentPorts, RentRequest
from compute_ops.core.rental_recovery_ports import Adapter, Ports
from compute_ops.core.retry_quit_choice import Terminal
from compute_ops.core.state.deletion_types import Presence
from compute_ops.providers.base.provider_observation import ExactMatch

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.rent_types import RentResult
    from compute_ops.core.rental_selection_types import RentalSelection
    from compute_ops.core.settlement_session import Resolver
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_inventory import VolumeInfo
    from compute_ops.providers.base.provider_observation import LookupResult


class Fresh(Site):
    """A site whose volume lookup answers for whichever volume is asked about."""

    def get_volume(self, ref: ResourceId) -> LookupResult[VolumeInfo]:
        """Echo the asked volume, labelled by the latest volume order."""
        label = self.volume_orders[-1].attempt.label if self.volume_orders else None
        users = self.attached
        return ExactMatch(volume(ref=ref, label=label, attached_instances=users))


def rows(root: Path, sql: str) -> list[tuple[object, ...]]:
    """Read one fresh snapshot of the installation."""
    with viewed(root) as db:
        return [tuple(row) for row in db.execute(sql)]


@dataclass(slots=True)
class Voices:
    """Scripted answers to the three questions, noting the writer at each."""

    root: Path
    replies: dict[str, str] = field(default_factory=dict)
    asked: list[tuple[str, bool]] = field(default_factory=list)

    def answer(self, who: str, _prompt: str) -> str:
        """Record whether the writer is held while asked, then answer."""
        self.asked.append((who, held(self.root)))
        return self.replies.get(who, "yes")

    def askers(self, *, advance: bool) -> Askers:
        """Build the consent, charge and retry askers over one script."""

        def at(who: str) -> Callable[[str], str]:
            return partial(self.answer, who)

        tty = (io.StringIO(), FakeTerminal())
        said = Confirmation(advance, at("consent"), *tty)
        return Askers(said, Terminal(at("charges"), *tty), Terminal(at("retry"), *tty))


def rent_at(  # noqa: PLR0913
    site: Site,
    voices: Voices,
    *,
    advance: bool = True,
    selection: RentalSelection = FRESH,
    retries: int = 1,
    sessions: Resolver | None = None,
) -> RentResult:
    """Run the locked coordinator once, with every port wired to the site."""
    account, port = site.bound.account, site.port or KindPort([Presence.UNKNOWN])
    scene = Scene(site.access, account, site.market, site, port, site.lookup)
    adapter = Adapter(Resolved(port, account), site.lookup)
    recovery = Ports(lambda _: adapter, lines, lambda _: None)
    pre = replace(scene.preflight(), recovery=recovery)
    ports = RentPorts(pre, ports_of(site), sessions or (lambda _: None))
    request = RentRequest(selection, instant_waiting(site.clock), retries)
    return rent(site.access, request, ports, voices.askers(advance=advance))
