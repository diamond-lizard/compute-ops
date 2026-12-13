"""Generic, speakjump4-agnostic engine for provisioning vast.ai GPU instances.

This package holds everything that is genuinely generic: searching and renting
marketplace offers, instance and volume lifecycle, local state, credentials,
recovery from rate limits and other transient failures, SSH and host-key
handling, persistent cache volume semantics, and running a program remotely so
that it survives a lost connection.

It must never contain knowledge of speakjump4, or of any other particular
program it might be asked to provision for. The adapter package may import from
this package; this package must never import from the adapter package.
"""
