#!/usr/bin/env python3
# Match approved patch statements exactly once during make structure.
"""Static checks cover common APIs; review dynamic rebinding and helper indirection."""

from typing import TYPE_CHECKING

from patch_sites import Site, sites

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence
    from pathlib import Path

    from patch_exceptions import Approval


class PatchPolicy:
    """Consume reviewed sites across one complete source inventory."""

    def __init__(self, approvals: Sequence[Approval]) -> None:
        """Keep duplicate approvals visible instead of granting extra uses."""
        self._unused: set[Site] = set()
        self._errors: list[str] = []
        for approval in approvals:
            self._register(approval)

    def _register(self, approval: Approval) -> None:
        site = approval.site
        label = f"{site.path}:{site.scope}"
        if not approval.documented():
            self._errors.append(f"{label}: incomplete patch justification")
        elif not site.targets or any("?" in name for name in site.targets):
            self._errors.append(f"{label}: unresolved patch approval")
        elif site in self._unused:
            self._errors.append(f"{label}: duplicate patch approval")
        else:
            self._unused.add(site)

    def check(self, path: Path, source: bytes) -> Iterator[str]:
        """Report unapproved, altered, repeated and unresolved substitutions."""
        for line, site, target in sites(path, source):
            yield from self._match(line, site, target)

    def _match(self, line: int, site: Site, target: str) -> Iterator[str]:
        if site in self._unused:
            self._unused.remove(site)
            return
        reason = "unresolved" if any("?" in t for t in site.targets) else "unapproved"
        yield (
            f"{site.path}:{line}: {reason} {site.mechanism} on {target} "
            f"in {site.scope}; inject a dependency or request site review"
        )

    def finish(self) -> Iterator[str]:
        """Require every approval to match exactly once, even after file deletion."""
        yield from self._errors
        for site in sorted(self._unused, key=lambda item: (item.path, item.scope)):
            yield f"{site.path}:{site.scope}: remove stale {site.mechanism} approval"
