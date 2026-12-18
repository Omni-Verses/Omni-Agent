"""LLM backend: any OpenAI-compatible endpoint (Chat Completions or Responses API).

It converts internal messages to the wire format (local image paths become data URLs), sends one request
and parses the reply into ``LLMResponse``. Failures are raised as ``LLMError`` with a ``kind``; retrying is
the job of the ``retry`` plugin.
"""
from __future__ import annotations

import base64
import copy
import io
import json
import os
import time
from pathlib import Path

from ..i18n import Text
from ..kernel.kernel import Plugin
from ..types import LLMResponse, ToolCall, Usage

PROVIDERS = {
    "openai": {"base_url": None, "key_env": "OPENAI_API_KEY", "base_url_env": "OPENAI_BASE_URL"},
    "deepseek": {"base_url": "https://api.deepseek.com/v1", "key_env": "DEEPSEEK_API_KEY"},
    "dashscope": {"base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1", "key_env": "DASHSCOPE_API_KEY"},
    "openrouter": {"base_url": "https://openrouter.ai/api/v1", "key_env": "OPENROUTER_API_KEY"},
}
RESPONSES_PREFIXES = ("gpt-6", "gpt-5.6")
_QUOTA_MARKERS = ("quota", "insufficient")
_CONTEXT_MARKERS = ("maximum context length", "context length", "context_length_exceeded", "prompt is too long",
                    "input is too long", "too many tokens")
_QUOTA_MARKERS_ZH = ("\u4f59\u989d", "\u989d\u5ea6")  # "balance", "quota" in Chinese error messages

T = Text({
    "en": {
        "unreadable": "[Image could not be read or is not a valid image: {path}]",
        "over_budget": "[Earlier image omitted to limit the request size: {path}; view it again if needed]",
    },
    "zh": {
        "unreadable": "[图片无法读取或不是有效图像：{path}]",
        "over_budget": "[较早的图片已省略以控制请求大小：{path}，需要时请重新查看]",
    },
})


class LLMError(Exception):
    """``kind`` decides handling: rate_limit / server / timeout / network are retryable; quota, auth,
    bad_request and other abort the turn (recorded as an infrastructure failure); context (the request is
    longer than the model's context window) ends the turn with status ``context_limit``."""

    def __init__(self, kind: str, message: str, status: int | None = None):
        super().__init__(f"[{kind}] {message}")
        self.kind, self.message, self.status = kind, message, status

    @property
    def retryable(self) -> bool:
        return self.kind in ("rate_limit", "server", "timeout", "network")


def load_dotenv(path: str | Path) -> bool:
    """Load KEY=VALUE lines into ``os.environ`` without overriding existing variables."""
    p = Path(path)
    if not p.is_file():
        return False
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("export "):
            line = line[7:].strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    return True


def resolve_api(api: str, model: str) -> str:
    if api == "auto":
        return "responses" if model.startswith(RESPONSES_PREFIXES) else "chat"
    if api not in ("chat", "responses"):
        raise ValueError(f"llm.api must be chat, responses or auto, got {api!r}")
    return api


_API_FORMATS = {"PNG": "image/png", "JPEG": "image/jpeg", "GIF": "image/gif", "WEBP": "image/webp"}


def _image_to_data_url(path: str) -> str | None:
    """Encode by the image's real format; re-encode formats the API rejects (TIFF, BMP, 16-bit, ...) as PNG,
    and large images as JPEG. Returns None if the file is not a readable image."""
    try:
        from PIL import Image
        raw = Path(path).read_bytes()
        im = Image.open(io.BytesIO(raw))
        fmt = (im.format or "").upper()
        ok_mode = im.mode in ("RGB", "RGBA", "L", "LA", "P")
        if fmt in _API_FORMATS and ok_mode and len(raw) <= 1.5 * 2 ** 20 and max(im.size) <= 8000:
            return f"data:{_API_FORMATS[fmt]};base64," + base64.b64encode(raw).decode()
        im.seek(0)
        if len(raw) > 1.5 * 2 ** 20 or max(im.size) > 4096:
            if max(im.size) > 4096:
                im.thumbnail((4096, 4096))
            rgb = im.convert("RGBA") if "A" in im.getbands() else im.convert("RGB") if im.mode != "L" else im
            if rgb.mode == "RGBA":
                bg = Image.new("RGB", rgb.size, (255, 255, 255))
                bg.paste(rgb, mask=rgb.split()[-1])
                rgb = bg
            buf = io.BytesIO()
            rgb.save(buf, format="JPEG", quality=90)
            return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
        if im.mode not in ("RGB", "RGBA", "L"):
            im = im.convert("RGBA" if "A" in im.getbands() else "RGB")
        if max(im.size) > 4096:
            im.thumbnail((4096, 4096))
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:  # noqa: BLE001
        return None


