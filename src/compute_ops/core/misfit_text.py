#!/usr/bin/env python3
# Imported wherever advice concerns an instance whose saved records disagree.
"""The console comes first; then only forced forgetting works on such records."""

UNDESTROYABLE = "can neither destroy nor keep it"


def unfit(command: str, target: str) -> str:
    """Say what to do about an instance whose saved records disagree."""
    return (
        f"Its saved records do not fit together, so compute-ops {UNDESTROYABLE}. "
        "Destroy it in the Vast console if it is not needed. Once the "
        f"console is checked, '{command} forget --instance {target} --force' "
        "discards its records, which does not prove that it is gone. If that ID "
        "leads to two instances, the command says which ID to use."
    )
