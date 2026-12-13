"""Minimal synchronous event bus (port of src/core/Events.js).

The simulation emits; audio, HUD, scoring and telemetry subscribe. Handlers for ``'*'``
receive ``(type, payload)``; all others receive ``payload``.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

Handler = Callable[..., Any]


class Events:
    """Event bus: subscribe with ``on``, publish with ``emit``.

    ``on(type, fn)`` subscribes and returns an unsubscribe function; ``emit`` calls the handlers in order.
    """

    def __init__(self) -> None:
        """Create a bus with no handlers."""
        self.handlers: dict[str, dict[Handler, None]] = {}  # insertion-ordered sets, as JavaScript Set

    def on(self, type_: str, fn: Handler) -> Callable[[], None]:
        """Subscribe fn to events of type_ ('*' for all); return a function that unsubscribes it."""
        hs = self.handlers.setdefault(type_, {})
        hs[fn] = None

        def off() -> None:
            """Unsubscribe this handler (a no-op if it is already gone)."""
            hs.pop(fn, None)

        return off

    def emit(self, type_: str, payload: Any = None) -> None:
        """Call every handler of type_ with payload, then every '*' handler with (type_, payload)."""
        hs = self.handlers.get(type_)
        if hs:
            for fn in list(hs):
                fn(payload)
        anys = self.handlers.get("*")
        if anys:
            for fn in list(anys):
                fn(type_, payload)