_IMG_BUDGET = 35 * 2 ** 20


def _to_wire(messages: list[dict], base_dir: Path, lang: str = "en", max_images: int = 0) -> list[dict]:
    """Replace internal ``image_path`` parts with ``image_url`` data URLs.

    Images are limited to 35 MB of data URLs per request (endpoints reject requests of about 50 MB) and, when
    ``max_images`` is set, to that many images (self-hosted servers cap images per prompt): counting from the
    newest image backwards, images beyond either limit are replaced by a short text placeholder, as are
    unreadable images.
    """
    urls, used, kept = {}, 0, 0
    for i in range(len(messages) - 1, -1, -1):
        c = messages[i].get("content")
        if not isinstance(c, list):
            continue
        for j in range(len(c) - 1, -1, -1):
            p = c[j]
            if p.get("type") != "image_path":
                continue
            url = _image_to_data_url(str(base_dir / p["path"]))
            if url is None:
                urls[(i, j)] = {"type": "text", "text": T(lang, "unreadable", path=p["path"])}
            elif used + len(url) > _IMG_BUDGET or (max_images and kept >= max_images):
                urls[(i, j)] = {"type": "text", "text": T(lang, "over_budget", path=p["path"])}
            else:
                used += len(url)
                kept += 1
                urls[(i, j)] = {"type": "image_url", "image_url": {"url": url}}
    out = []
    for i, m in enumerate(messages):
        c = m.get("content")
        if isinstance(c, list):
            m = {**m, "content": [urls.get((i, j), p) if p.get("type") == "image_path" else p for j, p in enumerate(c)]}
        out.append(m)
    return out


def _classify(e: Exception) -> LLMError:
    import openai
    status = getattr(e, "status_code", None)
    text = str(e)
    low = text.lower()
    if any(m in low for m in _QUOTA_MARKERS) or any(m in text for m in _QUOTA_MARKERS_ZH):
        return LLMError("quota", text, status)
    if isinstance(e, openai.RateLimitError):
        return LLMError("rate_limit", text, status)
    if isinstance(e, openai.APITimeoutError):
        return LLMError("timeout", text, status)
    if isinstance(e, openai.APIConnectionError):
        return LLMError("network", text, status)
    if isinstance(e, openai.AuthenticationError):
        return LLMError("auth", text, status)
    if isinstance(e, openai.BadRequestError):
        if any(m in low for m in _CONTEXT_MARKERS):
            return LLMError("context", text, status)
        return LLMError("bad_request", text, status)
    if status and status >= 500:
        return LLMError("server", text, status)
    return LLMError("other", text, status)


def _to_responses_input(msgs: list[dict]) -> list[dict]:
    """Chat messages -> stateless Responses API input items."""
    out = []
    for m in msgs:
        role, c = m["role"], m.get("content")
        if role == "tool":
            out.append({"type": "function_call_output", "call_id": m["tool_call_id"],
                        "output": c if isinstance(c, str) else json.dumps(c, ensure_ascii=False)})
            continue
        if role == "assistant":
            if c:
                out.append({"role": "assistant", "content": c})
            for tc in m.get("tool_calls") or []:
                out.append({"type": "function_call", "call_id": tc["id"], "name": tc["function"]["name"],
                            "arguments": tc["function"]["arguments"]})
            continue
        if isinstance(c, list):
            parts = []
            for p in c:
                if p.get("type") == "text":
                    parts.append({"type": "input_text", "text": p["text"]})
                elif p.get("type") == "image_url":
                    parts.append({"type": "input_image", "image_url": p["image_url"]["url"]})
            c = parts
        out.append({"role": role, "content": c})
    return out


