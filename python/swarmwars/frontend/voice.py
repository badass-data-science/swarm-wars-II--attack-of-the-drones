"""Cockpit voice (the browser's audio/Voice.js): warnings and wing radio.

Spoken by speech-dispatcher (spd-say, which is also what Chromium's speech synthesis uses on Linux). A
priority queue with per-key cooldowns and a 3 s staleness limit keeps callouts from piling up; priority ≥ 3
interrupts. Silent without spd-say.
"""

from __future__ import annotations

import shutil
import subprocess
import threading
import time


class Voice:
    """Speak short callouts in a background thread."""

    def __init__(self, enabled: bool = True) -> None:
        """Find spd-say and start the speaking thread; silent if disabled or spd-say is missing."""
        self.cmd = shutil.which("spd-say")
        self.enabled = enabled and self.cmd is not None
        self.queue: list[dict[str, object]] = []
        self.last: dict[str, float] = {}
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._proc: subprocess.Popen[bytes] | None = None
        if self.enabled:
            threading.Thread(target=self._run, daemon=True, name="voice").start()

    def say(
        self, text: str, key: str | None = None, priority: int = 1, cooldown: float = 4, kind: str = "warn"
    ) -> None:
        """Queue a callout (dropped if the same key was spoken within `cooldown` s)."""
        if not self.enabled:
            return
        key = key or text
        now = time.monotonic()
        with self._lock:
            if now - self.last.get(key, -1e9) < cooldown:
                return
            self.last[key] = now
            self.queue = [q for q in self.queue if q["key"] != key]
            self.queue.append({"text": text, "key": key, "priority": priority, "kind": kind, "t": now})
            self.queue.sort(key=lambda q: -int(q["priority"]))  # type: ignore[call-overload]
            if priority >= 3 and self._proc is not None and self._proc.poll() is None:
                self._cancel_speech()
        self._wake.set()

    def cancel(self) -> None:
        """Stop speaking and drop the queue."""
        with self._lock:
            self.queue = []
        self._cancel_speech()

    def _cancel_speech(self) -> None:
        """Interrupt the current utterance."""
        if self.cmd:
            subprocess.run(
                [self.cmd, "-C"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False
            )

    def _run(self) -> None:
        """Worker: speak queued callouts one at a time."""
        assert self.cmd is not None
        while True:
            self._wake.wait()
            with self._lock:
                now = time.monotonic()
                self.queue = [q for q in self.queue if now - float(q["t"]) < 3]  # type: ignore[arg-type]
                q = self.queue.pop(0) if self.queue else None
                if not self.queue:
                    self._wake.clear()
            if q is None:
                continue
            warn = q["kind"] == "warn"
            args = [
                self.cmd,
                "-w",
                "-t",
                "female1" if warn else "male1",
                "-r",
                "15" if warn else "25",
                "-p",
                "10" if warn else "-15",
                str(q["text"]),
            ]
            self._proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self._proc.wait()
