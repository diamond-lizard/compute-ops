"""Writing a file so that it can never be found half-written.

Content is written to a temporary file beside the target, forced out to disk,
and then renamed over the target in one step. A reader therefore sees either
the previous content or the new content, never a partial mixture, even if the
process is killed at the worst possible moment.
"""

import json
import os
import tempfile
from pathlib import Path


def write_text_atomically(path: Path, content: str) -> None:
    """Write content to path via a temporary file in the same directory.

    The temporary file must share the target's directory, because a rename is
    only atomic within a single filesystem.
    """
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    handle, temporary_name = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    temporary_path = Path(temporary_name)
    try:
        _write_and_sync(handle, content)
        temporary_path.replace(path)
    finally:
        temporary_path.unlink(missing_ok=True)


def write_json_atomically(path: Path, payload: object) -> None:
    """Write payload as sorted, indented JSON, atomically.

    Sorted keys keep the file stable between writes, so that a diff shows what
    actually changed rather than a reshuffling.
    """
    write_text_atomically(path, json.dumps(payload, indent=2, sort_keys=True) + "\n")


def _write_and_sync(handle: int, content: str) -> None:
    """Write content through an open descriptor and force it out to disk.

    Without the flush and sync, a rename can land while the content it points
    at is still only in a buffer.
    """
    with os.fdopen(handle, "w", encoding="utf-8") as stream:
        stream.write(content)
        stream.flush()
        os.fsync(stream.fileno())