def _parse_args(raw: str | None) -> dict:
    try:
        args = json.loads(raw or "{}")
        return args if isinstance(args, dict) else {"_raw": raw}
    except json.JSONDecodeError:
        return {"_raw": raw}


def parse_response(r) -> LLMResponse:
    """Chat Completions SDK object -> ``LLMResponse``."""
    if not r.choices:
        raise LLMError("other", "response has no choices")
    ch = r.choices[0]
    msg = ch.message
    calls = [ToolCall(id=c.id, name=c.function.name, args=_parse_args(c.function.arguments)) for c in msg.tool_calls or []]
    u = r.usage
    details = getattr(u, "prompt_tokens_details", None) if u else None
    usage = Usage(input=getattr(u, "prompt_tokens", 0) or 0,
                  cached=(getattr(details, "cached_tokens", 0) or 0) if details else 0,
                  output=getattr(u, "completion_tokens", 0) or 0)
    cfr = getattr(ch, "content_filter_results", None) or {}
    filtered = ch.finish_reason == "content_filter" or any(
        isinstance(v, dict) and v.get("filtered") for v in (cfr.values() if isinstance(cfr, dict) else []))
    return LLMResponse(text=msg.content or "", tool_calls=tuple(calls), usage=usage,
                       finish_reason=ch.finish_reason, raw_id=getattr(r, "id", None), filtered=filtered)


def parse_responses_output(r) -> LLMResponse:
    """Responses API SDK object -> ``LLMResponse``."""
    text, calls = [], []
    for o in r.output or []:
        if o.type == "message":
            text += [getattr(p, "text", "") for p in o.content or [] if getattr(p, "type", "") == "output_text"]
        elif o.type == "function_call":
            calls.append(ToolCall(id=o.call_id, name=o.name, args=_parse_args(o.arguments)))
    u = r.usage
    det = getattr(u, "input_tokens_details", None) if u else None
    usage = Usage(input=getattr(u, "input_tokens", 0) or 0, cached=(getattr(det, "cached_tokens", 0) or 0) if det else 0,
                  output=getattr(u, "output_tokens", 0) or 0)
    status = getattr(r, "status", None)
    fr = "tool_calls" if calls else ("length" if status == "incomplete" else "stop")
    return LLMResponse(text="".join(text), tool_calls=tuple(calls), usage=usage, finish_reason=fr,
                       raw_id=getattr(r, "id", None), filtered=False)


