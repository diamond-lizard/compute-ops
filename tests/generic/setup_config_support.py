#!/usr/bin/env python3
# Imported by the setup composition tests to write one usable settings file.
"""The SSH key pair and credential entry are synthetic."""

from base64 import b64encode
from typing import TYPE_CHECKING

from yaml import safe_dump

from compute_ops.config.generation import generate_config
from compute_ops.config.yaml_input import read_config_file

if TYPE_CHECKING:
    from pathlib import Path

_PUBLIC_BLOB = b"\0\0\0\x0bssh-ed25519\0\0\0\x20" + b"a" * 32
PUBLIC = "ssh-ed25519 " + b64encode(_PUBLIC_BLOB).decode("ascii")
ENTRY = "private-reference"


def configured(tmp_path: Path) -> Path:
    path = generate_config({}, home=tmp_path, selected=tmp_path / "setup.yml")
    private = tmp_path / "key"
    private.write_bytes(b"not a real key: synthetic test material")
    private.with_suffix(".pub").write_text(PUBLIC + " local", encoding="utf-8")
    config = dict(read_config_file(path))
    config.update(
        ssh_private_key_path=str(private),
        providers={"vast": {"api_key_pass_entry": ENTRY}},
    )
    path.write_text(safe_dump(config), encoding="utf-8")
    return path


def read_key(entry: str) -> str:
    assert entry == ENTRY
    return "injected-test-key"
