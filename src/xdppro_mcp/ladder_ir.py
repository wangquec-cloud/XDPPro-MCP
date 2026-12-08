"""Structured Ladder IR compiler (IR -> XDPPro XML grid) and SVG preview renderer."""

from __future__ import annotations

from html import escape
from typing import Any

from .xdp_io import LadderLine, LadderNode

# Contact type codes observed in unencrypted XDPPro 3.8.x XML grids
SINGLE_CONTACT_TYPES: dict[str, int] = {
    "LD": 2, "AND": 2, "OR": 2,
    "LDI": 3, "ANI": 3, "ORI": 3,
    "LDP": 30, "ANDP": 30, "ORP": 30,
    "LDF": 31, "ANDF": 31, "ORF": 31,
}

# 2-column comparison contact (left_type, right_type)
COMPARE_CONTACT_TYPES: dict[str, tuple[int, int]] = {
    "LD=": (4, 5), "AND=": (4, 5), "OR=": (4, 5),
    "LD>=": (6, 7), "AND>=": (6, 7), "OR>=": (6, 7),
    "LD<>": (8, 9), "AND<>": (8, 9), "OR<>": (8, 9),
    "LD<": (10, 11), "AND<": (10, 11), "OR<": (10, 11),
    "LD>": (26, 27), "AND>": (26, 27), "OR>": (26, 27),
    "LD<=": (28, 29), "AND<=": (28, 29), "OR<=": (28, 29),
    "DLD=": (33, 34), "DAND=": (33, 34), "DOR=": (33, 34),
    "DLD>=": (35, 36), "DAND>=": (35, 36), "DOR>=": (35, 36),
    "DLD<>": (37, 38), "DAND<>": (37, 38), "DOR<>": (37, 38),
    "DLD<": (39, 40), "DAND<": (39, 40), "DOR<": (39, 40),
    "DLD>": (41, 42), "DAND>": (41, 42), "DOR>": (41, 42),
    "DLD<=": (43, 44), "DAND<=": (43, 44), "DOR<=": (43, 44),
}

OUTPUT_TYPES: dict[str, int] = {
    "OUT": 22,
    "SET": 23,
    "RST": 24,
}
DEFAULT_FUNC_OUTPUT_TYPE = 21
COMMENT_TYPE = 25
OUTPUT_COL = 11


def contact_width(op: str) -> int:
    return 2 if op.upper() in COMPARE_CONTACT_TYPES else 1


def _fmt_inst(op: str, args: list[str]) -> str:
    return "\t".join([op.upper(), *[str(a).strip() for a in args]])


