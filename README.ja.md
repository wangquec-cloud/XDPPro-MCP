# XDPPro-MCP

<p align="left">
  <a href="README.md">简体中文</a> | <a href="README.en.md">English</a> | <strong>日本語</strong>
</p>

Xinje（信捷）XDPPro `.xdp`（ZIP + XML）PLC プロジェクト向けの非公式オープンソース **MCP（Model Context Protocol）サーバー & AI Skill** です。  
非暗号化 `.xdp` の**オフライン解析、ラダー / ST 静的検証、SVG ラダープレビュー、非破壊編集**に対応し、**標準 MCP 対応のあらゆる AI Agent で共通利用できます**。

> リポジトリ: https://github.com/wangquec-cloud/XDPPro-MCP

---

## 主な特徴

- **マルチ AI Agent 共通対応**：標準 MCP `stdio`（JSON-RPC 2.0）準拠、`mcp 1.x` / `2.x` 両対応、Windows UTF-8 文字化け対策済み。**Codex、Cursor、Claude Desktop、Antigravity、DeepSeek Harness** などのクライアントからそのまま接続できます。
- **オフライン `.xdp` 読み書き（ラダー + ST + グローバル変数表）**：
  - 非暗号化 ZIP + XML 形式の `.xdp` を直接解析（XDPPro `3.8.2` で動作確認済み）。
  - **非破壊設計**：元ファイルの上書きを禁止し、書き出し後は ZIP 整合性（`testzip()`）および未変更エントリのバイト一致を自動検証します。
- **構造化ラダー IR コンパイラ + SVG プレビュー**：AI がラング単位の JSON を出力するだけで座標・結線を自動計算し、コメント付き SVG プレビューを生成します。
- **Xinje 向け静的バリデータ**：
  - **ラダー**：8 進数 `X`/`Y` チェック（`X8`/`Y9` を検出）、Xinje 固有の 3 引数 `TMR` タイムベース検証（`K1`/`K10`/`K100`）、引数数・列数超過（>11）・二重コイル検出。
  - **ST**：全角コメント記号（`＊）`）検出、ブロック対応（`IF`/`CASE`/`FOR`/`WHILE`/`FUNCTION_BLOCK`）、末尾 `;` 漏れ、`AT %`/`AT &` 禁止、32 ビット `D`/`HD` 上位ワード重複検出。

---

## インストール（Python >= 3.10）

```bash
git clone https://github.com/wangquec-cloud/XDPPro-MCP.git
cd XDPPro-MCP

# uv を使用する場合（推奨）
uv venv .venv --python 3.11
uv pip install --python .venv/Scripts/python.exe -e .

# 標準 venv + pip を使用する場合
python -m venv .venv
.venv\Scripts\pip install -e .
```

実行ファイルは `<パス>\XDPPro-MCP\.venv\Scripts\xdppro-mcp.exe`（macOS/Linux は `.venv/bin/xdppro-mcp`）に生成されます。

---

## 各 AI Agent での共通設定

### 1. DeepSeek Harness
DeepSeek Harness でそのまま次のように指示できます：
> `https://github.com/wangquec-cloud/XDPPro-MCP` をインストールして、MCP サーバーと `xdppro-plc` Skill を設定してください。

手動設定する場合は `.venv\Scripts\xdppro-mcp.exe` を標準 `stdio` MCP サーバーとして登録し、[`skill/SKILL.md`](skill/SKILL.md) を `.dsh/skills/xdppro-plc/SKILL.md` に配置してください。

### 2. Codex（CLI / Desktop App / IDE 拡張）
`~/.codex/config.toml` の末尾に追記：

```toml
[mcp_servers.xdppro_mcp]
command = 'E:\path\to\XDPPro-MCP\.venv\Scripts\xdppro-mcp.exe'
args = []
```

### 3. Claude Desktop / Cursor / Antigravity / 一般的な JSON MCP クライアント
各クライアントの MCP 設定ファイル（`claude_desktop_config.json`、`.cursor/mcp.json`、`mcp_config.json` 等）に追記：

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

### 4. 付属ルーティング Skill の導入（推奨）
[`skill/SKILL.md`](skill/SKILL.md) を各 AI Agent の Skills ディレクトリに配置してください：

| AI Agent | 配置先パス |
| :--- | :--- |
| **DeepSeek Harness** | `.dsh/skills/xdppro-plc/SKILL.md` |
| **Codex** | `~/.codex/skills/xdppro-plc/SKILL.md` |
| **Antigravity** | `~/.gemini/config/skills/xdppro-plc/SKILL.md` |
| **その他の `SKILL.md` 対応 Agent** | `.agents/skills/xdppro-plc/SKILL.md` など |

---

## 提供ツール一覧（9 ツール）

| ツール名 | 用途 |
| :--- | :--- |
| `xdp_inspect_project` | PLC 型式、XDPPro バージョン、SHA256、ラダー・ST POU・GVL 一覧を取得 |
| `xdp_read_ladder` | メインラダーのノード・結線・デバイスコメントを読み取り |
| `xdp_validate_ir` | 構造化ラダー IR の静的検証（8 進数 X/Y、3 引数 TMR、二重コイル等） |
| `xdp_compile_and_write` | 検証・コンパイルして**新規 `.xdp`** へ出力（未変更エントリのバイト検証付き） |
| `xdp_render_svg` | 構造化ラダー IR をコメント付き SVG プレビューに変換 |
| `xdp_read_st_and_gvl` | 非暗号化 ST POU とグローバル変数表（GVL）を読み取り |
| `xdp_lint_st` | Xinje ST コードの静的検証（コメント、ブロック整合、32 ビット重複、8 進 I/O） |
| `xdp_update_st_pou` | ST 検証後に既存 ST POU を**新規 `.xdp`** へ反映（`ResultCode` を自動クリア） |
| `xdp_create_st_pou` | ST 検証後に**新規 ST POU を作成**して**新規 `.xdp`** へ出力（ラダー→ST 変換対応） |

---

## 対応範囲・法的事項・安全上の注意

- **対応範囲（v0.2.0）**：単一 PLC（`plc1`）のメインラダー、ST POU 本文編集、デバイスコメント、静的検証、SVG プレビュー（XDPPro `3.8.2` の `XD2` / `XL5H` で検証済み）。暗号化・パスワード保護された `.xdp` には非対応です。
- **非公式・クリーンルーム実装**：本プロジェクトは無錫信捷電気（Wuxi Xinje Electric）とは無関係の独立したオープンソースプロジェクトです。公式バイナリの逆コンパイル・改変・暗号解除は一切行わず、ユーザーが作成した非暗号化 `.xdp`（ZIP/XML）データのみを扱います。
- **産業安全に関する免責**：AI が生成・変更した PLC プログラムは必ず公式 XDPPro でコンパイル確認し、インターロックおよび非常停止回路を十分に検証した上で実機へ書き込んでください。

## License

[MIT](LICENSE)
