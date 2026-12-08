"""Tests for MCP tool functions in server.py."""

from pathlib import Path
import tempfile
import unittest

from xdppro_mcp.server import (
    tool_compile_and_write,
    tool_inspect_project,
    tool_read_ladder,
    tool_render_svg,
    tool_validate_ir,
)

SAMPLE = Path(__file__).resolve().parent.parent / "samples" / "xdh60a32_blank.xdp"


class TestServerTools(unittest.TestCase):
    def test_validate_and_render(self) -> None:
        ir = {
            "rungs": [
                {"branches": [[{"op": "LD", "args": ["X0"]}]], "outputs": [{"op": "SET", "args": ["Y0"]}]},
                {"branches": [[{"op": "LD", "args": ["X1"]}]], "outputs": [{"op": "RST", "args": ["Y0"]}]},
            ]
        }
        self.assertTrue(tool_validate_ir(ir)["ok"])
        with tempfile.TemporaryDirectory() as tmp:
            svg_path = Path(tmp) / "preview.svg"
            res = tool_render_svg(ir, {"X0": "启动"}, str(svg_path))
            self.assertTrue(svg_path.is_file())
            self.assertIn("preview.svg", res["saved_to"])

    @unittest.skipUnless(SAMPLE.is_file(), "Local sample .xdp not present")
    def test_end_to_end_compile_and_write(self) -> None:
        meta = tool_inspect_project(str(SAMPLE))
        self.assertEqual(meta["model"], "XDH-60A32")
        before = tool_read_ladder(str(SAMPLE))
        self.assertIsInstance(before["nodes"], list)

        ir = {
            "rungs": [
                {"comment": "启动", "branches": [[{"op": "LD", "args": ["X0"]}]], "outputs": [{"op": "SET", "args": ["Y0"]}]},
                {"comment": "停止", "branches": [[{"op": "LD", "args": ["X1"]}]], "outputs": [{"op": "RST", "args": ["Y0"]}]},
            ]
        }
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "after_set_rst.xdp"
            res = tool_compile_and_write(str(SAMPLE), str(out), ir, {"X0": "启动", "X1": "停止", "Y0": "输出"})
            self.assertTrue(res["written"])
            self.assertTrue(out.is_file())
            after = tool_read_ladder(str(out))
            insts = [n["inst"] for n in after["nodes"]]
            self.assertIn("SET\tY0", insts)
            self.assertIn("RST\tY0", insts)


if __name__ == "__main__":
    unittest.main()
