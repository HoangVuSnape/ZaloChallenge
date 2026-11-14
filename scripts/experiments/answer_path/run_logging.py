"""Logging of a development run (eval_train): progress on the terminal, everything in ``run.log``.

- Terminal: INFO and above from ``datamate.*`` and ``scripts.*``: shop and question progress, the step each
  question is in (linking, context, model, execute), HTTP status and latency, the outcome of each question.
- ``<run>/run.log``: DEBUG and above from the same loggers, never truncated: candidates, context sizes, every
  prompt, every raw model output, metric queries, SQL and results, HTTP tries, tracebacks.
- Stall watch: when no INFO line has arrived for ``stall_s`` seconds, a WARNING names the last step and
  how long it has been waiting (repeated every ``stall_s``), so a hung model call or gold build shows up.

The API key never reaches a log: requests are logged by URL, size and status only.
"""

from __future__ import annotations

import logging
import sys
import threading
import time
from pathlib import Path

LOGGERS = ("datamate", "scripts")
FILE_FORMAT = "%(asctime)s.%(msecs)03d %(levelname)-7s %(name)s: %(message)s"
CONSOLE_FORMAT = "%(asctime)s %(message)s"


class _LastLine(logging.Handler):
    """Remembers the time and text of the last INFO+ record (the stall watch reads it)."""

    def __init__(self) -> None:
        super().__init__(logging.INFO)
        self.at = time.monotonic()
        self.text = "start"

    def emit(self, record: logging.LogRecord) -> None:
        self.at = time.monotonic()
        self.text = record.getMessage().splitlines()[0][:200]


class RunLogging:
    """Installs the handlers; ``close()`` removes them and stops the stall watch."""

    def __init__(self, run_dir: Path, *, console_level: int = logging.INFO, stall_s: float = 30.0) -> None:
        self.path = run_dir / "run.log"
        self._handlers: list[logging.Handler] = []
        file_handler = logging.FileHandler(self.path, encoding="utf-8")
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(logging.Formatter(FILE_FORMAT, "%Y-%m-%d %H:%M:%S"))
        reconfigure = getattr(sys.stdout, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(errors="replace")          # a console that cannot show Vietnamese must not crash the run
        console = logging.StreamHandler(sys.stdout)
        console.setLevel(console_level)
        console.setFormatter(logging.Formatter(CONSOLE_FORMAT, "%H:%M:%S"))
        self.last = _LastLine()
        self._handlers = [file_handler, console, self.last]
        self._saved: list[tuple[logging.Logger, int, bool]] = []
        for name in LOGGERS:
            logger = logging.getLogger(name)
            self._saved.append((logger, logger.level, logger.propagate))
            logger.setLevel(logging.DEBUG)
            logger.propagate = False
            for handler in self._handlers:
                logger.addHandler(handler)
        self._stop = threading.Event()
        self._stall_s = stall_s
        self._watch = threading.Thread(target=self._watch_stalls, name="stall-watch", daemon=True)
        self._watch.start()

    def _watch_stalls(self) -> None:
        log = logging.getLogger("scripts.stall")
        warned_at = 0.0
        while not self._stop.wait(min(5.0, self._stall_s)):
            idle = time.monotonic() - self.last.at
            if idle >= self._stall_s and time.monotonic() - warned_at >= self._stall_s:
                warned_at = time.monotonic()
                at, text = self.last.at, self.last.text
                log.warning("still waiting %.0f s since: %s", idle, text)
                self.last.at, self.last.text = at, text      # the warning itself is not progress

    def close(self) -> None:
        self._stop.set()
        self._watch.join(timeout=10)
        for logger, level, propagate in self._saved:
            for handler in self._handlers:
                logger.removeHandler(handler)
            logger.setLevel(level)
            logger.propagate = propagate
        for handler in self._handlers:
            handler.close()
