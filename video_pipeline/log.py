"""Logging setup with rich console output."""

from __future__ import annotations

import logging
from pathlib import Path

from rich.console import Console
from rich.logging import RichHandler

console = Console()

_configured = False


def setup_logging(log_dir: Path | None = None, verbose: bool = False) -> logging.Logger:
    global _configured
    if _configured:
        return logging.getLogger("video_pipeline")

    level = logging.DEBUG if verbose else logging.INFO

    handlers: list[logging.Handler] = [
        RichHandler(console=console, show_path=False, markup=True),
    ]

    if log_dir:
        log_dir.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(log_dir / "pipeline.log")
        fh.setFormatter(logging.Formatter("%(asctime)s %(name)s %(levelname)s %(message)s"))
        handlers.append(fh)

    logging.basicConfig(level=level, handlers=handlers, format="%(message)s")
    _configured = True
    return logging.getLogger("video_pipeline")


def get_logger(name: str = "video_pipeline") -> logging.Logger:
    return logging.getLogger(name)
