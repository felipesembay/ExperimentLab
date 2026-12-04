"""Permanent calculation errors shared across CLI and spawned module identities."""


class InvalidJobPayloadError(Exception):
    """A trusted handler rejects stored inputs permanently."""


class InvalidJobResultError(Exception):
    """A calculation result failed validation at the fenced publication boundary."""
