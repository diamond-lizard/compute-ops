"""Turning one described call into the request that carries it.

The API key enters here and nowhere else: one place builds the header that
carries it, so there is one place to check that nothing else ever copies it.
"""

import json
from typing import TYPE_CHECKING
from urllib.parse import urlencode

from compute_ops.providers.vast.http_types import DEFAULT_TIMEOUT_SECONDS, HttpRequest

if TYPE_CHECKING:
    from collections.abc import Mapping

    from compute_ops.providers.vast.api_call import ApiCall

JSON_CONTENT_TYPE = "application/json"


def build_request(
    call: ApiCall,
    base_url: str,
    api_key: str,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
) -> HttpRequest:
    """Return the request that carries out one described call."""
    return HttpRequest(
        method=call.method,
        url=build_url(base_url, call.path, call.query),
        headers=build_headers(api_key, has_body=call.payload is not None),
        body=encode_payload(call.payload),
        timeout_seconds=timeout_seconds,
    )


def build_url(base_url: str, path: str, query: Mapping[str, str]) -> str:
    """Return the full URL of a call, with any query parameters attached."""
    base = base_url.rstrip("/")
    if not query:
        return f"{base}{path}"
    return f"{base}{path}?{urlencode(dict(query))}"


def build_headers(api_key: str, *, has_body: bool) -> dict[str, str]:
    """Return the headers for one call, including the credential it needs.

    The key goes in a header rather than in the URL, where it would end up in
    logs and in browser history on its way through anything at all.
    """
    headers = {"Authorization": f"Bearer {api_key}", "Accept": JSON_CONTENT_TYPE}
    if has_body:
        headers["Content-Type"] = JSON_CONTENT_TYPE
    return headers


def encode_payload(payload: Mapping[str, object] | None) -> bytes | None:
    """Return a call's body as the JSON bytes that are actually sent."""
    if payload is None:
        return None
    return json.dumps(dict(payload)).encode("utf-8")
