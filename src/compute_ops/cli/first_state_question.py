#!/usr/bin/env python3
# Imported by compute_ops.cli.action_binding to word the question it asks.
"""Say what creating a new database for records means and when to answer no."""

from typing import TYPE_CHECKING

from compute_ops.core.reports.report_text import line_safe

if TYPE_CHECKING:
    from compute_ops.cli.shown_storage import ShownStorage

_AFTER_ID = (
    "- sync to disk any unwritten changes in the state directory and in each",
    "  directory above it, up to and including the storage named above, to help",
    "  the new records survive a crash",
    "It will not copy anything, and it will leave your other files and",
    "directories alone. This costs nothing and changes nothing at Vast. The",
    "records stay even if you decline a later question.",
    "Answer no if the account or the storage is not the right one.",
)
_EARLIER_LINKED = (
    "IF YOU HAVE RENTED OR ADOPTED ANYTHING WITH THIS PROGRAM BEFORE, your",
    "earlier records are missing or somewhere else. Those instances and volumes",
    "may still be billing, and the new records would not show them. Answer no,",
    "then check that state_dir is right, where the link leads, and that the disk",
    "is mounted. Answer yes only if you mean to start again without the earlier",
    "records, and have checked on Vast's website what still exists.",
)
_EARLIER = (
    "IF YOU HAVE RENTED OR ADOPTED ANYTHING WITH THIS PROGRAM BEFORE, your",
    "earlier records are missing or somewhere else. Those instances and volumes",
    "may still be billing, and the new records would not show them. Answer no,",
    "then check that state_dir is right and that the disk is mounted. Answer yes",
    "only if you mean to start again without the earlier records, and have",
    "checked on Vast's website what still exists.",
)


def first_state_question(shown: ShownStorage, account: str) -> str:
    """Return the whole question about creating state for ``account``.

    It ends with a line break, which separates it from the prompt.
    """
    linked = shown.linked()
    lines = [
        "No records were found in the state directory:",
        f"  {shown.root}",
        *linked,
        "",
        *shown.notice(),
        "",
        "If you answer yes, this program will:",
        "- create a new database for its records in the state directory, tied to",
        f"  Vast account ID {account}; it will not include anything from an earlier",
        "  database",
        "- create the state directory first, if it does not exist",
        *_AFTER_ID,
        "",
        *(_EARLIER_LINKED if linked else _EARLIER),
        "",
    ]
    return "\n".join(map(line_safe, lines))
