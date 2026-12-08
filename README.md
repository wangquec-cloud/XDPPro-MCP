# XDPPro-MCP

<p align="left">
  <strong>简体中文</strong> | <a href="README.en.md">English</a> | <a href="README.ja.md">日本語</a>
</p>

开源、非官方的 **信捷（Xinje）XDPPro `.xdp` PLC 工程 MCP Server & AI Skill**。  
支持对未加密的 XDPPro `.xdp`（ZIP + XML）工程进行**离线读取、梯形图 / ST 静态校验、SVG 梯形图预览、以及非破坏性编辑**，**适用于所有支持标准 MCP（Model Context Protocol）协议的 AI Agent 客户端**。

> 项目地址：https://github.com/wangquec-cloud/XDPPro-MCP

---

## 核心特性

- **通用 MCP 标准，多 Agent 开箱即用**：基于标准 `stdio` JSON-RPC 2.0 协议，兼容 `mcp 1.x` 与 `mcp 2.x`，内置 Windows UTF-8 防断连保护，一次部署即可接入 **Codex、Cursor、Claude Desktop、Antigravity、DeepSeek Harness** 等任意 MCP 客户端。
- **离线读写 `.xdp`（梯形图 + ST + 全局变量表）**：
  - 直接解析未加密的 ZIP + XML `.xdp` 工程（已实测 XDPPro `3.8.2`）；
  - 读取 PLC 型号、工程 SHA256、梯形图网格、软元件注释、ST POU 与 GVL；
  - **强制非破坏性写入**：绝不覆盖源文件，每次输出新 `.xdp` 后自动验证 ZIP 完整性（`testzip()`）及所有未改动条目逐字节一致。
- **结构化梯形图 IR 编译器 + SVG 预览**：AI 按梯级（`comment` / 并联 `branches` / 串联 `series` / 并联 `outputs`）输出 JSON，自动生成精准网格坐标与连线，并可渲染带注释的 SVG 梯形图预览。
- **信捷确定性静态校验器**（写回前自动拦截常见低级错）：
  - **梯形图**：八进制 `X`/`Y` 检查（拦截 `X8`/`Y9`）、信捷 `TMR` 3 参数时基校验（`K1`/`K10`/`K100`）、操作数个数、超宽（>11 列）、双线圈 `OUT` 冲突；
  - **ST**：全角注释吞代码拦截（`＊）`）、块配对（`IF`/`CASE`/`FOR`/`WHILE`/`FUNCTION_BLOCK`）、`END_*;` 分号检查、`AT %`/`AT &` 拦截、32 位 `D`/`HD` 高字重叠检测。

---

## 快速安装

需要 **Python >= 3.10**，推荐使用 `uv` 或 `pip` 在独立虚拟环境中安装：

```bash
git clone https://github.com/wangquec-cloud/XDPPro-MCP.git
cd XDPPro-MCP

# 方式一：使用 uv（推荐）
uv venv .venv --python 3.11
uv pip install --python .venv/Scripts/python.exe -e .

# 方式二：使用标准 python venv + pip
python -m venv .venv
.venv\Scripts\pip install -e .
```

安装完成后，可执行文件位于：`<你的路径>\XDPPro-MCP\.venv\Scripts\xdppro-mcp.exe`（macOS/Linux 为 `.venv/bin/xdppro-mcp`）。

---

## 各 AI Agent 通用接入指南

由于本服务遵循标准 MCP `stdio` 协议，**不同 Agent 只需填写同一条命令路径**（请将下方路径替换为你本机实际路径）：

### 1. DeepSeek Harness（一句话安装 & 接入）
打开 DeepSeek Harness 对话框，直接发送：
> 帮我下载安装 `https://github.com/wangquec-cloud/XDPPro-MCP`，按 README 配置好 MCP 服务和 `xdppro-plc` Skill。

如需手动配置，将本服务作为标准 `stdio` MCP Server 注册（命令指向 `.venv\Scripts\xdppro-mcp.exe`），并将 [`skill/SKILL.md`](skill/SKILL.md) 放入 DeepSeek Harness 的 skills 目录（如 `.dsh/skills/xdppro-plc/SKILL.md`）。

### 2. Codex（CLI / Desktop App / IDE 扩展通用）
在 `~/.codex/config.toml` 末尾添加：

```toml
[mcp_servers.xdppro_mcp]
command = 'E:\path\to\XDPPro-MCP\.venv\Scripts\xdppro-mcp.exe'
args = []
```

### 3. Claude Desktop / Cursor / Antigravity / 通用 JSON 配置客户端
在对应客户端的 MCP 配置文件（如 `claude_desktop_config.json`、`.cursor/mcp.json`、`mcp_config.json`）中添加：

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

