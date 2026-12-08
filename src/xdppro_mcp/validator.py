"""Deterministic static validator for Xinje XD/XL series Structured Ladder IR."""

from __future__ import annotations

import re
from typing import Any

from .ladder_ir import (
    COMPARE_CONTACT_TYPES,
    OUTPUT_COL,
    SINGLE_CONTACT_TYPES,
    contact_width,
)

# Standard Xinje XD/XL device syntax patterns
_OCTAL_XY = re.compile(r"^[XY]([0-7]+)$")
_BAD_XY = re.compile(r"^[XY]\d+$")
_VALID_DEVICE = re.compile(
    r"^(?:"
    r"[XY][0-7]+|"
    r"(?:M|HM|SM|S|T|C|D|HD|SD|HS|HT|HC|ID|QD|DM|FD|P)\d+|"
    r"K-?\d+|H[0-9A-Fa-f]+|E-?\d+(?:\.\d+)?"
    r")$"
)

# Expected operand count (min, max) for common Xinje instructions
OP_ARITY: dict[str, tuple[int, int]] = {
    "OUT": (1, 2),
    "SET": (1, 1),
    "RST": (1, 1),
    "TMR": (3, 3),
    "CNT": (2, 2),
    "MOV": (2, 2),
    "DMOV": (2, 2),
    "ADD": (3, 3),
    "DADD": (3, 3),
    "SUB": (3, 3),
    "DSUB": (3, 3),
    "MUL": (3, 3),
    "DMUL": (3, 3),
    "DIV": (3, 3),
    "DDIV": (3, 3),
    "INC": (1, 1),
    "DEC": (1, 1),
    "CALL": (1, 1),
    "END": (0, 0),
}


def validate_device(token: str) -> str | None:
    """Return error message if token is not a valid Xinje device/literal, else None."""
    t = token.strip().upper()
    if _BAD_XY.match(t) and not _OCTAL_XY.match(t):
        return f"Invalid octal I/O address '{token}' (Xinje X/Y addresses use octal digits 0-7)."
    if not _VALID_DEVICE.match(t):
        return f"Unrecognized Xinje device or literal '{token}'."
    return None


def validate_ir(ir: dict[str, Any], check_double_coils: bool = True) -> dict[str, Any]:
    """Validate structured Ladder IR and return {ok, errors, warnings}."""
    errors: list[str] = []
    warnings: list[str] = []
    out_coils: dict[str, list[int]] = {}

    rungs = ir.get("rungs")
    if not isinstance(rungs, list) or not rungs:
        return {"ok": False, "errors": ["IR must contain a non-empty 'rungs' list."], "warnings": []}

    for idx, rung in enumerate(rungs, start=1):
        branches = rung.get("branches") or [[]]
        series = rung.get("series") or []
        outputs = rung.get("outputs") or []

        if not outputs:
            errors.append(f"Rung {idx}: missing 'outputs'.")

        max_bw = 0
        for b_idx, br in enumerate(branches, start=1):
            w = 0
            for item in br:
                op = str(item.get("op", "")).upper()
                args = [str(a) for a in item.get("args", [])]
                _check_contact(idx, f"branch {b_idx}", op, args, errors)
                w += contact_width(op)
            max_bw = max(max_bw, w)

        sw = 0
        for item in series:
            op = str(item.get("op", "")).upper()
            args = [str(a) for a in item.get("args", [])]
            _check_contact(idx, "series", op, args, errors)
            sw += contact_width(op)

        if max_bw + sw > OUTPUT_COL:
            errors.append(f"Rung {idx}: total contact width {max_bw + sw} exceeds {OUTPUT_COL} columns.")

        for out in outputs:
            op = str(out.get("op", "")).upper()
            args = [str(a) for a in out.get("args", [])]
            if not op:
                errors.append(f"Rung {idx}: output missing 'op'.")
                continue
            if op in OP_ARITY:
                lo, hi = OP_ARITY[op]
                if not (lo <= len(args) <= hi):
                    errors.append(f"Rung {idx}: '{op}' expects {lo}..{hi} args, got {len(args)}.")
            for a in args:
                err = validate_device(a)
                if err:
                    errors.append(f"Rung {idx} ({op}): {err}")
            if op == "TMR" and len(args) == 3 and args[2].upper() not in ("K1", "K10", "K100"):
                errors.append(
                    f"Rung {idx} (TMR): 3rd arg time-base must be K1 (1ms), K10 (10ms), or K100 (100ms), got '{args[2]}'."
                )
            if op == "OUT" and args:
                dev = args[0].upper()
                out_coils.setdefault(dev, []).append(idx)

    if check_double_coils:
        for dev, rows in out_coils.items():
            if len(rows) > 1:
                errors.append(f"Double coil detected: OUT {dev} used on rungs {rows}.")

    return {"ok": len(errors) == 0, "errors": errors, "warnings": warnings}


def _check_contact(
    rung_idx: int,
    loc: str,
    op: str,
    args: list[str],
    errors: list[str],
) -> None:
    if op in SINGLE_CONTACT_TYPES:
        if len(args) != 1:
            errors.append(f"Rung {rung_idx} ({loc}): '{op}' expects 1 operand, got {len(args)}.")
    elif op in COMPARE_CONTACT_TYPES:
        if len(args) != 2:
            errors.append(f"Rung {rung_idx} ({loc}): '{op}' expects 2 operands, got {len(args)}.")
    else:
        errors.append(f"Rung {rung_idx} ({loc}): unsupported contact op '{op}'.")
        return

    for a in args:
        err = validate_device(a)
        if err:
            errors.append(f"Rung {rung_idx} ({loc} {op}): {err}")
