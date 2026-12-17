"""Input files: manifest, verification, download and packing.

The inputs are not in the git repository. They are distributed as one tar.gz archive whose members are
``<task>/inputs/<path>``; ``bench/manifest.json`` lists the sha256 and size of every file and of the archive.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path, PurePosixPath

ARCHIVE_NAME = "omnisense_bench_inputs_v1.tar.gz"
# TODO(owner): placeholder until the dataset is published; override with --url or $OMNI_BENCH_DATA_URL.
DEFAULT_URL = f"https://huggingface.co/datasets/Omni-Verses/OmniSense-Bench/resolve/main/{ARCHIVE_NAME}"
CHUNK = 1 << 20


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(CHUNK), b""):
            h.update(b)
    return h.hexdigest()


def load_manifest(path: str | Path) -> dict:
    m = json.loads(Path(path).read_text(encoding="utf-8"))
    for name in m["files"]:
        _check_member_name(name)
    return m


def _check_member_name(name: str) -> None:
    p = PurePosixPath(name)
    if p.is_absolute() or ".." in p.parts or len(p.parts) < 3 or p.parts[1] != "inputs":
        raise ValueError(f"manifest entry is not of the form <task>/inputs/<path>: {name!r}")


def verify(bench_dir: str | Path, manifest: dict, tasks: set[str] | None = None, quick: bool = False) -> dict:
    """Check every manifest file under ``bench_dir/tasks``. Returns ``{"ok": [...], "missing": [...],
    "bad": [...]}``; ``quick`` compares sizes only."""
    root = Path(bench_dir) / "tasks"
    out = {"ok": [], "missing": [], "bad": []}
    for name, rec in sorted(manifest["files"].items()):
        if tasks and name.split("/", 1)[0] not in tasks:
            continue
        p = root / name
        if not p.is_file():
            out["missing"].append(name)
        elif p.stat().st_size != rec["size"] or (not quick and sha256_file(p) != rec["sha256"]):
            out["bad"].append(name)
        else:
            out["ok"].append(name)
    return out


def _download(url: str, dst: Path, expect: dict | None) -> None:
    tmp = dst.with_suffix(dst.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "omni-agent-bench"})
    h = hashlib.sha256()
    with urllib.request.urlopen(req, timeout=600) as r, open(tmp, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        for b in iter(lambda: r.read(CHUNK), b""):
            f.write(b)
            h.update(b)
            done += len(b)
            if total:
                print(f"\r{done / 2**20:.0f} / {total / 2**20:.0f} MB", end="", file=sys.stderr, flush=True)
    print(file=sys.stderr)
    if expect and expect.get("sha256") and h.hexdigest() != expect["sha256"]:
        tmp.unlink()
        raise ValueError(f"archive checksum mismatch for {url}")
    tmp.replace(dst)


def fetch(bench_dir: str | Path, manifest: dict, url: str | None = None, archive: str | Path | None = None,
          cache_dir: str | Path | None = None, force: bool = False, tasks: set[str] | None = None) -> dict:
    """Download (or use a local) archive and unpack the files listed in the manifest into the task directories.

    Every member is checked against the manifest's sha256 before it is moved into place; members that are not
    in the manifest are ignored. Files that are already present and correct are kept unless ``force``.
    Returns the result of ``verify`` after unpacking.
    """
    bench_dir = Path(bench_dir)
    files = {n: r for n, r in manifest["files"].items() if not tasks or n.split("/", 1)[0] in tasks}
    if not force:
        pre = verify(bench_dir, {"files": files})
        files = {n: files[n] for n in pre["missing"] + pre["bad"]}
        if not files:
            return verify(bench_dir, manifest, tasks)
    if archive is None:
        url = url or os.environ.get("OMNI_BENCH_DATA_URL") or DEFAULT_URL
        cache = Path(cache_dir or Path(os.environ.get("OMNI_AGENT_CACHE", "~/.cache/omni-agent")).expanduser() / "bench")
        cache.mkdir(parents=True, exist_ok=True)
        archive = cache / (manifest.get("archive", {}).get("file") or ARCHIVE_NAME)
        if not archive.is_file() or (manifest.get("archive", {}).get("sha256")
                                     and sha256_file(archive) != manifest["archive"]["sha256"]):
            print(f"downloading {url}", file=sys.stderr)
            try:
                _download(url, archive, manifest.get("archive"))
            except OSError as e:
                raise OSError(f"could not download the inputs archive from {url} ({e}); "
                              "pass --url or --archive, or set OMNI_BENCH_DATA_URL") from e
    root = bench_dir / "tasks"
    with tarfile.open(archive, "r:*") as tf:
        for m in tf:
            if m.name not in files or not m.isfile():
                continue
            rec = files[m.name]
            dst = root / m.name
            if not (root / m.name.split("/", 1)[0]).is_dir():
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=dst.parent, prefix=".part-")
            h = hashlib.sha256()
            with os.fdopen(fd, "wb") as out, tf.extractfile(m) as src:
                for b in iter(lambda: src.read(CHUNK), b""):
                    out.write(b)
                    h.update(b)
            if h.hexdigest() != rec["sha256"]:
                os.unlink(tmp)
                raise ValueError(f"checksum mismatch for {m.name}")
            os.replace(tmp, dst)
    return verify(bench_dir, manifest, tasks)


def pack(src_tasks: str | Path, out_dir: str | Path, task_ids: list[str], level: int = 6) -> dict:
    """Build the inputs archive from ``src_tasks/<task>/inputs`` (deterministic: sorted members, zero mtimes and
    owners) and return the manifest. Writes ``out_dir/<ARCHIVE_NAME>`` and ``out_dir/manifest.json``."""
    src_tasks, out_dir = Path(src_tasks), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    files = {}
    for tid in sorted(task_ids):
        inp = src_tasks / tid / "inputs"
        if not inp.is_dir():
            raise FileNotFoundError(f"no inputs for task {tid} in {src_tasks}")
        for p in sorted(inp.rglob("*")):
            if p.is_symlink():
                raise ValueError(f"symlinks are not supported: {p}")
            if p.is_file():
                name = f"{tid}/inputs/{p.relative_to(inp).as_posix()}"
                _check_member_name(name)
                files[name] = {"sha256": sha256_file(p), "size": p.stat().st_size}
    arc = out_dir / ARCHIVE_NAME
    tmp = arc.with_suffix(".part")
    with open(tmp, "wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, compresslevel=level, mtime=0) as gz, \
            tarfile.open(fileobj=gz, mode="w", format=tarfile.PAX_FORMAT) as tf:
        dirs = set()
        for name in files:
            parts = PurePosixPath(name).parts
            for i in range(1, len(parts)):
                d = "/".join(parts[:i])
                if d not in dirs:
                    dirs.add(d)
                    tf.addfile(_info(d, tarfile.DIRTYPE, 0o755))
            ti = _info(name, tarfile.REGTYPE, 0o644, files[name]["size"])
            with open(src_tasks / name, "rb") as f:
                tf.addfile(ti, f)
    tmp.replace(arc)
    manifest = {"name": "OmniSense-Bench", "version": "1",
                "archive": {"file": ARCHIVE_NAME, "sha256": sha256_file(arc), "size": arc.stat().st_size},
                "n_files": len(files), "total_size": sum(r["size"] for r in files.values()), "files": files}
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    return manifest


def _info(name: str, typ: bytes, mode: int, size: int = 0) -> tarfile.TarInfo:
    ti = tarfile.TarInfo(name)
    ti.type, ti.mode, ti.size, ti.mtime = typ, mode, size, 0
    ti.uid = ti.gid = 0
    ti.uname = ti.gname = ""
    return ti


def write_manifest(manifest: dict, path: str | Path) -> None:
    Path(path).write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")