### 4. 安装配套路由 Skill（强烈推荐，多 Agent 通用）
将仓库中的 [`skill/SKILL.md`](skill/SKILL.md) 复制到你的 Agent Skills 目录，让 AI 自动遵守「先读后改 → 先静态校验 → 另存新文件 → 四级验证诚实汇报」工作流：

| AI Agent | Skill 放置路径 |
| :--- | :--- |
| **DeepSeek Harness** | `.dsh/skills/xdppro-plc/SKILL.md` |
| **Codex** | `~/.codex/skills/xdppro-plc/SKILL.md` |
| **Antigravity** | `~/.gemini/config/skills/xdppro-plc/SKILL.md` |
| **其他支持 `SKILL.md` 的 Agent** | `.agents/skills/xdppro-plc/SKILL.md` 或自定义规则目录 |

---

## 对话示例（直接这样问 AI）

- **梯形图重构**：
  > 用 `xdppro-plc` 读取 `D:\demo\改动前程序.xdp`，把里面的启保停改成 `SET`/`RST` 方式，给 `X0` 启动、`X1` 停止、`Y0` 电机加上注释，另存为 `D:\demo\改动后程序_SET_RST.xdp`，并生成一份 SVG 梯形图预览。
- **加延时与逻辑**：
  > 读取 `D:\demo\test.xdp`，在启动梯级并联一个 1 秒延时定时器 `T0`（10ms 时基 `K100 K10`），静态校验通过后另存为新文件。
- **ST 程序审查与修改**：
  > 用 `xdppro-mcp` 读取 `D:\demo\project.xdp` 里的所有 ST 功能块和全局变量表，检查是否存在全角注释、八进制地址错误或 32 位 `HD` 寄存器重叠。

- **梯形图一键转 ST（从零新建 ST 块）**：
  > 把刚才的启保停程序改写成 ST 语言，用 `xdp_create_st_pou` 新建一个 `FB_StartStop` 功能块，静态检查通过后另存为 `D:\demo\启保停_ST.xdp`。

---

## 暴露的 9 个 MCP 工具

| 工具名 | 说明 |
| :--- | :--- |
| `xdp_inspect_project` | 读取 PLC 型号、XDPPro 版本、工程 SHA256、梯形图模块、ST POU 与 GVL 概览 |
| `xdp_read_ladder` | 读取主梯形图节点、连线网格与软元件注释 |
| `xdp_validate_ir` | 对结构化梯形图 IR 执行确定性静态检查（八进制 X/Y、TMR 3 参数、双线圈等） |
| `xdp_compile_and_write` | 校验并编译梯形图 IR 到**新 `.xdp` 文件**，写后自动执行逐字节无损校验 |
| `xdp_render_svg` | 将结构化梯形图 IR 渲染为带软元件注释的 SVG 预览图 |
| `xdp_read_st_and_gvl` | 读取未加密的 ST POU 与全局变量表（GVL） |
| `xdp_lint_st` | 对信捷 ST 代码执行静态检查（注释、块配对、32 位重叠、八进制 I/O） |
| `xdp_update_st_pou` | 校验并更新已有 ST POU 到**新 `.xdp` 文件**（自动清空 `ResultCode` 触发 XDPPro 重编译） |
| `xdp_create_st_pou` | 校验并在工程中**从零新建 ST POU** 写入**新 `.xdp` 文件**（支持梯形图转 ST） |

---

## 适用范围与验证边界（v0.2.0）

- **当前范围**：单 PLC（`plc1`）主梯形图、ST POU 实现体修改、软元件注释读取/写入与静态校验；已在 XDPPro `3.8.2`（`XD2` / `XL5H`）上完成实机编译验证。
- **暂不支持**：加密/带密码保护的 `.xdp` 工程、多 PLC（`plc2+`）、SFC / 轴控 / PID 硬件组态自动修改。
- **四级验证原则**：本工具保证 `static_check`（静态检查）与 `archive_integrity`（压缩包完整性），**不可替代**官方 XDPPro 编译检查（`ide_compile`）与现场安全调试（`field_test`）。

---

## 开源合规与法律声明

- **非官方独立项目**：本项目为独立开源工具，与无锡信捷电气股份有限公司无任何官方关联、授权或背书；`XINJE`、`XDPPro` 商标归其各自权利人所有。
- **纯净互操作（Clean-Room）**：本项目仅读写用户自行创建的未加密 `.xdp`（ZIP + XML）数据文件；**不反编译、不逆向、不修改**任何信捷官方软件二进制，**不绕过**任何授权或加密机制。
- **无厂商资产**：本仓库不包含任何官方软件、DLL、手册原文或专有模板文件。

## 工业安全免责声明

AI 生成或修改的 PLC 逻辑仅作工程辅助。**严禁未经具备资质的工程师在官方 XDPPro 中重新编译审查，以及在离线/仿真环境中验证硬件互锁与急停回路之前，直接下载到运行中的工业设备。**

## License

[MIT](LICENSE)
