"""Tests for every refusal that guards forgetting a record."""

from pathlib import Path

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport

from vast_engine.confirmation import Confirmation
from vast_engine.forgetting import (
    NothingRecordedError,
    StillOnAccountError,
    forget_records,
)
from vast_engine.http_types import HttpResponse, NetworkFailureError
from vast_engine.retry_errors import TransientFailurePersistedError
from vast_engine.vast_client import VastClient


def areas(tmp_path: Path) -> list[Path]:
    """Return both workflows' state directories under one temporary root."""
    return [tmp_path / "development", tmp_path / "production"]


def agreed() -> Confirmation:
    """Return a confirmation already given in advance."""
    return Confirmation(given_in_advance=True)


def answering(*bodies: str) -> VastClient:
    """Return a client answering each request with one scripted body."""
    return scripted_client(ScriptedTransport([HttpResponse(200, b) for b in bodies]))


def test_refuses_while_the_account_still_lists_the_instance(tmp_path: Path) -> None:
    listed = '{"instances": [{"id": 7, "label": "x"}]}'
    with pytest.raises(StillOnAccountError, match="instance 7"):
        forget_records(answering(listed), areas(tmp_path), 7, agreed())


def test_refuses_while_the_account_still_lists_the_volume(tmp_path: Path) -> None:
    listed = '{"instances": [], "volumes": [{"id": 7}]}'
    with pytest.raises(StillOnAccountError, match="volume 7"):
        forget_records(answering(listed, listed), areas(tmp_path), 7, agreed())


def test_an_unreachable_account_is_a_question_not_an_answer(tmp_path: Path) -> None:
    failed = NetworkFailureError("GET", "/api/v0/instances/", "timed out")
    transport = ScriptedTransport([failed] * 3)
    with pytest.raises(TransientFailurePersistedError, match="list your instances"):
        forget_records(scripted_client(transport), areas(tmp_path), 7, agreed())


def test_an_identifier_nobody_recorded_says_so(tmp_path: Path) -> None:
    empty = '{"instances": [], "volumes": []}'
    with pytest.raises(NothingRecordedError, match="42"):
        forget_records(answering(empty, empty), areas(tmp_path), 42, agreed())
