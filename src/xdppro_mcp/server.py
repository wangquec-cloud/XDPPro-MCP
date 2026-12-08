"""FastMCP stdio server for offline inspection, validation, preview, and editing of .xdp projects."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Any

from .ladder_ir import compile_ir_to_grid, render_ir_svg
from .st_validator import lint_st
from .validator import validate_ir
from .xdp_io import (
    create_st_pou,
    inspect_xdp,
    read_gvls,
    read_ladder,
    read_st_pous,
    update_st_pou,
    write_ladder,
)


def tool_inspect_project(xdp_path: str) -> dict[str, Any]:
    """Inspect metadata (XDPPro version, PLC model, modules, counts) of an unencrypted .xdp file."""
    return inspect_xdp(xdp_path)


def tool_read_ladder(xdp_path: str) -> dict[str, Any]:
    """Read raw ladder nodes, wiring segments, and device comments from plc1 in an .xdp file."""
    return read_ladder(xdp_path)


def tool_validate_ir(ir: dict[str, Any], check_double_coils: bool = True) -> dict[str, Any]:
    """Run deterministic Xinje XD/XL static checks (octal X/Y, arity, double coil, width) on Ladder IR."""
    return validate_ir(ir, check_double_coils=check_double_coils)


def tool_compile_and_write(
    src_xdp_path: str,
    dst_xdp_path: str,
    ir: dict[str, Any],
    comments: dict[str, str] | None = None,
    check_double_coils: bool = True,
) -> dict[str, Any]:
    """Validate Ladder IR, compile to XDPPro XML grid, and write into a NEW .xdp file."""
    report = validate_ir(ir, check_double_coils=check_double_coils)
    if not report["ok"]:
        return {"written": False, "validation": report}
    nodes, lines = compile_ir_to_grid(ir)
    out = write_ladder(src_xdp_path, dst_xdp_path, nodes, lines, comments=comments)
    return {
        "written": True,
        "output_path": str(out),
        "node_count": len(nodes),
        "line_count": len(lines),
        "validation": report,
    }


def tool_render_svg(
    ir: dict[str, Any],
    comments: dict[str, str] | None = None,
    output_svg_path: str | None = None,
) -> dict[str, Any]:
    """Render structured Ladder IR to an SVG preview (optionally saving to output_svg_path)."""
    svg = render_ir_svg(ir, comments=comments)
    saved_to = None
    if output_svg_path:
        p = Path(output_svg_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(svg, encoding="utf-8")
        saved_to = str(p.resolve())
    return {"saved_to": saved_to, "svg": svg if not saved_to else f"<saved to {saved_to}>"}


def tool_read_st_and_gvl(xdp_path: str) -> dict[str, Any]:
    """Read all unencrypted ST POUs and Global Variable Tables (GVLs) from an .xdp file."""
    return {
        "st_pous": read_st_pous(xdp_path),
        "gvls": read_gvls(xdp_path),
    }


def tool_lint_st(code: str, allow_direct_io: bool = True) -> dict[str, Any]:
    """Run deterministic Xinje XDPPro ST static checks (comments, pairing, octal X/Y, 32-bit overlap)."""
    return lint_st(code, allow_direct_io=allow_direct_io)


def tool_update_st_pou(
    src_xdp_path: str,
    dst_xdp_path: str,
    pou_name: str,
    decl: str,
    body: str,
) -> dict[str, Any]:
    """Lint ST code and update an existing ST POU into a NEW .xdp file (clears ResultCode)."""
    report = lint_st(decl + "\n" + body)
    if not report["ok"]:
        return {"written": False, "validation": report}
    out = update_st_pou(src_xdp_path, dst_xdp_path, pou_name, decl, body)
    return {"written": True, "output_path": str(out), "validation": report}


def tool_create_st_pou(
    src_xdp_path: str,
    dst_xdp_path: str,
    pou_name: str,
    decl: str,
    body: str,
    pou_type: str = "FunctionBlock",
    folder_name: str | None = None,
    instantiate_in_ladder: bool = True,
    instance_name: str | None = None,
    replace_ladder: bool = False,
) -> dict[str, Any]:
    """Lint ST code, create a brand-new ST POU, and (by default) instantiate it in GVL + call it via LD SM0 in main ladder."""
    report = lint_st(decl + "\n" + body)
    if not report["ok"]:
        return {"written": False, "validation": report}
    inst = (instance_name or f"{pou_name}_1").strip()
    out = create_st_pou(
        src_xdp_path,
        dst_xdp_path,
        pou_name,
        decl,
        body,
        pou_type=pou_type,
        folder_name=folder_name,
        instantiate_in_ladder=instantiate_in_ladder,
        instance_name=inst,
        replace_ladder=replace_ladder,
    )
    return {
        "written": True,
        "output_path": str(out),
        "pou_name": pou_name,
        "instance_name": inst if instantiate_in_ladder else None,
        "validation": report,
    }


def build_mcp():
    """Create and configure the MCP server instance (compatible with mcp 1.x and 2.x)."""
    try:
        from mcp.server.mcpserver import MCPServer as _ServerCls
    except ImportError:
        from mcp.server.fastmcp import FastMCP as _ServerCls

    mcp = _ServerCls("xdppro-mcp")
    mcp.tool(name="xdp_inspect_project")(tool_inspect_project)
    mcp.tool(name="xdp_read_ladder")(tool_read_ladder)
    mcp.tool(name="xdp_validate_ir")(tool_validate_ir)
    mcp.tool(name="xdp_compile_and_write")(tool_compile_and_write)
    mcp.tool(name="xdp_render_svg")(tool_render_svg)
    mcp.tool(name="xdp_read_st_and_gvl")(tool_read_st_and_gvl)
    mcp.tool(name="xdp_lint_st")(tool_lint_st)
    mcp.tool(name="xdp_update_st_pou")(tool_update_st_pou)
    mcp.tool(name="xdp_create_st_pou")(tool_create_st_pou)
    return mcp


def main() -> None:
    # Force UTF-8 on Windows stdio so GBK consoles do not corrupt MCP JSON-RPC frames
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    build_mcp().run()


if __name__ == "__main__":
    main()
