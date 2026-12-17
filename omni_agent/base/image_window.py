"""Image window plugin: keep only the most recent images in the history sent to the model; older ones are
replaced by a one-line note (on ``request.before``). The log is untouched and the files remain viewable."""
from ..i18n import Text
from ..kernel.kernel import Plugin

T = Text({
    "en": {"dropped": "[Earlier viewed image {path} omitted from history; view it again with view_image if needed]"},
    "zh": {"dropped": "[较早查看过的图片 {path} 已从历史中省略；需要时可以再用 view_image 查看]"},
})


class ImageWindowPlugin(Plugin):
    name = "image_window"
    options = {"keep_last": (3, "number of most recent images kept in the history")}

    def setup(self, ctx):
        c = self.settings(ctx)
        self.lang = c.get("lang", "en")
        self.keep_last = c["keep_last"]
        ctx.on("request.before", self.trim, order=50)

    def trim(self, p):
        msgs = p["messages"]
        total = sum(1 for m in msgs if isinstance(m.get("content"), list)
                    for part in m["content"] if part.get("type") == "image_path")
        if total <= self.keep_last:
            return None
        to_drop = total - self.keep_last
        out = []
        for m in msgs:
            c = m.get("content")
            if to_drop and isinstance(c, list) and any(x.get("type") == "image_path" for x in c):
                parts = []
                for x in c:
                    if x.get("type") == "image_path" and to_drop:
                        to_drop -= 1
                        parts.append({"type": "text", "text": T(self.lang, "dropped", path=x["path"])})
                    else:
                        parts.append(x)
                m = {**m, "content": parts}
            out.append(m)
        return {"messages": out}
