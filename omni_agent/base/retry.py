"""Retry plugin: on ``request.error``, retry retryable errors (rate limit, 5xx, timeout, network) with
exponential back-off ``base_s * 2**attempt``; anything else aborts the turn as an infrastructure failure."""
from ..kernel.kernel import Plugin


class RetryPlugin(Plugin):
    name = "retry"
    options = {
        "max_retries": (3, "retries per request"),
        "base_s": (2.0, "first back-off in seconds (doubles on each retry)"),
    }

    def setup(self, ctx):
        c = self.settings(ctx)
        self.max_retries, self.base_s = c["max_retries"], c["base_s"]
        ctx.on("request.error", self.decide)

    def decide(self, p):
        e = p["error"]
        if getattr(e, "retryable", False) and p["attempt"] < self.max_retries:
            return {"action": "retry", "wait_s": self.base_s * (2 ** p["attempt"])}
        return None
