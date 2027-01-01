"""The client every vast.ai call goes through.

It holds only the plumbing --- a transport, a credential, where the API lives,
and how transient failures are recovered from --- and knows nothing about any
individual endpoint. The calls themselves are ordinary functions elsewhere in
this package, each taking one of these as its first argument, so that each
remains directly usable on its own.

The key is supplied as an argument. This class never reads it from `pass`, or
from anywhere else, so one of these can be constructed in a test with no
credential store involved at all. Every call is made from wherever this object
lives --- the operator's own machine --- and never from a rented instance.
"""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.providers.vast.reply_text import shown_reply
from compute_ops.providers.vast.retry import send_with_retries
from compute_ops.providers.vast.vast_errors import MissingCredentialError
from compute_ops.providers.vast.vast_requests import build_request
from compute_ops.providers.vast.vast_responses import decoded_payload

if TYPE_CHECKING:
    from compute_ops.core.retry_recovery import Recovery
    from compute_ops.providers.vast.api_call import ApiCall
    from compute_ops.providers.vast.http_transport import HttpTransport
    from compute_ops.providers.vast.http_types import HttpResponse

DEFAULT_BASE_URL = "https://console.vast.ai"


class VastClient:
    """Carries out described calls against vast.ai, with shared recovery."""

    def __init__(
        self,
        transport: HttpTransport,
        api_key: str,
        recovery: Recovery,
        base_url: str = DEFAULT_BASE_URL,
    ) -> None:
        """Store what this client works through, and refuse an absent key.

        Refusing here rather than at the first call means the complaint names
        the missing credential, instead of arriving later as an authentication
        error that looks like a different problem entirely.
        """
        if not api_key.strip():
            raise MissingCredentialError
        self._transport = transport
        self._api_key = api_key
        self._recovery = recovery
        self._base_url = base_url

    def without_retries(self) -> VastClient:
        """Return a client over the same transport which makes one attempt only."""
        policy = replace(self._recovery.policy, max_attempts=1)
        once = replace(self._recovery, policy=policy)
        return VastClient(self._transport, self._api_key, once, self._base_url)

    def _exchange(self, call: ApiCall) -> HttpResponse:
        request = build_request(call, self._base_url, self._api_key)
        return send_with_retries(
            self._transport,
            request,
            call.kind,
            call.description,
            self._recovery,
        )

    def perform(self, call: ApiCall) -> object:
        """Carry out one call and return the data vast.ai answered with."""
        response = self._exchange(call)
        return decoded_payload(response, call.description, self._api_key)

    def perform_shown(self, call: ApiCall) -> tuple[object, str]:
        """As ``perform``, with the whole reply as the operator may be shown it.

        For a create whose reply may still prove not to be a success.
        """
        response = self._exchange(call)
        payload = decoded_payload(response, call.description, self._api_key)
        return payload, shown_reply(response.status, response.body)
