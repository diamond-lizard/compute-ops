#!/usr/bin/env python3
# Build consistent installed-snapshot values for the recovery assessment tests.
"""Historical work is retired and terminal, as installation leaves it."""

from typing import TYPE_CHECKING

from report_inventory_rows import inst, vol

from compute_ops.core.recovery import assess_types as model
from compute_ops.core.reports import inventory_results as listed
from compute_ops.core.state import attempts, deletions, local_inventory, snapshots
from compute_ops.core.state.deletion_types import DeleteBudget, DeleteOutcome
from compute_ops.core.state.operation_observations import ObservedOperation, Work
from compute_ops.core.state.operation_outcome import Outcome
from compute_ops.core.state.operation_probe import Liveness
from compute_ops.core.state.readiness import Readiness
from compute_ops.core.state.recovery import Recovery
from compute_ops.core.state.resources import Provenance, Resource, Target
from compute_ops.core.state.transactions import Stamp
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.provider_inventory import InstanceInfo, VolumeInfo
from compute_ops.providers.base.verified_account import VerifiedAccount

if TYPE_CHECKING:
    from compute_ops.core.state.release_evidence import ReleasedLabel

PREFIX = DEFAULT_TOOL_IDENTITY.label_prefix
LABEL = f"{PREFIX}_" + "ab" * 16
MACHINE = ResourceId("vast", "77")
DISK = ResourceId("vast", "9")
HERE = Stamp("restored", 2)
THEN = Stamp("previous", 7)
ACCOUNT = VerifiedAccount("vast", "account-1", 1)
RUNNING = inst("vast", "77")
STORAGE = vol("vast", "9")

type Fact = attempts.Attempt | deletions.Deletion | Readiness


def kind_of(identity: ResourceId) -> ResourceKind:
    return ResourceKind.VOLUME if identity == DISK else ResourceKind.INSTANCE


def operation(*facts: Fact, live: Liveness = Liveness.TERMINAL) -> ObservedOperation:
    done = live is Liveness.TERMINAL
    state, ended = ("retired", 3) if done else ("open", None)
    key = ("op-1", "vast", THEN.installation_id, "rental", "ssh")
    made = tuple(f for f in facts if isinstance(f, attempts.Attempt))
    asked = tuple(f for f in facts if isinstance(f, deletions.Deletion))
    startup = next((f for f in facts if isinstance(f, Readiness)), None)
    work = Work(Outcome(*key, state, ended), made, asked, startup, None, ())
    return ObservedOperation(work, live)


def deletion(
    identity: ResourceId = MACHINE,
    outcome: DeleteOutcome = DeleteOutcome.PENDING,
    *,
    retired_at: int | None = 3,
    in_flight: bool = False,
) -> deletions.Deletion:
    """Record one historical request with tries left unless exhausted."""
    spent = 3 if outcome is DeleteOutcome.EXHAUSTED else 1
    what = (identity, kind_of(identity), DeleteBudget(3, 0), THEN, 2, outcome)
    state = (retired_at, None, spent, in_flight)
    return deletions.Deletion("delete-1", "op-1", *what, *state)


def record(identity: ResourceId = MACHINE, label: str = LABEL) -> Resource:
    target = Target(identity, kind_of(identity), label)
    return Resource(target, Provenance.RENTAL, 1, "a1", None if identity == DISK else 1)


def installed(
    *operations: ObservedOperation,
    records: tuple[Resource, ...] = (),
    live: tuple[InstanceInfo | VolumeInfo, ...] = (),
    coverage: listed.Coverage = listed.Coverage.COMPLETE,
    names: tuple[str, ...] = (),
    releases: tuple[ReleasedLabel, ...] = (),
) -> model.Installed:
    """List one verified, bound Vast account against the given local evidence."""
    stored = local_inventory.Inventory(records, (), names)
    local = (operations, (), Recovery(HERE, "snapshot", 3, None, None), (), stored)
    machines = tuple(row for row in live if isinstance(row, InstanceInfo))
    disks = tuple(row for row in live if isinstance(row, VolumeInfo))
    provider = listed.ProviderInventory(
        "vast",
        ACCOUNT,
        bound=True,
        fault=None,
        instances=listed.KindResult(coverage, machines),
        volumes=listed.KindResult(coverage, disks),
    )
    evidence = snapshots.ReportEvidence(HERE, (("vast", "account-1"),), (), *local)
    inventory = listed.AccountInventory(evidence, (provider,), releases)
    only = frozenset({"vast"})
    return model.Installed(inventory=inventory, configured=only, prefix=PREFIX)
