#!/usr/bin/env python3
# Track the installation guards held by the current thread.
"""Prevent a thread from waiting on its own open description."""

import threading


class Held[G](threading.local):
    """Guards of this thread by process and root identity."""

    def __init__(self) -> None:
        """Start with no guards in this thread."""
        self.roots: dict[tuple[int, tuple[int, int]], G] = {}
