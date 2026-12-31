#!/usr/bin/env python3
# Name what one adoption asks of a provider, of its caller and what it returns.
"""Typed request, read-only provider port, observed evidence and typed result."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from decimal import Decimal

    from compute_ops.core.confirmation import Confirmation
    from compute_ops.core.state.adoption_lookup import Disposition
    from compute_ops.core.state.resources import Resource, Target
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.base.identity import ResourceId, ResourceKind
    from compute_ops.providers.base.provider_observation import LookupResult


@dataclass(frozen=True, slots=True)
class AdoptRequest:
    """The one explicit kind and qualified opaque ID the operator named."""

    kind: ResourceKind
    identity: ResourceId

    @property
    def qualified(self) -> str:
        """Return the provider-qualified ID as an operator types it."""
        return f"{self.identity.provider}:{self.identity.native_id}"


@dataclass(frozen=True, slots=True)
class Exposure:
    """Continuing charges and listed size shown now; None means none was reported."""

    hourly: Decimal | None = None
    currency: str | None = None
    size_gb: int | None = None  # a volume's listed size, never a saved one


class AdoptionPort(Protocol):
    """Read-only provider evidence for one account; nothing here can change it."""

    @property
    def provider(self) -> str:
        """Name the provider whose account this port reads."""
        ...

    def find(self, kind: ResourceKind, native_id: str) -> LookupResult[Target]:
        """Read one exact ID, reporting the label it actually carries."""
        ...

    def find_label(self, kind: ResourceKind, label: str) -> LookupResult[Target]:
        """Look one exact label up in a complete listing of that kind."""
        ...

    def exposure(self, kind: ResourceKind, native_id: str) -> Exposure:
        """Report what the last exact read of the ID showed, independent of terms."""
        ...


@dataclass(frozen=True, slots=True)
class Evidence:
    """The live target as observed, uniquely labelled, with its known exposure."""

    target: Target
    exposure: Exposure


@dataclass(frozen=True, slots=True)
class Adoption:
    """Who verifies the account, what is read, and how the operator agrees."""

    access: StateAccess
    port: AdoptionPort
    confirmation: Confirmation


@dataclass(frozen=True, slots=True)
class AdoptionResult:
    """What was recorded, with the gaps that remain and the unchanged gate."""

    disposition: Disposition
    resource: Resource
    exposure: Exposure
    gaps: tuple[str, ...]
    recovery_pending: bool
    volumes: tuple[ResourceId, ...] = ()


class AdoptionDeclinedError(Exception):
    """Raised when what adoption would record was shown and not confirmed."""

    def __init__(self, what: str) -> None:
        """Record the target left alone."""
        self.what = what
        super().__init__(f"{what} was not confirmed; nothing was recorded")
