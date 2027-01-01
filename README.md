# compute-ops

A command-line tool and Python library for renting, tracking and tearing down
GPU instances and persistent volumes. It is designed to keep local records,
reconcile them with the provider account, report costs and pin SSH host keys.
Requires Python 3.14.10 or newer. Only Vast is configured.

## Current limits: read this first

**This is not ready for operational use with paid resources.** Nearly all
behaviour described here has been checked only offline, against simulated
provider responses.

**Renting spends real money.** `rent-instance` rents an instance without a
volume, with a new one (`--create-volume`) or with one you have (`--volume`).
Reuse needs an offer on the volume's machine. A volume keeps billing until you
destroy it, and a failed rental never deletes one you already had, or a new one
which it sees another instance using. One real
rental without a volume has worked: the instance became ready, SSH login as root succeeded and
`destroy-instance` removed it. One real run with volumes has also worked: a rental
with a new volume, then a second instance on the same volume, which still held the
data written by the first; both instances and the volume were then destroyed. Each
was one host, so a rental on
another machine may still fail. compute-ops then says so on standard error and
tries to destroy the instance, which can also fail. The first Ctrl-C does not
stop that cleanup; a second one does, and the instance may then keep billing.
The next `rent-instance` takes the cleanup up: after an acknowledged delete it
only reads the list, otherwise it tries again. That may not end the billing. If
the reply to the create is lost and the instance cannot be identified, nothing is
destroyed and it may keep billing. Watch the instance in the Vast console.
When a create is not a proven success, Vast's HTTP status and whole reply (or the exception, if no complete reply could be read) are printed on standard error, unfiltered: the text may contain secrets, so do not share it (see [commands](docs/commands.md)). It is never saved.

