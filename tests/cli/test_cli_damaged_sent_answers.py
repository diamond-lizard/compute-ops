#!/usr/bin/env python3
# Check the words for each thing a run may have sent before a record stopped it.
"""A lost or unrecorded answer is never worded as a delete which did nothing."""

import pytest

from compute_ops.cli.damaged_record_text import unfinishable
from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_damage import DestroyDamagedError
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.providers.base.identity import ResourceId, ResourceKind


@pytest.mark.parametrize(
    ("replies", "said"),
    [
        ((), "This run sent no delete."),
        ((None,), "This run may have sent a delete, but no answer to it was recorded."),
        (
            (Reply.UNKNOWN,),
            "This run sent a delete, but no usable answer to it came back.",
        ),
        ((Reply.REFUSED,), "This run sent a delete, and the provider refused it."),
        (
            (Reply.NOT_FOUND,),
            (
                "This run sent a delete, and the provider answered it by finding "
                "no such instance."
            ),
        ),
        (
            (Reply.UNKNOWN, Reply.DELETED),
            "This run sent 2 deletes, and the provider acknowledged the last one.",
        ),
        (
            (Reply.UNKNOWN, None),
            (
                "This run sent a delete and may have sent one more, for which no "
                "answer was recorded."
            ),
        ),
        (
            (Reply.UNKNOWN, Reply.REFUSED, None),
            (
                "This run sent 2 deletes and may have sent one more, for which no "
                "answer was recorded."
            ),
        ),
    ],
)
def test_each_answer_is_worded(replies: tuple[Reply | None, ...], said: str) -> None:
    target = Target(ResourceId("vast", "9"), ResourceKind.INSTANCE)
    error = DestroyDamagedError("The record is missing", replies)
    assert f"The record is missing. {said} compute-ops" in unfinishable(error, target)
