"""Runtime configuration and logging for ReelForge.

Configuration is environment-driven (12-factor style) so the same code
runs unchanged on a laptop, in Docker, or on a small VPS:

==========================  ============================  ==============
Variable                    Meaning                       Default
==========================  ============================  ==============
``REELFORGE_HOST``          API bind host                 ``127.0.0.1``
``REELFORGE_PORT``          API bind port                 ``8000``
``REELFORGE_LOG_LEVEL``     DEBUG/INFO/WARNING/ERROR      ``INFO``
``REELFORGE_MAX_BODY_BYTES`` Max API request body (bytes) ``1048576``
``REELFORGE_WEB_DIR``       Override web-demo directory   ``<repo>/web``
==========================  ============================  ==============

Invalid values fail fast with a clear ``ValueError`` instead of being
silently ignored. Secrets are never read here: the provenance HMAC key
is supplied per-command via ``--signing-key-env`` (see cli.py).
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000
DEFAULT_MAX_BODY_BYTES = 1024 * 1024  # 1 MiB — scripts are small JSON
LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")


@dataclass(frozen=True)
class Settings:
    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT
    log_level: str = "INFO"
    max_body_bytes: int = DEFAULT_MAX_BODY_BYTES
    web_dir: Path | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.host, str) or not self.host.strip():
            raise ValueError("host must not be empty")
        if not isinstance(self.port, int) or isinstance(self.port, bool) \
                or not (0 <= self.port <= 65535):
            raise ValueError(f"port must be 0-65535, got {self.port}")
        if not isinstance(self.log_level, str) \
                or self.log_level.upper() not in LOG_LEVELS:
            raise ValueError(
                f"log level must be one of {', '.join(LOG_LEVELS)}, "
                f"got {self.log_level!r}")
        if not isinstance(self.max_body_bytes, int) \
                or isinstance(self.max_body_bytes, bool) \
                or self.max_body_bytes <= 0:
            raise ValueError("max_body_bytes must be positive")


def _env_int(env: dict, name: str, default: int) -> int:
    raw = env.get(name)
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except ValueError:
        raise ValueError(f"{name} must be an integer, got {raw!r}") from None


def load_settings(env: dict | None = None, **overrides) -> Settings:
    """Build Settings from the environment, with explicit overrides.

    ``overrides`` values of ``None`` are ignored, so CLI flags can be
    passed through directly (flag > env > default).
    """
    env = dict(os.environ if env is None else env)
    values = {
        "host": env.get("REELFORGE_HOST") or DEFAULT_HOST,
        "port": _env_int(env, "REELFORGE_PORT", DEFAULT_PORT),
        "log_level": (env.get("REELFORGE_LOG_LEVEL") or "INFO").upper(),
        "max_body_bytes": _env_int(
            env, "REELFORGE_MAX_BODY_BYTES", DEFAULT_MAX_BODY_BYTES),
        "web_dir": Path(env["REELFORGE_WEB_DIR"])
        if env.get("REELFORGE_WEB_DIR") else None,
    }
    values.update({k: v for k, v in overrides.items() if v is not None})
    return Settings(**values)


def setup_logging(level: str = "INFO") -> logging.Logger:
    """Configure the ``reelforge`` logger (idempotent)."""
    logger = logging.getLogger("reelforge")
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter(
            "%(asctime)s %(levelname)s %(name)s: %(message)s",
            datefmt="%H:%M:%S"))
        logger.addHandler(handler)
    logger.propagate = False
    return logger
