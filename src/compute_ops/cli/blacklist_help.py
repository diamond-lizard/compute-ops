#!/usr/bin/env python3
# Imported by compute_ops.cli.blacklist for the text of its --help.
"""Say what each blacklist command does and how it exits."""

GROUP_HELP = """Keep a list of machines to avoid.

search and rent-instance do not use the list yet: a listed machine is still
offered and can be rented.

Only state_dir is read from the configuration. No credential is read and no
provider is contacted. None of these commands creates records.

\b
Exit codes: 0 success, 1 refused or failed, 2 invalid usage.
"""

ADD_HELP = """Put machine MACHINE_ID on the blacklist.

A machine already listed keeps its entry, which is shown. Without --reason the
entry says that none was given. The reason is stored as one printable line, cut
after 200 characters. Refused while a restoration recovery is pending.

search and rent-instance do not use the list yet.

\b
Exit codes: 0 added or already listed, 1 no records yet, refused or failed,
2 invalid usage.
"""

REMOVE_HELP = """Take machine MACHINE_ID off the blacklist, whoever added it.

Refused while a restoration recovery is pending.

\b
Exit codes: 0 removed, 1 not listed, no records yet, refused or failed,
2 invalid usage.
"""

LIST_HELP = """List the blacklisted machines with their dates and reasons.

--text is plain text, looked for without regard to case in the reason and the
provider message. With a filter, the number of entries left out is shown.
Nothing is changed.

\b
Exit codes: 0 listed, also when there is no entry or there are no records,
1 refused or failed, 2 invalid usage.
"""
