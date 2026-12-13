"""Every engine-designed outcome reaches the operator as words, never a traceback.

guard_interrupts renders exactly the exceptions in REFUSALS, so these
pins keep every deliberately reachable failure of the engine's
lifecycle inside that set: an omission shows up here as a failing
assertion instead of as a traceback in front of an operator.
"""

from pathlib import Path

import pytest

from vast_engine.config_errors import MissingSettingError
from vast_engine.confirmation import ConfirmationRequiredError
from vast_engine.credential_errors import EntryUnreadableError
from vast_engine.destruction import DestructionDeclinedError
from vast_engine.mount_check import VolumeNotMountedError
from vast_engine.output_directory import OutputDirectoryError
from vast_engine.refusals import REFUSALS
from vast_engine.run_errors import RestartMarkerUnavailableError, RunLaunchError
from vast_engine.run_staging import StageError
from vast_engine.run_workspace import RunPathOnVolumeError
from vast_engine.ssh_access import SshKeyUnusableError
from vast_engine.vast_errors import (
    ApiStatusError,
    MalformedResponseError,
    MissingCredentialError,
)
from vast_engine.volume_contents import WorkspaceIncompleteError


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
        (
            WorkspaceIncompleteError("/volume", ("/volume/speakjump4/.git",)),
            "is incomplete:",
        ),
        (
            OutputDirectoryError("/runs/out-0001.wav", "permission denied"),
            "could not create output directory",
        ),
        (
            StageError("disk full"),
            "disk full",
        ),
        (
            RunPathOnVolumeError("/volume/out.wav", "/volume"),
            "is on the persistent volume",
        ),
        (
            RestartMarkerUnavailableError(9),
            "would not say when it last started",
        ),
        (
            RunLaunchError("run-1", 9),
            "could not be started on instance",
        ),
    ]
)
def test_every_designed_outcome_is_a_registered_refusal(
    error: Exception,
    match: str,
) -> None:
    assert match in str(error)
    assert isinstance(error, REFUSALS)
