"""SDK-wide logging configuration."""

from __future__ import annotations

import logging
import sys

_CONFIGURED = False


def setup_logger(level: int = logging.INFO) -> logging.Logger:
    """Return the SDK root logger, configuring it once on first call."""
    global _CONFIGURED  # noqa: PLW0603
    sdk_logger = logging.getLogger("inmobi_agent_ads")

    if not _CONFIGURED:
        sdk_logger.setLevel(level)
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(
            logging.Formatter(
                "[%(asctime)s] %(name)s %(levelname)s: %(message)s",
                datefmt="%H:%M:%S",
            )
        )
        sdk_logger.addHandler(handler)
        _CONFIGURED = True

    return sdk_logger