class OpenAIChat:
    """One configured model on one OpenAI-compatible endpoint. ``complete()`` returns ``(LLMResponse, ms)``."""

    def __init__(self, model: str, provider: str = "openai", base_url: str | None = None, api_key: str | None = None,
                 api_key_env: str | None = None, timeout_s: float = 300, base_dir: str | Path = ".",
                 extra_body: dict | None = None, api: str = "auto", reasoning_effort: str | None = None,
                 lang: str = "en", max_images: int = 0):
        import openai
        if provider not in PROVIDERS:
            raise ValueError(f"unknown provider {provider!r}; choose one of {sorted(PROVIDERS)} "
                             "or use provider openai with base_url")
        cfg = PROVIDERS[provider]
        key_env = api_key_env or cfg["key_env"]
        key = api_key or os.environ.get(key_env, "")
        if not key:
            raise LLMError("auth", f"no API key found: set {key_env} in the environment or in a .env file")
        url = base_url or (os.environ.get(cfg["base_url_env"]) if cfg.get("base_url_env") else None) or cfg["base_url"]
        self.model = model
        self.api_mode = api
        self.api = resolve_api(api, model)
        self.reasoning_effort = reasoning_effort or ("medium" if api == "auto" and self.api == "responses" else None)
        self.base_dir = Path(base_dir)
        self.extra_body = extra_body or {}
        self.lang = lang
        self.max_images = int(max_images or 0)
        self.settings = {"provider": provider, "base_url": base_url, "api_key": api_key, "api_key_env": api_key_env,
                         "timeout_s": timeout_s, "extra_body": dict(self.extra_body), "api": api, "model": model,
                         "reasoning_effort": reasoning_effort, "max_images": self.max_images}
        self.client = openai.OpenAI(base_url=url, api_key=key, timeout=timeout_s, max_retries=0)

    def with_model(self, model: str | None) -> OpenAIChat:
        """A copy that uses another model on the same endpoint (used for auxiliary calls)."""
        if not model or model == self.model:
            return self
        a = copy.copy(self)
        a.model = model
        a.api = resolve_api(self.api_mode if self.api_mode != "responses" else "auto", model)
        a.reasoning_effort = "medium" if a.api == "responses" else None
        a.settings = {**self.settings, "model": model, "reasoning_effort": None,
                      "api": self.api_mode if self.api_mode != "responses" else "auto"}
        return a

    def complete(self, messages: list[dict], tools: list[dict] | None = None) -> tuple[LLMResponse, int]:
        wire = _to_wire(messages, self.base_dir, self.lang, self.max_images)
        t0 = time.monotonic()
        try:
            if self.api == "responses":
                kwargs = {"model": self.model, "input": _to_responses_input(wire), "store": False}
                if tools:
                    kwargs["tools"] = [{"type": "function", "name": t["function"]["name"],
                                        "description": t["function"].get("description", ""),
                                        "parameters": t["function"]["parameters"]} for t in tools]
                if self.reasoning_effort:
                    kwargs["reasoning"] = {"effort": self.reasoning_effort}
                if self.extra_body:
                    kwargs["extra_body"] = self.extra_body
                r = self.client.responses.create(**kwargs)
            else:
                kwargs = {"model": self.model, "messages": wire}
                if tools:
                    kwargs["tools"] = tools
                if self.reasoning_effort:
                    kwargs["reasoning_effort"] = self.reasoning_effort
                if self.extra_body:
                    kwargs["extra_body"] = self.extra_body
                r = self.client.chat.completions.create(**kwargs)
        except Exception as e:  # noqa: BLE001
            raise _classify(e) from e
        ms = int((time.monotonic() - t0) * 1000)
        return (parse_responses_output(r) if self.api == "responses" else parse_response(r)), ms


class LLMPlugin(Plugin):
    """Provides the ``llm`` service."""
    name = "llm"
    options = {
        "provider": ("openai", "openai | deepseek | dashscope | openrouter; any other OpenAI-compatible server: "
                               "openai + base_url"),
        "model": (None, "model name (required)"),
        "base_url": (None, "endpoint URL; for provider openai defaults to $OPENAI_BASE_URL, then the official API"),
        "api_key": (None, "API key (prefer the environment variable)"),
        "api_key_env": (None, "name of the environment variable holding the key (default per provider, "
                              "e.g. OPENAI_API_KEY)"),
        "api": ("auto", "chat | responses | auto (responses for gpt-6* and gpt-5.6*, chat otherwise)"),
        "reasoning_effort": (None, "reasoning effort passed to the API (auto mode uses medium with responses)"),
        "timeout_s": (300, "request timeout in seconds"),
        "extra_body": ({}, "extra JSON fields sent with every request"),
        "max_images": (0, "most images sent per request, newest first (0: no limit; vLLM's --limit-mm-per-prompt)"),
    }

    def setup(self, ctx):
        c = self.settings(ctx)
        if not c["model"]:
            raise ValueError("llm plugin: no model configured")
        ctx.provide("llm", OpenAIChat(model=c["model"], provider=c["provider"], base_url=c["base_url"],
                                      api_key=c["api_key"], api_key_env=c["api_key_env"], timeout_s=c["timeout_s"],
                                      base_dir=c["run_dir"], extra_body=dict(c["extra_body"] or {}), api=c["api"],
                                      reasoning_effort=c["reasoning_effort"], lang=c.get("lang", "en"),
                                      max_images=c["max_images"]))
