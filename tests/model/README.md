# Random lifecycle sequences

Generated sequences of rent, lost reply, delayed visibility, restart, adoption,
deletion, backup and restore, against real local state and a scripted account.
After every step a small model checks that nothing is created again while a
create is uncertain, that failed-rental cleanup deletes only what its rental
made, that consumed delete tries stay consumed and that a restore retires every
earlier consent.

Run them with `make check-model`. No other target runs them: pytest collects
these files only when they are named. Each run generates new sequences.

Each run ends by counting how often it reached the situations in which each
invariant can be broken. A count of zero is not a failure; the walks reach the
main paths on every run.

A failure prints the shortest sequence found, as calls on `state`. Keep it as an
ordinary test in `test_model_regressions.py`, which `make check` runs.

Hypothesis bounds the number of examples, steps and the time spent shrinking,
and the account fails an example which keeps asking it. A loop which never asks
the account is not bounded; run it as `timeout 1800 make check-model` where that
matters.
