#!/usr/bin/env python3
# Compare account rotation through a fake directory and scripted Vast sessions.
"""An authenticated user is stable across keys, not proof of inventory ownership."""

import pytest
from account_cases import TOKENS, Registration, fake_accounts, user_response
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok, refused

from compute_ops.core.state.bindings import require_proof
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.vast.account_evidence import current_user_id
from compute_ops.providers.vast.fresh_account import AccountCheck
from compute_ops.providers.vast.vast_errors import VastApiError


def _vast_user(index: int, credential: str) -> str:
    transport = user_response(index)
    observed = current_user_id(scripted_client(transport, credential))
    (request,) = transport.requests
    assert request.method == "GET"
    assert request.url.endswith("/api/v0/users/current/")
    assert request.headers["Authorization"] == f"Bearer {credential}"
    assert request.body is None
    assert credential not in request.url
    return str(observed)


@pytest.mark.parametrize("vast", [False, True], ids=["fake", "vast"])
def test_rotation_keeps_subject_but_another_users_token_does_not(*, vast: bool) -> None:
    identities: tuple[str | ProviderFailure, ...]
    if vast:
        identities = tuple(
            _vast_user(i, credential) for i, credential in enumerate(TOKENS)
        )
    else:
        accounts = fake_accounts(Registration.PRESENT)
        identities = tuple(accounts.user(credential) for credential in TOKENS)
    first, rotated, other = identities
    assert isinstance(first, str)
    assert isinstance(other, str)
    assert first == rotated
    assert first != other


def test_failed_authentication_is_classified_and_does_not_echo_credential() -> None:
    token = "test-unknown-account-credential"
    fake = fake_accounts(Registration.PRESENT)
    assert fake.user(token) == ProviderFailure(FailureCause.AUTH)
    transport = ScriptedTransport([refused(401, "auth", f"key {token} refused")])
    with pytest.raises(VastApiError) as failure:
        current_user_id(scripted_client(transport, token))
    assert failure.value.provider_failure == ProviderFailure(FailureCause.AUTH)
    assert token not in str(failure.value)
    assert len(transport.requests) == 1


def test_successful_vast_user_read_is_not_writer_authority() -> None:
    transport = ScriptedTransport([ok('{"id":42}')])
    client = scripted_client(transport)
    assert current_user_id(client) == 42
    with pytest.raises(StateError, match="Verify the provider account"):
        require_proof(AccountCheck(client, None).proof())
    assert len(transport.requests) == 1
