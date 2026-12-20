#!/usr/bin/env python3
# Limit the private known-hosts record to one exact endpoint and key.
"""Rebuild one strict known-hosts line from a saved pin file's exact record.

The saved file is only evidence. Exactly one key line is accepted, naming
exactly the literal host token ssh would look up for this endpoint, or its
salted hash. Markers, wildcards, negations, host lists, other tokens and
trailing options are refused, so the line handed to ssh is built here and never
copied from the file.
"""

import base64
import binascii
import hmac
import re

from compute_ops.core.unverified_pin import UnverifiedPinError

SSH_DEFAULT_PORT = 22
MIN_FIELDS = 3
HASH_PARTS = 4
_KEY_TYPE = re.compile(r"[a-z0-9][a-z0-9@.-]*")
_KEY_BLOB = re.compile(r"[A-Za-z0-9+/]+={0,2}")
_HASH_PREFIX = "|1|"
_RECORD_TEXT = re.compile(rb"[\x20-\x7e\t\n]*")
_FIELD_SEPARATOR = re.compile(r"[ \t]+")


def host_token(host: str, port: int) -> str:
    """Return the one name ssh looks up and ssh-keygen records for the endpoint."""
    return host if port == SSH_DEFAULT_PORT else f"[{host}]:{port}"


def _hashed_for(field: str, token: str) -> bool:
    """Return whether a salted ``|1|`` field is the hash of exactly this token."""
    parts = field.split("|")
    if len(parts) != HASH_PARTS or parts[:2] != ["", "1"]:
        return False
    try:
        salt = base64.b64decode(parts[2], validate=True)
        digest = base64.b64decode(parts[3], validate=True)
    except binascii.Error:
        return False
    data = token.encode("ascii")
    expected = hmac.new(salt, data, digestmod="sha1").digest()
    return hmac.compare_digest(expected, digest)


def _fields(payload: bytes) -> list[str]:
    """Return the fields of the file's single non-comment line, or refuse."""
    if not _RECORD_TEXT.fullmatch(payload):
        message = "The saved pin file is not plain text"
        raise UnverifiedPinError(message)
    lines = payload.decode("ascii").strip(" \t\n").split("\n")
    keys = [
        _FIELD_SEPARATOR.split(line.strip(" \t")) for line in lines if line.strip(" \t")
    ]
    if len(keys) != 1 or len(keys[0]) < MIN_FIELDS:
        message = "The saved pin file must hold exactly one key line"
        raise UnverifiedPinError(message)
    return keys[0]


def exact_record(payload: bytes, host: str, port: int) -> str:
    """Return the strict line for this endpoint and the one saved key, or refuse."""
    token = host_token(host, port)
    field, key_type, blob = _fields(payload)[:3]
    literal = field == token
    hashed = field.startswith(_HASH_PREFIX) and _hashed_for(field, token)
    named = literal or hashed
    if not named or not _KEY_TYPE.fullmatch(key_type) or not _KEY_BLOB.fullmatch(blob):
        message = "The saved pin file does not hold one exact record for this endpoint"
        raise UnverifiedPinError(message)
    return f"{token} {key_type} {blob}\n"
