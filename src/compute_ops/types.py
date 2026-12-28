#!/usr/bin/env python3
# Import compute_ops.types for resource targets and the exceptions operations raise.
"""Public identity values and failure types.

Every exception here means the named operation did not complete. Catching one
never makes it safe to repeat a paid request; read the message and inspect the
state first.
"""

from compute_ops.core.adoption_types import AdoptionDeclinedError
from compute_ops.core.blacklist_changes import NoRecordsError
from compute_ops.core.config_errors import ConfigError
from compute_ops.core.confirmation import ConfirmationRequiredError
from compute_ops.core.deletion_port import PresenceUnknownError, RefusedError, Target
from compute_ops.core.destroy_gone import TargetGoneError, UnseenPendingError
from compute_ops.core.destroy_verify import AcknowledgedError
from compute_ops.core.destruction import DestructionDeclinedError
from compute_ops.core.forgetting import (
    ForgetDeclinedError,
    NothingRecordedError,
    StillOnAccountError,
)
from compute_ops.core.native_ids import NativeIdError
from compute_ops.core.rental_selection_types import Refusal, SelectionError
from compute_ops.core.settle_attempt import SettlementDeclinedError
from compute_ops.core.settlement_refusals import (
    CandidateStandsError,
    LiveMatchError,
    UnverifiedAbsenceError,
)
from compute_ops.core.ssh_errors import SshError
from compute_ops.core.ssh_fingerprints import FingerprintError
from compute_ops.core.state.locks import WriterBusyError
from compute_ops.core.state.resource_conflict import ResourceConflictError
from compute_ops.core.state.schema import StateError
from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.provider_outcomes import ProviderCallError
from compute_ops.providers.vast.vast_errors import VastApiError

__all__ = [
    "AcknowledgedError",
    "AdoptionDeclinedError",
    "CandidateStandsError",
    "ConfigError",
    "ConfirmationRequiredError",
    "DestructionDeclinedError",
    "FingerprintError",
    "ForgetDeclinedError",
    "LiveMatchError",
    "NativeIdError",
    "NoRecordsError",
    "NothingRecordedError",
    "PresenceUnknownError",
    "ProviderCallError",
    "Refusal",
    "RefusedError",
    "ResourceConflictError",
    "ResourceId",
    "ResourceKind",
    "SelectionError",
    "SettlementDeclinedError",
    "SshError",
    "StateError",
    "StillOnAccountError",
    "Target",
    "TargetGoneError",
    "UnseenPendingError",
    "UnverifiedAbsenceError",
    "UnverifiedPinError",
    "VastApiError",
    "WriterBusyError",
]
