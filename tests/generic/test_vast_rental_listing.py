#!/usr/bin/env python3
# Refuse whole rentals over an instance listing which cannot be read, make pytest.
"""Pages are scripted by the request's cursor; nothing is sent on a bad traversal."""

from typing import TYPE_CHECKING
from urllib.parse import parse_qs, urlsplit

import pytest
from vast_rental_adapter_support import Rig
from vast_rental_wire_support import Wire, answer

from compute_ops.core.rent_types import Status
from compute_ops.providers.vast.http_types import HttpResponse

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.vast.http_types import HttpRequest

type Pages = dict[str | None, HttpResponse]


def page(ids: list[int], total: int, cursor: str | None = None) -> HttpResponse:
    """Return one listing page of foreign instances."""
    rows = [{"id": n, "label": "mine", "actual_status": "running"} for n in ids]
    return answer({"instances": rows, "total_instances": total, "next_token": cursor})


class Paged(Wire):
    """Serve scripted pages by cursor once set; otherwise the complete listing."""

    def __init__(self) -> None:
        """Start unscripted and note the cursor of every listing request."""
        super().__init__()
        self.pages: Pages = {}
        self.cursors: list[str | None] = []
        self.cursor: str | None = None

    def send(self, request: HttpRequest) -> HttpResponse:
        """Keep the requested cursor for the listing route."""
        query = parse_qs(urlsplit(request.url).query)
        self.cursor = query.get("after_token", [None])[0]
        return super().send(request)

    def listing(self) -> HttpResponse:
        """Answer the page scripted for this cursor."""
        self.cursors.append(self.cursor)
        return self.pages[self.cursor] if self.pages else super().listing()


FIRST = page([5], 2, "a")
DENIED = HttpResponse(403, b'{"msg": "no"}')
BAD = "unreadable_response"
# Each script holds exactly the cursors which its traversal asks for.
FAULTS: dict[str, tuple[Pages, str]] = {
    "short": ({None: page([5], 2)}, BAD),
    "repeated-cursor": ({None: page([5], 3, "a"), "a": page([6], 3, "a")}, BAD),
    "duplicate-id": ({None: FIRST, "a": page([5, 6], 2)}, BAD),
    "total-changes": ({None: page([5], 3, "a"), "a": page([6], 2)}, BAD),
    "second-page-refused": ({None: FIRST, "a": DENIED}, "access_denied"),
    "wrong-shape": ({None: FIRST, "a": answer([])}, BAD),
}


@pytest.mark.parametrize("when", ["before", "between"])
@pytest.mark.parametrize("fault", FAULTS)
def test_an_unreadable_listing_rents_nothing(
    tmp_path: Path, fault: str, when: str
) -> None:
    pages, cause = FAULTS[fault]
    wire, asked = Paged(), list[Rig]()
    rig = Rig(tmp_path, wire=wire)
    if when == "before":
        wire.pages = pages

    def consented(seen: Rig) -> None:
        asked.append(seen)
        wire.pages = pages

    result = rig.rent(change=consented)
    assert result.status is Status.BLOCKED
    assert f"could not be read completely (cause {cause})" in result.detail
    assert "Nothing is rented" in result.detail
    assert len(asked) == (when == "between")
    assert wire.cursors == [*[None] * (when == "between"), *pages]
    assert wire.sent("PUT") == []


def test_a_complete_two_page_listing_rents(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    wire = Paged()
    wire.pages = {None: FIRST, "a": page([6], 2)}
    assert Rig(tmp_path, wire=wire).rent().status is Status.RENTED
    shown = capsys.readouterr().err
    assert "vast:5 (label mine)" in shown
    assert "vast:6 (label mine)" in shown
    assert wire.cursors[:4] == [None, "a", None, "a"]
    assert len(wire.sent("PUT")) == 1
