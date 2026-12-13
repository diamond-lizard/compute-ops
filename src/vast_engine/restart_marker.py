"""Telling whether an instance has restarted since a run was launched.

A rented instance is a container, and that rules out most of the obvious
answers: the host kernel's boot identifier, its boot time and its uptime all
belong to the machine underneath and survive a container restart untouched, so
comparing any of them would report a restart as if nothing had happened.

What does change is the container's own first process. It is replaced when the
container starts again, and the kernel reports when it started, counted from
the host's boot --- a number that also differs between two containers started at
different moments on the same machine.

The field is read positionally, after everything up to the last bracket has been
discarded, because a process name may itself contain spaces and brackets and
would otherwise shift every field after it.
"""

from vast_engine.instance_access import Access
from vast_engine.run_errors import RestartMarkerUnavailableError

MARKER_COMMAND = "sed 's/.*) //' /proc/1/stat | cut -d' ' -f20"


def current_marker(access: Access) -> str | None:
    """Return the instance's restart marker now, or None if it would not say.

    Not knowing and having changed are different answers, and only the caller
    can decide what to make of the first, so it is reported rather than guessed
    at here.
    """
    asked = access.transport.run(access.target, MARKER_COMMAND)
    if asked.status != 0:
        return None
    return asked.stdout.strip() or None


def read_marker(access: Access) -> str:
    """Return the instance's restart marker, insisting that it has one."""
    marker = current_marker(access)
    if marker is None:
        raise RestartMarkerUnavailableError(access.instance_vast_id)
    return marker
