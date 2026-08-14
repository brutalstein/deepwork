"""Actionable public errors raised by the DeepWork core."""


class DeepWorkError(Exception):
    """Base class for expected, user-actionable failures."""


class InvalidStateError(DeepWorkError):
    """Persisted state is missing, malformed, or incompatible."""


class StateConflictError(DeepWorkError):
    """A concurrent writer changed task state first."""


class UnsafePathError(DeepWorkError):
    """A state or installation path crosses its allowed boundary."""


class AdapterError(DeepWorkError):
    """A host hook payload does not satisfy the adapter contract."""
