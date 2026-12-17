"""Structure cards: a format-agnostic dump of the structure and metadata actually present in each file.

Formats are identified by content (magic numbers, container family) rather than by suffix; a few formats
with dedicated readers (EDF, NIfTI, FITS, miniSEED, MAT, NPY, PLY) are recognised by suffix. Nothing is
interpreted. Standalone script, run with the tool interpreter so it can use whatever readers that
environment has:

    python -I cards_worker.py <file_or_dir> [--detail] [--lang en|zh]
"""
from __future__ import annotations

import json
import re
import statistics
import subprocess
import sys
from pathlib import Path

PER_FILE = 10000
SUFFIX_FORMATS = (".mseed", ".miniseed", ".nii", ".nii.gz", ".edf", ".fits", ".fit", ".mat", ".npy", ".ply")
LANG = "en"

TEXT = {
    "en": {
        "sep": ": ",
        "head": "{name} ({size} bytes)",
        "lim_short": " ...",
        "lim_long": " ... (truncated, {n} characters in total)",
        "edf_cal": "\n  calibration: ",
        "edf_cal_item": "{k} ({n} channels: {names}{more})",
        "edf_cal_join": "; ",
        "npy": "npy shape={shape} dtype={dtype} (the meaning of the axes is not declared in the file)",
        "ply": "PLY header\n",
        "meta_fail": "failed to read metadata ({err})",
        "text_v1": "text\n",
        "text_more": "\n...",
        "binary_v1": "binary, no recognizable header. Printable prefix: ",
        "square": "\n  note: as 2-byte samples, the sample count {n} is a perfect square ({fac})",
        "hdf5": "HDF5 container (identified by magic number)\n",
        "collapse": "{tmpl}: ×{n}, by index ",
        "dicom_seq": "{ind}{name}: sequence of {n} items",
        "dicom": "DICOM (identified by the DICM magic number), all non-pixel elements\n",
        "grib_msg": "message {n}: ",
        "grib": "GRIB (identified by magic number)\n",
        "pcapng": "pcapng (identified by magic number), {n} bytes",
        "pcap": "pcap (identified by magic number) magic={magic} (timestamp precision: {prec}, byte order {order})"
                " version={vmaj}.{vmin} thiszone={tz} snaplen={snap} linktype={link} packets={n} captured_bytes_total={caps}",
        "ns": "nanoseconds", "us": "microseconds", "le": "little-endian", "be": "big-endian",
        "fcs": "FCS (identified by magic number) header={hdr}, all keywords of the TEXT segment:\n  ",
        "zip": "ZIP: ",
        "sqlite": "SQLite:\n  ",
        "xml_bad": "markup text (not well-formed XML, treated as text)\n",
        "xml_attrs": "attribute combinations per element (example values of the value attribute listed separately; ×count):",
        "xml_vals": " value e.g.: {vals}",
        "xml_paths": "element paths (last three levels) and counts: ",
        "xml_texts": "short text content: ",
        "xml": "XML (identified by content)\n",
        "json": "JSON (identified by content)\n  ",
        "text_full": "text, {n} lines, full text:\n",
        "text_n": "text, {n} lines",
        "text_meta": "comment or key-value lines (within the first 400 lines):\n  ",
        "text_first": "first 6 lines from line {i}:\n  ",
        "text_last": "last 3 lines:\n  ",
        "mono": " monotonically increasing, median step={med:g}, distinct steps={n}",
        "nonnum": "{c}: non-numeric, {n} distinct values",
        "nonnum_all": ": {vals}",
        "nonnum_eg": ", e.g. {vals}",
        "cols": "split on '{sep}', {n} data rows, columns:\n  ",
        "file_cmd": "file command: {desc}\n",
        "missing_lib": "identified as {fam}, but the reader library is missing in this environment ({name})",
        "read_fail": "identified as {fam}, reading failed ({err})",
        "gzip": "gzip-compressed, ",
    },
    "zh": {
        "sep": "：",
        "head": "{name}（{size} 字节）",
        "lim_short": " ……",
        "lim_long": " ……（截断，共 {n} 字符）",
        "edf_cal": "\n  校准：",
        "edf_cal_item": "{k}（{n} 路：{names}{more}）",
        "edf_cal_join": "；",
        "npy": "npy shape={shape} dtype={dtype}（轴的含义未在文件中声明）",
        "ply": "PLY 头\n",
        "meta_fail": "读取元数据失败（{err}）",
        "text_v1": "文本\n",
        "text_more": "\n……",
        "binary_v1": "二进制，无可识别的头。可打印前缀：",
        "square": "\n  注：按 2 字节样本，样本数 {n} 是完全平方数（{fac}）",
        "hdf5": "HDF5 容器（按魔数识别）\n",
        "collapse": "{tmpl}: ×{n}，按编号 ",
        "dicom_seq": "{ind}{name}: 序列 {n} 项",
        "dicom": "DICOM（按 DICM 魔数识别），全部非像素元素\n",
        "grib_msg": "消息 {n}: ",
        "grib": "GRIB（按魔数识别）\n",
        "pcapng": "pcapng（按魔数识别），{n} 字节",
        "pcap": "pcap（按魔数识别）magic={magic}（时间戳精度：{prec}，字节序 {order}）"
                " version={vmaj}.{vmin} thiszone={tz} snaplen={snap} linktype={link} 包数={n} 捕获字节合计={caps}",
        "ns": "纳秒", "us": "微秒", "le": "小端", "be": "大端",
        "fcs": "FCS（按魔数识别）header={hdr}，TEXT 段全部关键字：\n  ",
        "zip": "ZIP：",
        "sqlite": "SQLite：\n  ",
        "xml_bad": "标记文本（非良构 XML，按文本处理）\n",
        "xml_attrs": "各元素出现过的属性组合（value 属性单独列出例值；×出现次数）：",
        "xml_vals": " value 例：{vals}",
        "xml_paths": "元素路径（末三级）与出现次数：",
        "xml_texts": "短文本内容：",
        "xml": "XML（按内容识别）\n",
        "json": "JSON（按内容识别）\n  ",
        "text_full": "文本，{n} 行，全文：\n",
        "text_n": "文本，{n} 行",
        "text_meta": "注释或键值行（前 400 行内）：\n  ",
        "text_first": "第 {i} 行起前 6 行：\n  ",
        "text_last": "末 3 行：\n  ",
        "mono": " 单调递增，步长中位数={med:g}，不同步长数={n}",
        "nonnum": "{c}: 非数值，{n} 种取值",
        "nonnum_all": "：{vals}",
        "nonnum_eg": "，例 {vals}",
        "cols": "按 '{sep}' 分列，{n} 行数据，各列：\n  ",
        "file_cmd": "file 命令识别：{desc}\n",
        "missing_lib": "识别为 {fam}，但当前环境缺少读取库（{name}）",
        "read_fail": "识别为 {fam}，读取失败（{err}）",
        "gzip": "gzip 压缩，",
    },
}


