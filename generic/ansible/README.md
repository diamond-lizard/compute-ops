# Generic Ansible content

Provider-neutral connection and package setup for rented instances.

## Connection plumbing

`ansible.cfg`, at the project root, holds connection policy alone: host key
checking stays on, and `IdentitiesOnly` makes the configured key the only key
ever offered. No operator-specific value appears in it.

`add_host.yml` bridges one rented instance into Ansible's in-memory
inventory. A playbook that works on an instance includes it first, passing
what the lifecycle layer already holds:

- `instance_id` — the instance's provider-qualified identity;
- `instance_host` and `instance_port` — the proxy host and port the provider
  handed out;
- `instance_user` — the user to connect as;
- `instance_ssh_private_key` — the configured SSH private key path;
- `instance_known_hosts_file` — the validated known-hosts path the library
  returned for the instance's recorded host key. It is opaque, absolute and in
  OpenSSH format: never build, search for or modify it, and do not rely on its
  directory or file name.

The library returns that path only while the instance's recorded host key is
current for its present endpoint. The bridge refuses to add an instance whose
file is missing or empty, so host key checking is never weakened to reach an
instance. Later plays target the added host by name, or the `rented` group.

## System packages role

`system_packages` expects a root connection and installs the packages in
`system_packages_list` with the target's system package manager. Optionally,
`system_packages_python_packages` installs Python packages system-wide with
`uv`. The target image must already provide `uv`; there is no fallback
installer. The Python package task does not run in check mode.

Set `system_packages_shell_block_lines` to manage a shell configuration block.
The default path is `/root/.bashrc`; override it with
`system_packages_shell_path`. Set `system_packages_shell_marker` to identify
this caller's block. The marker must contain `{mark}` and defaults to
`# {mark} managed shell setup`. Keep the marker stable across runs to update
the same block.

Use the bridge and role only after SSH readiness and, if applicable, mount
verification succeed. The optional `tests/ansible/exercise_generic_roles.yml`
playbook uses localhost in check mode and is not part of the default suite.
