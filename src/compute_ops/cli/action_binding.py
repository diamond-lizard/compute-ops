#!/usr/bin/env python3
# Imported by the rental and adoption runners on their open provider session.
"""Create state where none was ever published, only after a terminal answer."""

from dataclasses import replace
from typing import TYPE_CHECKING

import click

from compute_ops.cli.action_absence import never_published
from compute_ops.cli.first_state_question import first_state_question
from compute_ops.cli.shown_storage import ShownStorage
from compute_ops.core.confirmation import ConfirmationRequiredError, confirmed
from compute_ops.core.state.filesystem import native_filesystem
from compute_ops.core.state.schema import StateError
from compute_ops.maintenance import DurableStorage, bind_state
from compute_ops.providers.base.verified_account import UNPROVEN_KEY

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.api import VastSession
    from compute_ops.core.confirmation import Confirmation
    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.vast_client import VastClient


def _declare(storage: ShownStorage, account: str, confirmation: Confirmation) -> None:
    """Ask at a terminal; advance consent never answers this question."""
    summary = first_state_question(storage, account)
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


def bind_absent_state(
    session: VastSession, confirmation: Confirmation, configured: Path
) -> None:
    """Bind an absent state area to the account ``session`` proves, once.

    Existing state is left to the operation, with no question and no extra
    proof. The session holds where the ``configured`` path really leads. After
    the answer, that path must still lead there and the storage location must
    be as shown. The library proves the account again under the writer lock,
    which must be the one asked about, and refuses state another process
    created, lost or damaged meanwhile.
    """
    state = session.state
    if not never_published(state.root):
        return
    proof = state.verify()
    if proof is None or proof.provider != "vast":
        message = f"{UNPROVEN_KEY}; no state was created"
        raise StateError(message)
    fs = native_filesystem()
    storage = ShownStorage.find(configured=configured, root=state.root, fs=fs)
    _declare(storage, proof.account_id, confirmation)
    storage.require_unchanged()
    durable = DurableStorage(storage.ancestor.path)
    bind_state(_consented(session, proof, storage), durable)
