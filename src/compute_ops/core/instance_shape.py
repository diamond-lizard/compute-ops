"""The shape an instance comes up in, stated directly rather than saved anywhere.

Every value here is named in the creation request itself, taken from the
operator's own configuration: the image, the disk, which volume to attach and
where to mount it. Nothing is looked up from a saved configuration held on
vast.ai's side, so an instance's shape is defined in one place only.

The caller supplies the guest mount path for an attached volume.
"""

from dataclasses import dataclass

# Connections go through vast.ai's own SSH proxy rather than a port opened on
# the machine, since a proxied instance is reachable regardless of what the host
# allows through.
SSH_RUNTYPE = "ssh"

# vast.ai wraps every SSH session in tmux, and its tmux cannot start on the
# images this project uses: without a terminal it reports "not a terminal", and
# with one it reports its own forced terminal type unsuitable, so no command ---
# not even a liveness probe --- can ever run. The wrapper's documented switch
# is a file in root's home, created here at first boot by vast.ai's onstart
# hook, before any SSH session is attempted. Sessions then behave as plain sshd
# sessions, which is what survivable remote execution requires.
NO_AUTO_TMUX_ONSTART = "touch /root/.no_auto_tmux"

# A create that cannot be scheduled should fail, not leave a stopped instance
# whose storage is still billed. vast.ai documents cancel_unavail as true for an
# on-demand request whose target state is running; both are named here so that a
# changed default cannot alter that.
TARGET_STATE = "running"
CANCEL_UNAVAIL = True


@dataclass(frozen=True)
class VolumeAttachment:
    """Which volume an instance comes up with, and where it is mounted.

    Always a volume that already exists. vast.ai can also create one as part of
    creating an instance, which is deliberately not used: a volume made that way
    cannot be given a name, so it could carry no label of ours, and an
    interrupted attempt could never be traced back to what it created.
    """

    mount_path: str
    volume_id: int


def build_instance_shape(
    image: str,
    disk_gb: int,
    label: str,
    attachment: VolumeAttachment | None = None,
) -> dict[str, object]:
    """Return the creation request describing exactly one instance."""
    shape: dict[str, object] = {
        "image": image,
        "disk": disk_gb,
        "label": label,
        "runtype": SSH_RUNTYPE,
        "onstart": NO_AUTO_TMUX_ONSTART,
        "target_state": TARGET_STATE,
        "cancel_unavail": CANCEL_UNAVAIL,
    }
    if attachment is not None:
        shape["volume_info"] = volume_info(attachment)
    return shape


def volume_info(attachment: VolumeAttachment) -> dict[str, object]:
    """Return how vast.ai is told to attach an existing volume."""
    return {
        "create_new": False,
        "volume_id": attachment.volume_id,
        "mount_path": attachment.mount_path,
    }
