# Setup

Read the [current limits](../README.md#current-limits-read-this-first) first.
Completing this setup does not make the tool ready for paid operation.
`rent-instance` spends real money.

## Requirements

Everything needs Python 3.14.10 or newer. These instructions use `uv`. Other
prerequisites depend on what you do:

| Operation | Also needs |
| --- | --- |
| `init-config` | Nothing more |
| `search` | A Vast API key in [`pass`](https://www.passwordstore.org/) |
| `setup-check` | The API key in `pass`, and an SSH key pair |
| `status`, `reconcile` | Existing readable state and the API key in `pass`; `ssh-keygen` to examine saved host keys. `status` also needs `ssh_private_key_path` set |
| `backup-state` | Existing state; `ssh-keygen` if host keys are saved |
| `migrate-state` | Nothing more; this release has no upgrade to apply, also not for [older state](state-and-recovery.md#migration) |
| `blacklist` | `remove` needs existing state; `list` also runs without it. `add` with no state needs the API key in `pass` and a terminal, and creates the state after a question |
| `destroy-instance`, `destroy-volume` | Existing state and the API key, and a terminal unless advance consent applies |
| `forget` | Existing state, the API key and a terminal |
| `adopt` | The API key and a terminal; it creates missing state after a question |
| `record-host-key` | Existing state, the API key, `ssh-keyscan`, `ssh-keygen` and a terminal |
| `restore-state` | A backup and a terminal for `--from`, or pending recovery for `--resume`; `ssh-keygen` for saved host keys. The API key is read if possible |
| `rent-instance` (only without a volume) | The API key in `pass`, an SSH key pair registered with Vast, `ssh`, `ssh-keygen` (the OpenSSH client; both are checked before the charge and consent questions), and a terminal unless advance consent applies; missing state is created only after a question at a terminal |

Operations on managed state (anything under `state_dir`) also need:

- Linux.
- A SQLite linked to Python with the WAL reset fix: 3.44.6 or later within
  3.44, 3.50.7 or later within 3.50, 3.51.3 or later within 3.51, or 3.53 or
  later within 3.x.
- Persistent local storage, available at the same path after a restart, that
  supports atomic no-replace and exchange renames, directory synchronisation
  and consistent mount identity.

## Installing and running

The instructions here install from a checkout. No package is published. A wheel
built from an earlier revision was installed and started outside a checkout,
with and without the `ansible` extra.

```sh
uv sync
```

There are three ways to start the same command line.

**Installed command.** Installing the package provides `compute-ops`:

```sh
uv run compute-ops --help
```

**Module.** With the environment's interpreter:

```sh
.venv/bin/python -m compute_ops --help
```

**Checkout wrapper.** `bin/compute-ops` runs the checkout's own `.venv` from any
directory, directly or through a symlink:

```sh
ln -s /path/to/checkout/bin/compute-ops ~/.local/bin/compute-ops
compute-ops --help
```

Relative arguments are resolved from your current directory. Help shows the
name you invoked. If `.venv` is missing, the wrapper exits 1 and tells you to
run `uv sync`.

Later examples write `compute-ops`; use whichever form you chose.

## Configuration

### Which file is read

1. The file named by `--config-file`, given after the command name. For
   `blacklist` it goes after `add`, `remove` or `list`.
2. Otherwise `$XDG_CONFIG_HOME/compute-ops/config.yml`, if `XDG_CONFIG_HOME` is
   an absolute path.
3. Otherwise `~/.config/compute-ops/config.yml`.

Every command except `init-config` needs the file to exist.

### Creating it

```sh
compute-ops init-config
compute-ops init-config --config-file ./trial.yml
```

The command prints the path it created. It never reads or overwrites an existing
file. See the [example file](../config.example.yml).

Replace the `CHANGE_ME` values needed by the commands you run. For example:

```yaml
state_dir: ~/.local/state/compute-ops
ssh_private_key_path: ~/.ssh/id_ed25519
gpu_count: 1
min_gpu_ram_gb: 24
disk_gb: 64
image: your-registry/your-image:tag
new_volume_gb: 100
mount_path: /workspace
readiness_timeout_seconds: 1200
mount_timeout_seconds: 120
charges_lookback_days: 30
status_check_interval_seconds: 10
unclear_outcome_wait_seconds: 60
lock_wait_seconds: 30
cleanup_destroy_attempts: 3
cleanup_destroy_wait_seconds: 30
retry:
  initial_backoff_seconds: 2
  max_backoff_seconds: 60
  max_attempts: 6
providers:
  vast:
    api_key_pass_entry: vast/api-key
```

Rules:

- Counts, sizes in GiB (`disk_gb` and `new_volume_gb`), days, attempts and
  seconds are positive whole numbers. `min_gpu_ram_gb` is a positive number. Do
  not quote numbers.
- `cleanup_destroy_attempts` is how many times a delete may be tried, and
  `cleanup_destroy_wait_seconds` is the pause between tries. Their product (90
  seconds above) is also the longest wait for the instance list after Vast
  acknowledges an instance delete. For an instance Vast has shown, they do not
  set how often the list is read then. An instance Vast has never shown is read
  only after each `cleanup_destroy_wait_seconds`, at most
  `cleanup_destroy_attempts` times (with the values above, after 30, 60 and 90
  seconds), because the list may only be behind. See
  [deleting an instance](state-and-recovery.md#deleting-an-instance).
- `retry.max_backoff_seconds` must not be below
  `retry.initial_backoff_seconds`.
- `mount_path` is one canonical absolute path on the instance, without the
  replacement character U+FFFD.
- Duplicate keys are rejected.
- Unknown keys are ignored without a message, so check the spelling of the
  optional `gpu_model`.
- `gpu_model` is optional. It only narrows an instance search.

The numbers that `init-config` fills in come from the generated file, not from
built-in fallbacks. A command that needs a removed key reports it as missing.

### Paths

In the configuration, a leading `~/` in `state_dir` or `ssh_private_key_path`
is expanded. A relative path is accepted but is resolved from the directory you
run the command in, so use an absolute or `~/` path.

`state_dir` may lead through symbolic links, also to storage on another
filesystem. It must not contain `..`, and the commands that use the state
refuse a broken link, a loop of links or something that is not a directory.
`setup-check` reports these on its `state directory` line. See
[the state directory](state-and-recovery.md#the-state-directory).

Paths you pass to the library are not taken from this file. Give
`compute_ops.ansible.extra_vars` a report built with an absolute key path; it
refuses a relative one, including an unexpanded `~`. It also refuses a key path
with `%`, `${`, unprintable characters, or spaces at either end.

The state directory is read only from `state_dir`. `XDG_STATE_HOME` is used
by `init-config` alone, to suggest it.

### Flags and required keys

The flags `--gpu-count`, `--min-gpu-ram-gb`, `--disk-gb`, `--gpu-model`,
`--new-volume-gb`, `--image` and `--mount-path` override the matching keys on
the commands that offer them. A configured volume size or mount path never
creates or attaches a volume by itself.

| Command | Settings |
| --- | --- |
| `init-config` | None |
| `search` | `providers`, `retry`, `gpu_count`, `min_gpu_ram_gb`, `disk_gb`, `gpu_model` (optional); `state_dir` is read for the blacklist and not required |
| `search --volume-offers` | `providers`, `retry`, `new_volume_gb`; `state_dir` as above |
| `setup-check` | Every key in the example except `gpu_model` |
| `status` | `state_dir`, `providers`, `retry`, `ssh_private_key_path`; `charges_lookback_days` with `--charges` |
| `reconcile` | `state_dir`, `providers`, `retry` |
| `backup-state`, `migrate-state` | `state_dir` |
| `blacklist add`, `blacklist remove`, `blacklist list` | `state_dir`; `add` with no state also needs `providers` and `retry` |
| `restore-state` | `state_dir`; `providers` and `retry` for provider access |
| `destroy-instance`, `destroy-volume` | `state_dir`, `providers`, `retry`; `cleanup_destroy_attempts` and `cleanup_destroy_wait_seconds` for a new deletion, not for closing one Vast acknowledged once the instance is no longer listed |
| `adopt`, `record-host-key`, `forget` | `state_dir`, `providers`, `retry`; `lock_wait_seconds` for `forget --rental-attempt` |
| `rent-instance` | Every key in the example except `gpu_model` and `charges_lookback_days`; `mount_path` and `mount_timeout_seconds` only with a volume, `new_volume_gb` only with `--create-volume`; a rental with a volume is then refused |

See [commands](commands.md) for all options.

The library does not read this file, except through `check_setup`. You pass
settings to library calls as arguments.

## Credentials and SSH key

The configuration holds the name of a `pass` entry, never the API key. Do not
put secrets in the file.

```sh
pass insert vast/api-key
```

The key is taken from the first line of the entry, when a command needs it, and
is sent to the provider by commands that contact it. Only personal accounts are
supported; team keys are refused. They are recognised by the team ID Vast
reports, so a key which Vast reports as having no team is treated as personal,
and one whose record does not say is refused. The key
needs `user_read` and `instance_read` without constraints. Searching offers, and
therefore `setup-check`, needs `misc`. Reading charges may also need
`billing_read`. Vast documents `instance_write` for destroying instances and
volumes, which has not been tested with a limited key. If the key is not shown
to see every instance, renting is refused and `setup-check` fails its account
check; other commands still work. See
[the account check](../README.md#the-account-check).

`ssh_private_key_path` names the private key. Its public half must be next to
it, with `.pub` added, in OpenSSH format. Register that public key with your
Vast account yourself; the command does not register it. The private key is not
sent to the provider.

The private key must be usable non-interactively, without a passphrase. SSH
connections run in batch mode with `IdentityAgent=none`, so nothing prompts and
`ssh-agent` is not consulted. `setup-check` does not verify this.

## Checking the setup

```sh
compute-ops setup-check
```

This changes no setting, record or anything at the provider, and creates no
state directory. It checks the settings and the key pair, inspects the state
directory, reads the credential, checks which account the key belongs to,
searches the marketplace and reads the registered SSH keys. Each
line begins with `ok`, `failed` or `not attempted`.

It exits 0 when every line is `ok`. `vast account owner` fails for a team key or
a key that is not shown to see every instance, and names the cause when a read
fails.

The `state directory` line reads `state_dir` as the other commands do. It names
the real location, and also the configured path when a link leads there. It
passes when the state database opens and no restoration recovery is pending, or
when no records are found there and the tests below find nothing against
creating them. It creates no directory and no record. It fails with the reason
for, among other things, a broken link, a loop of links, `..`, something that is
not a directory, lost or interrupted state, a damaged or older database, a
pending recovery, or a new state directory you cannot write to. It also fails
where this system cannot use managed state, for example with an unsupported
SQLite. It is `not attempted` when `state_dir` or the configuration file is
unusable.

No records found is what a new installation looks like, but a wrong `state_dir`
or a disk which is not mounted can look the same. If you have rented or adopted
anything with this program before, check both before you answer any question
about creating state.

Opening existing records is the same read `status` makes: it can leave SQLite's
own `-wal` and `-shm` files beside the database, exactly as `status` does. It
waits, printing nothing, while another command creates, replaces or briefly
locks the installation.

The line cannot show everything:

- It does not read individual records, so a damaged one may go unnoticed, and
  it does not test that existing records can be written.
- Existing records are bound to one Vast account. It does not compare that
  account with your API key.
- The last test of the filesystem, the atomic renames that publishing needs,
  runs only when records are created, because it creates temporary directories.
- When the storage's own directory entry cannot be verified, the first use also
  asks you to declare that it survives a crash, and the line says so.

`setup-check` does not check that the storage is persistent, or that the two
halves of the SSH key pair match.

A search rents and reserves nothing:

```sh
compute-ops search --provider vast --gpu-count 1 --min-gpu-ram-gb 24 --disk-gb 64
compute-ops search --provider vast --volume-offers --new-volume-gb 100
```

`status` and `reconcile` are not setup checks. They need existing readable
state: without it they exit 1 and make no report. With it they normally exit 3,
because volume listings are incomplete.

## Permissions and scope

- `init-config` creates the file readable and writable by its owner only (mode
  0600), and creates a missing configuration directory with mode 0700. Later
  reads do not check the file's permissions; keep them restrictive.
- State directories and files must belong to the user running the command and
  give no access to group or others. Unsafe entries are refused.
- A state area is bound to one provider account. Use the same `state_dir` for
  every configuration that uses that account: separate directories share no
  locks, records or host keys.
- Backups include saved host keys. Restore only backups you trust. See
  [state and recovery](state-and-recovery.md).

## Optional Ansible support

Ansible is needed only to run playbooks. No command and no other library
operation runs one.

```sh
uv sync --extra ansible
```

`extra_vars` supplies connection variables only for an instance that the report
lists as owned and recorded, with a recorded, trusted host key. Otherwise it
raises `InventoryRefusedError`. `adopt` followed by `record-host-key` creates
those records for an existing instance with this tool's label.

```python
from pathlib import Path

from compute_ops.ansible import extra_vars, run_playbook
from compute_ops.api_inputs import KeygenReader, run_command
from compute_ops.reports import ConnectionSetup, build_report
from compute_ops.types import ResourceId

setup = ConnectionSetup(key_path, KeygenReader(run_command))
report = build_report(session, connections=setup)
instance = ResourceId("vast", native_id)
status = run_playbook(Path("site.yml"), extra_vars(report, instance))
```

`session`, `key_path` (an absolute path) and `native_id` are yours to provide.

That check limits what the helper hands over, not what a playbook does. A
playbook is trusted code that runs with your privileges: it can contact other
hosts, act on your own machine or override the connection settings. Run only
playbooks you trust, and put no secrets in extra variables. See the
[Ansible content guide](../src/compute_ops/ansible/data/README.md) for the
inventory bridge and the packaged role.
