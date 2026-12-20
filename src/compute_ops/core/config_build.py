"""Building the typed generic configuration out of parsed configuration data.

Validation happens here, once, so that everything downstream can rely on having
values of the right kind rather than re-checking. A setting that is missing, of
the wrong type, unusable, or left at the example's placeholder stops the run
with a message naming that setting.
"""

from pathlib import Path
from typing import TYPE_CHECKING

from compute_ops.core.config_errors import InvalidSettingError
from compute_ops.core.config_schema import GenericConfig, RetryConfig
from compute_ops.core.config_values import text, whole_number

if TYPE_CHECKING:
    from collections.abc import Mapping

GENERIC_SECTION = "generic"


def setting_path(name: str) -> str:
    """Return the dotted path of one generic setting, for error messages."""
    return f"{GENERIC_SECTION}.{name}"


def build_generic_config(data: Mapping[str, object]) -> GenericConfig:
    """Validate the generic section of parsed data and return it as a structure."""
    return GenericConfig(
        vast_api_key_pass_entry=text(data, setting_path("vast_api_key_pass_entry")),
        ssh_private_key_path=_private_key_path(data),
        instance_disk_gb=whole_number(data, setting_path("instance_disk_gb")),
        volume_size_gb=whole_number(data, setting_path("volume_size_gb")),
        volume_mount_path=_mount_path(data),
        readiness_timeout_seconds=whole_number(
            data, setting_path("readiness_timeout_seconds")
        ),
        status_check_interval_seconds=whole_number(
            data, setting_path("status_check_interval_seconds")
        ),
        retry=_build_retry(data),
    )


def _private_key_path(data: Mapping[str, object]) -> Path:
    """Return the configured SSH private key path, with any leading ~ expanded."""
    return Path(text(data, setting_path("ssh_private_key_path"))).expanduser()


def _mount_path(data: Mapping[str, object]) -> str:
    """Return the volume mount path, which must be absolute on the instance."""
    path = setting_path("volume_mount_path")
    value = text(data, path)
    if not value.startswith("/"):
        raise InvalidSettingError(path, "be an absolute path")
    return value


def _build_retry(data: Mapping[str, object]) -> RetryConfig:
    """Return the retry limits as a structure of their own."""
    return RetryConfig(
        initial_backoff_seconds=whole_number(
            data, setting_path("retry.initial_backoff_seconds")
        ),
        max_backoff_seconds=whole_number(
            data, setting_path("retry.max_backoff_seconds")
        ),
        max_attempts=whole_number(data, setting_path("retry.max_attempts")),
    )
