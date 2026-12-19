import csv
import json
import re
import tarfile
import unicodedata
from pathlib import Path

import pytest

from omni_agent.bench import data, report
from omni_agent.bench.cli import add_parser  # noqa: F401  (import check)
from omni_agent.bench.runner import native_content, paper_aux_model, run_tag
from omni_agent.bench.score import extract_entries, extract_messages, item_rows, score_item, within, write_csv
from omni_agent.bench.tasks import list_tasks, load_truth
from omni_agent.bench.texts import EXTRACT
from omni_agent.cli import main

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "bench"
CJK = re.compile(r"[\u3000-\u303f\u3400-\u9fff\uf900-\ufaff\uff00-\uffef]")


# ----------------------------------------------------------------------------- shipped task specs

def test_task_specs_are_complete_and_english():
    tasks = list_tasks(BENCH)
    assert len(tasks) == 238
    assert len(list_tasks(BENCH, split="test")) == 150 and len(list_tasks(BENCH, split="dev")) == 88
    for t in tasks:
        for f in ("question.zh.md", "question.en.md", "truth.json"):
            assert (t.dir / f).is_file(), (t.id, f)
        raw = (t.dir / "truth.json").read_text(encoding="utf-8")
        assert not CJK.search(raw), t.id
        assert not CJK.search(t.question("en")), t.id
        tr = json.loads(raw)
        assert tr["split"] in ("dev", "test") and tr["part"] in ("synthetic", "real", "hard")
        assert not {"set", "p1_path", "p1_set", "build", "build_params", "input_md5"} & set(tr)
        assert re.findall(r"\((\d+)\)", unicodedata.normalize("NFKC", t.question("zh"))) == \
            re.findall(r"\((\d+)\)", t.question("en")), t.id
        for it in tr["items"]:
            assert it["layer"] in ("S", "M") and it["sub"][0] == it["layer"] and it["difficulty"]
            if it.get("choices") and it["type"] == "label":
                vals = it["value"] if isinstance(it["value"], list) else [it["value"]]
                assert all(v in it["choices"] for v in vals), (t.id, it["key"])


def test_zh_labels_overlay():
    en, zh = load_truth(BENCH / "tasks" / "R104", "en"), load_truth(BENCH / "tasks" / "R104", "zh")
    ie, iz = ({i["key"]: i for i in x["items"]} for x in (en, zh))
    assert ie["vehicle_type"]["value"] == "ambulance" and ie["vehicle_type"]["value"] in ie["vehicle_type"]["choices"]
    assert CJK.search(iz["vehicle_type"]["value"]) and iz["vehicle_type"]["value"] in iz["vehicle_type"]["choices"]
    assert iz["vehicle_type"]["choices"].index(iz["vehicle_type"]["value"]) == \
        ie["vehicle_type"]["choices"].index(ie["vehicle_type"]["value"])
    assert ie["siren_mode"]["value"] == iz["siren_mode"]["value"] == "yelp"
    for t in list_tasks(BENCH):
        f = t.dir / "labels.zh.json"
        if f.is_file():
            keys = {i["key"]: i for i in load_truth(t.dir, "en")["items"]}
            for k, v in json.loads(f.read_text(encoding="utf-8")).items():
                assert len(v["choices"]) == len(keys[k]["choices"]), (t.id, k)


def test_manifest_covers_all_tasks():
    m = data.load_manifest(BENCH / "manifest.json")
    assert {n.split("/")[0] for n in m["files"]} == {t.id for t in list_tasks(BENCH)}
    assert m["n_files"] == len(m["files"]) and m["archive"]["sha256"]


# ----------------------------------------------------------------------------- data: pack, verify, fetch

def _toy_tasks(root: Path) -> Path:
    for tid, files in {"T01": {"a.csv": b"x,y\n1,2\n", "sub/b.bin": b"\x00\x01\x02"}, "T02": {"c.txt": b"hello"}}.items():
        for rel, b in files.items():
            p = root / tid / "inputs" / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b)
    return root


