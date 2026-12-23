#!/usr/bin/env python3
# Imported by the Vast rental adapter wherever recovery or cleanup may delete.
"""Pair a deletion port with an account proven at the moment of asking."""

from typing import TYPE_CHECKING

from compute_ops.providers.base.provider_failures import ProviderFailure
from compute_ops.providers.vast.destroy_resume import vast_resolver
from compute_ops.providers.vast.rental_adapter_runtime import PROVIDER

if TYPE_CHECKING:
    from compute_ops.core.destroy_resume_results import Resolved
    from compute_ops.providers.vast.rental_adapter_runtime import Runtime


def resolved(run: Runtime, provider: str) -> Resolved | None:
    """Return the port for Vast under a fresh proof; foreign providers never."""
    if provider != PROVIDER:
        return None
    proof = run.check_access()
    if isinstance(proof, ProviderFailure):
        return None
    return vast_resolver(run.client, proof)(provider)
