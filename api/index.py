# Vercel entry point: serves the FastAPI app from backend/ at /api/*
import os
import sys
from urllib.parse import parse_qsl, quote, urlencode

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from main import app  # noqa: E402,F401


class RealPath:
    """Vercel may hand over the rewritten address (/api/index) instead of the one the visitor asked for.
    vercel.json passes the asked one along as ?__p=, and this puts it back."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and b"__p=" in scope.get("query_string", b""):
            pairs = parse_qsl(scope["query_string"].decode("latin-1"), keep_blank_values=True)
            asked = next((v for k, v in pairs if k == "__p"), "")
            scope = dict(scope, query_string=urlencode([(k, v) for k, v in pairs if k != "__p"]).encode())
            if scope["path"].rstrip("/") == "/api/index":
                scope["path"] = "/api/" + asked.lstrip("/")
                scope["raw_path"] = quote(scope["path"]).encode()
        await self.inner(scope, receive, send)


app.add_middleware(RealPath)