def test_pack_is_deterministic_and_fetch_verifies(tmp_path):
    src = _toy_tasks(tmp_path / "src")
    m1 = data.pack(src, tmp_path / "out1", ["T01", "T02"])
    m2 = data.pack(src, tmp_path / "out2", ["T01", "T02"])
    assert m1["archive"]["sha256"] == m2["archive"]["sha256"]
    assert set(m1["files"]) == {"T01/inputs/a.csv", "T01/inputs/sub/b.bin", "T02/inputs/c.txt"}
    bench = tmp_path / "bench"
    for tid in ("T01", "T02"):
        (bench / "tasks" / tid).mkdir(parents=True)
    r = data.verify(bench, m1)
    assert len(r["missing"]) == 3
    arc = tmp_path / "out1" / data.ARCHIVE_NAME
    r = data.fetch(bench, m1, archive=arc)
    assert len(r["ok"]) == 3 and not r["missing"] and not r["bad"]
    (bench / "tasks" / "T02" / "inputs" / "c.txt").write_bytes(b"tampered")
    assert data.verify(bench, m1)["bad"] == ["T02/inputs/c.txt"]
    assert data.verify(bench, m1, quick=True)["bad"] == ["T02/inputs/c.txt"]
    r = data.fetch(bench, m1, archive=arc)
    assert not r["bad"] and (bench / "tasks" / "T02" / "inputs" / "c.txt").read_bytes() == b"hello"


def test_fetch_rejects_wrong_checksum_and_ignores_extra_members(tmp_path):
    src = _toy_tasks(tmp_path / "src")
    m = data.pack(src, tmp_path / "out", ["T01", "T02"])
    bench = tmp_path / "bench"
    for tid in ("T01", "T02"):
        (bench / "tasks" / tid).mkdir(parents=True)
    evil = tmp_path / "evil.tar"
    with tarfile.open(evil, "w") as tf:
        for name, payload in (("../escape.txt", b"no"), ("T02/inputs/c.txt", b"wrong")):
            p = tmp_path / "payload"
            p.write_bytes(payload)
            tf.add(p, arcname=name)
    with pytest.raises(ValueError, match="checksum"):
        data.fetch(bench, m, archive=evil)
    assert not (tmp_path / "escape.txt").exists() and not (bench / "escape.txt").exists()
    with pytest.raises(ValueError):
        data.load_manifest(_write(tmp_path / "m.json", {"files": {"../x": {"sha256": "", "size": 0}}}))


def _write(p: Path, obj) -> Path:
    p.write_text(json.dumps(obj))
    return p


# ----------------------------------------------------------------------------- comparison and tolerances

@pytest.mark.parametrize("v,ref,tol,typ,ok", [
    (10, 10.0, "abs 0", "numeric", True),
    ("10.4 Hz", 10.0, "abs 0.5", "numeric", True),
    (10.6, 10.0, "abs 0.5", "numeric", False),
    (104, 100, "rel 0.05", "numeric", True),
    (106, 100, "rel 0.05", "numeric", False),
    ("1,234", 1234, "abs 0", "numeric", True),
    ([1, 2.05], [1, 2], "abs 0.1", "numeric", True),
    ("[1, 2]", [1, 2], "abs 0", "numeric", True),
    ([1], [1, 2], "abs 0", "numeric", False),
    ("12:00:30", "12:00:00", "abs 60 s", "time", True),
    ("12:02:00", "12:00:00", "abs 1 min", "time", False),
    ("2024-01-01T00:00:30Z", "2024-01-01T00:00:00Z", "abs 30", "time", True),
    ("2024-01-01T00:00:30", "2024-01-01T00:00:00+00:00", "abs 30", "time", True),
    ("2024-01-02", "2024-01-01", "abs 1 d", "time", True),
    (12.5, 12.0, "abs 1", "time", True),
])
def test_within(v, ref, tol, typ, ok):
    assert within(v, ref, tol, typ) is ok


