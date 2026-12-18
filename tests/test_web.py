"""omni-agent web: HTTP API, uploads, Sense open, multi-turn questions, stop, token and path checks (fake model)."""
import http.client
import json
import os
import threading
import time

import pytest

from omni_agent.web import WebApp, make_server
from tests.conftest import DATA
from tests.fake_llm import FakeLLM, FakeLLMPlugin, call, say

H = {"X-Omni-Agent": "1"}


class Client:
    def __init__(self, port, token=None, host="127.0.0.1"):
        self.port, self.token, self.host = port, token, host

    def req(self, method, path, body=None, headers=None, raw=False):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        h = {"Host": f"{self.host}:{self.port}", **(headers or {})}
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        if isinstance(body, dict):
            body = json.dumps(body).encode()
            h["Content-Type"] = "application/json"
        c.request(method, path, body=body, headers=h)
        r = c.getresponse()
        data = r.read()
        c.close()
        if raw:
            return r, data
        return r.status, (json.loads(data) if data and r.getheader("Content-Type", "").startswith("application/json") else data)

    def get(self, path, **kw):
        return self.req("GET", path, **kw)

    def post(self, path, body=None, headers=H):
        return self.req("POST", path, body if body is not None else {}, headers)

    def put_file(self, cid, name, data):
        return self.req("PUT", f"/api/conversations/{cid}/files?name={name}", data,
                        {**H, "Content-Type": "application/octet-stream"})


@pytest.fixture
def server(tmp_path):
    started = []

    def start(fake=None, token=None, host="127.0.0.1", **kw):
        plugins = {"llm": FakeLLMPlugin(fake)} if fake is not None else None
        app = WebApp(runs_dir=tmp_path / "runs", token=token, plugins=plugins, config_dir=tmp_path / "cfg",
                     overrides={"retry": {"base_s": 0}}, **kw)
        srv = make_server(app, host, 0)
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        started.append((srv, app))
        return app, srv.server_address[1]

    yield start
    for srv, app in started:
        srv.shutdown()
        srv.server_close()
        app.close()


def wait_done(cl, cid, timeout=60):
    t0 = time.time()
    while time.time() - t0 < timeout:
        st, d = cl.get(f"/api/conversations/{cid}")
        if not d["running"]:
            return d
        time.sleep(0.05)
    raise AssertionError("turn did not finish")


def test_page_state_and_static(server):
    _, port = server(FakeLLM([]))
    cl = Client(port)
    r, body = cl.get("/", raw=True)
    assert r.status == 200 and b"Omni-Agent" in body and "default-src 'self'" in r.getheader("Content-Security-Policy")
    st, js = cl.get("/static/app.js")
    assert st == 200 and b"I18N" in js
    st, d = cl.get("/api/state")
    assert st == 200 and d["presets"] == ["tools", "sense", "omni"] and "api_key" not in d["settings"]
    assert cl.get("/static/../server.py")[0] == 404


def test_upload_ask_follow_up_and_events(server):
    fake = FakeLLM([call(("c1", "read_text", {"path": "inputs/sensor.csv", "max_lines": 2})), say("**1201** lines"),
                    say("three columns")])
    app, port = server(fake)
    cl = Client(port)
    st, c = cl.post("/api/conversations")
    assert st == 201
    cid = c["id"]
    st, d = cl.put_file(cid, "sensor.csv", (DATA / "sensor.csv").read_bytes())
    assert st == 201 and d["files"] == [{"name": "sensor.csv", "size": (DATA / "sensor.csv").stat().st_size,
                                         "state": "pending"}]
    st, d = cl.post(f"/api/conversations/{cid}/ask", {"question": "How many lines?", "preset": "tools"})
    assert st == 202 and d["running"]
    d = wait_done(cl, cid)
    assert d["turns"][0]["status"] == "ok" and d["turns"][0]["answer"] == "**1201** lines"
    assert d["preset"] == "tools" and [f["state"] for f in d["files"]] == ["ready"]
    assert not (app.runs_dir / cid / ".uploads" / "sensor.csv").exists()
    st, ev = cl.get(f"/api/conversations/{cid}/events?after=0")
    types = [e["type"] for e in ev["events"]]
    assert types[0] == "user" and "tool_result" in types and types[-1] == "final"
    tr = next(e for e in ev["events"] if e["type"] == "tool_result")
    assert tr["name"] == "read_text" and tr["ok"]
    last = ev["events"][-1]["seq"]
    st, d = cl.post(f"/api/conversations/{cid}/ask", {"question": "And columns?"})
    d = wait_done(cl, cid)
    assert d["turns"][1]["answer"] == "three columns" and d["turns"][1]["k"] == 1
    assert any(m["role"] == "assistant" and m["content"] == "**1201** lines" for m in fake.seen[-1][0])
    st, ev2 = cl.get(f"/api/conversations/{cid}/events?after={last}")
    assert ev2["events"][0]["type"] == "user" and ev2["events"][0]["question"] == "And columns?"
    meta = json.loads((app.runs_dir / cid / "web.json").read_text())
    assert meta["title"] == "How many lines?" and len(meta["turns"]) == 2
    st, lst = cl.get("/api/conversations")
    assert lst["conversations"][0]["id"] == cid and lst["conversations"][0]["turns"] == 2


