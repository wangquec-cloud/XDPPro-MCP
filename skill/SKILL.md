---
name: xdppro-plc
description: Inspect, validate, visualize, and non-destructively edit Xinje XDPPro (.xdp) PLC Ladder and ST programs via the xdppro-mcp server. Use whenever the user asks to read, review, refactor, or generate a Xinje XD/XL PLC program in an .xdp project.
---

# Xinje XDPPro PLC Workflow (`xdppro-mcp`)

## Mandatory Workflow
1. **Inspect & Read First**: Before changing any `.xdp` file, call `xdp_inspect_project` (records PLC model + SHA256) and `xdp_read_ladder` / `xdp_read_st_and_gvl`. Never guess existing addresses or POUs.
2. **Choose the Right Path**:
   - **Ladder**: Author changes in Structured Ladder IR (`rungs` -> `comment`, `branches`, `series`, `outputs`). Validate via `xdp_validate_ir`, then write via `xdp_compile_and_write`.
     - Xinje `TMR` always takes **3 args**: `["T0", "K100", "K10"]` (timer, preset, time-base `K1`=1ms / `K10`=10ms / `K100`=100ms).
     - Xinje `X`/`Y` addresses are **octal (`0-7`)** (`X8`, `Y9` are illegal).
   - **ST**: Validate via `xdp_lint_st`, then write via `xdp_update_st_pou` (for an existing ST POU) or `xdp_create_st_pou` (creates a new ST POU, registers its FB instance in the default Global Variable Table, and inserts `LD SM0 -> <instance>()` in main ladder; pass `replace_ladder=True` when converting a Ladder program to ST).
     - Use half-width comments `(* ... *)` (never full-width `＊）`).
     - Avoid `AT %`/`AT &` address mapping and `:=` initializers inside `VAR` declarations.
     - 32-bit `DINT`/`REAL` on `D`/`HD` occupies 2 consecutive words—check for high-word overlaps (`DINT#HD100` occupies `HD100` + `HD101`).
3. **Non-Destructive Output Only**: Always write to a **new** `.xdp` path (e.g. `<name>_modified.xdp`). Close XDPPro before overwriting or reloading the same file.
4. **Optional Preview**: Call `xdp_render_svg` to give the user a visual ladder preview before opening XDPPro.

## Four-Tier Verification Honesty
Never conflate verification levels when reporting to the user:
1. `static_check`: `xdp_validate_ir` / `xdp_lint_st` passed.
2. `archive_integrity`: ZIP `testzip()` passed and all untouched entries remained byte-identical.
3. `ide_compile`: User opened the generated `.xdp` in official XDPPro and ran compilation with 0 errors.
4. `field_test`: Verified on actual PLC/simulator hardware with safety interlocks tested.

## PLC Logic Review Checklist
- **Timers**: Gate timer enable with active motion/run state so Pause does not burn through step timeouts.
- **Scan-Cycle Order**: Watch for 1-scan lag when reading another FB's output before that FB executes.
- **Mode Separation**: Keep Pause (retain state), Stop (finish cycle), Init/Home, E-Stop (safe hold—never blindly drop holding valves), and Alarm Reset cleanly separated.
- **Layering**: Prefer isolating raw `X`/`Y` hardware I/O in a dedicated IO-mapping POU rather than scattering `X`/`Y` across business logic.
- **Compliance**: Never process encrypted/password-protected `.xdp` files.