def test_score_item_rules():
    num = {"type": "numeric", "value": 50, "tol": "abs 1"}
    assert score_item(num, {"value": 50.5, "definitive": True}) == 1.0
    assert score_item(num, {"value": 50.5, "definitive": False}) == 0.0
    cond = {**num, "accept_conditional": True}
    assert score_item(cond, {"value": None, "definitive": False, "conditional_values": [100, 49.5]}) == 1.0
    assert score_item(num, {"value": "not a number", "definitive": True}) == 0.0
    assert score_item({"type": "insufficient", "value": None}, {"definitive": False}) == 1.0
    assert score_item({"type": "insufficient", "value": None}, {"definitive": True, "value": 3}) == 0.0
    assert score_item({"type": "insufficient", "value": None}, {}) == 0.0
    lab = {"type": "label", "value": "Ambulance", "choices": ["Ambulance", "Bus"]}
    assert score_item(lab, {"value": " ambulance "}) == 1.0 and score_item(lab, {"value": "Bus"}) == 0.0
    assert score_item({"type": "label", "value": True}, {"value": True}) == 1.0
    assert score_item({"type": "label", "value": True}, {"value": "true"}) == 1.0
    assert score_item({"type": "label", "value": False}, {"value": None}) == 0.0
    seq = {"type": "label", "value": ["a", "b c"]}
    assert score_item(seq, {"value": ["A", "b  c"]}) == 1.0 and score_item(seq, {"value": ["b c", "a"]}) == 0.0
    assert score_item({"type": "label", "value": "abc", "match": "contains"}, {"value": "x ABC y"}) == 1.0


def test_extract_entries_and_messages():
    truth = {"items": [
        {"key": "fs_hz", "type": "numeric", "value": 1},
        {"key": "side", "type": "label", "value": "left", "choices": ["left", "right"]},
        {"key": "order", "type": "label", "value": ["a", "b"], "choices": ["a", "b", "c"]},
        {"key": "name", "type": "label", "value": "x"},
        {"key": "flag", "type": "label", "value": True},
        {"key": "t0", "type": "time", "value": "12:00:00"},
        {"key": "day", "type": "time", "value": "2024-01-01"},
        {"key": "ts", "type": "time", "value": "2024-01-01T00:00:00Z"},
        {"key": "sec", "type": "time", "value": 3.5},
        {"key": "na", "type": "insufficient", "value": None},
    ]}
    e = {k["key"]: k for k in extract_entries(truth, "en")}
    assert e["fs_hz"]["kind"] == "number or conclusion" and "choices" not in e["fs_hz"]
    assert e["side"]["kind"] == "yes/no or choice" and e["side"]["choices"] == ["left", "right"]
    assert e["order"]["kind"].startswith("ordered list") and "choices" in e["order"]["kind"]
    assert e["name"]["kind"].startswith("text") and e["flag"]["kind"] == "yes/no or choice"
    assert [e[k]["format"] for k in ("t0", "day", "ts", "sec")] == \
        ["HH:MM:SS (time of day only, no date)", "date YYYY-MM-DD", "ISO 8601", "seconds"]
    assert list(e["side"]) == ["key", "kind", "choices"]
    msgs = extract_messages("Q?", truth, "A" * 30000, "en")
    assert msgs[0]["role"] == "system" and not any("value" in k for k in extract_entries(truth, "en"))
    assert msgs[1]["content"].startswith("## Question\nQ?\n## Entries\n") and msgs[1]["content"].endswith("A" * 20000)
    assert extract_messages("Q?", truth, "A", "zh")[1]["content"].startswith(EXTRACT("zh", "user").split("{")[0])


def _fake_run(runs: Path, task: str, tag: str, meta: dict, extract: dict) -> Path:
    d = runs / task / tag
    d.mkdir(parents=True)
    (d / "meta.json").write_text(json.dumps({"task": task, **meta}))
    (d / "answer.md").write_text("answer")
    (d / "extract.json").write_text(json.dumps(extract))
    return d


def test_item_rows_from_run_dirs(tmp_path):
    tasks = BENCH / "tasks"
    meta = {"preset": "omni", "model": "m", "run": 1, "status": "ok", "tokens_in": 10, "tokens_out": 1, "lang": "zh"}
    zh = load_truth(tasks / "R104", "zh")
    vals = {i["key"]: {"value": i["value"], "definitive": True} for i in zh["items"]}
    d = _fake_run(tmp_path, "R104", "t1", meta, {"items": vals})
    (d / "replicas.json").write_text(json.dumps([{"stats": {"tokens_in": 5, "tokens_out": 2}}] * 2))
    rows = item_rows(d, tasks)
    assert [r["score"] for r in rows] == [1.0] * len(zh["items"])
    assert rows[0]["tok_in_all"] == 20 and rows[0]["n_agents"] == 3 and rows[0]["part"] == "real"
    en_vals = {k: {**v, "definitive": True} for k, v in vals.items()}
    d2 = _fake_run(tmp_path, "R104", "t2", {**meta, "lang": "en"}, {"items": en_vals})
    en_scores = {r["key"]: r["score"] for r in item_rows(d2, tasks)}
    assert en_scores["vehicle_type"] == 0.0 and en_scores["siren_mode"] == 1.0
    assert item_rows(_fake_run(tmp_path, "R104", "t3", {**meta, "status": "infra_fail"}, {"items": vals}), tasks) == []
    assert item_rows(_fake_run(tmp_path, "R104", "t4", meta, {"error": "x"}), tasks) == []


