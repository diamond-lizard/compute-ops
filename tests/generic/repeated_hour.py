#!/usr/bin/env python3
# Provide one deterministic zone whose local wall-clock hour repeats.
"""Fold 0 is UTC-4 and fold 1 is UTC-5, so one local time names two instants."""

from datetime import datetime, timedelta, tzinfo


class RepeatedHour(tzinfo):
    """A zone whose wall clock repeats: fold 0 is UTC-4, fold 1 is UTC-5."""

    def utcoffset(self, dt: datetime | None) -> timedelta:
        """Offset of the first or second occurrence of the local time."""
        return timedelta(hours=-5 if dt and dt.fold else -4)

    def dst(self, _dt: datetime | None) -> timedelta:
        """Report no separate daylight-saving component."""
        return timedelta(0)

    def tzname(self, _dt: datetime | None) -> str:
        """Name the zone without distinguishing its two offsets."""
        return "REPEATED"
