#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_cleanup_keygen_missing.py
"""Without ssh-keygen the advised destroy command must still work."""

from typing import TYPE_CHECKING

from fake_openssh import FakeOpenSsh
from library_api_support import answering, rig_session
from local_failure_ports import Deletable
from vast_rental_adapter_support import Rig

from compute_ops import ResourceId, ResourceKind
from compute_ops.core.rent_delivery_types import Status
from compute_ops.lifecycle import DeleteBudget, DestroyPolicy, destroy
from compute_ops.types import Target

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.command_runner import CommandResult


class NoKeygen(FakeOpenSsh):
    """A machine whose ssh-keygen vanished after the rental's launch check."""

    def keygen(self, path: Path) -> CommandResult:
        """Fail to launch."""
        raise FileNotFoundError(2, "No such file or directory", str(path))


def test_the_instance_is_kept_and_destroy_instance_then_removes_it(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path, wire=Deletable(), ssh=NoKeygen())
    done = rig.rent().delivery
    assert done is not None
    assert done.status is Status.FAILED
    assert "instance vast:4242 was not destroyed" in done.detail
    assert rig.wire.sent("DELETE") == []
    target = Target(ResourceId("vast", "4242"), ResourceKind.INSTANCE)
    policy = DestroyPolicy(DeleteBudget(2, 5), lambda _: (), lambda _: None)
    destroy(rig_session(rig), target, answering("yes"), policy)
    assert len(rig.wire.sent("DELETE")) == 1
