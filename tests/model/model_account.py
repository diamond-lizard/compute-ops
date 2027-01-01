#!/usr/bin/env python3
# Answer the adoption reads from the scripted account.
"""Only shown resources are found; nothing here changes the account."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from model_creates import Creating

from compute_ops.core.adoption_types import Exposure
from compute_ops.core.state.resources import Target
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
)

if TYPE_CHECKING:
    from compute_ops.providers.base.identity import ResourceKind
    from compute_ops.providers.base.provider_observation import LookupResult


@dataclass(slots=True)
class Account(Creating):
    """The account as the adoption port reads it."""

    provider: str = "vast"

    def find(self, kind: ResourceKind, native_id: str) -> LookupResult[Target]:
        """Read one exact shown ID with its label."""
        self.tick()
        key = (kind.value, native_id)
        if key not in self.visible():
            return CompleteNegative()
        found = Target(ResourceId("vast", native_id), kind, self.live[key])
        return ExactMatch(found)

    def find_label(self, kind: ResourceKind, label: str) -> LookupResult[Target]:
        """Look one exact label up among the shown resources of this kind."""
        self.tick()
        key = self.named(kind, label)
        return CompleteNegative() if key is None else self.find(kind, key[1])

    def exposure(self, kind: ResourceKind, native_id: str) -> Exposure:  # noqa: ARG002
        """Report no rate."""
        return Exposure()
