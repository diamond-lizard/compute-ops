#!/usr/bin/env python3
# Imported by the guarded destruction: name the damaged record which stopped it.
"""Every other failure passes unchanged; nothing sent or saved differs."""

import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from compute_ops.core.destroy_damaged_rows import damaged_record
from compute_ops.core.sqlite_failures import system_failure
from compute_ops.core.state.damaged_record import DamagedRecordError
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from compute_ops.core.deletion_port import DeletionPort, Sent, Target
    from compute_ops.core.state.delete_evidence import Reply
    from compute_ops.core.state.deletion_types import Presence
    from compute_ops.providers.base.identity import ResourceId


@dataclass(slots=True)
class Watched:
    """Pass every call to the port, noting each delete and its answer.

    An answer of None means that the send never returned one.
    """

    port: DeletionPort
    replies: list[Reply | None] = field(default_factory=list)

    def observe(self, target: Target, *, inventory: bool = False) -> Presence:
        """Read through the port."""
        return self.port.observe(target, inventory=inventory)

    def survey(self, instance: Target | None, label: str) -> Presence:
        """List through the port."""
        return self.port.survey(instance, label)

    def users(self, volume: Target, *, once: bool = False) -> tuple[ResourceId, ...]:
        """Read through the port."""
        return self.port.users(volume, once=once)

    def listed_label(self, instance: ResourceId) -> str | None:
        """Read through the port."""
        return self.port.listed_label(instance)

    def send(self, target: Target) -> Sent:
        """Note the delete before it leaves, then its answer."""
        self.replies.append(None)
        sent = self.port.send(target)
        self.replies[-1] = sent.reply
        return sent


class DestroyDamagedError(DamagedRecordError):
    """A damaged record stopped a destruction after its writer was taken."""

    def __init__(self, message: str, replies: tuple[Reply | None, ...]) -> None:
        """Keep the answers of the deletes this run sent, oldest first."""
        self.replies = replies
        super().__init__(message)


def _from_records(error: StateError | sqlite3.Error) -> bool:
    """Say whether a damaged record can have caused this failure.

    A refusal of its own kind, or one over a lock or another system failure,
    says something else.
    """
    if isinstance(error, sqlite3.Error):
        return not system_failure(error)
    return type(error) is StateError and error.__cause__ is None


@contextmanager
def explaining(root: Path, port: DeletionPort, target: Target) -> Iterator[Watched]:
    """Lend a watched port; turn a failure over a damaged record into its name.

    Enter only around the steps which use the records, once the answer, the
    account and what the provider lists have been checked again.
    """
    watched = Watched(port)
    try:
        yield watched
    except DamagedRecordError as error:
        raise DestroyDamagedError(str(error), tuple(watched.replies)) from error
    except (StateError, sqlite3.Error) as error:
        damage = damaged_record(root, target) if _from_records(error) else None
        if damage is None:
            raise
        raise DestroyDamagedError(damage, tuple(watched.replies)) from error