The tool proves which account an API key belongs to before anything that
depends on it (see [the account check](#the-account-check)).

| Command | Current behaviour |
| --- | --- |
| `init-config` | Creates a configuration file |
| `search` | Reads marketplace offers with your API key. Offers on blacklisted machines are hidden and counted; `--show-blacklisted` lists them |
| `setup-check` | Checks settings, the key pair, the state directory, the account, the marketplace and SSH key registration |
| `status`, `reconcile` | Need existing readable state. List and compare instances and volumes |
| `destroy-instance`, `destroy-volume` | Need existing state. Destroy after confirmation |
| `adopt` | Records an existing labelled instance or volume, creating state after a question |
| `record-host-key` | Pins a host key you verified independently |
| `forget` | Discards records of instances and rental attempts that are not listed; `--instance ID --force` also discards records of a listed or unverifiable instance or contradicting ones, so one that still runs keeps billing and may go unnoticed. For an instance Vast has never shown it asks at a terminal, and proves nothing about it. A volume creation attempt is released only on your answer after you check the listed volumes; the volume may still exist and bill. A volume record can be forgotten once the whole volume list omits the volume |
| `rent-instance` | **Spends real money.** Rents an instance, with no volume, a new one or one you have, after confirmation. With no state, first asks at a terminal whether to create it. A blacklisted machine is refused |
| `backup-state` | Local only; needs existing state |
| `migrate-state` | Local only; with no state it exits 0 and creates nothing |
| `blacklist add`, `remove`, `list` | Keeps a list of machines to avoid, which `search` hides and `rent-instance` refuses. Local only, except that `add` with no state first checks your account with Vast, then asks whether to create the state |
| `restore-state` | Installs a compatible backup and runs the recovery that follows |

The `blacklist` commands take one machine number, a comma-separated list, inclusive ranges, or both, and add at most 1,000 machines at once:

```sh
compute-ops blacklist add --provider vast 123,456-789,10,2 --reason "slow disk"
compute-ops blacklist list --machine-id 456-500
compute-ops blacklist remove --provider vast 456-500
```

Removing a range also removes older entries in it and entries the program added, so look at it with `list --machine-id` first. See the [machine blacklist](docs/state-and-recovery.md#machine-blacklist).

A rental also adds a machine by itself, when Vast reports that the startup failed or the startup limit is reached (not if the last SSH login attempt was refused). The limit cannot tell a machine which does not answer from a network of your own which blocks SSH; if several rentals in a row end that way, look at `blacklist list`. The entry stays until you remove it. See [when a rental adds a machine](docs/state-and-recovery.md#when-a-rental-adds-a-machine). This has been tested only with simulated replies.

`restore-state --from` needs no live proof for a backup of the same account as
the current state, subject to its other checks and your confirmation at a
terminal. A backup of a different account is refused unless your API key proves
to belong to that account and you confirm the change. **The backup's account is
not checked before installation when there is no current state, or when the
current state is lost or its account cannot be read.** Confirm yourself that the
backup comes from a trusted source and belongs to the account you intend. A
refusal before installation exits 1. Once installed, recovery completes (exit 0)
or stays pending (exit 5).

**Do not rely on this command alone to find or stop charges.** Use the
provider's console to see what exists and to delete it. An incomplete or empty
report does not show that nothing is billing.

## The account check

The tool reads the authenticated user and that user's API key records, and
accepts the account only if the key in use is the user's own, outside any team.
It reads again each time it needs the answer.

- **Personal accounts only.** Team keys are refused. They are recognised by the
  team ID Vast reports, so a key which Vast reports as having no team is treated
  as personal. A key whose record does not say is refused.
- The key needs `user_read` and `instance_read` without constraints. Searching
  offers, and therefore `setup-check`, needs `misc`. Reading charges may also
  need `billing_read`. Vast documents `instance_write` for destroying instances
  and volumes, which has not been tested with a limited key.
- **The key must be shown to see every instance before you can rent.** The tool
  reads the key's own permissions and accepts only `instance_read` without
  constraints. Otherwise, or if Vast does not report them, it refuses to rent
  and `setup-check` fails its account check. Other commands still work. Where
  one closes or discards the record of an
  unlisted instance without sending a delete, and in Markdown reports, it warns
  that an instance may exist without being listed.
- This relies on what Vast reports, and has not been tested with a running
  instance. It says nothing about volumes, which a limited key may still hide.
  Before `forget`, confirm in the Vast console if you are unsure.
- A replacement key for the same account works.
- The check cannot detect a reused account number.

The check has passed against the live service with one personal key, before it
also judged the key's permissions. That part and the refusal of team keys have
been checked only offline, against simulated replies.

Other limits:

- A new volume is created on the offer's machine and attached to the new
  instance. `--volume` attaches a volume you already have, only to an offer on
  its machine. Each has worked in one real run, on one host.
- A Vast volume list read without a fault is taken as complete, although Vast is
  not proven to list every volume.
- The library's `rent` also rents, and spends real money the same way, with
  the same limits.
- Disk and volume sizes are in GiB, also where an option, configuration key or
  field name ends in `gb`.
- Offline checks do not establish that destruction or recovery behaves correctly
  against the live Vast service.
- Managed state is supported on Linux only.

## Money and risk

- Provisioned instances and volumes can continue to accrue charges until their
  deletion is confirmed. What is charged depends on the provider and on the
  resource's state.
- Vast acknowledging an instance delete is not confirmation. `destroy-instance`
  then waits and reads the instance list until the instance is absent. For an
  instance Vast has shown, the first read comes after 2 seconds; with the default
  settings the waiting is at most 90 seconds. An instance Vast has never shown is
  read only after each `cleanup_destroy_wait_seconds`, so with the default
  settings after 30, 60 and 90 seconds, because the list may only be behind. See
  [deleting an instance](docs/state-and-recovery.md#deleting-an-instance).
- Destroying an instance does not destroy a volume.
- The tool sets no spending limit and no maximum rental duration.
- Search results are offers. They reserve nothing and prices can change.
- A failed or interrupted operation may leave something billing. Check the
  provider's console before trying a paid operation again.
- Reports read billed charges only when asked; `destroy-instance` also reads
  billed bandwidth for its warning. Coverage is never claimed complete. Missing
  is not zero. Report charges are counted over whole UTC days, and a Vast charge
  which names no currency is assumed to be in US dollars.

## Getting started

From a checkout:

```sh
uv sync
uv run compute-ops --help
uv run compute-ops init-config
```

## Documentation

- [Setup](docs/setup.md): installation, configuration, credentials,
  permissions, Ansible and library use.
- [Commands](docs/commands.md): options and command outcomes.
- [State and recovery](docs/state-and-recovery.md): local state, backups and
  restoration.

## Supported library

The supported names are those in `__all__` of these modules. Everything else,
including `compute_ops.core` and `compute_ops.providers`, is private.

| Module | Contents |
| --- | --- |
| `compute_ops` | Qualified resource IDs, verified account type, consent, tool identity |
| `compute_ops.api` | Opening a session |
| `compute_ops.lifecycle` | `rent`, `destroy`, `adopt`, `settle_attempt`, `forget`, `record_host_key` |
| `compute_ops.maintenance` | `bind_state`, `migrate_state`, `backup_state`, `restore_state`, `resume_recovery`, `blacklist_machines`, `blacklist_machines_on_new_state`, `unblacklist_machines`, `read_blacklist`, `MachineIds` |
| `compute_ops.reports` | `check_setup`, searches, `build_report`, `render_report` |
| `compute_ops.types` | Resource targets and exceptions |
| `compute_ops.api_inputs` | Requests and injected tools |
| `compute_ops.api_outcomes` | Results |
| `compute_ops.api_interaction` | Askers, prompts, streams and waiting |
| `compute_ops.ansible` | Inventory variables, packaged Ansible files, playbook runner (running playbooks needs the `ansible` extra) |

```python
from compute_ops.api import LocalState, RetryConfig, open_vast_session
from compute_ops.reports import InstanceQuery, Requirement, search_instances

local = LocalState(state_root, utc_microseconds)
retry = RetryConfig(initial_backoff_seconds=1, max_backoff_seconds=30, max_attempts=5)
need = Requirement(gpu_count=1, vram_per_gpu_gb=24, disk_gb=64)
with open_vast_session(api_key, local, retry) as session:
    quotes = search_instances(session, InstanceQuery(need))
```

`state_root`, `utc_microseconds` and `api_key` are yours to provide. Searching
does not ask for the account check.

The search functions take a market, not a state directory, and do not filter by
the blacklist: they also return offers on listed machines. Use `read_blacklist`
if you want to leave them out. `rent` refuses a listed machine with
`SelectionError`, and refuses every rental while the list cannot be read.

`rent` adds a machine to the list by itself after some failed startups; see
[when a rental adds a machine](docs/state-and-recovery.md#when-a-rental-adds-a-machine).
`result.delivery.blacklisting`, a `Blacklisting` from `compute_ops.api_outcomes`,
says `ADDED`, `KEPT`, `FAILED` or `NOT_APPLICABLE`. `FAILED` means that the
entry could not be confirmed: it was not written, or it is not known whether it
was. A result without a delivery added nothing.

`state_root` may lead through symbolic links. Opening a session,
`backup_state`, `migrate_state` and the blacklist functions find its real
location once and work only there. A path with `..`, a broken link, a loop of
links or a non-directory raises `StateError`, also when the session is only used
for searching.

## What you supply

- `DurableStorage(ancestor)` (`compute_ops.maintenance`), for creating or
  restoring state, names an existing directory above the state area that you
  have already made durable on a local disk. Give it as an absolute resolved
  path; it must be above where the state root really leads. The library checks
  that it stays in place, not that it is durable.

The library proves the account itself; see
[the account check](#the-account-check). Operations on a session refuse a key
that cannot be shown to be personal, and may raise `VastApiError`
(`compute_ops.types`) when a read fails. Reports and restorations record the
failure instead.

## Consent

Operations that change state take the writer lock themselves. `adopt`,
`settle_attempt` and `record_host_key` need an interactive answer. `rent`,
`destroy` and `forget` also accept consent given in advance, except `destroy`
and `forget` while a restoration recovery is pending, and `forget` with
`force=True`, which needs an interactive answer. Acknowledging outstanding
charges and choosing retry or quit are separate questions. `restore_state` asks
through the answers you pass it. `backup_state`, `bind_state`,
`blacklist_machines`, `blacklist_machines_on_new_state` and
`unblacklist_machines` do not ask. Prompts and notices default to the terminal
and standard error.

`rent` always names a newly created, billing instance on standard error. At a
terminal it also narrates startup where `RentalTools.waiting.progress` points;
`ProgressPreference(wanted=False)` there silences the narration.

## Migration

`migrate_state(root, confirm, reader)` works on local state only. It upgrades
state to a newer schema: it previews the change, asks, and takes a verified
backup first. This release has no upgrade to apply. Absent or current state is
reported and left alone. State with an older or newer schema raises `StateError`
and is not changed. This release cannot upgrade older state: keep using the
release that wrote it, or check on the provider's website that nothing recorded
there still exists or bills and then use a new state directory. Newer state needs
a newer release. See [state and recovery](docs/state-and-recovery.md#migration).

## Versioning

Semantic versioning, at 0.x: a new minor version may break callers and a patch
release does not. Pin a minor version. The API stays at 0.x until a second
provider has exercised it. Provider-neutral types do not make another provider
pluggable.
