"""A cursor that is neither null nor usable text gives no bandwidth total."""

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok

from compute_ops.providers.vast.vast_charges import bandwidth_charges
from compute_ops.providers.vast.vast_errors import MalformedResponseError


@pytest.mark.parametrize("token", ["5", '" "'], ids=["numeric", "blank"])
def test_an_unusable_cursor_gives_no_total(token: str) -> None:
    row = '{"source": "instance-9", "items": [{"type": "bwd", "amount": 0.25}]}'
    body = f'{{"results": [{row}], "total": 2, "next_token": {token}}}'
    transport = ScriptedTransport([ok(body)])
    with pytest.raises(MalformedResponseError, match="invalid charge cursor"):
        bandwidth_charges(scripted_client(transport), 9, 0, 1)
