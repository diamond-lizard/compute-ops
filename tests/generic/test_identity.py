#!/usr/bin/env python3
# Exercise qualified keys and opaque state text with make pytest.
"""Resource addressing must not merge providers, kinds or opaque identifiers."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from compute_ops.core.state.values import mount_path, resource_key
from compute_ops.providers.base.identity import ResourceId, ResourceKind, nonempty_text


@settings(max_examples=50, derandomize=True)
@given(native_id=st.text(min_size=1, max_size=128))
def test_keys_keep_providers_and_resource_kinds_separate(native_id: str) -> None:
    keys = {
        resource_key(ResourceId(provider, native_id), kind)
        for provider in ("compute", "compute_ops")
        for kind in ResourceKind
    }
    assert keys == {
        ("compute", "instance", native_id),
        ("compute", "volume", native_id),
        ("compute_ops", "instance", native_id),
        ("compute_ops", "volume", native_id),
    }


def test_storage_key_preserves_long_suffix_and_leading_zeros() -> None:
    suffix = "0001:/" + "\u03bb" * 8192
    resource = ResourceId("remote", suffix)
    provider, kind, stored_id = resource_key(resource, ResourceKind.INSTANCE)
    assert ResourceId(provider, stored_id) == resource
    assert ResourceKind(kind) is ResourceKind.INSTANCE
    assert ResourceId("remote", "001") != ResourceId("remote", "1")


@pytest.mark.parametrize(
    ("provider", "native_id"),
    [("", "1"), ("provider", ""), ("a:b", "1")],
)
def test_reject_invalid_resource_id(provider: str, native_id: str) -> None:
    with pytest.raises(ValueError, match=r"(?i)provider|native id"):
        ResourceId(provider, native_id)


@pytest.mark.parametrize("value", [True, 0, None, b"1"])
def test_identifier_types_are_not_coerced(value: object) -> None:
    with pytest.raises(TypeError, match="native ID"):
        nonempty_text(value, "native ID")


@settings(max_examples=50, derandomize=True)
@given(suffix=st.text(alphabet=st.characters(exclude_characters="\x00"), max_size=128))
def test_guest_mount_spelling_survives_validation(suffix: str) -> None:
    path = f"/data directory//{suffix}/"
    assert mount_path(path) == path


@pytest.mark.parametrize("path", ["", "relative", "/data\x00other"])
def test_invalid_guest_mount_paths_are_rejected(path: str) -> None:
    with pytest.raises(ValueError, match="mount path"):
        mount_path(path)
