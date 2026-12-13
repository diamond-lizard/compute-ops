"""The identifier one launched run is known by.

Generated here rather than derived from anything about the program being run,
so that this stays useful whatever that program turns out to be. It names the
run's own directory on the instance as well as its local record, so two runs
launched moments apart on the same instance can never be confused for one
another.
"""

import uuid


def new_run_id() -> str:
    """Return an identifier for one launched run.

    Unique across workflows, machines and instances alike: the same identifier
    names a directory on an instance and a record locally, and a collision in
    either place would attribute one run's outcome to another.
    """
    return uuid.uuid4().hex
