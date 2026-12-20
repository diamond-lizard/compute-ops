"""How safe each kind of vast.ai call is to simply make again.

Recovering from a transient failure cannot be one rule for everything, because
making a call a second time is not equally harmless in every case. Every call
this project makes is therefore sorted into exactly one of three kinds, and the
shared retry mechanism treats each kind differently:

``READ`` covers calls with nothing to duplicate --- searching offers, listing or
inspecting instances and volumes --- and also the few calls whose only effect is
one that costs nothing and can be repeated harmlessly, such as registering an
SSH public key. Any transient failure on these is simply tried again.

``CREATE`` is reserved for calls that create something chargeable, an instance
or a volume. No transient failure, a rate limit included, proves such a call was
rejected before it could take effect, so each might have created something this
project never heard about. It is reported as genuinely unclear rather than tried
again, which could mean paying twice.

``DESTROY`` covers destroying an instance or a volume. Destroying something
twice is harmless, but each send spends one try of a recorded budget, so no
transient failure is retried here: the caller charges and sends again only
after looking the target up, and an unclear outcome stays unclear until then.
"""

from enum import StrEnum


class CallKind(StrEnum):
    """Which of the three recovery rules a given call is subject to."""

    READ = "read"
    CREATE = "create"
    DESTROY = "destroy"
