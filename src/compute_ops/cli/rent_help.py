#!/usr/bin/env python3
# Imported by compute_ops.cli.rent for its --help text.
"""Document the rental's selectors, questions and exit codes."""

RENT_HELP = """Rent exactly the instance offer named as <provider>:<handle>.

One real rental without a volume became ready and accepted an SSH login as root.
One real run with volumes also worked: a new volume, then a second instance on
it, which still held the data. Each was on one host; on another machine a rental
may still fail.

This spends money. The offer is checked again and never replaced by another.
A machine on the blacklist is refused before you are asked to consent, and
checked again up to the create request; the message gives the reason and the
command which removes the entry. While the blacklist cannot be read, every
rental is refused. --yes changes neither.

A rental adds its machine by itself when Vast reports that the startup failed,
or the startup limit is reached and the last SSH login attempt was not refused,
and at no other ending. The limit cannot tell a machine which does not answer
from a network of yours which blocks SSH; if several rentals in a row end so,
look at blacklist list. The result says so. The entry stays until you remove it
with blacklist remove. This has been tested only with simulated replies.

--gpu-count, --min-gpu-ram-gb, --disk-gb and --image default to the config keys
of the same name. A volume is asked for only with --volume <provider>:<id> or
--create-volume. Either needs --mount-path (config key mount_path).
--new-volume-gb (config key new_volume_gb) and --volume-offer apply to
--create-volume only.

--create-volume buys the volume first, on the machine of the offer, then the
instance which mounts it. A volume which cannot be shown to be the one asked for
is left unresolved: it may bill, and nothing is sent again. A later rent-instance
looks for it again. A failed rental tries to delete the new volume, unless it
sees another instance using it: that volume is kept and billing until
destroy-volume. Destroying the instance later keeps the volume too, and --volume
attaches it again.

--volume attaches a volume you already have. It needs an offer on that volume's
machine (search --volume <provider>:<id> lists them), and the volume must be
free. That is checked again before the instance is created, and the rental fails
if the volume then lists any instance but the new one. The volume keeps billing,
and a failed rental never deletes it. Before consent the terms show the size
Vast lists now, its status and, where the purchase is recorded here, the rates
accepted then. The prices shown do not include its storage. Attaching a volume
has worked in one real run; refusals and failures have been tested only with
simulated replies.

The terms are shown before the rental is sent. Unfinished earlier work is
handled first and may delete resources without a question. --yes consents to
the rental only: it never acknowledges outstanding charges or chooses to retry
an unresolved create, which are asked at a terminal.

Once the instance is recorded, standard error shows the accepted offer, then the
new instance's ID and the startup limit; it bills from then. At a terminal,
startup progress follows. A refused SSH key is tried again for up to 600 seconds
from the first refusal after Vast reports the instance running; the startup limit
can end the wait sooner. The rental then fails, says why and tries to destroy the
instance.

Before a rental is cleaned up, one line on standard error says why and what
Ctrl-C does now. If the cleanup started by itself, the first Ctrl-C does not stop
it and a second one does. If your Ctrl-C started it, the next one stops it.
Stopping it may leave an instance billing. The next rent-instance takes the
cleanup up: after an acknowledged delete it only reads the list, otherwise it
tries again. That may not end the billing.

Where the state directory holds no state yet, a terminal question first asks to
create it for the proven Vast account and shows where it will be stored, which
must be persistent local storage at the same path after restarts. It also asks
you to declare a parent entry durable only when the boundary cannot be verified.
--yes never answers it. Without a proven account owner nothing is created.

\b
Exit codes: 0 the instance is ready, 1 refused, failed or not ready,
2 invalid usage.
"""
