"""Preparing a run's output location on its instance.

A program that refuses missing output directories is common, and that
directory is environment the run needs rather than any part of the
program's own logic --- so resolving where outputs will land, making
sure that directory exists, belongs to the launch, the same way staging
inputs does.

A template beginning with ``~`` means the instance's own home, not a
literal directory named tilde: it is resolved against the remote ``$HOME``
before anything is built from it, so the command, the local record and
the retrieval instructions all name one and the same place.
"""

import posixpath
import shlex

from vast_engine.instance_access import Access
from vast_engine.run_spec import RunSpec


class OutputDirectoryError(Exception):
    """Raised when the run's output directory could not be created."""

    def __init__(self, directory: str, reason: str) -> None:
        """Record which directory failed, and what the instance said."""
        self.directory = directory
        reason_text = reason or "no explanation given"
        message = f"could not create output directory {directory}: {reason_text}"
        super().__init__(message)


def resolve_template(access: Access, template: str) -> str:
    """Return the template with a leading tilde made absolute."""
    if not template.startswith("~"):
        return template
    answer = access.transport.run(access.target, 'printf %s "$HOME"')
    if answer.status != 0 or not answer.stdout.strip():
        return template
    return answer.stdout.strip() + template[1:]


def ensure_output_directory(access: Access, directory: str) -> None:
    """Create one output directory on the instance, refusing to guess why not."""
    made = access.transport.run(
        access.target,
        f"mkdir -p {shlex.quote(directory)}",
    )
    if made.status != 0:
        raise OutputDirectoryError(directory, made.stderr.strip())


def prepare_output_location(access: Access, spec: RunSpec) -> None:
    """Ensure the output directory of an already-resolved spec exists."""
    template = spec.requested.get("output_template")
    if isinstance(template, str):
        ensure_output_directory(access, posixpath.dirname(template))
