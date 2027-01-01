#!/usr/bin/env python3
# Name what the generated steps choose from.
"""Repeated entries make a plain reply the likely one."""

from hypothesis import strategies as st

# "ok-unlisted" is answered with an ID but not yet listed: that confirms an
# instance, and leaves a volume unclear. "unsent" is a hard kill after the
# attempt was saved and before anything was sent.
REPLIES = st.sampled_from(
    [
        *["ok"] * 6,
        "ok-unlisted",
        "lost-visible",
        "lost-hidden",
        "lost-never",
        "refused",
        "killed",
        "unsent",
    ]
)
# "lingers" acknowledges a delete but keeps listing the instance; "returns" drops
# it from the listing only until revealed; "blind" makes the account unreadable;
# "stuck" answers nothing conclusive.
FAULTS = st.sampled_from(
    [
        *[""] * 3,
        "before",
        "after",
        "stuck",
        "refused",
        "lingers",
        "returns",
        "blind",
    ]
)
PICKS = st.integers(0, 15)
# A rental which has work left stops the next one, so an example mostly admits
# only its first: a volume is there from the start and "existing" is weighted.
POLICIES = st.sampled_from(["fresh", "plain", "existing", "existing"])
STARTS = st.sampled_from(["empty", "outside", "outside", "adopted"])
