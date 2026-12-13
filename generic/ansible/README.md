# Generic Ansible content

The Ansible building blocks shared by every workflow, none of which hold any
knowledge of the specific program they are used to run.

## Connection plumbing

`ansible.cfg`, at the project root, holds connection policy alone: host key
checking stays on, and `IdentitiesOnly` makes the configured key the only key
ever offered. No operator-specific value appears in it.

`add_host.yml` bridges one rented instance into Ansible's in-memory
inventory. A playbook that works on an instance includes it first, passing
what the lifecycle layer already holds:

- `instance_vast_id` — the instance's vast.ai identifier;
- `instance_host` and `instance_port` — the proxy host and port vast.ai
  handed out;
- `instance_user` — the user to connect as;
- `instance_ssh_private_key` — the configured SSH private key path;
- `instance_known_hosts_file` — the per-instance known-hosts file recorded
  when the lifecycle layer first connected.

The bridge refuses to add an instance whose host key was never recorded, so
host key checking is never weakened to reach an instance. Later plays target
the added host by name, or the `rented` group.

## Roles

- `system_packages` — installs a caller-supplied list of system packages
  (`system_packages_list`). Which packages a program needs is that program's own
  knowledge; this role only knows how to install a list.
- `python_environment` — validates a persistent Python environment at
  `python_environment_path` against a caller-supplied package list
  (`python_environment_packages`) and smoke-check command
  (`python_environment_smoke_command`), rebuilding it from the
  same specification when validation fails. A recorded creation path that no
  longer matches the environment's current path counts as a failure, since
  such an environment is not relocatable.

## Preconditions

Both roles, and the bridge, run only after the readiness waiting and the
mounted-volume confirmation have already succeeded. They take every connection
detail as explicit input and discover none independently.
