#!/usr/bin/env python3
# Imported by compute_ops.cli.resource_action_destroy to describe each outcome.
"""Say what was destroyed, what may still bill and the next command to run."""

from typing import TYPE_CHECKING

import click

from compute_ops.cli.damaged_record_text import unfinishable
from compute_ops.core.reports.report_text import line_safe
from compute_ops.core.state.damaged_record import DamagedRecordError
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.lifecycle import destroy
from compute_ops.providers.base.verified_account import key_warning
from compute_ops.types import (
    AcknowledgedError,
    PresenceUnknownError,
    RefusedError,
    ResourceKind,
    StateError,
    TargetGoneError,
    UnseenPendingError,
    VastApiError,
)

if TYPE_CHECKING:
    from compute_ops.api import VastSession
    from compute_ops.api_interaction import Confirmation
    from compute_ops.lifecycle import DestroyPolicy
    from compute_ops.types import Target


def destroyed(target: Target, command: str, *, unsent: bool = False) -> str:
    """Return the success report with the follow-up for charges and volumes."""
    name = f"{target.kind.value} {target.qualified}"
    lines = [f"Destroyed {name}."]
    if unsent:
        gone = f"The {name} was already gone after an earlier acknowledged delete"
        lines = [f"{gone}; nothing was sent by this run."]
    if target.kind is ResourceKind.INSTANCE:
        lines.append(f"Volumes are retained; list them with `{command} status --all`.")
    billing = "Check charges on the provider's billing page"
    lines.append(f"{billing}; status does not show them for destroyed resources.")
    return "\n".join(lines)


def _gone(gone: TargetGoneError, command: str) -> str:
    target = gone.target
    stale = f"`{command} forget --{target.kind.value} {target.qualified}`"
    state = "its pending deletion is now closed" if gone.closed else "nothing changed"
    warning = key_warning(target.kind, sees_every_instance=gone.sees_every_instance)
    return (
        f"{target.kind.value} {target.qualified} is not listed for this API key; "
        f"nothing was sent and {state}. Discard a stale record with {stale}. "
        f"{warning}"
    ).rstrip()


def _survivor(target: Target, command: str) -> str:
    repeat = f"`{command} destroy-{target.kind.value} {target.qualified}`"
    return (
        f"{target.kind.value} {target.qualified} is not confirmed destroyed; it "
        f"may still exist and be billing. Check `{command} status --all`, then "
        f"run {repeat} if it remains."
    )


def destroy_reporting(
    session: VastSession,
    target: Target,
    consent: Confirmation,
    policy: DestroyPolicy,
) -> bool:
    """Destroy once agreed; a failure or interrupt names what may survive.

    Return True where nothing was sent: an acknowledged instance was gone.
    """
    command = DEFAULT_TOOL_IDENTITY.command_name
    try:
        return destroy(session, target, consent, policy)
    except TargetGoneError as gone:
        raise click.ClickException(_gone(gone, command)) from None
    except (UnseenPendingError, AcknowledgedError) as pending:
        raise click.ClickException(line_safe(pending)) from None
    except DamagedRecordError as damaged:
        raise click.ClickException(unfinishable(damaged, target)) from None
    except (PresenceUnknownError, RefusedError, StateError, VastApiError) as error:
        message = f"{line_safe(error)}. {_survivor(target, command)}"
        raise click.ClickException(message) from None
    except KeyboardInterrupt as interrupted:
        stopped = f"destroy-{target.kind.value} was interrupted."
        interrupted.add_note(f"{stopped} {_survivor(target, command)}")
        raise