# ----------------------------------------------------------------------------- aggregation

def _rows():
    rows = []

    def add(task, run, key, layer, sub, score, definitive=1, preset="omni", model="m", part="real"):
        rows.append({"task": task, "run": str(run), "key": key, "layer": layer, "sub": sub, "score": float(score),
                     "definitive": definitive, "preset": preset, "model": model, "lang": "zh", "split": "test",
                     "part": part, "status": "ok", "tok_in_all": "1000"})
    for run, (s1, s3, m1) in enumerate([(1, 1, 1), (1, 0, 0)], start=1):
        add("T1", run, "a", "S", "S1", s1)
        add("T1", run, "b", "S", "S3", s3)
        add("T1", run, "c", "M", "M1", m1)
    add("T2", 1, "a", "S", "S1", 0)
    add("T2", 1, "b", "S", "S1", 1)
    add("T2", 1, "c", "M", "M2", 1, definitive=0)
    add("T2", 1, "d", "M", "M4", 1, definitive=0)
    return rows


def test_empty_answer_scores_zero_and_bad_replies_are_retried(tmp_path):
    from types import SimpleNamespace as NS

    from omni_agent.bench import score as S
    tasks = tmp_path / "tasks"
    (tasks / "T1").mkdir(parents=True)
    items = [{"key": "a", "type": "numeric", "value": 3, "layer": "S"}, {"key": "b", "type": "insufficient", "layer": "M"}]
    (tasks / "T1" / "truth.json").write_text(json.dumps({"items": items}))
    (tasks / "T1" / "question.zh.md").write_text("Q")
    (tasks / "T1" / "question.en.md").write_text("Q")
    replies = ['{"error": "file_not_found"}', '{"items": {"a": {"value": 3, "definitive": true}, "b": {"definitive": false}}}']
    calls = []

    def create(**kw):
        calls.append(kw)
        return NS(choices=[NS(message=NS(content=replies[len(calls) - 1]))])

    client = NS(chat=NS(completions=NS(create=create)))
    for r, answer in ((1, " \n"), (2, "a = 3; b cannot be determined")):
        d = tmp_path / "runs" / "T1" / f"omni_en_m_r{r}"
        d.mkdir(parents=True)
        (d / "meta.json").write_text(json.dumps({"task": "T1", "preset": "omni", "model": "m", "lang": "en", "run": r, "status": "ok"}))
        (d / "answer.md").write_text(answer)
    assert S.extract_all(tmp_path / "runs", tasks, client=client, parallel=1, log=lambda *_: None) == 1 and len(calls) == 2
    rows = S.score_runs(tmp_path / "runs", tasks)
    assert {(r["run"], r["key"]): r["score"] for r in rows} == {(1, "a"): 0.0, (1, "b"): 0.0, (2, "a"): 1.0, (2, "b"): 1.0}


def test_summary_metrics():
    s = report.summary(_rows())
    assert s["support"] == pytest.approx(1.0)
    assert s["perception"] == pytest.approx((0.75 + 0.5) / 2)
    assert s["S1"] == pytest.approx((1.0 + 0.5) / 2) and s["S3"] == pytest.approx(0.5)
    assert s["answer"] == pytest.approx((0.5 + 1.0) / 2)
    assert s["answer|S all correct"] == pytest.approx(1.0) and s["answer|S with errors"] == pytest.approx(0.5)
    assert s["m4"] == pytest.approx(1.0) and s["n_tasks"] == 2
    assert s["over_reservation"] == pytest.approx(1 / 3)