def compile_ir_to_grid(ir: dict[str, Any]) -> tuple[list[LadderNode], list[LadderLine]]:
    """Compile structured Ladder IR dict into XDPPro (LadderNode, LadderLine) lists."""
    nodes: list[LadderNode] = []
    lines: list[LadderLine] = []
    cur_row = 0

    for rung in ir.get("rungs", []):
        comment = (rung.get("comment") or "").strip()
        if comment:
            text = comment if comment.startswith(";") else f";{comment}"
            nodes.append(LadderNode(cur_row, 0, 0, COMMENT_TYPE, text))
            cur_row += 1

        branches: list[list[dict[str, Any]]] = rung.get("branches") or [[]]
        series: list[dict[str, Any]] = rung.get("series") or []
        outputs: list[dict[str, Any]] = rung.get("outputs") or []

        branch_widths = [sum(contact_width(c["op"]) for c in br) for br in branches]
        join_col = max(branch_widths, default=0)
        series_width = sum(contact_width(c["op"]) for c in series)
        if join_col + series_width > OUTPUT_COL:
            raise ValueError(
                f"Rung exceeds {OUTPUT_COL} contact columns ({join_col} + {series_width})."
            )

        rung_rows = max(len(branches), len(outputs), 1)
        has_multi_branch = len(branches) > 1

        # 1. Place parallel input branches on left
        for b_idx, br in enumerate(branches):
            row = cur_row + b_idx
            col = 0
            for item in br:
                op = item["op"].upper()
                inst = _fmt_inst(op, item.get("args", []))
                if op in SINGLE_CONTACT_TYPES:
                    nodes.append(LadderNode(row, col, 0, SINGLE_CONTACT_TYPES[op], inst))
                    col += 1
                elif op in COMPARE_CONTACT_TYPES:
                    lt, rt = COMPARE_CONTACT_TYPES[op]
                    nodes.append(LadderNode(row, col, 0, lt, inst))
                    nodes.append(LadderNode(row, col + 1, 0, rt, inst))
                    col += 2
                else:
                    raise ValueError(f"Unsupported contact op: {op}")
            # Horizontal fill from branch end to join_col
            for fill_col in range(col, join_col):
                lines.append(LadderLine(row, fill_col, 10))
            # Vertical join segment on secondary branch rows at join_col
            if has_multi_branch and b_idx > 0:
                vcode = 1 if b_idx == len(branches) - 1 else 3
                lines.append(LadderLine(row, join_col, vcode))

        # 2. Place common series contacts on top row of rung (starting at join_col)
        top_row = cur_row
        col = join_col
        for s_idx, item in enumerate(series):
            op = item["op"].upper()
            inst = _fmt_inst(op, item.get("args", []))
            # Attach downward vertical link on the first series node when branches merge here
            flag = 2 if (has_multi_branch and s_idx == 0) else 0
            if op in SINGLE_CONTACT_TYPES:
                nodes.append(LadderNode(top_row, col, flag, SINGLE_CONTACT_TYPES[op], inst))
                col += 1
            elif op in COMPARE_CONTACT_TYPES:
                lt, rt = COMPARE_CONTACT_TYPES[op]
                nodes.append(LadderNode(top_row, col, flag, lt, inst))
                nodes.append(LadderNode(top_row, col + 1, 0, rt, inst))
                col += 2
            else:
                raise ValueError(f"Unsupported series contact op: {op}")

        # Horizontal wire from end of contacts to output column (11)
        if has_multi_branch and not series and col < OUTPUT_COL:
            # Merge branches directly onto horizontal wire
            lines.append(LadderLine(top_row, col, 12))
            col += 1
        for fill_col in range(col, OUTPUT_COL):
            lines.append(LadderLine(top_row, fill_col, 10))

        # 3. Place 1..N parallel outputs at col 11
        for o_idx, out in enumerate(outputs):
            row = cur_row + o_idx
            op = out["op"].upper()
            inst = _fmt_inst(op, out.get("args", []))
            tcode = OUTPUT_TYPES.get(op, DEFAULT_FUNC_OUTPUT_TYPE)
            if len(outputs) == 1:
                oflag = 0
            elif o_idx == 0:
                oflag = 2
            elif o_idx == len(outputs) - 1:
                oflag = 1
            else:
                oflag = 3
            nodes.append(LadderNode(row, OUTPUT_COL, oflag, tcode, inst))

        cur_row += rung_rows

    return nodes, lines