def test_images_written_by_code_are_listed(server):
    code = ("import shutil\nopen('plot.png', 'wb').write(b'\\x89PNG' + bytes(64))\n"
            "shutil.copy('plot.png', 'copy.png')\nopen('notes.txt', 'w').write('x')")
    fake = FakeLLM([call(("c1", "run_python", {"code": code})), say("done")])
    _, port = server(fake)
    cl = Client(port)
    cid = cl.post("/api/conversations")[1]["id"]
    cl.post(f"/api/conversations/{cid}/ask", {"question": "plot", "preset": "tools"})
    d = wait_done(cl, cid)
    written = d["turns"][0]["written"]
    assert len(written) == 1 and written[0] in (f"/files/{cid}/work/plot.png", f"/files/{cid}/work/copy.png")
    assert cl.get(written[0])[0] == 200


def test_open_without_model(server):
    pytest.importorskip("librosa")
    _, port = server(FakeLLM([]))
    cl = Client(port)
    cid = cl.post("/api/conversations")[1]["id"]
    cl.put_file(cid, "tones.wav", (DATA / "tones.wav").read_bytes())
    st, d = cl.post(f"/api/conversations/{cid}/open")
    assert st == 200
    o = d["opened"][0]
    assert o["name"] == "tones.wav" and "wav" in o["text"].lower() and o["images"]
    r, img = cl.get(o["images"][0], raw=True)
    assert r.status == 200 and r.getheader("Content-Type") == "image/png" and img[:4] == b"\x89PNG"
    assert "sandbox" in r.getheader("Content-Security-Policy")


def test_examples_and_copy_from(server):
    _, port = server(FakeLLM([]))
    cl = Client(port)
    st, d = cl.post("/api/conversations", {"examples": ["sensor.csv"]})
    assert st == 201 and d["files"][0]["name"] == "sensor.csv"
    assert cl.post("/api/conversations", {"examples": ["../pyproject.toml"]})[0] == 400


def test_path_checks(server, tmp_path):
    app, port = server(FakeLLM([]))
    cl = Client(port)
    cid = cl.post("/api/conversations")[1]["id"]
    for bad in ["../x.csv", "/etc/passwd", ".hidden", "a/../../b", "a\\b"]:
        st, _ = cl.put_file(cid, bad, b"1")
        assert st == 400, bad
    st, d = cl.put_file(cid, "series/IM0001.dcm", b"abc")
    assert st == 201 and d["files"][0]["name"] == "series/IM0001.dcm"
    outside = tmp_path / "secret.txt"
    outside.write_text("secret")
    os.symlink(outside, app.runs_dir / cid / "link.txt")
    assert cl.get(f"/files/{cid}/link.txt")[0] == 403
    assert cl.get(f"/files/{cid}/../../secret.txt")[0] in (403, 404)
    assert cl.get(f"/files/{cid}/%2e%2e/%2e%2e/secret.txt")[0] == 403
    assert cl.get("/files/nope/web.json")[0] == 404
    r, body = cl.get(f"/files/{cid}/web.json", raw=True)
    assert r.status == 200 and r.getheader("Content-Type").startswith("text/plain")


def test_write_requests_need_header_and_loopback_host(server):
    _, port = server(FakeLLM([]))
    cl = Client(port)
    assert cl.req("POST", "/api/conversations", {}, {})[0] == 403
    assert Client(port, host="evil.example").get("/api/state")[0] == 403


