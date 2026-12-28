#!/usr/bin/env python3
# Imported by the runners which may create state, on their open provider session.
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
        agreed = confirmed("create a new database", summary, asking)
    except ConfirmationRequiredError:
        message = (
            "Creating a new database needs an answer at a terminal and standard "
            "input is not one; nothing was created."
        )
        raise click.ClickException(message) from None
    if not agreed:
        message = "Creating a new database was declined; nothing was created."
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
    """Bind an absent state area to the account ``session`` proves, once."""
    agreed = agreed_first_state(session, confirmation, configured)
    if agreed is not None:
        bind_state(*agreed)


def agreed_first_state(
    session: VastSession, confirmation: Confirmation, configured: Path
) -> tuple[VastSession, DurableStorage] | None:
    """Ask about an absent state area; return what creating it must be given.

    Existing state gives None, with no question and no extra proof: it is left
    to the operation. The session holds where the ``configured`` path really
    leads. After the answer, that path must still lead there and the storage
    location must be as shown. The library proves the account again under the
    writer lock, which must be the one asked about, and refuses state another
    process created for another account, lost or damaged meanwhile.
    """
    state = session.state
    if not never_published(state.root):
        return None
    proof = state.verify()
    if proof is None or proof.provider != "vast":
        message = f"{UNPROVEN_KEY}; no state was created"
        raise StateError(message)
    fs = native_filesystem()
    storage = ShownStorage.find(configured=configured, root=state.root, fs=fs)
    _declare(storage, proof.account_id, confirmation)
    storage.require_unchanged()
    durable = DurableStorage(storage.ancestor.path)
    return _consented(session, proof, storage), durable
