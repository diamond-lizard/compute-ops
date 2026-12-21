"""Collect expected lifecycle exceptions for callers that render refusals."""

from compute_ops.core.config_errors import ConfigError
from compute_ops.core.confirmation import ConfirmationRequiredError
from compute_ops.core.credential_errors import CredentialError
from compute_ops.core.deletion_port import PresenceUnknownError, RefusedError
from compute_ops.core.destruction import DestructionDeclinedError, VolumeAbsentError
from compute_ops.core.forgetting import (
    ForgetDeclinedError,
    NothingRecordedError,
    StillOnAccountError,
)
from compute_ops.core.mount_check import VolumeNotMountedError
from compute_ops.core.native_ids import NativeIdError
from compute_ops.core.ssh_errors import SshError
from compute_ops.core.state.locks import WriterBusyError
from compute_ops.core.state.pin_slots import PinSlotError
from compute_ops.core.state.resource_conflict import ResourceConflictError
from compute_ops.core.state.schema import StateError
from compute_ops.providers.vast.instance_states import InstanceAbsentError
from compute_ops.providers.vast.offer_validation import (
    OfferGoneError,
    OfferUnsuitableError,
)
from compute_ops.providers.vast.retry_errors import TransientFailurePersistedError
from compute_ops.providers.vast.ssh_access import SshKeyUnusableError
from compute_ops.providers.vast.vast_errors import (
    ApiStatusError,
    MalformedResponseError,
    MissingCredentialError,
)
from compute_ops.providers.vast.volume_reuse import ReuseUndeterminedError

_GENERIC_REFUSALS: tuple[type[Exception], ...] = (
    SshError,
    OfferGoneError,
    OfferUnsuitableError,
    DestructionDeclinedError,
    VolumeAbsentError,
    ConfirmationRequiredError,
    ConfigError,
    CredentialError,
    MissingCredentialError,
    ApiStatusError,
    MalformedResponseError,
    SshKeyUnusableError,
    VolumeNotMountedError,
    ReuseUndeterminedError,
    InstanceAbsentError,
    NativeIdError,
    ForgetDeclinedError,
    NothingRecordedError,
    StillOnAccountError,
    TransientFailurePersistedError,
    PresenceUnknownError,
    RefusedError,
    StateError,
    WriterBusyError,
    PinSlotError,
    ResourceConflictError,
)


def register_refusals(*additional: type[Exception]) -> tuple[type[Exception], ...]:
    """Return a caller-local exception tuple including any additional refusals."""
    if not additional:
        return _GENERIC_REFUSALS
    return _GENERIC_REFUSALS + additional
