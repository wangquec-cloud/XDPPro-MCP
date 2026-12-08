"""Deterministic static linter for Xinje XDPPro Structured Text (ST) POUs."""

from __future__ import annotations

import re
from typing import Any

_FULLWIDTH_COMMENT = re.compile(r"（\*|\*）|（＊|＊）")
_BLOCK_PAIRS = [
    ("FUNCTION_BLOCK", "END_FUNCTION_BLOCK"),
    ("IF", "END_IF"),
    ("CASE", "END_CASE"),
    ("FOR", "END_FOR"),
    ("WHILE", "END_WHILE"),
    ("REPEAT", "END_REPEAT"),
]
_END_NEEDS_SEMI = re.compile(r"^\s*(END_IF|END_CASE|END_FOR|END_WHILE|END_REPEAT)\s*$", re.IGNORECASE)
_AT_MAPPING = re.compile(r"\bAT\s+[%&]", re.IGNORECASE)
_DECL_INIT = re.compile(r"^\s*[A-Za-z_]\w*\s*:\s*[^;:=]+:=")
_BAD_OCTAL_XY = re.compile(r"\b([XY])(\d+)\b")
_WORD32_REF = re.compile(r"\b(?:DINT|UDINT|DWORD|REAL)#(HD|D)(\d+)\b", re.IGNORECASE)
_WORD16_REF = re.compile(r"(?<!#)\b(HD|D)(\d+)\b", re.IGNORECASE)


def _strip_comments_and_strings(code: str) -> tuple[str, list[str]]:
    errors: list[str] = []
    if _FULLWIDTH_COMMENT.search(code):
        errors.append("Full-width comment delimiter detected (e.g. '＊）'); use half-width '(* ... *)'.")

    out: list[str] = []
    i, n = 0, len(code)
    in_comment = 0
    in_str = False
    while i < n:
        ch = code[i]
        nxt = code[i + 1] if i + 1 < n else ""
        if not in_str and ch == "(" and nxt == "*":
            in_comment += 1
            out.append("  ")
            i += 2
            continue
        if in_comment and ch == "*" and nxt == ")":
            in_comment -= 1
            out.append("  ")
            i += 2
            continue
        if in_comment:
            out.append("\n" if ch == "\n" else " ")
            i += 1
            continue
        if ch == "'":
            in_str = not in_str
            out.append(" ")
            i += 1
            continue
        out.append(" " if in_str and ch != "\n" else ch)
        i += 1

    if in_comment > 0:
        errors.append("Unclosed block comment '(* ... *)'.")
    if in_str:
        errors.append("Unclosed single-quoted string literal.")
    return "".join(out), errors


def lint_st(code: str, allow_direct_io: bool = True) -> dict[str, Any]:
    """Run Xinje XDPPro ST static checks and return {ok, errors, warnings}."""
    cleaned, errors = _strip_comments_and_strings(code)
    warnings: list[str] = []

    # 1. Declaration-block rules (VAR .. END_VAR)
    in_var = False
    for lineno, line in enumerate(cleaned.splitlines(), start=1):
        u = line.strip().upper()
        if re.match(r"^VAR(?:_INPUT|_OUTPUT|_IN_OUT|_TEMP|_GLOBAL)?\b", u):
            in_var = True
            continue
        if u == "END_VAR":
            in_var = False
            continue
        if in_var:
            if _AT_MAPPING.search(line):
                errors.append(f"Line {lineno}: 'AT %'/'AT &' address mapping is unsupported in XDPPro ST; reference devices directly.")
            if _DECL_INIT.match(line):
                warnings.append(f"Line {lineno}: initializer ':=' inside VAR block may fail on legacy XDPPro; initialize in body instead.")
        else:
            if _END_NEEDS_SEMI.match(line):
                errors.append(f"Line {lineno}: missing trailing ';' after '{line.strip()}'.")

    # 2. Block keyword pairing
    for opener, closer in _BLOCK_PAIRS:
        # Exclude END_<OPENER> when counting opener
        open_cnt = len(re.findall(rf"(?<!END_)\b{opener}\b", cleaned, flags=re.IGNORECASE))
        close_cnt = len(re.findall(rf"\b{closer}\b", cleaned, flags=re.IGNORECASE))
        if open_cnt != close_cnt:
            errors.append(f"Unbalanced block '{opener}' ({open_cnt}) vs '{closer}' ({close_cnt}).")

    # 3. Octal X/Y address check + optional direct I/O guardrail
    for m in _BAD_OCTAL_XY.finditer(cleaned):
        prefix, digits = m.group(1), m.group(2)
        if any(c in "89" for c in digits):
            errors.append(f"Invalid octal I/O address '{prefix}{digits}' (Xinje X/Y use octal 0-7).")
        elif not allow_direct_io:
            warnings.append(f"Direct hardware I/O '{prefix}{digits}' referenced outside IO-mapping layer.")

    # 4. 32-bit word overlap detection on D / HD registers
    words32: dict[tuple[str, int], set[str]] = {}
    for m in _WORD32_REF.finditer(cleaned):
        bank, addr = m.group(1).upper(), int(m.group(2))
        words32.setdefault((bank, addr), set()).add(f"{bank}{addr}(32-bit)")
        words32.setdefault((bank, addr + 1), set()).add(f"{bank}{addr}(32-bit high word)")

    for (bank, addr), owners in words32.items():
        if len(owners) > 1:
            errors.append(f"32-bit register overlap at {bank}{addr}: {', '.join(sorted(owners))}.")

    for m in _WORD16_REF.finditer(cleaned):
        bank, addr = m.group(1).upper(), int(m.group(2))
        if (bank, addr) in words32:
            # Check if this 16-bit ref hits the high word of a 32-bit value
            owners = words32[(bank, addr)]
            if any("high word" in o for o in owners):
                errors.append(f"Register {bank}{addr} collides with high word of {', '.join(sorted(owners))}.")

    return {"ok": len(errors) == 0, "errors": errors, "warnings": warnings}
