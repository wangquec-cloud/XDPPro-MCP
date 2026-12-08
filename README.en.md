# XDPPro-MCP

<p align="left">
  <a href="README.md">简体中文</a> | <strong>English</strong> | <a href="README.ja.md">日本語</a>
</p>

Unofficial, open-source **Model Context Protocol (MCP) server & AI Skill** for Xinje XDPPro `.xdp` (ZIP + XML) PLC projects.  
Supports **offline inspection, deterministic Ladder & ST static validation, SVG ladder previews, and non-destructive editing**—**universal across all MCP-compatible AI Agents**.

> Repository: https://github.com/wangquec-cloud/XDPPro-MCP

---

## Key Features

- **Universal Across AI Agents**: Built on standard MCP `stdio` JSON-RPC 2.0, compatible with both `mcp 1.x` and `mcp 2.x`, with Windows UTF-8 stdio protection. Works out of the box with **Codex, Cursor, Claude Desktop, Antigravity, DeepSeek Harness**, and any other MCP client.
- **Offline `.xdp` I/O (Ladder + ST + GVL)**:
  - Reads unencrypted ZIP + XML `.xdp` files (verified on XDPPro `3.8.2`).
  - Inspects PLC model, project SHA256, ladder grid, device comments, ST POUs, and Global Variable Tables (GVLs).
  - **Non-destructive by design**: Refuses to overwrite source files, and runs ZIP integrity (`testzip()`) plus byte-for-byte untouched-entry verification after every write.
- **Structured Ladder IR Compiler + SVG Preview**: AI authors ladder logic by rungs (`comment`, parallel `branches`, `series`, parallel `outputs`) without hand-calculating grid coordinates, and renders annotated SVG previews.
- **Deterministic Xinje Static Validators**:
  - **Ladder**: Octal `X`/`Y` check (catches `X8`/`Y9`), Xinje 3-arg `TMR` time-base check (`K1`/`K10`/`K100`), operand arity, column overflow (>11), and double-coil `OUT` detection.
  - **ST**: Full-width comment delimiter guard (`＊）`), block pairing (`IF`/`CASE`/`FOR`/`WHILE`/`FUNCTION_BLOCK`), trailing `;`, `AT %`/`AT &` guard, and 32-bit `D`/`HD` high-word overlap detection.

---

## Installation

Requires **Python >= 3.10**:

```bash
git clone https://github.com/wangquec-cloud/XDPPro-MCP.git
cd XDPPro-MCP

# Option 1: uv (recommended)
uv venv .venv --python 3.11
uv pip install --python .venv/Scripts/python.exe -e .

# Option 2: standard venv + pip
python -m venv .venv
.venv\Scripts\pip install -e .
```

The server binary is created at `<path>\XDPPro-MCP\.venv\Scripts\xdppro-mcp.exe` (`.venv/bin/xdppro-mcp` on macOS/Linux).

---

## Universal AI Agent Setup

### 1. DeepSeek Harness
In DeepSeek Harness, simply prompt:
> Install `https://github.com/wangquec-cloud/XDPPro-MCP`, configure the MCP server, and install the `xdppro-plc` Skill.

For manual setup, register `.venv\Scripts\xdppro-mcp.exe` as a standard `stdio` MCP server and place [`skill/SKILL.md`](skill/SKILL.md) under `.dsh/skills/xdppro-plc/SKILL.md`.

### 2. Codex (CLI / Desktop App / IDE Extension)
Append to `~/.codex/config.toml`:

```toml
[mcp_servers.xdppro_mcp]
command = 'E:\path\to\XDPPro-MCP\.venv\Scripts\xdppro-mcp.exe'
args = []
```

### 3. Claude Desktop / Cursor / Antigravity / Generic JSON MCP Clients
Add to your client's MCP config file (`claude_desktop_config.json`, `.cursor/mcp.json`, `mcp_config.json`, etc.):

```json
{
  "mcpServers": {
    "xdppro-mcp": {
      "command": "E:\\path\\to\\XDPPro-MCP\\.venv\\Scripts\\xdppro-mcp.exe",
      "args": []
    }
  }
}
```

### 4. Install the Companion Routing Skill (Recommended)
Copy [`skill/SKILL.md`](skill/SKILL.md) into your AI Agent's skills directory:

| AI Agent | Skill Path |
| :--- | :--- |
| **DeepSeek Harness** | `.dsh/skills/xdppro-plc/SKILL.md` |
| **Codex** | `~/.codex/skills/xdppro-plc/SKILL.md` |
| **Antigravity** | `~/.gemini/config/skills/xdppro-plc/SKILL.md` |
| **Other `SKILL.md` Agents** | `.agents/skills/xdppro-plc/SKILL.md` or your agent's rules folder |

---

## Exposed MCP Tools (9)

| Tool | Purpose |
| :--- | :--- |
| `xdp_inspect_project` | Read PLC model, XDPPro version, SHA256, Ladder modules, ST POUs, and GVLs |
| `xdp_read_ladder` | Read main ladder nodes, wiring segments, and device comments |
| `xdp_validate_ir` | Static-check Structured Ladder IR (octal X/Y, 3-arg TMR, double coils) |
| `xdp_compile_and_write` | Validate + compile Ladder IR into a **new** `.xdp` with byte-level safety check |
| `xdp_render_svg` | Render Structured Ladder IR to an annotated SVG preview |
| `xdp_read_st_and_gvl` | Read unencrypted ST POUs and Global Variable Tables |
| `xdp_lint_st` | Static-check Xinje ST code (comments, pairing, 32-bit overlap, octal I/O) |
| `xdp_update_st_pou` | Lint + update an existing ST POU in a **new** `.xdp` (clears `ResultCode`) |
| `xdp_create_st_pou` | Lint + create a **brand-new ST POU** in a **new** `.xdp` (supports LD -> ST conversion) |

---

## Scope & Verification Boundaries (v0.2.0)

- **Supported**: Single-PLC (`plc1`) main Ladder, ST POU body updates, device comments, static validation, and SVG preview (verified on XDPPro `3.8.2` with `XD2` / `XL5H`).
- **Not Yet Supported**: Encrypted/password-protected `.xdp` projects, multi-PLC (`plc2+`), or automated SFC/axis/PID hardware config editing.
- **Four-Tier Verification**: This tool guarantees `static_check` and `archive_integrity`; it does **not** replace official XDPPro compilation (`ide_compile`) or hardware/safety commissioning (`field_test`).

---

## Legal & Industrial Safety Notice

- **Unofficial Project**: Independent open-source project; not affiliated with, endorsed by, or sponsored by Wuxi Xinje Electric Co., Ltd. (`XINJE` and `XDPPro` are trademarks of their respective owners).
- **Clean-Room Interoperability**: Only reads and writes user-created, unencrypted `.xdp` ZIP/XML data files. Does **not** decompile, reverse-engineer, modify, or bypass any Xinje binary, license check, or encryption.
- **Industrial Safety**: AI-generated PLC logic is for engineering assistance only. **Always compile in official XDPPro and verify interlocks and emergency stops before downloading to physical equipment.**

## License

[MIT](LICENSE)
