"""Collect expected lifecycle exceptions for callers that render refusals."""

from vast_engine.config_errors import ConfigError
from vast_engine.confirmation import ConfirmationRequiredError
from vast_engine.credential_errors import CredentialError
from vast_engine.destruction import DestructionDeclinedError
from vast_engine.forgetting import (
    ForgetDeclinedError,
    NothingRecordedError,
    StillOnAccountError,
)
from vast_engine.instance_states import InstanceAbsentError
from vast_engine.mount_check import VolumeNotMountedError
from vast_engine.offer_validation import (
    OfferGoneError,
    OfferUnsuitableError,
)
from vast_engine.rent import RentalDeclinedError
from vast_engine.retry_errors import TransientFailurePersistedError
from vast_engine.ssh_access import SshKeyUnusableError
from vast_engine.ssh_errors import SshError
from vast_engine.vast_errors import (
    ApiStatusError,
    MalformedResponseError,
    MissingCredentialError,
)
from vast_engine.volume_action import VolumeMeansError
from vast_engine.volume_capacity import NoVolumeCapacityError
from vast_engine.volume_reuse import ReuseUndeterminedError

_GENERIC_REFUSALS: tuple[type[Exception], ...] = (
    SshError,
    OfferGoneError,
    OfferUnsuitableError,
    RentalDeclinedError,
    DestructionDeclinedError,
    ConfirmationRequiredError,
    ConfigError,
    CredentialError,
    MissingCredentialError,
    ApiStatusError,
    MalformedResponseError,
    SshKeyUnusableError,
    VolumeNotMountedError,
    VolumeMeansError,
    NoVolumeCapacityError,
    ReuseUndeterminedError,
    InstanceAbsentError,
    ForgetDeclinedError,
    NothingRecordedError,
    StillOnAccountError,
    TransientFailurePersistedError,
)


def register_refusals(*additional: type[Exception]) -> tuple[type[Exception], ...]:
    """Return a caller-local exception tuple including any additional refusals."""
    if not additional:
        return _GENERIC_REFUSALS
    return _GENERIC_REFUSALS + additional