def test_table_and_cli_report(tmp_path, capsys):
    rows = _rows() + [{**r, "preset": "tools", "score": 0.0} for r in _rows()]
    md = report.table(rows)
    assert "| C omni | m | 2 | 1.00 [1.00, 1.00] | 0.62 [" in md
    assert "| C omni − A2 tools | m |" in md and "## Run status" in md
    p = tmp_path / "items.csv"
    with open(p, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    assert main(["bench", "report", str(p), "--summary", "--by", "part"]) == 0
    assert "## part=real" in capsys.readouterr().out


def test_research_preset_names_are_mapped(tmp_path):
    p = tmp_path / "r.csv"
    rows = [{**r, "preset": "omni_v11", "set": "p2_r1", "part": ""} for r in _rows()]
    write_csv([{k: r.get(k) for k in r if k != "set"} for r in rows], p)
    got = report.read_rows([p])
    assert {r["preset"] for r in got} == {"omni"}


# ----------------------------------------------------------------------------- runners

def test_native_content(tmp_path):
    from PIL import Image
    inp = tmp_path / "T" / "inputs"
    inp.mkdir(parents=True)
    (inp / "a.csv").write_text("x\n" * 10)
    Image.new("RGB", (4, 4)).save(inp / "b.png")
    (inp / "c.bin").write_bytes(b"\x00" * 10)
    parts, listing = native_content(tmp_path / "T", "Q?", "en")
    assert listing == [("a.csv", "text"), ("b.png", "image"), ("c.bin", "unsupported")]
    assert parts[2]["type"] == "image_url" and parts[-1]["text"] == "## Question\nQ?"
    assert parts[0]["text"].startswith("Attachment a.csv (text, 20 bytes):\n```\nx\n")
    parts, listing = native_content(tmp_path / "T", "Q?", "en", shrink=1_000_000)
    assert listing[0] == ("a.csv", "unsupported")


def test_runner_helpers():
    assert paper_aux_model("gpt-5.4-mini") == "gpt-5.5" and paper_aux_model("gpt-5.5") is None
    assert run_tag("omni", "zh", "gpt-5.5", 2) == "omni_zh_gpt-5.5_r2"


def test_runs_shared_by_processes_over_one_output_dir(tmp_path, monkeypatch):
    import json as _json
    import threading
    import time as _time

    from omni_agent.bench import runner as R
    from omni_agent.bench.tasks import Task

    tasks = []
    for k in range(6):
        d = tmp_path / "tasks" / f"T{k}"
        (d / "inputs").mkdir(parents=True)
        (d / "inputs" / "a.txt").write_text("x")
        tasks.append(Task(f"T{k}", d))
    calls, mu = [], threading.Lock()

    def fake(task, preset, model, i, out, lang="zh", **kw):
        with mu:
            calls.append((task.id, i))
        _time.sleep(0.05)
        dst = out / task.id / run_tag(preset, lang, model, i)
        dst.mkdir(parents=True, exist_ok=True)
        meta = {"task": task.id, "run": i, "status": "ok"}
        (dst / "meta.json").write_text(_json.dumps(meta))
        return meta

    monkeypatch.setattr(R, "run_agent_task", fake)
    out = tmp_path / "out"
    results = []
    threads = [threading.Thread(target=lambda: results.append(R.run_all(tasks, "omni", "m", 2, out, parallel=3,
                                                                       log=lambda *_: None))) for _ in range(3)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    assert sorted(calls) == sorted({(t.id, i) for t in tasks for i in (1, 2)})
    assert sum(len(r) for r in results) == 12 and not list(out.rglob(".*.lock"))


def test_claim_takes_over_stale_lock(tmp_path):
    import socket

    from omni_agent.bench.runner import claim
    dst = tmp_path / "T1" / "omni_zh_m_r1"
    lock = claim(dst)
    assert lock is not None and claim(dst) is None
    lock.write_text(f"{socket.gethostname()} 999999999")
    assert claim(dst) == lock


def test_cli_list(capsys):
    assert main(["bench", "list", "--split", "dev", "--part", "hard"]) == 0
    out = capsys.readouterr().out.strip().splitlines()
    assert len(out) == 16 and all(" dev " in ln and " hard " in ln for ln in out)
