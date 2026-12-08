"""Safe offline reader and non-destructive writer for unencrypted .xdp (ZIP+XML) projects."""

from __future__ import annotations

from dataclasses import dataclass, asdict
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile


@dataclass(frozen=True)
class LadderNode:
    row: int
    col: int
    flag: int
    type_code: int
    inst: str  # raw instruction text, e.g. "LD\tX0"

    @property
    def parts(self) -> list[str]:
        return [p for p in self.inst.split("\t") if p != ""]


@dataclass(frozen=True)
class LadderLine:
    row: int
    col: int
    code: int


class XdpFormatError(ValueError):
    """Raised when an .xdp file is missing, encrypted, or not a valid ZIP+XML project."""


def file_sha256(path: str | Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _open_xdp(path: Path) -> zipfile.ZipFile:
    if not path.is_file():
        raise XdpFormatError(f"File not found: {path}")
    if not zipfile.is_zipfile(path):
        raise XdpFormatError(f"Not a standard ZIP-based .xdp project: {path}")
    zf = zipfile.ZipFile(path, "r")
    bad = zf.testzip()
    if bad is not None:
        zf.close()
        raise XdpFormatError(f"Corrupted ZIP entry in .xdp: {bad}")
    for info in zf.infolist():
        if info.flag_bits & 0x1:
            zf.close()
            raise XdpFormatError("Encrypted .xdp projects are not supported.")
    return zf


def _read_xml(zf: zipfile.ZipFile, member: str) -> ET.Element:
    try:
        raw = zf.read(member)
    except KeyError as exc:
        raise XdpFormatError(f"Missing expected project entry: {member}") from exc
    return ET.fromstring(raw.decode("utf-8"))


def _text(elem: ET.Element, tag: str, default: str = "") -> str:
    node = elem.find(tag)
    return (node.text or "").strip() if node is not None else default


def parse_compress_nodes(raw: str) -> list[LadderNode]:
    nodes: list[LadderNode] = []
    for line in raw.splitlines():
        line = line.strip()
        if not line or ":" not in line:
            continue
        row_str, payload = line.split(":", 1)
        row = int(row_str)
        tokens = payload.rstrip(",").split(",")
        if len(tokens) % 4 != 0:
            raise XdpFormatError(f"Unexpected CompressLadNodes tuple count at row {row}: {payload}")
        for i in range(0, len(tokens), 4):
            nodes.append(
                LadderNode(
                    row=row,
                    col=int(tokens[i]),
                    flag=int(tokens[i + 1]),
                    type_code=int(tokens[i + 2]),
                    inst=tokens[i + 3],
                )
            )
    return nodes


def serialize_compress_nodes(nodes: list[LadderNode]) -> str:
    by_row: dict[int, list[LadderNode]] = {}
    for n in sorted(nodes, key=lambda x: (x.row, x.col)):
        by_row.setdefault(n.row, []).append(n)
    if not by_row:
        return ""
    lines = []
    for row in sorted(by_row):
        chunks = [f"{n.col},{n.flag},{n.type_code},{n.inst}" for n in by_row[row]]
        lines.append(f"{row}:" + ",".join(chunks) + ",")
    return "\r\n" + "\r\n".join(lines)


def parse_compress_lines(raw: str) -> list[LadderLine]:
    result: list[LadderLine] = []
    for line in raw.splitlines():
        line = line.strip()
        if not line or ":" not in line:
            continue
        row_str, payload = line.split(":", 1)
        row = int(row_str)
        tokens = payload.rstrip(",").split(",")
        if len(tokens) % 2 != 0:
            raise XdpFormatError(f"Unexpected CompressLines tuple count at row {row}: {payload}")
        for i in range(0, len(tokens), 2):
            result.append(LadderLine(row=row, col=int(tokens[i]), code=int(tokens[i + 1])))
    return result


def serialize_compress_lines(lines: list[LadderLine]) -> str:
    by_row: dict[int, list[LadderLine]] = {}
    for seg in sorted(lines, key=lambda x: (x.row, x.col)):
        by_row.setdefault(seg.row, []).append(seg)
    if not by_row:
        return ""
    rows = []
    for row in sorted(by_row):
        chunks = [f"{s.col},{s.code}" for s in by_row[row]]
        rows.append(f"{row}:" + ",".join(chunks) + ",")
    return "\r\n" + "\r\n".join(rows)


def parse_comments(raw: str) -> dict[str, str]:
    comments: dict[str, str] = {}
    for line in raw.splitlines():
        line = line.strip()
        if not line or ":" not in line:
            continue
        dev, text = line.split(":", 1)
        comments[dev.strip()] = text
    return comments


def serialize_comments(comments: dict[str, str]) -> str:
    if not comments:
        return ""
    return "\r\n".join(f"{k}:{v}" for k, v in comments.items()) + "\r\n"


def inspect_xdp(path: str | Path) -> dict:
    """Return high-level metadata of an .xdp project without modifying it."""
    p = Path(path)
    with _open_xdp(p) as zf:
        prj = _read_xml(zf, "prjinfo.xmd")
        plc_names = [el.text.strip() for el in prj.findall("./PLCNames/string") if el.text]
        plc = _read_xml(zf, "plc1/plcinfo.xmd")
        sel = plc.find("./VerInfo/SelInfo")
        mods = _read_xml(zf, "plc1/ladmodules.xmd")
        mod_list = [
            {"id": _text(m, "ID"), "caption": _text(m, "Caption")}
            for m in mods.findall("./LadModuleInfos/LadModuleInfo")
        ]
        lad = _read_xml(zf, "plc1/ladnodes_instlist.xmd")
        nodes = parse_compress_nodes(lad.findtext("./LadNodes/CompressLadNodes") or "")
        comments = parse_comments(
            _read_xml(zf, "plc1/regcomment.xmd").findtext("./CompressRegComments") or ""
        )
        pou_root = _read_xml(zf, "plc1/poulist.xmd") if "plc1/poulist.xmd" in zf.namelist() else None
        st_pous = []
        encrypted_pous = 0
        if pou_root is not None:
            for sp in pou_root.findall("./STPOUList/*"):
                name = _text(sp, "POUName") or _text(sp, "Name")
                if name:
                    st_pous.append({
                        "name": name,
                        "has_result_cache": bool(_text(sp, "ResultCode")),
                    })
            encrypted_pous = len(list(pou_root.findall("./EncryPOUList/*")))
        gvl_root = (
            _read_xml(zf, "plc1/globalvartablelist.xmd")
            if "plc1/globalvartablelist.xmd" in zf.namelist()
            else None
        )
        gvls = (
            [_text(g, "GVTName") for g in gvl_root.findall("./GlobalVarTableList/GVT")]
            if gvl_root is not None
            else []
        )
        return {
            "file": str(p),
            "sha256": file_sha256(p),
            "xdppro_version": _text(prj, "XDPProVer"),
            "file_version": _text(prj, "FileVersion"),
            "plc_names": plc_names,
            "series": _text(sel, "SerialName") if sel is not None else "",
            "model": _text(sel, "ModelName") if sel is not None else "",
            "hardware": _text(sel, "HW") if sel is not None else "",
            "check_double_coils": _text(prj, "./ProjectConfig/CheckDoubleCoils") == "true",
            "modules": mod_list,
            "st_pous": st_pous,
            "gvls": gvls,
            "encrypted_pou_count": encrypted_pous,
            "node_count": len(nodes),
            "comment_count": len(comments),
        }


def read_st_pous(path: str | Path) -> list[dict[str, str]]:
    """Read all unencrypted ST POUs (name, decl, body) from plc1/poulist.xmd."""
    p = Path(path)
    with _open_xdp(p) as zf:
        if "plc1/poulist.xmd" not in zf.namelist():
            return []
        root = _read_xml(zf, "plc1/poulist.xmd")
        result = []
        for sp in root.findall("./STPOUList/*"):
            name = _text(sp, "POUName") or _text(sp, "Name")
            if not name:
                continue
            result.append({
                "name": name,
                "decl": sp.findtext("STResultCode") or "",
                "body": sp.findtext("SourceCode") or "",
            })
        return result


def read_gvls(path: str | Path) -> list[dict]:
    """Read all Global Variable Tables from plc1/globalvartablelist.xmd."""
    p = Path(path)
    with _open_xdp(p) as zf:
        if "plc1/globalvartablelist.xmd" not in zf.namelist():
            return []
        root = _read_xml(zf, "plc1/globalvartablelist.xmd")
        tables = []
        for g in root.findall("./GlobalVarTableList/GVT"):
            gvars = [
                {
                    "name": _text(v, "./BaseInfo/VarName") or _text(v, "VarName"),
                    "type": _text(v, "./BaseInfo/VarType") or _text(v, "VarType"),
                    "addr": _text(v, "./BaseInfo/VarAnonMapAddr") or _text(v, "VarAnonMapAddr"),
                }
                for v in g.findall("./GlobalVars/*")
            ]
            tables.append({
                "name": _text(g, "GVTName"),
                "classify": _text(g, "GVTClassify"),
                "text": g.findtext("TextOfTextEditor") or "",
                "vars": gvars,
            })
        return tables


def read_ladder(path: str | Path) -> dict:
    """Read ladder nodes, wiring segments, and device comments from plc1."""
    p = Path(path)
    with _open_xdp(p) as zf:
        lad = _read_xml(zf, "plc1/ladnodes_instlist.xmd")
        nodes = parse_compress_nodes(lad.findtext("./LadNodes/CompressLadNodes") or "")
        lines = parse_compress_lines(lad.findtext("./LadNodes/CompressLines") or "")
        comments = parse_comments(
            _read_xml(zf, "plc1/regcomment.xmd").findtext("./CompressRegComments") or ""
        )
        return {
            "nodes": [asdict(n) for n in nodes],
            "lines": [asdict(s) for s in lines],
            "comments": comments,
        }


def _replace_xml_tag(xml_text: str, tag: str, new_inner: str) -> str:
    open_tag, close_tag = f"<{tag}>", f"</{tag}>"
    empty_tag = f"<{tag} />"
    if open_tag in xml_text and close_tag in xml_text:
        start = xml_text.index(open_tag) + len(open_tag)
        end = xml_text.index(close_tag, start)
        return xml_text[:start] + new_inner + xml_text[end:]
    if empty_tag in xml_text:
        return xml_text.replace(empty_tag, f"{open_tag}{new_inner}{close_tag}", 1)
    raise XdpFormatError(f"Tag <{tag}> not found in XML payload.")


def _verify_untouched_entries(src: Path, dst: Path, modified: set[str]) -> None:
    """Verify ZIP integrity and byte-for-byte equality of all untouched entries."""
    with _open_xdp(src) as z1, _open_xdp(dst) as z2:
        if set(z1.namelist()) != set(z2.namelist()):
            raise XdpFormatError("Output .xdp entry list differs from source.")
        for name in z1.namelist():
            if name not in modified and z1.read(name) != z2.read(name):
                raise XdpFormatError(f"Untouched entry changed unexpectedly: {name}")


def write_ladder(
    src_path: str | Path,
    dst_path: str | Path,
    nodes: list[LadderNode],
    lines: list[LadderLine],
    comments: dict[str, str] | None = None,
) -> Path:
    """Write updated ladder nodes/lines (and optional comments) into a NEW .xdp file."""
    src, dst = Path(src_path).resolve(), Path(dst_path).resolve()
    if src == dst:
        raise ValueError("Refusing to overwrite source .xdp file; choose a new output path.")

    nodes_str = serialize_compress_nodes(nodes)
    lines_str = serialize_compress_lines(lines)
    comments_str = serialize_comments(comments) if comments is not None else None
    modified = {"plc1/ladmodules.xmd", "plc1/ladnodes_instlist.xmd"}
    if comments_str is not None:
        modified.add("plc1/regcomment.xmd")

    with _open_xdp(src) as zin, zipfile.ZipFile(dst, "w", compression=zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename in ("plc1/ladmodules.xmd", "plc1/ladnodes_instlist.xmd"):
                text = data.decode("utf-8")
                text = _replace_xml_tag(text, "CompressLadNodes", nodes_str)
                text = _replace_xml_tag(text, "CompressLines", lines_str)
                data = text.encode("utf-8")
            elif item.filename == "plc1/regcomment.xmd" and comments_str is not None:
                text = data.decode("utf-8")
                text = _replace_xml_tag(text, "CompressRegComments", comments_str)
                data = text.encode("utf-8")
            zout.writestr(item, data)
    _verify_untouched_entries(src, dst, modified)
    return dst


def update_st_pou(
    src_path: str | Path,
    dst_path: str | Path,
    pou_name: str,
    decl: str,
    body: str,
) -> Path:
    """Update an existing ST POU's declaration & body in a NEW .xdp file, clearing ResultCode."""
    src, dst = Path(src_path).resolve(), Path(dst_path).resolve()
    if src == dst:
        raise ValueError("Refusing to overwrite source .xdp file; choose a new output path.")

    with _open_xdp(src) as zin:
        if "plc1/poulist.xmd" not in zin.namelist():
            raise XdpFormatError("Project does not contain plc1/poulist.xmd")
        raw_pou = zin.read("plc1/poulist.xmd").decode("utf-8")
        root = ET.fromstring(raw_pou)
        target = None
        for sp in root.findall("./STPOUList/*"):
            name = _text(sp, "POUName") or _text(sp, "Name")
            if name == pou_name:
                target = sp
                break
        if target is None:
            raise XdpFormatError(f"ST POU '{pou_name}' not found in plc1/poulist.xmd")

        for tag, value in (("STResultCode", decl), ("SourceCode", body), ("ResultCode", "")):
            el = target.find(tag)
            if el is None:
                el = ET.SubElement(target, tag)
            el.text = value
        updated_xml = ('<?xml version="1.0" encoding="utf-8"?>\r\n' + ET.tostring(root, encoding="unicode")).encode("utf-8")

        with zipfile.ZipFile(dst, "w", compression=zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = updated_xml if item.filename == "plc1/poulist.xmd" else zin.read(item.filename)
                zout.writestr(item, data)

    _verify_untouched_entries(src, dst, {"plc1/poulist.xmd"})
    return dst


def _register_fb_instance_in_gvl(gvl_xml: str, instance_name: str, pou_name: str) -> str:
    """Insert an FB instance declaration into the default GVT (GTV_DEFAULT) if not present."""
    root = ET.fromstring(gvl_xml)
    target_gvt = None
    for g in root.findall("./GlobalVarTableList/GVT"):
        if _text(g, "GVTClassify") == "GTV_DEFAULT":
            target_gvt = g
            break
    if target_gvt is None:
        gvts = root.findall("./GlobalVarTableList/GVT")
        if not gvts:
            raise XdpFormatError("No GlobalVarTable found in plc1/globalvartablelist.xmd")
        target_gvt = gvts[-1]

    gvars = target_gvt.find("GlobalVars")
    if gvars is None:
        gvars = ET.SubElement(target_gvt, "GlobalVars")
    existing_vars = {
        _text(v, "./BaseInfo/VarName") for v in gvars.findall("VarDataInfo")
    }
    if instance_name in existing_vars:
        return gvl_xml

    # 1. Update TextOfTextEditor
    editor = target_gvt.find("TextOfTextEditor")
    if editor is None:
        editor = ET.SubElement(target_gvt, "TextOfTextEditor")
    cur_txt = editor.text or "VAR_GLOBAL\r\nEND_VAR\r\n"
    decl_line = f"    {instance_name} : {pou_name};"
    if "END_VAR" in cur_txt:
        idx = cur_txt.rfind("END_VAR")
        prefix = cur_txt[:idx].rstrip("\r\n")
        editor.text = f"{prefix}\r\n{decl_line}\r\n{cur_txt[idx:]}"
    else:
        editor.text = f"VAR_GLOBAL\r\n{decl_line}\r\nEND_VAR\r\n"

    # 2. Append structured VarDataInfo
    vdi = ET.SubElement(gvars, "VarDataInfo")
    bi = ET.SubElement(vdi, "BaseInfo")
    ET.SubElement(bi, "VarName").text = instance_name
    ET.SubElement(bi, "VarClassify").text = "VAR_GLOBAL"
    ET.SubElement(bi, "VarValue").text = json.dumps(
        {
            "DataName": instance_name,
            "DataType": pou_name,
            "DataIniValue": " ",
            "Comment": "",
            "Childs": [],
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )
    ET.SubElement(bi, "NetworkPublicity").text = "false"
    ET.SubElement(bi, "VarProperty").text = "0"
    ET.SubElement(bi, "IsSysVar").text = "false"
    ET.SubElement(bi, "VarType").text = pou_name
    ET.SubElement(bi, "VarMap")
    ET.SubElement(bi, "VarAnonMapAddr").text = "None0"
    ET.SubElement(bi, "VarComment")
    ET.SubElement(bi, "IsForbid").text = "false"

    return '<?xml version="1.0" encoding="utf-8"?>\r\n' + ET.tostring(root, encoding="unicode")


def create_st_pou(
    src_path: str | Path,
    dst_path: str | Path,
    pou_name: str,
    decl: str,
    body: str,
    pou_type: str = "FunctionBlock",
    folder_name: str | None = None,
    instantiate_in_ladder: bool = True,
    instance_name: str | None = None,
    replace_ladder: bool = False,
) -> Path:
    """Create a brand-new ST POU, optionally instantiating it in GVL and calling it in main ladder."""
    src, dst = Path(src_path).resolve(), Path(dst_path).resolve()
    if src == dst:
        raise ValueError("Refusing to overwrite source .xdp file; choose a new output path.")
    name_clean = pou_name.strip()
    if not name_clean:
        raise ValueError("pou_name must be non-empty.")
    inst_name = (instance_name or f"{name_clean}_1").strip()

    modified = {"plc1/poulist.xmd"}
    with _open_xdp(src) as zin:
        if "plc1/poulist.xmd" not in zin.namelist():
            raise XdpFormatError("Project does not contain plc1/poulist.xmd")
        root = ET.fromstring(zin.read("plc1/poulist.xmd").decode("utf-8"))
        st_list = root.find("STPOUList")
        if st_list is None:
            st_list = ET.SubElement(root, "STPOUList")

        used_ids: set[int] = set()
        for existing in list(st_list) + list(root.findall("./POUList/*")):
            ex_name = _text(existing, "Name") or _text(existing, "POUName")
            if ex_name == name_clean:
                raise XdpFormatError(f"POU '{name_clean}' already exists; use update_st_pou instead.")
            id_txt = _text(existing, "ID")
            if id_txt.isdigit():
                used_ids.add(int(id_txt))
        next_id = (max(used_ids) + 1) if used_ids else 0

        pou = ET.SubElement(st_list, "POUInfo")
        ET.SubElement(pou, "Name").text = name_clean
        ext = ET.SubElement(pou, "ExtendInfo")
        ET.SubElement(ext, "Author")
        ET.SubElement(ext, "Version").text = "1.0.0"
        ET.SubElement(ext, "DateTime")
        ET.SubElement(ext, "Comment")
        ET.SubElement(pou, "ParamVars")
        ET.SubElement(pou, "ID").text = str(next_id)
        ET.SubElement(pou, "ResultCode")
        ET.SubElement(pou, "STResultCode").text = decl
        ET.SubElement(pou, "SourceCode").text = body
        ET.SubElement(pou, "MarkerList")
        ET.SubElement(pou, "Type").text = pou_type
        ET.SubElement(pou, "Language").text = "ST"
        ET.SubElement(pou, "IsInternalEnable").text = "false"
        ET.SubElement(pou, "IsSecret").text = "false"
        ET.SubElement(pou, "RelabeledFromST").text = "false"
        enc = ET.SubElement(pou, "EncryptInfo")
        ET.SubElement(enc, "IsEncrypt").text = "false"
        ta = ET.SubElement(pou, "TypeAttributes")
        ET.SubElement(ta, "CommentInfos")
        ET.SubElement(pou, "Zoom").text = "0"
        ET.SubElement(pou, "StatementModel").text = "true"

        updated_pou_xml = (
            '<?xml version="1.0" encoding="utf-8"?>\r\n'
            + ET.tostring(root, encoding="unicode")
        ).encode("utf-8")

        updated_folder_xml: bytes | None = None
        if folder_name and "plc1/gloalfolderlist.xmd" in zin.namelist():
            froot = ET.fromstring(zin.read("plc1/gloalfolderlist.xmd").decode("utf-8"))
            for fld in froot.findall("./GloalFolderList/IECFolderLibrarySerializable"):
                if _text(fld, "Name") == folder_name:
                    cp = fld.find("ChildPOUs")
                    if cp is None:
                        cp = ET.SubElement(fld, "ChildPOUs")
                    existing_names = {el.text.strip() for el in cp.findall("string") if el.text}
                    if name_clean not in existing_names:
                        ET.SubElement(cp, "string").text = name_clean
                        updated_folder_xml = (
                            '<?xml version="1.0" encoding="utf-8"?>\r\n'
                            + ET.tostring(froot, encoding="unicode")
                        ).encode("utf-8")
                        modified.add("plc1/gloalfolderlist.xmd")
                    break

        updated_gvl_xml: bytes | None = None
        new_nodes_str: str | None = None
        new_lines_str: str | None = None
        if instantiate_in_ladder:
            if "plc1/globalvartablelist.xmd" in zin.namelist():
                gvl_raw = zin.read("plc1/globalvartablelist.xmd").decode("utf-8")
                updated_gvl_xml = _register_fb_instance_in_gvl(gvl_raw, inst_name, name_clean).encode("utf-8")
                modified.add("plc1/globalvartablelist.xmd")
            lad_el = _read_xml(zin, "plc1/ladnodes_instlist.xmd")
            cur_nodes = [] if replace_ladder else parse_compress_nodes(
                lad_el.findtext("./LadNodes/CompressLadNodes") or ""
            )
            cur_lines = [] if replace_ladder else parse_compress_lines(
                lad_el.findtext("./LadNodes/CompressLines") or ""
            )
            call_row = (max((n.row for n in cur_nodes), default=-1) + 1) if cur_nodes else 0
            cur_nodes.append(LadderNode(call_row, 0, 0, 2, "LD\tSM0"))
            cur_nodes.append(LadderNode(call_row, 11, 0, 45, f"{inst_name}\t(\t)"))
            for c in range(1, 11):
                cur_lines.append(LadderLine(call_row, c, 10))
            new_nodes_str = serialize_compress_nodes(cur_nodes)
            new_lines_str = serialize_compress_lines(cur_lines)
            modified.update({"plc1/ladmodules.xmd", "plc1/ladnodes_instlist.xmd"})

        with zipfile.ZipFile(dst, "w", compression=zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                if item.filename == "plc1/poulist.xmd":
                    data = updated_pou_xml
                elif item.filename == "plc1/gloalfolderlist.xmd" and updated_folder_xml is not None:
                    data = updated_folder_xml
                elif item.filename == "plc1/globalvartablelist.xmd" and updated_gvl_xml is not None:
                    data = updated_gvl_xml
                elif (
                    item.filename in ("plc1/ladmodules.xmd", "plc1/ladnodes_instlist.xmd")
                    and new_nodes_str is not None
                    and new_lines_str is not None
                ):
                    text = zin.read(item.filename).decode("utf-8")
                    text = _replace_xml_tag(text, "CompressLadNodes", new_nodes_str)
                    text = _replace_xml_tag(text, "CompressLines", new_lines_str)
                    data = text.encode("utf-8")
                else:
                    data = zin.read(item.filename)
                zout.writestr(item, data)

    _verify_untouched_entries(src, dst, modified)
    return dst
