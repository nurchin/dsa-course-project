"""Exceptions for rejected operations.

Every rejected command ends in one of these. The engine turns the message
into an ERROR line and an audit-log entry, so bad input never crashes the
program and the state is left exactly as it was.
"""


class CledeError(Exception):
    """Base class: an operation was rejected; str(exc) is the message."""


class InvalidInputError(CledeError):
    """Malformed input: wrong argument count, bad number, bad ID syntax."""


class DuplicateIdError(CledeError):
    """An ID that must be unique is already in use."""


class UnknownIdError(CledeError):
    """An ID does not name an existing vertex, vehicle, package or request."""


class EmptyStructureError(CledeError):
    """Removal or inspection on an empty tree, list, queue or heap."""


class IllegalStateError(CledeError):
    """The operation is not allowed in the entity's current state."""


class MapFrozenError(CledeError):
    """The static map cannot change after initialization."""
