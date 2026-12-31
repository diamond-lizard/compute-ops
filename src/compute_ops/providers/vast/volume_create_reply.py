#!/usr/bin/env python3
# Imported by compute_ops.providers.vast.vast_volumes: read one volume create reply.
"""The reply names the volume ``V.<id>``; that number is a claim, not a proof."""

import re
from collections.abc import Mapping
from typing import TYPE_CHECKING, Final

from compute_ops.providers.vast.mutation_responses import require_success, wordless
from compute_ops.providers.vast.vast_errors import VastApiError

if TYPE_CHECKING:
    from compute_ops.providers.vast.api_call import ApiCall
    from compute_ops.providers.vast.vast_client import VastClient

_NAMED: Final = re.compile(r"V\.([1-9][0-9]{0,18})")


def volume_create_number(client: VastClient, call: ApiCall) -> int | None:
    """Return the number an affirmed create names its volume by, else None.

    A failure is raised outside the handler of the error that quoted the reply,
    so nothing of the reply stays as cause or context, and it names no candidate.
    """
    try:
        payload = client.perform(call)
    except VastApiError as error:
        failed = wordless(error, None)
    else:
        require_success(payload, call.description)
        name = payload.get("volume_name") if isinstance(payload, Mapping) else None
        found = _NAMED.fullmatch(name) if isinstance(name, str) else None
        return None if found is None else int(found[1])
    raise failed
