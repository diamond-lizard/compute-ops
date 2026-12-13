"""What the workspace volume holds, and where on it each thing lives.

The volume is one workspace, mounted at the same absolute path on every
instance so that paths recorded inside environments and scripts stay
valid:

- ``speakjump4/``  --- the checkout of speakjump4's source. Its ``.venv``
  (uv's own default location) is the project environment, produced by
  ``uv sync`` from the checkout's lockfile and therefore matching
  whichever revision is checked out.
- ``uv-cache/``    --- uv's download cache, shared by every sync in every
  directory on the machine, so repeated or switched revisions cost
  seconds instead of gigabytes.
- ``weights/``     --- cached model weights, laid out by speakjump4's own
  downloader; this project points that download here rather than
  duplicating it, so the layout within belongs to whatever does the
  downloading.

What a verification of this workspace must find is therefore presence of
the three markers below --- not an allowlist of contents, which no longer
exists now that the environment is derived from the checkout rather than
curated alongside it.
"""

CHECKOUT_DIR = "speakjump4"
UV_CACHE_DIRNAME = "uv-cache"
WEIGHTS_DIR = "weights"
VENV_DIR = ".venv"
EPHEMERAL_ROOT = "/srv"


def checkout_path(mount_path: str) -> str:
    """Return where speakjump4's checkout lives on a workspace volume."""
    return f"{mount_path.rstrip('/')}/{CHECKOUT_DIR}"


def _root_of(mount_path: str | None) -> str:
    """Return the root every location composes from: the volume, or /srv."""
    return EPHEMERAL_ROOT if mount_path is None else mount_path


def checkout_destination(mount_path: str | None) -> str:
    """Return the checkout's location with and without a workspace volume.

    A volume-backed rental keeps the checkout on the volume; a deliberate
    no-volume rental still needs code to run, so its checkout mirrors the
    volume's layout under the ephemeral root for that instance's lifetime.
    """
    return checkout_path(_root_of(mount_path))


def venv_path(mount_path: str | None) -> str:
    """Return the project environment inside the checkout."""
    return f"{checkout_path(_root_of(mount_path))}/{VENV_DIR}"


def venv_bin(mount_path: str | None) -> str:
    """Return the environment's bin directory, for PATH and launches."""
    return f"{venv_path(mount_path)}/bin"


def uv_cache_path(mount_path: str | None) -> str:
    """Return where uv's download cache lives."""
    return f"{_root_of(mount_path).rstrip('/')}/{UV_CACHE_DIRNAME}"


def weights_path(mount_path: str | None) -> str:
    """Return where cached model weights live."""
    return f"{_root_of(mount_path).rstrip('/')}/{WEIGHTS_DIR}"


def shell_block_lines(mount_path: str | None) -> list[str]:
    """Return the managed lines that make interactive shells dev-ready.

    ``None`` means the ephemeral root ``/srv``: the same layout as a
    volume, nothing persisting beyond the instance.
    """
    return [
        f'export PATH="{venv_bin(mount_path)}:$PATH"',
        f'export UV_CACHE_DIR="{uv_cache_path(mount_path)}"',
    ]


def sync_environment(mount_path: str | None) -> dict[str, str]:
    """Return the environment a sync needs.

    ``None`` means the ephemeral root ``/srv``: the same layout as a
    volume, nothing persisting beyond the instance.
    """
    return {"UV_CACHE_DIR": uv_cache_path(mount_path)}


def uv_sync_log_path(mount_path: str | None) -> str:
    """Return where the environment sync's output is captured."""
    return f"{_root_of(mount_path).rstrip('/')}/uv-sync.log"


def uv_sync_status_path(mount_path: str | None) -> str:
    """Return where the environment sync's exit status lands."""
    return f"{_root_of(mount_path).rstrip('/')}/uv-sync.status"
