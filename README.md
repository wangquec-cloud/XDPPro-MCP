# xdppro-mcp

Unofficial open-source **Model Context Protocol (MCP) server & AI Skill** for offline inspection, static validation, SVG visualization, and non-destructive editing of unencrypted Xinje XDPPro `.xdp` (ZIP + XML) PLC project files (Ladder + ST + GVL).

## Features
- **Offline `.xdp` Reader & Non-Destructive Writer** (`xdp_io.py`): Parses unencrypted ZIP + XML `.xdp` files (`XDPPro 3.8.x`), reads PLC model, SHA256, ladder grid, device comments, ST POUs, and Global Variable Tables (GVLs). Every write runs ZIP integrity (`testzip()`) + byte-for-byte untouched-entry verification and refuses to overwrite source files.
- **Structured Ladder IR Compiler + SVG Preview** (`ladder_ir.py`): Authors ladder logic by rungs (`comment`, parallel `branches`, `series`, parallel `outputs`) without hand-calculating coordinates, and renders SVG ladder previews with comments.
- **Deterministic Xinje Ladder & ST Validators** (`validator.py`, `st_validator.py`):
  - Ladder: octal `X`/`Y` check, 3-arg `TMR` time-base (`K1`/`K10`/`K100`), operand arity, column overflow (>11), double-coil detection.
  - ST: half-width `(* ... *)` comment check, block pairing (`IF`/`CASE`/`FOR`/`WHILE`/`FUNCTION_BLOCK`), trailing `;`, `AT %`/`&` guard, 32-bit `D`/`HD` register overlap detection.
- **Windows-Safe FastMCP Server + Routing Skill** (`server.py`, `skill/SKILL.md`): Forces UTF-8 stdio on Windows and exposes 8 focused MCP tools.

## MCP Tools
| Tool | Purpose |
| :--- | :--- |
| `xdp_inspect_project` | Read PLC model, XDPPro version, SHA256, Ladder modules, ST POUs, GVLs |
| `xdp_read_ladder` | Read Ladder nodes, wiring segments, and device comments |
| `xdp_validate_ir` | Static-check Structured Ladder IR (octal X/Y, TMR 3-arg, double coils) |
| `xdp_compile_and_write` | Validate + compile Ladder IR into a **new** `.xdp` with byte-level safety check |
| `xdp_render_svg` | Render Structured Ladder IR to an SVG preview |
| `xdp_read_st_and_gvl` | Read unencrypted ST POUs and Global Variable Tables |
| `xdp_lint_st` | Static-check Xinje ST code (comments, pairing, 32-bit overlap, octal I/O) |
| `xdp_update_st_pou` | Lint + update an existing ST POU in a **new** `.xdp` (clears `ResultCode`) |

## Quick Start

```bash
pip install -e .
xdppro-mcp
```

### MCP Client Configuration Example
```json
{
  "mcpServers": {
    "xdppro-mcp": {
      "command": "xdppro-mcp"
    }
  }
}
```
Copy `skill/SKILL.md` into your AI client's skills directory to enable automatic inspect -> validate -> write -> preview routing.

## Legal & Compliance Notice
- **Unofficial Project**: Independent open-source project; **not** affiliated with, endorsed by, or sponsored by Wuxi Xinje Electric Co., Ltd. (`XINJE` / `XDPPro` are trademarks of their respective owners).
- **Clean-Room Interoperability**: Only reads and writes user-created, unencrypted `.xdp` ZIP/XML data files. Does **not** decompile, reverse-engineer, modify, or bypass any Xinje software binary, license check, or password/encryption mechanism.
- **No Vendor Assets**: No Xinje software binaries, DLLs, manuals, or proprietary templates are included.

## Industrial Safety Disclaimer
AI-generated or AI-modified PLC programs are strictly for engineering assistance. **Always open the generated `.xdp` in official XDPPro, run full compilation/syntax checks, and verify safety interlocks and emergency stops before downloading to any physical industrial equipment.**
