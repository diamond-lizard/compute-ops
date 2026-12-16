"""Collect expected lifecycle exceptions for callers that render refusals."""

from vast_engine.config_errors import ConfigError
from vast_engine.confirmation import ConfirmationRequiredError
from vast_engine.credential_errors import CredentialError
from vast_engine.destruction import DestructionDeclinedError, VolumeAbsentError
from vast_engine.forgetting import (
    ForgetDeclinedError,
    NothingRecordedError,
    StillOnAccountError,
)
from vast_engine.instance_states import InstanceAbsentError
from vast_engine.mount_check import VolumeNotMountedError
from vast_engine.native_ids import NativeIdError
from vast_engine.offer_changed import OfferChangedError
from vast_engine.offer_validation import (
    OfferGoneError,
    OfferUnsuitableError,
)
from vast_engine.rent import RentalDeclinedError
from vast_engine.rent_terms import RentalTermsError
from vast_engine.retry_errors import TransientFailurePersistedError
from vast_engine.ssh_access import SshKeyUnusableError
from vast_engine.ssh_errors import SshError
from vast_engine.state.locks import WriterBusyError
from vast_engine.state.pin_slots import PinSlotError
from vast_engine.state.resource_conflict import ResourceConflictError
from vast_engine.state.schema import StateError
from vast_engine.vast_errors import (
    ApiStatusError,
    MalformedResponseError,
    MissingCredentialError,
)
from vast_engine.volume_action import VolumeMeansError
from vast_engine.volume_capacity import NoVolumeCapacityError, StorageRateMissingError
from vast_engine.volume_creation import UnidentifiedVolumeError
from vast_engine.volume_provisioning import CapacityChangedError
from vast_engine.volume_rates import (
    VolumeQuoteInconsistentError,
    VolumeRateChangedError,
)
from vast_engine.volume_reuse import ReuseUndeterminedError
from vast_engine.volume_reuse_check import VolumeNotReusableError

_GENERIC_REFUSALS: tuple[type[Exception], ...] = (
    SshError,
    OfferGoneError,
    OfferUnsuitableError,
    RentalDeclinedError,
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
    VolumeMeansError,
    NoVolumeCapacityError,
    StorageRateMissingError,
    CapacityChangedError,
    VolumeRateChangedError,
    VolumeQuoteInconsistentError,
    UnidentifiedVolumeError,
    RentalTermsError,
    OfferChangedError,
    ReuseUndeterminedError,
    VolumeNotReusableError,
    InstanceAbsentError,
    NativeIdError,
    ForgetDeclinedError,
    NothingRecordedError,
    StillOnAccountError,
    TransientFailurePersistedError,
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
