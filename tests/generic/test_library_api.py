#!/usr/bin/env python3
# Check how a supported session is opened and what its account proof is asked.
"""A real session never reaches the provider: each call stops before a request."""

import json
import subprocess
import sys
from itertools import count
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from compute_ops.api import LocalState, RetryConfig, open_vast_session
from compute_ops.types import VastApiError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

SOURCE = Path(__file__).resolve().parents[2] / "src"
RETRY = RetryConfig(initial_backoff_seconds=1, max_backoff_seconds=1, max_attempts=1)
CHILD = """
import io, json, sys
from itertools import count
from pathlib import Path
sys.path.insert(0, sys.argv[1])
def barrier(event, args):
    if event in ("socket.connect", "socket.getaddrinfo", "socket.bind"):
        raise RuntimeError("the network is barred")
sys.addaudithook(barrier)
from compute_ops import Confirmation, ResourceId, ResourceKind, VerifiedAccount
from compute_ops.api import LocalState, RetryConfig, open_vast_session
from compute_ops.lifecycle import DeleteBudget, DestroyPolicy, destroy
from compute_ops.types import StateError, Target
class Terminal(io.StringIO):
    def isatty(self):
        return True
asked = []
def prove(key):
    asked.append(key)
    return VerifiedAccount("vast", "0009:wrong", 1_700_000_000_000_000)
local = LocalState(Path(sys.argv[2]), count(1).__next__)
target = Target(ResourceId("vast", "9"), ResourceKind.INSTANCE)
yes = Confirmation(ask=lambda _: "yes", output=io.StringIO(), input_stream=Terminal())
policy = DestroyPolicy(DeleteBudget(1, 0))
with open_vast_session("not-a-real-key", prove, local, RetryConfig(1, 1, 1)) as session:
    try:
        destroy(session, target, yes, policy)
    except StateError as error:
        print(json.dumps({"asked": asked, "refusal": str(error)}))
"""


def test_a_blank_key_is_refused_when_the_session_is_opened(
    installed_site: Site,
) -> None:
    local = LocalState(installed_site.access.root, count(1).__next__)
    opened = open_vast_session("  ", lambda _: None, local, RETRY)
    with pytest.raises(VastApiError), opened:
        pytest.fail("a session opened without a key")


def test_proof_of_another_account_is_refused_before_any_request(
    installed_site: Site, tmp_path: Path
) -> None:
    root = str(installed_site.access.root)
    done = subprocess.run(  # noqa: S603
        [sys.executable, "-I", "-B", "-c", CHILD, str(SOURCE), root],
        env={"HOME": str(tmp_path)},
        capture_output=True,
        check=True,
    )
    report = json.loads(done.stdout)
    assert report["asked"] == ["not-a-real-key"]
    assert "Account binding mismatch" in report["refusal"]
