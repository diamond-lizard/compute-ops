"""Tests for confirming a cached copy of a large download is really complete."""

from pathlib import Path

from fake_ssh import ScriptedSsh, target

from vast_engine.command_runner import CommandResult
from vast_engine.instance_access import Access
from vast_engine.volume_layout import weights_path
from vast_engine.weight_cache import CachedFile, cache_is_complete, validation_command

SMALL = (
    CachedFile("model-00001-of-00003.safetensors", 1_975_317_828),
    CachedFile("model-00002-of-00003.safetensors", 1_983_051_688),
)
LARGE = (CachedFile("model-00001-of-00010.safetensors", 1_886_424_044),)


def access_answering(status: int, state_dir: Path) -> Access:
    """Return access to an instance that answers a check with this status."""
    transport = ScriptedSsh(results=[CommandResult(status, "", "")])
    return Access(transport=transport, target=target(), state_dir=state_dir)


def test_a_complete_cache_is_confirmed_by_the_instance_itself(tmp_path: Path) -> None:
    access = access_answering(0, tmp_path)
    assert cache_is_complete(access, "/volume/weights/1.5B", SMALL)


def test_a_truncated_download_is_not_mistaken_for_a_working_cache(
    tmp_path: Path,
) -> None:
    assert not cache_is_complete(access_answering(1, tmp_path), "/volume/w/1.5B", SMALL)


def test_the_size_of_every_file_is_checked_not_merely_its_presence() -> None:
    asked = validation_command("/volume/weights/1.5B", SMALL)
    assert asked.count("stat -c %s") == 2
    assert "-ge 1975317828" in asked
    assert "-ge 1983051688" in asked


def test_a_missing_file_weighs_nothing_rather_than_failing_the_whole_check() -> None:
    assert "|| echo 0" in validation_command("/volume/weights/1.5B", SMALL)


def test_nothing_to_look_for_is_not_the_same_as_a_complete_cache(
    tmp_path: Path,
) -> None:
    assert validation_command("/volume/weights/1.5B", ()) == "false"
    assert not cache_is_complete(access_answering(0, tmp_path), "/volume", ())


def test_each_variant_is_confirmed_independently_of_the_other(tmp_path: Path) -> None:
    answers = [CommandResult(0, "", ""), CommandResult(1, "", "")]
    transport = ScriptedSsh(results=answers)
    access = Access(transport=transport, target=target(), state_dir=tmp_path)
    small_dir = f"{weights_path('/volume')}/small"
    large_dir = f"{weights_path('/volume')}/large"
    assert cache_is_complete(access, small_dir, SMALL)
    assert not cache_is_complete(access, large_dir, LARGE)
    assert small_dir in transport.commands[0]
    assert large_dir in transport.commands[1]
