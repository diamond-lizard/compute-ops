#!/usr/bin/env python3
# Imported by the rental and adoption runners on their open provider session.
"""Create state where none was ever published, only after a terminal answer."""

from dataclasses import replace
from typing import TYPE_CHECKING

import click

from compute_ops.cli.action_absence import never_published
from compute_ops.cli.shown_storage import ShownStorage
from compute_ops.core.confirmation import ConfirmationRequiredError, confirmed
from compute_ops.core.reports.report_text import line_safe
from compute_ops.core.state.filesystem import native_filesystem
from compute_ops.core.state.schema import StateError
from compute_ops.maintenance import DurableStorage, bind_state
from compute_ops.providers.base.verified_account import UNPROVEN_KEY

if TYPE_CHECKING:
    from compute_ops.api import VastSession
    from compute_ops.core.confirmation import Confirmation
    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.vast_client import VastClient


def _declare(storage: ShownStorage, account: str, confirmation: Confirmation) -> None:
    """Ask at a terminal; advance consent never answers this question."""
    summary = (
        f"No state exists yet in {line_safe(storage.root)}.\n"
        "Answering yes creates private local state there, bound to Vast account "
        f"{line_safe(account)}. {line_safe(storage.notice())} This step sends "
        "nothing that changes or bills the account, and the state stays if you "
        "decline what follows."
    )
    asking = replace(confirmation, given_in_advance=False)
    try:
        agreed = confirmed("create local state", summary, asking)
    except ConfirmationRequiredError:
        message = (
            "Creating local state needs an answer at a terminal and standard "
            "input is not one; nothing was created."
        )
        raise click.ClickException(message) from None
    if not agreed:
        message = "Creating local state was declined; nothing was created."
        raise click.ClickException(message)


def _consented(
    session: VastSession, shown: VerifiedAccount, storage: ShownStorage
) -> VastSession:
    """Let the session prove only the account and location in the question."""

    def verify(client: VastClient) -> VerifiedAccount:
        proof = session.verify(client)
        named = (shown.provider, shown.account_id)
        if proof is None or (proof.provider, proof.account_id) != named:
            message = (
                "The proven account changed or can no longer be proven since "
                "the question; no state was published"
            )
            raise StateError(message)
        storage.require_unchanged()
        return proof

    return replace(session, verify=verify)


def bind_absent_state(session: VastSession, confirmation: Confirmation) -> None:
    """Bind an absent state area to the account ``session`` proves, once.

    Existing state is left to the operation, with no question and no extra
    proof. The storage location must still be as shown after the answer. The
    library proves the account again under the writer lock, which must be the
    one asked about, and refuses state another process created, lost or damaged
    meanwhile.
    """
    state = session.state
    if not never_published(state.root):
        return
    proof = state.verify()
    if proof is None or proof.provider != "vast":
        message = f"{UNPROVEN_KEY}; no state was created"
        raise StateError(message)
    storage = ShownStorage.find(state.root, native_filesystem())
    ancestor = storage.ancestor.path
    if ancestor not in state.root.absolute().parents:
        message = (
            f"{line_safe(state.root)} leaves {line_safe(ancestor)} through a link; "
            "set state_dir to its resolved path. Nothing was created"
        )
        raise StateError(message)
    _declare(storage, proof.account_id, confirmation)
    storage.require_unchanged()
    bind_state(_consented(session, proof, storage), DurableStorage(ancestor))
