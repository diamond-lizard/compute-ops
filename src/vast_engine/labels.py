"""The label every vast.ai resource speakjump-ops creates carries.

The label combines a fixed identifier for speakjump-ops itself --- so that its
resources are never confused with those of some other, similarly derived tool
sharing the same vast.ai account --- with the identifier of the specific attempt
that created it.

Because the attempt identifier lives in the label, and not only in local
bookkeeping, it can be searched for directly on vast.ai. That is what makes it
possible to find out what an interrupted creation attempt actually did.

Only letters, digits and underscores appear in it. One label has to serve an
instance and a volume alike, and vast.ai accepts almost anything as an instance
label but restricts a volume's name to those characters, so the narrower rule
governs both.
"""

TOOL_IDENTIFIER = "speakjump_ops"
SEPARATOR = "_"
LABEL_PREFIX = f"{TOOL_IDENTIFIER}{SEPARATOR}"
MAX_LABEL_LENGTH = 64


def build_label(attempt_id: str) -> str:
    """Return the label carried by a resource created by one attempt."""
    return f"{LABEL_PREFIX}{attempt_id}"


def parse_label(label: str) -> str | None:
    """Return the attempt identifier within a label, or None if it is not ours.

    Used during reconciliation, where most labels encountered on an account may
    belong to something else entirely.
    """
    if not label.startswith(LABEL_PREFIX):
        return None
    return label.removeprefix(LABEL_PREFIX) or None


def is_ours(label: str) -> bool:
    """Return whether a label is one speakjump-ops itself created."""
    return parse_label(label) is not None
