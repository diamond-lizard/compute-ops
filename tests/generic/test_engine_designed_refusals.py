"""Check user-facing refusal messages and caller-specific registration."""

from pathlib import Path

import pytest

from vast_engine.config_errors import MissingSettingError
from vast_engine.confirmation import ConfirmationRequiredError
from vast_engine.credential_errors import EntryUnreadableError
from vast_engine.destruction import DestructionDeclinedError
from vast_engine.mount_check import VolumeNotMountedError
from vast_engine.refusals import register_refusals
from vast_engine.ssh_access import SshKeyUnusableError
from vast_engine.vast_errors import (
    ApiStatusError,
    MalformedResponseError,
    MissingCredentialError,
)


@pytest.mark.parametrize(
    ("error", "match"),
    [
        (DestructionDeclinedError("instance 9"), "was not confirmed"),
        (
            ConfirmationRequiredError("destroy instance 9"),
            "nobody to ask",
        ),
        (
            MissingSettingError("generic.readiness_timeout_seconds"),
            "required setting is missing",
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
            VolumeNotMountedError(9, "/volume", 30.0),
            "nothing is mounted at",
        ),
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
    assert isinstance(VolumeNotMountedError(9, "/volume", 30.0), extended)
    assert not isinstance(TypeError(), extended)
    assert not isinstance(KeyError(), register_refusals(ValueError))
    assert not isinstance(ValueError(), register_refusals())