def render_ir_svg(ir: dict[str, Any], comments: dict[str, str] | None = None) -> str:
    """Render a clean, self-contained SVG preview of the structured Ladder IR."""
    comments = comments or {}
    cell_w, row_h, left_pad, top_pad = 92, 54, 28, 24
    out_w = 150
    width = left_pad * 2 + OUTPUT_COL * cell_w + out_w

    svg_parts: list[str] = []
    y = top_pad

    for r_idx, rung in enumerate(ir.get("rungs", [])):
        comment = (rung.get("comment") or "").strip()
        if comment:
            svg_parts.append(
                f'<text x="{left_pad + 6}" y="{y + 16}" fill="#2563eb" font-size="13" '
                f'font-weight="600">; {escape(comment)}</text>'
            )
            y += 26

        branches = rung.get("branches") or [[]]
        series = rung.get("series") or []
        outputs = rung.get("outputs") or []
        rung_rows = max(len(branches), len(outputs), 1)
        branch_widths = [sum(contact_width(c["op"]) for c in br) for br in branches]
        join_col = max(branch_widths, default=0)

        # Left power rail for this rung
        rail_y1 = y + row_h // 2
        rail_y2 = y + (rung_rows - 1) * row_h + row_h // 2
        svg_parts.append(
            f'<line x1="{left_pad}" y1="{y}" x2="{left_pad}" y2="{y + rung_rows * row_h}" '
            f'stroke="#1e293b" stroke-width="3"/>'
        )

        # Branches
        for b_idx, br in enumerate(branches):
            cy = y + b_idx * row_h + row_h // 2
            col = 0
            for item in br:
                w_cols = contact_width(item["op"])
                x1 = left_pad + col * cell_w
                x2 = x1 + w_cols * cell_w
                _draw_contact(svg_parts, x1, x2, cy, item["op"], item.get("args", []), comments)
                col += w_cols
            if col < join_col:
                svg_parts.append(
                    f'<line x1="{left_pad + col * cell_w}" y1="{cy}" '
                    f'x2="{left_pad + join_col * cell_w}" y2="{cy}" stroke="#334155" stroke-width="2"/>'
                )
        if len(branches) > 1:
            jx = left_pad + join_col * cell_w
            by2 = y + (len(branches) - 1) * row_h + row_h // 2
            svg_parts.append(
                f'<line x1="{jx}" y1="{rail_y1}" x2="{jx}" y2="{by2}" stroke="#334155" stroke-width="2"/>'
            )

        # Series contacts
        col = join_col
        for item in series:
            w_cols = contact_width(item["op"])
            x1 = left_pad + col * cell_w
            x2 = x1 + w_cols * cell_w
            _draw_contact(svg_parts, x1, x2, rail_y1, item["op"], item.get("args", []), comments)
            col += w_cols

        # Wire to output column
        out_x = left_pad + OUTPUT_COL * cell_w
        svg_parts.append(
            f'<line x1="{left_pad + col * cell_w}" y1="{rail_y1}" x2="{out_x}" y2="{rail_y1}" '
            f'stroke="#334155" stroke-width="2"/>'
        )

        # Outputs
        if len(outputs) > 1:
            oy2 = y + (len(outputs) - 1) * row_h + row_h // 2
            svg_parts.append(
                f'<line x1="{out_x}" y1="{rail_y1}" x2="{out_x}" y2="{oy2}" stroke="#334155" stroke-width="2"/>'
            )
        for o_idx, out in enumerate(outputs):
            cy = y + o_idx * row_h + row_h // 2
            label = " ".join([out["op"].upper(), *map(str, out.get("args", []))])
            dev = str(out["args"][0]) if out.get("args") else ""
            svg_parts.append(
                f'<rect x="{out_x + 8}" y="{cy - 15}" width="{out_w - 16}" height="30" rx="5" '
                f'fill="#ecfdf5" stroke="#059669" stroke-width="1.8"/>'
                f'<text x="{out_x + out_w // 2}" y="{cy + 4}" text-anchor="middle" '
                f'fill="#065f46" font-size="12" font-weight="600">{escape(label)}</text>'
            )
            if dev in comments:
                svg_parts.append(
                    f'<text x="{out_x + out_w // 2}" y="{cy + 26}" text-anchor="middle" '
                    f'fill="#64748b" font-size="10">{escape(comments[dev][:12])}</text>'
                )

        y += rung_rows * row_h + 10

    height = max(y + 16, 100)
    header = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" style="background:#ffffff;font-family:Consolas,Microsoft YaHei,sans-serif">'
    )
    return header + "\n" + "\n".join(svg_parts) + "\n</svg>"


def _draw_contact(
    parts: list[str],
    x1: int,
    x2: int,
    cy: int,
    op: str,
    args: list[Any],
    comments: dict[str, str],
) -> None:
    op_u = op.upper()
    mid = (x1 + x2) // 2
    sym = "| |"
    if op_u in ("LDI", "ANI", "ORI"):
        sym = "|/|"
    elif op_u in ("LDP", "ANDP", "ORP"):
        sym = "|↑|"
    elif op_u in ("LDF", "ANDF", "ORF"):
        sym = "|↓|"
    elif op_u in COMPARE_CONTACT_TYPES:
        sym = f"[{op_u.replace('LD', '').replace('AND', '').replace('OR', '')}]"

    label = " ".join(map(str, args))
    parts.append(
        f'<line x1="{x1}" y1="{cy}" x2="{mid - 16}" y2="{cy}" stroke="#334155" stroke-width="2"/>'
        f'<line x1="{mid + 16}" y1="{cy}" x2="{x2}" y2="{cy}" stroke="#334155" stroke-width="2"/>'
        f'<text x="{mid}" y="{cy + 4}" text-anchor="middle" fill="#0f172a" font-size="14" font-weight="700">{escape(sym)}</text>'
        f'<text x="{mid}" y="{cy - 11}" text-anchor="middle" fill="#0f172a" font-size="11" font-weight="600">{escape(label)}</text>'
    )
    if args and str(args[0]) in comments:
        parts.append(
            f'<text x="{mid}" y="{cy + 20}" text-anchor="middle" fill="#64748b" font-size="10">'
            f'{escape(comments[str(args[0])][:10])}</text>'
        )
