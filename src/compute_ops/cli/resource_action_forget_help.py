#!/usr/bin/env python3
# Imported by resource_action_forget: the text `compute-ops forget --help` prints.
"""Kept apart from the command so that each stays small."""

from typing import Final

HELP: Final = """Discard one local record that the account no longer backs.

Give exactly one selector. Without --force a resource is forgotten only when a
complete listing shows it absent. A rental attempt is a request to rent an
instance, or to create a volume, whose outcome is unknown, named by the
32-character ID that compute-ops printed. An instance attempt is released only
when no instance carries its label; its request may still succeed later and
bill. Nothing is destroyed then, but a later rental may automatically delete the
new volume made for that rental attempt. --rental-attempt may ask you to dismiss
a saved instance ID; a wrong answer can leave an untracked instance billing.
Vast is not proven to return volume names, so no listing shows that a volume
attempt created nothing. It is released only on your answer, after the whole
volume list was read: check the listed volumes in the Vast console first, as the
volume may still exist and bill.
Forgetting an instance the provider has never shown proves nothing about it:
check the Vast console first, as it may still exist and bill.
--force, with --instance only, discards an instance's local records although they
contradict each other, the instance is still listed or the listing cannot be
read. It sends nothing to Vast, so an instance which still runs keeps billing and
may go unnoticed. Check the Vast console first. It always needs an answer at a
terminal.
Confirmation is asked at a terminal; there is no --yes. An API key with
restricted permissions can hide resources, so a resource can look absent while
it still bills: if unsure, confirm in the Vast console first.

\b
Exit codes: 0 forgotten, 1 refused, declined or unverifiable, 2 invalid usage.
"""
