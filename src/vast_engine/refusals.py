"""The engine's own designed refusals, registered where they are generic.

These are outcomes the lifecycle reaches deliberately --- an offer gone
or unsuitable, a declined confirmation, a prompt with nobody at the
terminal to answer it, a configuration that is missing, unedited, or
unusable, a credential that could not be obtained, cache means that
contradict the plan, no capacity on the machine, an unreachable,
untrusting, vanished, or dead-end-state instance, a reuse question the
account would not answer, a preparation or launch that could not
proceed, an answer that could not be had or could not be read, and an
account that never answered at all after its retries ran out. Each
writes a sentence meant to be read; none of them is ever a traceback.

The catalogue lives beside the lifecycle it belongs to, so a copied
engine carries its complete enforced set; an adaptation extends this
tuple with the outcomes only its own command surface can reach.
"""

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
from vast_engine.output_directory import OutputDirectoryError
from vast_engine.rent import RentalDeclinedError
from vast_engine.retry_errors import TransientFailurePersistedError
from vast_engine.run_errors import RestartMarkerUnavailableError, RunLaunchError
from vast_engine.run_staging import StageError
from vast_engine.run_workspace import RunPathOnVolumeError
from vast_engine.ssh_access import SshKeyUnusableError
from vast_engine.ssh_errors import SshError
from vast_engine.vast_errors import (
    ApiStatusError,
    MalformedResponseError,
    MissingCredentialError,
)
from vast_engine.volume_action import VolumeMeansError
from vast_engine.volume_capacity import NoVolumeCapacityError
from vast_engine.volume_contents import WorkspaceIncompleteError
from vast_engine.volume_reuse import ReuseUndeterminedError

REFUSALS = (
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
    OutputDirectoryError,
    StageError,
    RunPathOnVolumeError,
    RestartMarkerUnavailableError,
    RunLaunchError,
    SshKeyUnusableError,
    VolumeNotMountedError,
    WorkspaceIncompleteError,
    VolumeMeansError,
    NoVolumeCapacityError,
    ReuseUndeterminedError,
    InstanceAbsentError,
    ForgetDeclinedError,
    NothingRecordedError,
    StillOnAccountError,
    TransientFailurePersistedError,
)
