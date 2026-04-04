"""Custom exceptions for the InMobi Agent Ads SDK."""

from typing import Optional


class InMobiSDKError(Exception):
    """Base exception for all SDK errors."""


class OllamaConnectionError(InMobiSDKError):
    """Raised when Ollama is unreachable or the model is not available.

    Typical fix: ensure Ollama is running (`ollama serve`) and the model
    is pulled (`ollama pull <model>`).
    """

    def __init__(self, host: str, model: str, cause: Optional[Exception] = None):
        self.host = host
        self.model = model
        self.cause = cause
        msg = (
            f"Cannot connect to Ollama at {host} (model: {model}). "
            "Ensure Ollama is running (`ollama serve`) and the model is pulled "
            f"(`ollama pull {model}`)."
        )
        if cause:
            msg += f" Original error: {cause}"
        super().__init__(msg)


class OllamaExtractionError(InMobiSDKError):
    """Raised when the Ollama model returns unparseable or invalid output."""


class SSPError(InMobiSDKError):
    """Raised when the SSP/exchange request fails or returns an unexpected status."""

    def __init__(self, status_code: Optional[int] = None, detail: str = ""):
        self.status_code = status_code
        msg = f"SSP request failed"
        if status_code:
            msg += f" (HTTP {status_code})"
        if detail:
            msg += f": {detail}"
        super().__init__(msg)


class SSPTimeoutError(SSPError):
    """Raised when the SSP/exchange does not respond within tmax."""


class ConsentError(InMobiSDKError):
    """Raised when the user consent token is missing, invalid, or expired."""


class BrandSafetyError(InMobiSDKError):
    """Raised when a bid response violates bcat/badv blocklists."""

    def __init__(self, violation_type: str, value: str):
        self.violation_type = violation_type
        self.value = value
        super().__init__(f"Brand safety violation ({violation_type}): {value}")
