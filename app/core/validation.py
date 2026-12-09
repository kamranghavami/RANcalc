"""Input parsing/validation helpers shared by the GUI layer."""
from decimal import Decimal, InvalidOperation


class InputValidationError(ValueError):
    """Raised when a user-supplied value fails validation."""


def parse_positive_int(text: str, field_name: str) -> int:
    """Parse ``text`` as a non-negative integer, raising InputValidationError otherwise."""
    text = (text or "").strip()
    if not text:
        raise InputValidationError(f"{field_name} is required.")
    try:
        # Reject floats such as "123.4" explicitly instead of silently truncating.
        value = int(text, 10)
    except ValueError:
        raise InputValidationError(f"{field_name} must be a whole number.") from None
    if value < 0:
        raise InputValidationError(f"{field_name} must be a positive integer.")
    return value


def parse_positive_decimal(text: str, field_name: str) -> Decimal:
    """Parse ``text`` as a non-negative decimal, raising InputValidationError otherwise."""
    text = (text or "").strip()
    if not text:
        raise InputValidationError(f"{field_name} is required.")
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise InputValidationError(f"{field_name} must be a valid number.") from None
    if value < 0:
        raise InputValidationError(f"{field_name} must be a positive number.")
    return value
