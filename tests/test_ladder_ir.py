"""Tests for structured Ladder IR compilation, validation, SVG rendering, and .xdp export."""

from pathlib import Path
import unittest

from xdppro_mcp.ladder_ir import compile_ir_to_grid, render_ir_svg
from xdppro_mcp.validator import validate_ir
from xdppro_mcp.xdp_io import read_ladder, write_ladder

SAMPLE = Path(__file__).resolve().parent.parent / "samples" / "xdh60a32_blank.xdp"


class TestLadderIR(unittest.TestCase):
    def test_compile_latch_matches_xdppro_grid(self) -> None:
        ir = {
            "rungs": [
                {
                    "branches": [
                        [{"op": "LD", "args": ["X0"]}],
                        [{"op": "LD", "args": ["Y0"]}],
                    ],
                    "series": [{"op": "LDI", "args": ["X1"]}],
                    "outputs": [{"op": "OUT", "args": ["Y0"]}],
                }
            ]
        }
        res = validate_ir(ir)
        self.assertTrue(res["ok"], res)
        nodes, lines = compile_ir_to_grid(ir)
        self.assertEqual([(n.row, n.col, n.flag, n.type_code, n.inst) for n in nodes], [
            (0, 0, 0, 2, "LD\tX0"),
            (1, 0, 0, 2, "LD\tY0"),
            (0, 1, 2, 3, "LDI\tX1"),
            (0, 11, 0, 22, "OUT\tY0"),
        ])
        self.assertIn((1, 1, 1), [(l.row, l.col, l.code) for l in lines])

    def test_validator_catches_octal_and_double_coil(self) -> None:
        bad_ir = {
            "rungs": [
                {"branches": [[{"op": "LD", "args": ["X8"]}]], "outputs": [{"op": "OUT", "args": ["Y0"]}]},
                {"branches": [[{"op": "LD", "args": ["X0"]}]], "outputs": [{"op": "OUT", "args": ["Y0"]}, {"op": "TMR", "args": ["T0", "K100"]}]},
            ]
        }
        res = validate_ir(bad_ir)
        self.assertFalse(res["ok"])
        joined = "\n".join(res["errors"])
        self.assertIn("octal", joined.lower())
        self.assertIn("Double coil", joined)
        self.assertIn("TMR", joined)

    def test_compile_set_rst_and_svg(self) -> None:
        ir = {
            "rungs": [
                {
                    "comment": "启动置位",
                    "branches": [[{"op": "LDP", "args": ["X0"]}]],
                    "outputs": [
                        {"op": "SET", "args": ["Y0"]},
                        {"op": "TMR", "args": ["T0", "K100", "K10"]},
                    ],
                },
                {
                    "comment": "停止复位",
                    "branches": [[{"op": "LDP", "args": ["X1"]}]],
                    "outputs": [{"op": "RST", "args": ["Y0"]}],
                },
            ]
        }
        self.assertTrue(validate_ir(ir)["ok"])
        nodes, lines = compile_ir_to_grid(ir)
        svg = render_ir_svg(ir, {"X0": "启动", "X1": "停止", "Y0": "电机"})
        self.assertIn("<svg", svg)
        self.assertIn("SET Y0", svg)
        if SAMPLE.is_file():
            out = SAMPLE.parent / "test_set_rst_compiled.xdp"
            write_ladder(SAMPLE, out, nodes, lines, {"X0": "启动", "X1": "停止", "Y0": "电机", "T0": "延时"})
            reloaded = read_ladder(out)
            self.assertEqual(len(reloaded["nodes"]), len(nodes))


if __name__ == "__main__":
    unittest.main()
