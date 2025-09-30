"""Custom exceptions for the POI Management System."""

class POIError(Exception):
    """Base exception for POI-related errors."""


class ValidationError(POIError):
    """Raised when an input fails validation."""


class NotFoundError(POIError):
    """Raised when an entity is not found."""


class InvariantViolationError(POIError):
    """Raised when an operation would break a system invariant."""
