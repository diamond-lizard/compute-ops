#!/usr/bin/env python3
# Classify one Vast mutation response without resending or settling state.
"""An acknowledgement, a missing target and an uncertain outcome are distinct."""

from dataclasses import dataclass, replace
from http import HTTPStatus
from typing import TYPE_CHECKING

from compute_ops.providers.base.provider_failures import RejectionCertainty
from compute_ops.providers.base.provider_outcomes import DestroyResult
from compute_ops.providers.vast.offer_validation import OFFER_GONE_CODE
from compute_ops.providers.vast.vast_errors import (
    ApiStatusError,
    MalformedResponseError,
)
from compute_ops.providers.vast.vast_payloads import field_under, whole_number_under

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
    """Decode an instance create, retaining only endpoint-specific rejection proof."""
    try:
        payload = client.perform(call)
    except ApiStatusError as error:
        if error.status == HTTPStatus.NOT_FOUND and error.error_code == OFFER_GONE_CODE:
            error.provider_failure = replace(
                error.provider_failure,
                rejection=RejectionCertainty.PROVEN_REJECTED,
            )
        raise
    require_success(payload, call.description)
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
