#!/usr/bin/env python3
# Back up, restore and complete recovery through the real publication.
"""A restore sends nothing; installing it retires every consent in the model."""

from typing import TYPE_CHECKING

from model_refusals import REFUSALS, refused
from model_site import Saved
from pin_support import fingerprints
from restore_install_script import Script
from restore_install_support import Setup, run
from restore_verify_support import Fixture
from state_support import ACCOUNT

from compute_ops.core.recovery.install_kinds import RefusalKind
from compute_ops.core.recovery.install_published import (
    Installed,
    InstalledDisposalPending,
    PublicationUncertain,
)
from compute_ops.core.recovery.install_results import Refused
from compute_ops.core.state.backup import backup_state
from compute_ops.core.state.connections import connection
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.recovery import require_recovery
from compute_ops.core.state.recovery_assessment import Assessment, complete_recovery

if TYPE_CHECKING:
    from model_site import Site


def take_backup(site: Site) -> None:
    """Back up the state, remembering what is uncertain at this moment."""
    try:
        made = backup_state(site.bound.root, fingerprints)
    except REFUSALS as error:
        refused(site, "backup", error)
        return
    uncertain = frozenset(site.ledger.uncertain)
    ledger = site.ledger
    covered = ledger.rented | ledger.cleanup.keys() | ledger.explicit.keys()
    consented = frozenset(covered & site.world.live.keys())
    site.backups.append(Saved(made.path, made.manifest, uncertain, consented))
    site.note("backup")


def restore(site: Site, pick: int) -> None:
    """Restore one earlier backup, answering yes to every question."""
    saved = site.backups[pick % len(site.backups)]
    if site.ledger.uncertain - saved.uncertain:
        site.note("I1 restore of a backup lacking an uncertain create")
    fixture = Fixture(saved.path, site.base / "scratch", saved.manifest, "")
    before = (len(site.world.sends), len(site.ledger.labels))
    setup = Setup(now=site.access.clock)
    result = run(site.base, fixture, Script(site.bound.root), setup)
    if (len(site.world.sends), len(site.ledger.labels)) != before:
        site.ledger.violations.append("restoration changed the provider")
    if isinstance(result, PublicationUncertain):
        site.ledger.violations.append("publication outcome unknown")
    elif isinstance(result, Installed | InstalledDisposalPending):
        site.ledger.restored(saved.uncertain, saved.consented)
        site.note("restored")
    elif isinstance(result, Refused) and result.kind is RefusalKind.BLOCKED:
        site.note("restore refused")
    else:
        site.ledger.violations.append(f"restore failed: {result}")


def complete(site: Site) -> None:
    """Complete recovery with every finding acknowledged."""
    root = site.bound.root
    try:
        with (
            writer(root) as owner,
            installation(owner.root, owner) as tree,
            connection(tree.path, tree) as db,
        ):
            found = Assessment(
                observed=require_recovery(db).current,
                configured=frozenset({"vast"}),
                accounts=(ACCOUNT,),
                complete=True,
                blockers=frozenset(),
                findings=frozenset({"model"}),
            )
            complete_recovery(db, found, site.access.clock(), acknowledged=found)
    except REFUSALS as error:
        refused(site, "completion", error)
        return
    site.ledger.recovering = False
    site.note("recovery completed")
