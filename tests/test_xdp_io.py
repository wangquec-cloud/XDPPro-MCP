"""Unit tests for xdp_io using local sample .xdp if available."""

from pathlib import Path
import tempfile
import unittest

from xdppro_mcp.xdp_io import (
    LadderLine,
    LadderNode,
    inspect_xdp,
    parse_compress_lines,
    parse_compress_nodes,
    read_ladder,
    serialize_compress_lines,
    serialize_compress_nodes,
    write_ladder,
)

SAMPLE = Path(__file__).resolve().parent.parent / "samples" / "gemini测试程序.xdp"


class TestXdpIO(unittest.TestCase):
    def test_roundtrip_compress_serializers(self) -> None:
        nodes = [
            LadderNode(0, 0, 0, 2, "LD\tX0"),
            LadderNode(0, 1, 2, 3, "LDI\tX1"),
            LadderNode(0, 11, 0, 22, "OUT\tY0"),
            LadderNode(1, 0, 0, 2, "LD\tY0"),
        ]
        lines = [LadderLine(0, c, 10) for c in range(2, 11)] + [LadderLine(1, 1, 1)]
        self.assertEqual(parse_compress_nodes(serialize_compress_nodes(nodes)), nodes)
        self.assertEqual(parse_compress_lines(serialize_compress_lines(lines)), lines)

    @unittest.skipUnless(SAMPLE.is_file(), "Local sample .xdp not present")
    def test_inspect_and_non_destructive_write(self) -> None:
        meta = inspect_xdp(SAMPLE)
        self.assertEqual(meta["series"], "XD2")
        self.assertEqual(meta["model"], "XD2-24")
        self.assertEqual(meta["node_count"], 4)

        data = read_ladder(SAMPLE)
        self.assertEqual(data["comments"].get("T0"), "延时一秒（1ms定时器）")

        with self.assertRaises(ValueError):
            write_ladder(SAMPLE, SAMPLE, [], [])

        updated_nodes = [
            LadderNode(**{**n, "inst": "LD\tX3" if n["inst"] == "LD\tX0" else n["inst"]})
            for n in data["nodes"]
        ]
        updated_lines = [LadderLine(**s) for s in data["lines"]]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.xdp"
            write_ladder(SAMPLE, out, updated_nodes, updated_lines, {"X3": "启动按钮"})
            reloaded = read_ladder(out)
            self.assertEqual(reloaded["nodes"][0]["inst"], "LD\tX3")
            self.assertEqual(reloaded["comments"], {"X3": "启动按钮"})


if __name__ == "__main__":
    unittest.main()
