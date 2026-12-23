#!/usr/bin/env python3
# Classify one Vast mutation response without resending or settling state.
"""An acknowledgement, a missing target and an uncertain outcome are distinct."""

from dataclasses import dataclass, replace
from http import HTTPStatus
from typing import TYPE_CHECKING

from compute_ops.providers.base.provider_outcomes import DestroyResult
from compute_ops.providers.vast.offer_validation import is_offer_gone
from compute_ops.providers.vast.vast_errors import (
    ApiStatusError,
    MalformedResponseError,
    VastApiError,
)
from compute_ops.providers.vast.vast_payloads import field_under, whole_number_under
from compute_ops.providers.vast.vast_responses import new_contract_in

if TYPE_CHECKING:
    from compute_ops.providers.vast.api_call import ApiCall
    from compute_ops.providers.vast.vast_client import VastClient


@dataclass(frozen=True, slots=True)
class DeleteResponse:
    """One delete response, preserving the diagnostic for a not-found reply."""

    result: DestroyResult
    not_found: ApiStatusError | None = None


def require_success(payload: object, description: str) -> None:
    """Require literal true; HTTP success alone does not acknowledge a mutation."""
    if field_under(payload, "success", description) is not True:
        raise MalformedResponseError(
            description, "no affirmative success acknowledgement"
        )


def instance_create_id(client: VastClient, call: ApiCall) -> int:
    """Decode an instance create; no reply to a sent create proves a rejection."""
    try:
        payload = client.perform(call)
    except VastApiError as error:
        gone = isinstance(error, ApiStatusError) and is_offer_gone(error)
        error.provider_failure = replace(
            error.provider_failure, offer_gone=gone, candidate_id=error.new_contract
        )
        raise
    try:
        require_success(payload, call.description)
    except MalformedResponseError as error:
        kept = new_contract_in(payload)
        error.provider_failure = replace(error.provider_failure, candidate_id=kept)
        raise
    identifier = whole_number_under(payload, "new_contract", call.description)
    if identifier <= 0:
        raise MalformedResponseError(
            call.description, "invalid new instance identifier"
        )
    return identifier


def delete_once(client: VastClient, call: ApiCall) -> DeleteResponse:
    """Return 404 separately; the caller must corroborate absence before settlement."""
    try:
        payload = client.perform(call)
    except ApiStatusError as error:
        if error.status == HTTPStatus.NOT_FOUND:
            return DeleteResponse(DestroyResult.NOT_FOUND, not_found=error)
        raise
    require_success(payload, call.description)
    return DeleteResponse(DestroyResult.ACKNOWLEDGED)
