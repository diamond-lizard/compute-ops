# State and recovery

See the [README](../README.md), [setup](setup.md) and [commands](commands.md). Read [the account check](../README.md#the-account-check) first: it applies to most of what follows.

## The state directory

`state_dir` in the configuration names it. It holds the local database of records and the pinned SSH host keys, and by default the backups.

It must be on persistent local storage, available at the same path after every restart. The program does not check this. Providing it, including the source of any bind mount, is up to you.

Renting is refused, so from the command line new state is created by `adopt`, after a question, or restored from a backup. With no state, `status` and `reconcile` exit 1 and print no report.

## Storage questions

Before state is first created, and before `restore-state --from` installs a backup, you are shown a detected storage location: the highest readable directory above the state directory on the same mount. The program syncs that directory and each directory from there down to the state.

- If the location is verified to be where a mount begins, or the root of the filesystem, the ordinary question is enough.
- If the program cannot read the parent directory, or the parent is on another device under the same mount, it says which entry it cannot verify or sync. Agreeing then also declares that this entry was set up and synced to survive a crash before now. If you cannot honestly declare that, decline.

The question needs a terminal; `--yes` does not answer it. Declining changes no state. The state directory must not itself be a mount point; use a directory inside the mount. If the location changes after it was shown, nothing is published.

`restore-state --resume` asks no storage question.

## Backups

```sh
compute-ops backup-state
compute-ops backup-state --to /srv/backups/compute-ops-example
```

The backup is a new directory. Without `--to` it is created under `backups/` in the state directory, with a name made from the UTC time and a random suffix.

With `--to`, the path must not exist yet. Its parent must already exist, contain no symbolic links and not be writable by others unless it is a suitable sticky directory. Choose a place outside the state directory. The only accepted place inside it is directly in its existing private `backups/` directory.

A backup kept in the state directory is lost together with it, so also keep a copy on other storage.

| Backed up | Not backed up |
| --- | --- |
| The state database | The configuration file |
| SSH host key pin files | SSH keys |
| | API keys and other credentials |

The tool does not encrypt backups. Protect them like the state itself.

`backup-state` reads only `state_dir` from the configuration, contacts no provider, does not change the live records and never overwrites. It does not create state: with none, it fails. A warning about a pin discrepancy means the file was kept as found and is not trusted.

## Saved host keys

**Restore only backups you trust.** Restore carries forward saved host-key evidence. It does not automatically make every saved key usable for SSH:

- A pin is carried over only if it matches the recorded key and nothing marks it as discrepant. Others are left out, with a warning.
- A carried pin stays marked as carried: the restored installation never confirmed it. It is not turned into an ordinary pin by the restore.
- Reports are designed to show a carried pin separately, with its saved address, only for a recorded instance of a verified account and only while the file still matches exactly. An unverified account is shown none.

`record-host-key` is designed to pin only a key that matches a fingerprint you obtained independently of this tool.

## Migration

`compute-ops migrate-state` reads only `state_dir` and contacts no provider. This release has no upgrade step: it reports absent or current state, and refuses any other schema version without changing it.

## Unresolved evidence

When the outcome of a creation or deletion is unknown, the state keeps a record of it instead of guessing. Such a resource may exist and bill.

`forget --attempt` releases an unresolved instance creation after complete listings show no resource with its label; the request may still succeed later and bill. No error reply to a sent create proves that nothing was created, including one that says the offer is gone. An instance without a label keeps a lookup that found no match unresolved: label or remove the named instances in the Vast console. A damaged or error reply to a create can leave a candidate instance ID; while that instance exists or cannot be read, the attempt is not released and a new volume of that rental is not deleted. A pending instance deletion is resumed or closed by `destroy-instance`. An API key with restricted permissions can hide resources; if unsure, confirm in the Vast console first. **Volume records cannot be forgotten and volume creation attempts cannot be released,** because Vast volume listings cannot show absence.

Before you `forget` anything:

1. Check the account in the Vast console, and stop unwanted spending there. A restricted API key can hide resources, so confirm there if unsure.
2. Keep the state directory and its backups. Do not edit records by hand.
3. Remember that changing something in the console does not update local records.

## Troubleshooting without changing state

| Message or situation | What to do |
| --- | --- |
| `State directory ... is busy` | Wait for the other command, then retry |
| `Cannot guard ...` or `Cannot lock ...` | Do not assume another command holds a lock. Check access to the state directory, keep its contents as they are and read the rest of the message |
| `Interrupted publication at ...` | Keep the directory untouched. No command of this command line repairs it |
| Missing or lost installation | Check that `state_dir` is right and the storage is mounted before considering a restore |
| `status` or `reconcile` exits 1 with no report | Read the message. With no state at `state_dir` this is expected; use the Vast console |
| Report exits 3 | Treat the report as incomplete, and use the Vast console |

`compute-ops status`, `reconcile` and `setup-check` are read-only. `backup-state` writes only a new backup, creating `backups/` if needed.

## Restoring

**Warning: a restore is not a way to get back to normal today.** The restored state enters recovery, which cannot currently be completed for Vast because volume listings are incomplete. New rentals stay blocked while recovery is pending. Do not restore to try something out. If the current state can still be backed up, back it up first.

`restore-state` takes exactly one of `--from PATH` or `--resume`, once. It reads only `state_dir` and provider access from the configuration, and changes nothing at a provider.

`--from` installs a backup after you confirm at a terminal. It replaces only the active state; backups and other entries are kept. It does not undo anything done at the provider. Further questions can follow: about state that could not be read, a change of account, or discarding an incomplete recovery.

**The backup's account is not checked before installation when there is no existing state, or when the current state is lost or its account cannot be read.** Verify independently that it is the backup you intend and that it belongs to the intended account. Recovery stays pending afterwards and compares the backup's account with your API key.

```sh
compute-ops restore-state --from /srv/backups/compute-ops-example
```

A restore is refused, among other reasons, when:

- the backup belongs to a different account than the current state, and the configured API key does not prove to belong to that account;
- it would forget an unresolved creation or an uncertain volume deletion;
- the backup is unsafe or incompatible, or the state directory is busy.

| Exit | Meaning |
| --- | --- |
| 0 | Recovery complete |
| 1 | Refused, declined, nothing to resume, or installation uncertain |
| 2 | Invalid usage |
| 5 | Installed, and recovery is still active |

### After a restore

Read the output and act on what it reports.

- **Recovery is active (exit 5).** The backup is installed; do not install it again. Advance consent is not accepted for destroying while it is pending. `forget` needs an answer at a terminal meanwhile, and volume records cannot be forgotten.
- **Installation is uncertain.** Do not assume the old state is still in place. Keep the whole state directory and inspect the path the message names. The message also suggests `--resume`; that only reassesses a pending recovery and does not finish or repair an installation. If an interrupted publication is reported, stop and keep the directory as it is.
- **A superseded tree was not removed.** Leave that tree in place.

Only when a recovery is pending, and you want it assessed again:

```sh
compute-ops restore-state --resume
```

It never installs anything, and exits 1 if there is nothing to resume.
