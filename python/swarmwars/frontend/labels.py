"""Name controls the way they are printed on the connected controller (port of src/input/labels.js).

The functions take the browser's model of a controller and a binding, so their output can be compared with
the JavaScript's (tests/trace/trace.js ``labels``, python/tests/test_equivalence.py):

- a gamepad is ``{"id": str, "mapping": "standard" | ""}`` (the Gamepad API's id and mapping), or None
  for the keyboard;
- a button binding is ``{"kind": "button", "index": i}`` or ``{"kind": "axis", "index": i, "dir": ±1}``;
- an axis binding is ``{"index": i, ...}`` (no kind), or any binding with ``axis=True``.

Styles: ``dualAction`` (Logitech Dual Action, 046d:c216, buttons printed 1–12), ``xbox`` (any other
standard-mapping gamepad: Xbox letters), ``stick`` (flight stick or HOTAS: numbered buttons) and ``keyboard``.
The Panda3D front end translates its device bindings into this model (frontend/controls.py).
"""

from __future__ import annotations

import re
from typing import Any

# Dual Action printed button number → where it is on the controller.
DA_WHERE = {
    1: "left of the four right-hand buttons",
    2: "bottom of the four right-hand buttons",
    3: "right of the four right-hand buttons",
    4: "top of the four right-hand buttons",
    5: "upper left shoulder",
    6: "upper right shoulder",
    7: "lower left shoulder",
    8: "lower right shoulder",
    9: "small centre button, left",
    10: "small centre button, right",
    11: "press the left stick down until it clicks",
    12: "press the right stick down until it clicks",
}
# Browser standard-mapping index → Dual Action printed number (0–11); the D-pad is 12–15.
STD_TO_DA = [2, 3, 1, 4, 5, 6, 7, 8, 9, 10, 11, 12]
STD_XBOX = ["A", "B", "X", "Y", "LB", "RB", "LT", "RT", "Back", "Start", "L3", "R3"]
STD_XBOX_WHERE = {"L3": "click the left stick", "R3": "click the right stick"}
DPAD = {12: "↑", 13: "↓", 14: "←", 15: "→"}
STICK_AXES = {0: "left stick ←/→", 1: "left stick ↑/↓", 2: "right stick ←/→", 3: "right stick ↑/↓"}


def pad_style(gp: dict[str, Any] | None) -> str:
    """Return the label style of gamepad gp: 'dualAction', 'xbox', 'stick' or 'keyboard' (gp None)."""
    if not gp:
        return "keyboard"
    if re.search("046d", gp["id"], re.I) and re.search("c216", gp["id"], re.I):
        return "dualAction"
    if gp.get("mapping") == "standard":
        return "xbox"
    return "stick"


def _dpad(style: str, arrow: str, long: bool) -> str:
    """Return the label of a D-pad direction (arrow ↑ ↓ ← →); long says where the pad is on a Dual Action."""
    if style == "dualAction":
        return f"D-pad {arrow} (the cross-shaped pad, upper left)" if long else f"D-pad {arrow}"
    return f"D-pad {arrow}"


def _da_button(n: int, long: bool) -> str:
    """Return the label of Dual Action button n (printed number); long adds where to find it."""
    return f"button {n} ({DA_WHERE[n]})" if long and n in DA_WHERE else f"button {n}"


def binding_label(
    gp: dict[str, Any] | None, b: dict[str, Any] | None, long: bool = False, axis: bool = False
) -> str | None:
    """Return the label of binding b on gamepad gp (None for no binding), as labels.js bindingLabel.

    long adds where to find the control; axis names b as a stick axis whatever its kind.
    """
    if not b:
        return None
    style = pad_style(gp)
    std = bool(gp) and gp.get("mapping") == "standard"  # type: ignore[union-attr]
    i = b["index"]
    if axis or "kind" not in b:
        if style in ("dualAction", "xbox") and i in STICK_AXES:
            return STICK_AXES[i]
        if style == "dualAction" and not std and i in (4, 5):
            return "D-pad"
        return f"axis {i + 1}"
    if b["kind"] == "axis":
        d = b["dir"]
        # Firefox's broken Dual Action mapping puts D-pad up/down on axis 3 (bindings.js isFirefoxDualAction).
        if style == "dualAction" and std and i == 3 and re.match("046d-c216-", gp["id"], re.I):  # type: ignore[index]
            return _dpad(style, "↑" if d < 0 else "↓", long)
        if style == "dualAction" and not std and i == 5:
            return _dpad(style, "↑" if d < 0 else "↓", long)
        if style == "dualAction" and not std and i == 4:
            return _dpad(style, "←" if d < 0 else "→", long)
        return f"axis {i + 1} {'+' if d > 0 else '−'}"
    if std and i in DPAD:
        return _dpad(style, DPAD[i], long)
    if style == "dualAction":
        return _da_button((STD_TO_DA[i] if i < len(STD_TO_DA) else i + 1) if std else i + 1, long)
    if style == "xbox":
        n = STD_XBOX[i] if i < len(STD_XBOX) else f"button {i + 1}"
        return f"{n} ({STD_XBOX_WHERE[n]})" if long and n in STD_XBOX_WHERE else n
    return f"button {i + 1}"
