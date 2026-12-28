#!/usr/bin/env python3
# Imported by test_cli_linked_state_question; not run on its own.
"""The approved wording of the question about creating state."""

from compute_ops.cli.ancestor_climb import ClimbStop

REAL = "/srv/disk/state"
LINK = """\
Your state_dir setting means this path, which leads to the state directory
through a symbolic link:
  /home/u/state
"""
STORAGE = """\
The state directory must be on a local disk that keeps its contents and is
at the same path after every restart. This program does not check that, or
the source of any bind mount, so both are up to you.
This program found that the state directory is on this storage"""
EFFECTS = """\
If you answer yes, this program will:
- create a new database for its records in the state directory, tied to
  Vast account ID 0001:owner; it will not include anything from an earlier
  database
- create the state directory first, if it does not exist
- sync to disk any unwritten changes in the state directory and in each
  directory above it, up to and including the storage named above, to help
  the new records survive a crash
It will not copy anything, and it will leave your other files and
directories alone. This costs nothing and changes nothing at Vast. The
records stay even if you decline a later question.
Answer no if the account or the storage is not the right one.
"""
EARLIER = """\
IF YOU HAVE RENTED OR ADOPTED ANYTHING WITH THIS PROGRAM BEFORE, your
earlier records are missing or somewhere else. Those instances and volumes
may still be billing, and the new records would not show them. Answer no,
"""
WHERE_LINKED = """\
then check that state_dir is right, where the link leads, and that the disk
is mounted. Answer yes only if you mean to start again without the earlier
records, and have checked on Vast's website what still exists.
"""
WHERE = """\
then check that state_dir is right and that the disk is mounted. Answer yes
only if you mean to start again without the earlier records, and have
checked on Vast's website what still exists.
"""
DECLARED = """\
This program does not check or sync the entry for that storage in the
directory above it, which {}:
  /srv
Answering yes also declares that this entry was set up and synced before now,
so that it survives a crash. If you cannot declare that, answer no."""
FOUND = {
    ClimbStop.MOUNT_EDGE: ("/srv/disk", ", where a\nmount begins:\n  /srv/disk"),
    ClimbStop.NAMESPACE_ROOT: ("/", ", the root of\nthe filesystem:\n  /"),
    ClimbStop.UNREADABLE: (
        "/srv/disk",
        ":\n  /srv/disk\n" + DECLARED.format("cannot be read"),
    ),
    ClimbStop.DEVICE_CHANGE: (
        "/srv/disk",
        ":\n  /srv/disk\n"
        + DECLARED.format("is on another device under the same mount"),
    ),
}
