from __future__ import annotations

from typing import Iterable


class ScreeningError(Exception):
    """Base error for screening failures."""

    def __init__(self, message: str = "", *, missing_inputs: Iterable[str] = ()):
        super().__init__(message)
        # Named so a batch can report which inputs were missing without parsing the message.
        self.missing_inputs = list(missing_inputs)


class ConfigurationError(ScreeningError):
    """Invalid or missing configuration for a provider or runtime."""


class UpstreamDataError(ScreeningError):
    """Upstream data could not be retrieved or was missing."""


class ValidationError(ScreeningError):
    """Input or data failed validation."""