def _t(key: str, **kw) -> str:
    s = TEXT[LANG][key]
    return s.format(**kw) if kw else s


def _head(p: Path, size: int) -> str:
    return _t("head", name=p.name, size=size)


# ---------------------------------------------------------------- suffix-based readers
def _lim3(s: str, n: int = 3000) -> str:
    return s if len(s) <= n else s[:n] + _t("lim_short")


def card_by_suffix(path: Path, detail: bool = False) -> str:
    """Formats with dedicated readers, recognised by suffix; falls back to a text or binary preview."""
    p = Path(path)
    suf = "".join(p.suffixes).lower()
    size = p.stat().st_size
    head = _head(p, size)
    sep = _t("sep")
    try:
        if suf.endswith((".mseed", ".miniseed")):
            from obspy import read
            st = read(str(p), headonly=True)
            return head + sep + "miniSEED\n" + "\n".join(
                f"  {tr.id} start={tr.stats.starttime} end={tr.stats.endtime} fs={tr.stats.sampling_rate} npts={tr.stats.npts} "
                f"encoding={tr.stats.mseed.encoding} byteorder={tr.stats.mseed.byteorder}" for tr in st)
        if suf.endswith((".h5", ".hdf5")):
            import h5py
            lines = []
            with h5py.File(p, "r") as f:
                def visit(name, obj):
                    kind = f"dataset shape={obj.shape} dtype={obj.dtype}" if isinstance(obj, h5py.Dataset) else "group"
                    attrs = {k: (v.decode() if isinstance(v, bytes) else (v.item() if hasattr(v, 'item') and getattr(v, 'size', 2) == 1 else str(v)))
                             for k, v in obj.attrs.items()}
                    lines.append(f"  /{name}: {kind} attrs={attrs}")
                lines.append(f"  /: attrs={dict(f.attrs)}")
                f.visititems(visit)
            return head + sep + "HDF5\n" + _lim3("\n".join(lines))
        if suf.endswith((".nii", ".nii.gz")):
            import nibabel as nib
            img = nib.load(str(p))
            h = img.header
            return head + sep + f"NIfTI shape={h.get_data_shape()} dtype={h.get_data_dtype()} zooms={h.get_zooms()} units={h.get_xyzt_units()} " \
                f"scl_slope={img.dataobj.slope} scl_inter={img.dataobj.inter}" + \
                (f" endian={h.endianness} qform_code={int(h['qform_code'])} sform_code={int(h['sform_code'])} "
                 f"axcodes={nib.aff2axcodes(img.affine)} descrip={h['descrip'].tobytes().rstrip(chr(0).encode()).decode('latin1')!r}" if detail else "")
        if suf.endswith(".edf"):
            import pyedflib
            f = pyedflib.EdfReader(str(p))
            out = head + sep + f"EDF n_signals={f.signals_in_file} duration_s={f.file_duration} start={f.getStartdatetime()}\n  " + \
                ", ".join(f"{lb.strip()}@{f.getSampleFrequency(i)}Hz[{f.getPhysicalDimension(i)}]" for i, lb in enumerate(f.getSignalLabels()))
            if detail:
                grp = {}
                for i, lb in enumerate(f.getSignalLabels()):
                    k = f"phys {f.getPhysicalMinimum(i)}..{f.getPhysicalMaximum(i)} {f.getPhysicalDimension(i)}, dig {f.getDigitalMinimum(i)}..{f.getDigitalMaximum(i)}"
                    grp.setdefault(k, []).append(lb.strip())
                out = _lim3(out) + _t("edf_cal") + _t("edf_cal_join").join(
                    _t("edf_cal_item", k=k, n=len(v), names=",".join(v[:4]), more="…" if len(v) > 4 else "") for k, v in grp.items())
            f.close()
            return _lim3(out, 4000)
        if suf.endswith((".fits", ".fit")):
            from astropy.io import fits
            out = [head + sep + "FITS"]
            with fits.open(p) as h:
                for i, hdu in enumerate(h):
                    cols = getattr(getattr(hdu, "columns", None), "names", None)
                    keys = {k: hdu.header[k] for k in list(hdu.header.keys())[:25] if k not in ('COMMENT', 'HISTORY')}
                    out.append(f"  HDU{i} {type(hdu).__name__} shape={getattr(hdu.data, 'shape', None) if hdu.data is not None else None} "
                               f"cols={cols} keys={keys}")
            return _lim3("\n".join(out), 4000)
        if suf.endswith(".mat"):
            from scipy.io import whosmat
            return head + sep + "MATLAB " + str(whosmat(str(p)))
        if suf.endswith(".npy"):
            import numpy as np
            a = np.load(p, mmap_mode="r")
            return head + sep + _t("npy", shape=a.shape, dtype=a.dtype)
        if suf.endswith(".ply"):
            raw = p.read_bytes()[:2000]
            return head + sep + _t("ply") + raw[: raw.find(b"end_header") + 10].decode("latin1")
    except Exception as e:  # noqa: BLE001
        return head + sep + _t("meta_fail", err=f"{type(e).__name__}: {str(e)[:120]}")
    raw = p.read_bytes()[:4000]
    try:
        txt = raw.decode("utf-8")
        lines = txt.splitlines()
        return head + sep + _t("text_v1") + "\n".join(lines[:15]) + (_t("text_more") if len(lines) > 15 else "")
    except UnicodeDecodeError:
        fac = [f"{w}x{size // 2 // w}" for w in range(2, 5000) if (size // 2) % w == 0 and int((size // 2) ** 0.5) == w] if size % 2 == 0 else []
        return head + sep + _t("binary_v1") + re.sub(r"[^\x20-\x7e\n]", ".", raw[:200].decode("latin1")) + \
            (_t("square", n=size // 2, fac=fac[0]) if fac else "")


# ---------------------------------------------------------------- content-based families
def _lim(s: str, n: int = PER_FILE) -> str:
    return s if len(s) <= n else s[:n] + _t("lim_long", n=len(s))


def _short(v, n=120) -> str:
    if isinstance(v, bytes):
        try:
            v = v.decode()
        except UnicodeDecodeError:
            v = repr(v[:40])
    try:
        import numpy as np
        if isinstance(v, np.ndarray):
            v = v.tolist() if v.size <= 12 else f"array{v.shape} {v.dtype} first={v.ravel()[:6].tolist()}"
        elif isinstance(v, np.generic):
            v = v.item()
    except ImportError:
        pass
    s = str(v)
    return s if len(s) <= n else s[:n] + "…"


def _magic(p: Path) -> str:
    b = p.read_bytes()[:512]
    if b.startswith(b"\x89HDF\r\n\x1a\n"):
        return "hdf5"
    if b[:4] in (b"CDF\x01", b"CDF\x02", b"CDF\x05"):
        return "netcdf3"
    if len(b) >= 132 and b[128:132] == b"DICM":
        return "dicom"
    if b.startswith(b"GRIB"):
        return "grib"
    if b[:4] in (b"\xd4\xc3\xb2\xa1", b"\xa1\xb2\xc3\xd4", b"\x4d\x3c\xb2\xa1", b"\xa1\xb2\x3c\x4d"):
        return "pcap"
    if b.startswith(b"\x0a\x0d\x0d\x0a"):
        return "pcapng"
    if b.startswith(b"FCS"):
        return "fcs"
    if b.startswith(b"PK\x03\x04"):
        return "zip"
    if b.startswith(b"\x1f\x8b"):
        return "gzip"
    if b.startswith(b"SQLite format 3"):
        return "sqlite"
    try:
        t = b.decode("utf-8").lstrip("﻿ \t\r\n")
    except UnicodeDecodeError:
        return "binary"
    if t.startswith("<"):
        return "xml"
    if t.startswith(("{", "[")):
        try:
            json.loads(p.read_text(encoding="utf-8"))
            return "json"
        except Exception:  # noqa: BLE001
            return "text"
    return "text"


def _hdf5(p: Path) -> str:
    import h5py
    out = []
    with h5py.File(p, "r") as f:
        out.append(f"/ attrs={ {k: _short(v) for k, v in f.attrs.items()} }")

        def visit(name, obj):
            if isinstance(obj, h5py.Dataset):
                line = f"/{name}: dataset shape={obj.shape} dtype={obj.dtype}"
                if obj.size <= 8 or obj.dtype.kind in "SOU":
                    try:
                        line += f" value={_short(obj[()])}"
                    except Exception:  # noqa: BLE001
                        pass
            else:
                line = f"/{name}: group"
            if obj.attrs:
                line += f" attrs={ {k: _short(v) for k, v in obj.attrs.items()} }"
            out.append(line)
        f.visititems(visit)
    return _t("hdf5") + "\n".join("  " + x for x in _collapse(out))


def _collapse(lines: list[str]) -> list[str]:
    """Merge numbered siblings with the same structure (e.g. measurementList1..N) into one line per field."""
    num = re.compile(r"(?<=[A-Za-z_])(\d+)(?=/|$)")
    groups: dict[str, list] = {}
    order = []
    for ln in lines:
        path, _, rest = ln.partition(":")
        tmpl = num.sub("#", path)
        key = tmpl + ":" + re.sub(r"value=.*$", "", rest)
        if key not in groups:
            groups[key] = []
            order.append(key)
        nums = tuple(int(x) for x in num.findall(path))
        val = re.search(r"value=(.*)$", rest)
        groups[key].append((nums, val.group(1) if val else None, ln))
    out = []
    for key in order:
        g = groups[key]
        if len(g) < 3:
            out += [x[2] for x in g]
            continue
        g.sort()
        vals = [x[1] for x in g]
        tmpl = key.split(":")[0]
        if all(v is None for v in vals):
            out.append(f"{tmpl}: {key.split(':', 1)[1].strip()} ×{len(g)}")
        else:
            out.append(_t("collapse", tmpl=tmpl, n=len(g)) + ", ".join(f"{'.'.join(map(str, n))}→{v}" for n, v, _ in g[:80]))
    return out


def _netcdf3(p: Path) -> str:
    import netCDF4
    with netCDF4.Dataset(p) as d:
        out = [f"global attrs={ {k: _short(d.getncattr(k)) for k in d.ncattrs()} }",
               f"dims={ {k: len(v) for k, v in d.dimensions.items()} }"]
        for k, v in d.variables.items():
            out.append(f"var {k}{v.dimensions} {v.dtype} attrs={ {a: _short(v.getncattr(a)) for a in v.ncattrs()} }")
    return "netCDF classic\n" + "\n".join("  " + x for x in out)


def _dicom(p: Path) -> str:
    import pydicom
    ds = pydicom.dcmread(str(p), stop_before_pixels=True)
    out = []
    code_keys = {"CodeValue", "CodingSchemeDesignator", "CodeMeaning", "CodingSchemeVersion"}

    def walk(d, depth):
        for el in d:
            if len(out) > 400:
                return
            ind = "  " * (depth + 1)
            if el.VR == "SQ" and all(set(i.dir()) <= code_keys for i in el.value):
                codes = "; ".join(f"{getattr(i, 'CodeMeaning', '')} [{getattr(i, 'CodingSchemeDesignator', '')}:{getattr(i, 'CodeValue', '')}]"
                                  for i in el.value)
                out.append(f"{ind}{el.keyword or el.name}: {codes}")
            elif el.VR == "SQ":
                out.append(_t("dicom_seq", ind=ind, name=el.keyword or el.name, n=len(el.value)))
                for i, item in enumerate(el.value[:30]):
                    out.append(f"{ind}  [{i}]")
                    walk(item, depth + 2)
            elif el.tag.group != 0x7FE0 and not (el.VR == "UI" and "SOPClass" not in (el.keyword or "")
                                                 and "TransferSyntax" not in (el.keyword or "")):
                out.append(f"{ind}{el.keyword or el.name}={_short(el.value, 100)}")
    walk(ds.file_meta, 0)
    walk(ds, 0)
    return _t("dicom") + "\n".join(out)


def _grib(p: Path) -> str:
    import eccodes
    out = []
    with open(p, "rb") as f:
        for n in range(6):
            h = eccodes.codes_grib_new_from_file(f)
            if h is None:
                break
            kv = []
            it = eccodes.codes_keys_iterator_new(h, "ls")
            while eccodes.codes_keys_iterator_next(it):
                k = eccodes.codes_keys_iterator_get_name(it)
                try:
                    kv.append(f"{k}={eccodes.codes_get_string(h, k)}")
                except Exception:  # noqa: BLE001
                    pass
            eccodes.codes_keys_iterator_delete(it)
            for ns in ("time", "parameter", "vertical", "statistics"):
                it = eccodes.codes_keys_iterator_new(h, ns)
                while eccodes.codes_keys_iterator_next(it):
                    k = eccodes.codes_keys_iterator_get_name(it)
                    try:
                        s = f"{k}={eccodes.codes_get_string(h, k)}"
                        if s not in kv:
                            kv.append(s)
                    except Exception:  # noqa: BLE001
                        pass
                eccodes.codes_keys_iterator_delete(it)
            out.append(_t("grib_msg", n=n + 1) + ", ".join(kv))
            eccodes.codes_release(h)
    return _t("grib") + "\n".join("  " + x for x in out)


def _pcap(p: Path, ng: bool) -> str:
    import struct
    b = p.read_bytes()
    if ng:
        return _t("pcapng", n=len(b))
    m = b[:4]
    endian = "<" if m in (b"\xd4\xc3\xb2\xa1", b"\x4d\x3c\xb2\xa1") else ">"
    nano = m in (b"\x4d\x3c\xb2\xa1", b"\xa1\xb2\x3c\x4d")
    vmaj, vmin, tz, sig, snap, link = struct.unpack(endian + "HHiIII", b[4:24])
    n, off, caps = 0, 24, 0
    while off + 16 <= len(b):
        incl = struct.unpack(endian + "I", b[off + 8:off + 12])[0]
        caps += incl
        off += 16 + incl
        n += 1
    return _t("pcap", magic=m.hex(), prec=_t("ns") if nano else _t("us"), order=_t("le") if endian == "<" else _t("be"),
             vmaj=vmaj, vmin=vmin, tz=tz, snap=snap, link=link, n=n, caps=caps)


def _fcs(p: Path) -> str:
    b = p.read_bytes()
    hdr = b[:58].decode("latin1")
    ts, te = int(hdr[10:18]), int(hdr[18:26])
    text = b[ts:te + 1].decode("latin1")
    d = text[0]
    parts = text[1:].split(d)
    kv = [f"{parts[i]}={parts[i + 1]}" for i in range(0, len(parts) - 1, 2)]
    return _t("fcs", hdr=repr(hdr[:6])) + "\n  ".join(kv)


def _zip(p: Path) -> str:
    import zipfile
    with zipfile.ZipFile(p) as z:
        return _t("zip") + ", ".join(f"{i.filename}({i.file_size})" for i in z.infolist()[:80])


def _sqlite(p: Path) -> str:
    import sqlite3
    con = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    rows = con.execute("select type,name,sql from sqlite_master").fetchall()
    con.close()
    return _t("sqlite") + "\n  ".join(f"{t} {n}: {s}" for t, n, s in rows)


def _xml(p: Path) -> str:
    import xml.etree.ElementTree as ET
    try:
        return _xml_parse(p, ET)
    except ET.ParseError:
        return _t("xml_bad") + _text(p)


def _xml_parse(p: Path, ET) -> str:
    counts, attrsets = {}, {}
    texts = {}
    stack = []
    for ev, el in ET.iterparse(str(p), events=("start", "end")):
        tag = el.tag.split("}")[-1]
        if ev == "start":
            stack.append(tag)
            path = "/".join(stack[-3:])
            counts[path] = counts.get(path, 0) + 1
            if el.attrib:
                a = {k.split("}")[-1]: v for k, v in el.attrib.items() if len(v) < 120}
                val = a.pop("value", None)
                for k in [k for k, v in a.items() if re.fullmatch(r"[\w.:-]*\d{2,}[\w.:-]*", v)
                          and k.lower() in ("id", "index", "scan", "spectrumref", "ref")]:
                    a[k] = "…"
                key = json.dumps(a, ensure_ascii=False, sort_keys=True)
                s = attrsets.setdefault(tag, {})
                if key not in s and len(s) < 60:
                    s[key] = [0, []]
                if key in s:
                    s[key][0] += 1
                    if val is not None and val not in s[key][1] and len(s[key][1]) < 3:
                        s[key][1].append(val)
        else:
            t = (el.text or "").strip()
            if t and len(t) < 120:
                s = texts.setdefault(tag, [])
                if t not in s and len(s) < 6:
                    s.append(t)
            stack.pop()
            el.clear()
    out = [_t("xml_attrs")]
    for tag, s in attrsets.items():
        for key, (n, vals) in s.items():
            out.append(f"  <{tag}> {key} ×{n}" + (_t("xml_vals", vals=vals) if vals else ""))
    out.append(_t("xml_paths") + "; ".join(f"{k}×{v}" for k, v in list(counts.items())[:50]))
    if texts:
        out.append(_t("xml_texts") + "; ".join(f"<{k}> {', '.join(v)}" for k, v in texts.items()))
    return _t("xml") + "\n".join(out)


def _json(p: Path) -> str:
    d = json.loads(p.read_text(encoding="utf-8"))
    out = []

    def walk(x, path, depth):
        if len(out) > 150 or depth > 6:
            return
        if isinstance(x, dict):
            for k, v in x.items():
                walk(v, f"{path}.{k}", depth + 1)
        elif isinstance(x, list):
            out.append(f"{path}: list[{len(x)}]")
            if x:
                walk(x[0], f"{path}[0]", depth + 1)
        else:
            out.append(f"{path} = {_short(x, 80)}")
    walk(d, "$", 0)
    return _t("json") + "\n  ".join(out)


def _text(p: Path) -> str:
    raw = p.read_text(encoding="utf-8", errors="replace")
    lines = raw.splitlines()
    n = len(lines)
    if len(raw) <= 4000:
        return _t("text_full", n=n) + raw
    meta = [ln for ln in lines[:400] if re.match(r"\s*(#|;|%|//|!)", ln) or re.match(r"\s*[A-Za-z_][\w .\[\]/-]{0,40}\s*(=|:\s)\s*\S", ln)]
    first_data = next((i for i, ln in enumerate(lines) if ln.strip() and ln not in meta), 0)
    out = [_t("text_n", n=n)]
    if meta:
        out.append(_t("text_meta") + "\n  ".join(meta[:60]))
    out.append(_t("text_first", i=first_data + 1) + "\n  ".join(lines[first_data:first_data + 6]))
    out.append(_t("text_last") + "\n  ".join(lines[-3:]))
    sep = "," if lines[first_data].count(",") >= lines[first_data].count("\t") else "\t"
    cols = [c.strip() for c in lines[first_data].split(sep)]
    if len(cols) >= 2:
        body = [ln.split(sep) for ln in lines[first_data + 1:] if ln.strip() and not ln.lstrip().startswith(("#", ";", "%"))]
        stats = []
        for j, c in enumerate(cols[:40]):
            vals = []
            for r in body:
                if j < len(r):
                    try:
                        vals.append(float(r[j]))
                    except ValueError:
                        pass
            if len(vals) >= max(3, 0.8 * len(body)):
                s = f"{c}: min={min(vals):g} max={max(vals):g}"
                d = [b - a for a, b in zip(vals, vals[1:])]
                if d and all(x >= 0 for x in d):
                    s += _t("mono", med=statistics.median(d), n=len(set(round(x, 9) for x in d)))
                stats.append(s)
            elif body:
                uniq = sorted({r[j].strip() for r in body if j < len(r)})
                stats.append(_t("nonnum", c=c, n=len(uniq)) + (_t("nonnum_all", vals=", ".join(uniq[:8])) if len(uniq) <= 8
                                                              else _t("nonnum_eg", vals=", ".join(uniq[:3]))))
        out.append(_t("cols", sep=sep, n=len(body)) + "\n  ".join(stats))
    return "\n".join(out)


def _binary(p: Path) -> str:
    try:
        desc = subprocess.run(["file", "-b", str(p)], capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:  # noqa: BLE001
        desc = ""
    full = card_by_suffix(p)
    prefix = _head(p, p.stat().st_size) + _t("sep")
    return _t("file_cmd", desc=desc) + (full[len(prefix):] if full.startswith(prefix) else full)


FAMILY = {"hdf5": _hdf5, "netcdf3": _netcdf3, "dicom": _dicom, "grib": _grib, "fcs": _fcs, "zip": _zip,
          "sqlite": _sqlite, "xml": _xml, "json": _json, "text": _text, "binary": _binary}


def card(p: Path, detail: bool = False) -> str:
    size = p.stat().st_size
    head = _head(p, size)
    suf = "".join(p.suffixes).lower()
    if suf.endswith(SUFFIX_FORMATS):
        return card_by_suffix(p, detail)
    fam = _magic(p)
    try:
        if fam in ("pcap", "pcapng"):
            body = _pcap(p, fam == "pcapng")
        elif fam == "gzip":
            body = _t("gzip") + _binary(p)
        else:
            body = FAMILY[fam](p)
    except ImportError as e:
        body = _t("missing_lib", fam=fam, name=e.name)
    except Exception as e:  # noqa: BLE001
        body = _t("read_fail", fam=fam, err=f"{type(e).__name__}: {str(e)[:120]}")
    return _lim(head + _t("sep") + body)


def cards(root: Path, detail: bool = False) -> str:
    root = Path(root)
    files = [root] if root.is_file() else sorted(f for f in root.rglob("*") if f.is_file())
    return "\n".join(card(f, detail) for f in files)


if __name__ == "__main__":
    argv = sys.argv[1:]
    if "--lang" in argv:
        i = argv.index("--lang")
        LANG = argv[i + 1]
        del argv[i:i + 2]
    print(cards(Path(argv[0]), "--detail" in argv))
