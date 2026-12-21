"""Check user-facing refusal messages and caller-specific registration."""

from pathlib import Path

import pytest

from compute_ops.config.effective_values import EffectiveSettingError
from compute_ops.core.confirmation import ConfirmationRequiredError
from compute_ops.core.credential_errors import EntryUnreadableError
from compute_ops.core.destruction import DestructionDeclinedError, VolumeAbsentError
from compute_ops.core.mount_check import VolumeNotMountedError
from compute_ops.core.state.locks import WriterBusyError
from compute_ops.core.state.pin_slots import PinSlotError
from compute_ops.core.state.resource_conflict import ResourceConflictError
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.vast.refusals import register_refusals
from compute_ops.providers.vast.ssh_access import SshKeyUnusableError
from compute_ops.providers.vast.vast_errors import (
    ApiStatusError,
    MalformedResponseError,
    MissingCredentialError,
)

INSTANCE = ResourceId("vast", "9")


@pytest.mark.parametrize(
    ("error", "match"),
    [
        (DestructionDeclinedError("instance 9"), "was not confirmed"),
        (
            ConfirmationRequiredError("destroy instance 9"),
            "nobody to ask",
        ),
        (
            EffectiveSettingError("readiness_timeout_seconds", "is required"),
            "readiness_timeout_seconds: is required",
        ),
        (
            MissingCredentialError(),
            "no vast.ai API key was supplied",
        ),
        (
            EntryUnreadableError("vast.ai/api-key", "no such entry"),
            "could not read your vast.ai API key",
        ),
        (
            ApiStatusError(
                "look up instance 9",
                401,
                None,
                "the API key was not accepted",
            ),
            "vast.ai answered 401",
        ),
        (
            MalformedResponseError(
                "look up instance 9",
                "'instances' is not a record",
            ),
            "unreadable answer",
        ),
        (
            SshKeyUnusableError(Path("/keys/id_ed25519"), "does not exist"),
            "the configured SSH key at",
        ),
        (
            VolumeNotMountedError(INSTANCE, "/volume", 30.0),
            "could not confirm a mount at",
        ),
        (VolumeAbsentError(9, "compute-ops"), "nothing to delete"),
        (StateError("Confirm removal of the instance"), "Confirm removal"),
        (WriterBusyError("State directory is busy"), "is busy"),
        (PinSlotError("Cannot pin the known-hosts directory"), "known-hosts"),
        (ResourceConflictError("already managed"), "already managed"),
    ],
)
def test_every_designed_outcome_is_a_registered_refusal(
    error: Exception,
    match: str,
) -> None:
    assert match in str(error)
    assert isinstance(error, register_refusals())


def test_registration_is_scoped_to_the_caller() -> None:
    """Check that extensions preserve generic refusals without leaking to others."""
    extended = register_refusals(LookupError, ValueError)
    assert isinstance(KeyError(), extended)
    assert isinstance(ValueError(), extended)
    assert isinstance(VolumeNotMountedError(INSTANCE, "/volume", 30.0), extended)
    assert not isinstance(TypeError(), extended)
    assert not isinstance(KeyError(), register_refusals(ValueError))
    assert not isinstance(ValueError(), register_refusals())
