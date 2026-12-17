#!/usr/bin/env python3
# Run ./tests/quality/check_project.py structure or imports from the project root.
"""Run repository checks without loading the application or contacting providers."""

import re
import sys
import tomllib
from pathlib import Path
from typing import TYPE_CHECKING

from import_graph import check_imports
from patch_exceptions import APPROVED
from source_limits import INHERITED, check_structure

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence

SOURCE_SUFFIXES = frozenset({".py", ".yml", ".yaml", ".sh"})
USAGE = """Usage: ./tests/quality/check_project.py {structure|imports}
Run from the project root. Violations are reported on stderr and fail the check.
  structure  Check source sizes, Python depth and test substitutions.
  imports    Check static import cycles and runtime dependencies on tests.
"""

# Distribution names need not be import names.
IMPORT_NAMES = {"pyyaml": "yaml"}


def runtime_roots(manifest: Path) -> set[str]:
    """Read direct runtime dependencies, not the host's installed dev environment."""
    with manifest.open("rb") as stream:
        requirements = tomllib.load(stream)["project"].get("dependencies", [])
    names = (re.split(r"[^a-z0-9_.-]", s.lower(), maxsplit=1)[0] for s in requirements)
    return {IMPORT_NAMES.get(name, name.replace("-", "_")) for name in names}


def sources() -> Iterator[Path]:
    """Include new files, not just those already added to Git."""
    yield Path("Makefile")
    for name in ("src", "tests", "generic", "bin"):
        yield from source_files(Path(name))


def source_files(directory: Path) -> Iterator[Path]:
    """Find maintained sources below one root, excluding caches and symlinks."""
    for path in sorted(directory.rglob("*")):
        if "__pycache__" in path.parts or path.is_symlink():
            continue
        if directory.name != "bin" and path.suffix not in SOURCE_SUFFIXES:
            continue
        if path.is_file():
            yield path


def main(args: Sequence[str]) -> int:
    """Run the requested check and return a shell exit status."""
    if len(args) == 1 and args[0] == "--help":
        sys.stderr.write(USAGE)
        return 0
    if not Path("src").is_dir() or not Path("tests").is_dir():
        sys.stderr.write("Missing project directories.\n" + USAGE)
        return 2
    match args:
        case ["structure"]:
            issues = check_structure(sources(), INHERITED, APPROVED)
        case ["imports"]:
            modules = (p for p in sources() if p.suffix == ".py")
            root = Path.cwd()
            declared = runtime_roots(root / "pyproject.toml")
            issues = check_imports(root, modules, declared)
        case _:
            sys.stderr.write("Expected one check name.\n" + USAGE)
            return 2
    return report(issues)


def report(issues: Iterable[str]) -> int:
    """Emit every diagnostic and return a failing status if any were reported."""
    failed = False
    for issue in issues:
        sys.stderr.write(f"{issue}\n")
        failed = True
    return int(failed)


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        sys.exit(1)
