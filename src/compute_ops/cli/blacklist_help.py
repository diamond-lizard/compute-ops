#!/usr/bin/env python3
# Imported by compute_ops.cli.blacklist for the text of its --help.
"""Say what each blacklist command does and how it exits."""

GROUP_HELP = """Keep a list of machines to avoid.

rent-instance refuses a listed machine. search leaves its offers out and says
how many; search --show-blacklisted lists them with their reasons.

You add machines with add. rent-instance also adds one by itself when Vast
reports that the startup failed, or the startup limit is reached and the last
SSH login attempt was not refused. A network of yours which blocks SSH reaches
that limit too, so look with list if several rentals in a row end that way.
Every entry stays until remove takes it off.

Only state_dir is read from the configuration, no credential is read and no
provider is contacted, with one exception: where there are no records yet, add
asks at a terminal whether to create them for your Vast account. To ask, it
reads the provider settings and the API key and checks the account with Vast.
remove and list never create records.

\b
Exit codes: 0 success, 1 refused or failed, 2 invalid usage.
"""

ADD_HELP = """Put machines on the blacklist.

MACHINE_IDS is one machine number, a comma-separated list, inclusive ranges with
a dash, or both, for example 123,456-789,10,2. Repeated and overlapping numbers
count once. One add covers at most 1,000 machines, all added together with one
reason and date, or none.

A machine already listed keeps its entry. If you name one machine, that entry is
shown; if you name several, only their number is. Without --reason the entries say
that none was given. The reason is stored as one printable line, cut after 200
characters. Refused while a restoration recovery is pending.

Where there are no records yet, add shows where they would be kept and for which
Vast account, and asks at a terminal whether to create them with these machines
already listed. There is no way to agree in advance. For this it reads the
provider settings and the API key from pass, and asks Vast which account the key
belongs to.

search then hides these machines, and rent-instance refuses them.

\b
Exit codes: 0 added or already listed, 1 declined, no terminal to ask at,
refused or failed, 2 invalid usage.
"""

REMOVE_HELP = """Take machines off the blacklist, whoever added them.

MACHINE_IDS is written as for add, and a range may be of any size. Removing a
range also removes older entries and entries the program added, so look first
with list --machine-id. How many of the machines were not listed is shown.
Refused while a restoration recovery is pending.

\b
Exit codes: 0 removed, 1 none listed, no records yet, refused or failed,
2 invalid usage.
"""

LIST_HELP = """List the blacklisted machines with their dates and reasons.

--machine-id keeps only the machines named, written as for add and of any size,
for example 7,100-200. --text is plain text, looked for without regard to case
in the reason and the provider message. With a filter, the number of entries
left out is shown. Nothing is changed.

\b
Exit codes: 0 listed, also when there is no entry or there are no records,
1 refused or failed, 2 invalid usage.
"""
