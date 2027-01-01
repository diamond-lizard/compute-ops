#!/usr/bin/env python3
# Classify one Vast mutation response without resending or settling state.
"""An acknowledgement, a missing target and an uncertain outcome are distinct."""

from dataclasses import dataclass, replace
from http import HTTPStatus
from typing import TYPE_CHECKING

from compute_ops.providers.base.provider_outcomes import DestroyResult
from compute_ops.providers.vast.offer_validation import is_offer_gone
from compute_ops.providers.vast.reply_text import showing
from compute_ops.providers.vast.vast_errors import (
    ApiStatusError,
    MalformedResponseError,
    VastApiError,
)
from compute_ops.providers.vast.vast_payloads import field_under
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


def wordless(error: VastApiError, candidate: str | None) -> VastApiError:
    """Keep the facts of a failed create and none of the words of its reply."""
    gone = False
    if isinstance(error, ApiStatusError):
        gone = is_offer_gone(error)
        bare: VastApiError = ApiStatusError(error.description, error.status, None, "")
    else:
        bare = error
    bare.provider_failure = replace(
        error.provider_failure, offer_gone=gone, candidate_id=candidate
    )
    return bare


def instance_create_id(client: VastClient, call: ApiCall) -> int:
    """Decode an instance create; no reply to a sent create proves a rejection.

    A reply can hold a secret, so a failure is raised outside the handler of
    the error that quoted it: nothing of it stays as cause or context.
    """
    try:
        payload, shown = client.perform_shown(call)
    except VastApiError as error:
        failed = wordless(error, error.new_contract)
    else:
        return _created(payload, shown, call.description)
    raise failed


def _created(payload: object, shown: str, description: str) -> int:
    """Return the new ID of an affirmed create, which is a positive whole number.

    A reply that is not a proven success carries ``shown`` for the operator only.
    """
    kept = new_contract_in(payload)
    try:
        require_success(payload, description)
    except MalformedResponseError as error:
        error.provider_failure = replace(error.provider_failure, candidate_id=kept)
        raise showing(error, shown) from None
    if kept is None:
        unnamed = MalformedResponseError(description, "invalid new instance identifier")
        raise showing(unnamed, shown)
    return int(kept)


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