def test_token(server):
    _, port = server(FakeLLM([]), token="s3cret-token")
    assert Client(port).get("/api/state")[0] == 401
    r, body = Client(port).get("/", raw=True)
    assert r.status == 401 and b"token" in body
    assert Client(port, token="wrong").get("/api/state")[0] == 401
    assert Client(port, token="s3cret-token").get("/api/state")[0] == 200
    r, _ = Client(port).get("/?token=s3cret-token", raw=True)
    assert r.status == 303 and "omni_agent_token=s3cret-token" in r.getheader("Set-Cookie")
    st, _ = Client(port).get("/api/state", headers={"Cookie": "omni_agent_token=s3cret-token"})
    assert st == 200


def test_non_loopback_host_gets_a_token(tmp_path):
    app = WebApp(runs_dir=tmp_path / "runs", config_dir=tmp_path / "cfg")
    srv = make_server(app, "0.0.0.0", 0)
    try:
        assert app.token and len(app.token) >= 20
    finally:
        srv.server_close()


def test_busy_and_stop(server):
    gate = threading.Event()

    def slow(messages, tools):
        gate.wait(10)
        return call(("c1", "list_files", {}))

    fake = FakeLLM([slow, say("never")])
    _, port = server(fake)
    cl = Client(port)
    cid = cl.post("/api/conversations")[1]["id"]
    assert cl.post(f"/api/conversations/{cid}/ask", {"question": "q1", "preset": "tools"})[0] == 202
    time.sleep(0.2)
    assert cl.post(f"/api/conversations/{cid}/ask", {"question": "q2"})[0] == 409
    cl.post(f"/api/conversations/{cid}/stop")
    gate.set()
    d = wait_done(cl, cid)
    assert d["turns"][0]["status"] == "stopped" and len(fake.script) == 1


def test_settings_keep_the_key_on_the_server(server, tmp_path):
    _, port = server(FakeLLM([]))
    cl = Client(port)
    st, d = cl.post("/api/settings", {"api_key": "sk-test-0123456789abcdef", "model": "gpt-5.4-mini", "remember": True})
    assert st == 200 and "0123456789abcdef" not in json.dumps(d)
    assert d["settings"]["key"] == {"source": "settings", "hint": "...cdef"} and d["settings"]["model"] == "gpt-5.4-mini"
    f = tmp_path / "cfg" / "web.json"
    assert f.is_file() and (f.stat().st_mode & 0o777) == 0o600
    assert cl.post("/api/settings", {"provider": "nope"})[0] == 400
    assert cl.post("/api/settings", {"base_url": "file:///etc"})[0] == 400
    st, d = cl.post("/api/settings", {"remember": False, "clear_key": True})
    assert not f.exists() and d["settings"]["key"]["source"] in ("environment", "missing")


def test_missing_key_is_reported(server, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    app, port = server(None)
    cl = Client(port)
    cid = cl.post("/api/conversations")[1]["id"]
    cl.put_file(cid, "sensor.csv", (DATA / "sensor.csv").read_bytes())
    cl.post(f"/api/conversations/{cid}/ask", {"question": "q", "preset": "tools"})
    d = wait_done(cl, cid)
    assert d["turns"][0]["status"] == "error" and "API key" in d["turns"][0]["error"]
    assert [f["state"] for f in d["files"]] == ["pending"] and not (app.runs_dir / cid / "inputs").exists()


def test_past_conversations_are_read_only(server, tmp_path):
    fake = FakeLLM([say("done")])
    app, port = server(fake)
    cl = Client(port)
    cid = cl.post("/api/conversations")[1]["id"]
    cl.post(f"/api/conversations/{cid}/ask", {"question": "hello", "preset": "tools"})
    wait_done(cl, cid)
    _, port2 = server(FakeLLM([]))
    cl2 = Client(port2)
    st, d = cl2.get(f"/api/conversations/{cid}")
    assert st == 200 and d["readonly"] and d["turns"][0]["answer"] == "done"
    st, ev = cl2.get(f"/api/conversations/{cid}/events?after=0")
    assert ev["events"][-1]["type"] == "final"
    assert cl2.post(f"/api/conversations/{cid}/ask", {"question": "again"})[0] == 409
    st, d2 = cl2.post("/api/conversations", {"copy_from": cid})
    assert st == 201 and not d2["readonly"]
