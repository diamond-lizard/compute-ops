#!/usr/bin/env python3
# Import compute_ops.api_outcomes to read what an operation reported.
"""Public result types of lifecycle operations and of restoring a backup."""

from compute_ops.core.adoption_types import AdoptionResult, Exposure
from compute_ops.core.create_attempt_types import Unresolved
from compute_ops.core.failed_startup import Blacklisting
from compute_ops.core.host_key_record_types import Recorded as HostKeyRecorded
from compute_ops.core.host_key_record_types import RecordOutcome
from compute_ops.core.recovery.install_kinds import Decision, Difference, RefusalKind
from compute_ops.core.recovery.install_published import (
    Installed,
    InstalledDisposalPending,
    PublicationUncertain,
)
from compute_ops.core.recovery.install_results import (
    Changed,
    Declined,
    IncomingMismatch,
    IncomingUnverified,
    Refused,
)
from compute_ops.core.recovery.restore_results import Restored, RestoreResult
from compute_ops.core.recovery.restore_results import exit_status as restore_exit
from compute_ops.core.rent_delivery_types import Delivery
from compute_ops.core.rent_delivery_types import Status as DeliveryStatus
from compute_ops.core.rent_types import RentResult
from compute_ops.core.rent_types import Status as RentStatus
from compute_ops.core.rental_cleanup_report import CleanupResult
from compute_ops.core.rental_resource_report import ResourceReport
from compute_ops.core.retry_quit_choice import Disposition as RetryDisposition
from compute_ops.core.retry_quit_choice import Outcome as RetryOutcome
from compute_ops.core.state.adoption_lookup import Disposition as AdoptionDisposition
from compute_ops.core.state.readiness import Readiness
from compute_ops.core.state.resources import Provenance, Resource
from compute_ops.core.state.resources import Target as ResourceTarget
from compute_ops.core.terms_comparison import TermsComparison
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure

__all__ = [
    "AdoptionDisposition",
    "AdoptionResult",
    "Blacklisting",
    "Changed",
    "CleanupResult",
    "Decision",
    "Declined",
    "Delivery",
    "DeliveryStatus",
    "Difference",
    "Exposure",
    "FailureCause",
    "HostKeyRecorded",
    "IncomingMismatch",
    "IncomingUnverified",
    "Installed",
    "InstalledDisposalPending",
    "Provenance",
    "ProviderFailure",
    "PublicationUncertain",
    "Readiness",
    "RecordOutcome",
    "RefusalKind",
    "Refused",
    "RentResult",
    "RentStatus",
    "Resource",
    "ResourceReport",
    "ResourceTarget",
    "RestoreResult",
    "Restored",
    "RetryDisposition",
    "RetryOutcome",
    "TermsComparison",
    "Unresolved",
    "restore_exit",
]
