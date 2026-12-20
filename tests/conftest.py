"""Make the shared behavioural test helpers available throughout the suite."""

import sys
from pathlib import Path

GENERIC_TEST_HELPERS = str(Path(__file__).resolve().parent / "generic")
if GENERIC_TEST_HELPERS not in sys.path:
    sys.path.insert(0, GENERIC_TEST_HELPERS)
