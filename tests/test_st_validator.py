"""Tests for Xinje ST static linter and ST POU update safety."""

from pathlib import Path
import tempfile
import unittest
import zipfile

from xdppro_mcp.st_validator import lint_st
from xdppro_mcp.xdp_io import create_st_pou, read_gvls, read_ladder, read_st_pous, update_st_pou

SAMPLE = Path(__file__).resolve().parent.parent / "samples" / "xdh60a32_blank.xdp"


class TestStValidator(unittest.TestCase):
    def test_valid_st_passes(self) -> None:
        code = """
FUNCTION_BLOCK FB_Demo
VAR_INPUT
    bStart : BOOL;
END_VAR
(* half-width comment *)
IF bStart THEN
    DINT#HD100 := DINT#HD102 + 1;
END_IF;
END_FUNCTION_BLOCK
"""
        res = lint_st(code)
        self.assertTrue(res["ok"], res)

    def test_catches_fullwidth_comment_swallow(self) -> None:
        bad_comment = "(* fullwidth close ＊）\nM0 := TRUE;"
        res = lint_st(bad_comment)
        self.assertFalse(res["ok"])
        joined = "\n".join(res["errors"])
        self.assertIn("Full-width", joined)
        self.assertIn("Unclosed", joined)

    def test_catches_xinje_st_pitfalls(self) -> None:
        bad = """
FUNCTION_BLOCK FB_Bad
VAR
    a : INT := 1;
    b AT %MW0 : INT;
END_VAR
IF X8 THEN
    DINT#HD100 := 10;
    HD101 := 5;
END_IF
END_FUNCTION_BLOCK
"""
        res = lint_st(bad)
        self.assertFalse(res["ok"])
        joined = "\n".join(res["errors"])
        self.assertIn("AT %", joined)
        self.assertIn("trailing ';'", joined)
        self.assertIn("octal", joined.lower())
        self.assertIn("HD101", joined)
        self.assertTrue(any(":=" in w for w in res["warnings"]))

    def test_update_st_pou_preserves_untouched_entries(self) -> None:
        pou_xml = """<?xml version="1.0" encoding="utf-8"?>
<SerialPOU>
  <Version>1</Version>
  <STPOUList>
    <STPOU>
      <POUName>POU_Test</POUName>
      <STResultCode>FUNCTION_BLOCK POU_Test\nEND_FUNCTION_BLOCK</STResultCode>
      <SourceCode>M0 := TRUE;</SourceCode>
      <ResultCode>OLD_CACHE</ResultCode>
    </STPOU>
  </STPOUList>
</SerialPOU>
"""
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "src.xdp"
            dst = Path(tmp) / "dst.xdp"
            with zipfile.ZipFile(src, "w") as zf:
                zf.writestr("plc1/poulist.xmd", pou_xml.encode("utf-8"))
                zf.writestr("plc1/untouched.xmd", b"<KeepMe>123</KeepMe>")

            update_st_pou(
                src,
                dst,
                "POU_Test",
                "FUNCTION_BLOCK POU_Test\nEND_FUNCTION_BLOCK",
                "M1 := TRUE;",
            )
            pous = read_st_pous(dst)
            self.assertEqual(len(pous), 1)
            self.assertEqual(pous[0]["body"], "M1 := TRUE;")
            with zipfile.ZipFile(dst, "r") as zf:
                self.assertNotIn("OLD_CACHE", zf.read("plc1/poulist.xmd").decode("utf-8"))
                self.assertEqual(zf.read("plc1/untouched.xmd"), b"<KeepMe>123</KeepMe>")

    def test_create_st_pou_from_blank_project(self) -> None:
        decl = "FUNCTION_BLOCK FB_StartStop\r\nVAR\r\nEND_VAR\r\nEND_FUNCTION_BLOCK"
        body = "(* Start/Stop in ST *)\r\nIF X0 THEN\r\n    Y0 := TRUE;\r\nEND_IF;\r\nIF X1 THEN\r\n    Y0 := FALSE;\r\nEND_IF;\r\n"
        self.assertTrue(lint_st(decl + "\n" + body)["ok"])
        if SAMPLE.is_file():
            out = SAMPLE.parent / "test_created_st_pou_v2.xdp"
            create_st_pou(
                SAMPLE,
                out,
                "FB_StartStop",
                decl,
                body,
                instantiate_in_ladder=True,
                replace_ladder=True,
            )
            pous = read_st_pous(out)
            self.assertEqual([p["name"] for p in pous], ["FB_StartStop"])
            gvls = read_gvls(out)
            default_gvl = next(g for g in gvls if g["classify"] == "GTV_DEFAULT")
            self.assertIn("FB_StartStop_1 : FB_StartStop;", default_gvl["text"])
            self.assertTrue(any(v["name"] == "FB_StartStop_1" for v in default_gvl["vars"]))
            lad = read_ladder(out)
            insts = [n["inst"] for n in lad["nodes"]]
            self.assertIn("LD\tSM0", insts)
            self.assertIn("FB_StartStop_1\t(\t)", insts)


if __name__ == "__main__":
    unittest.main()
