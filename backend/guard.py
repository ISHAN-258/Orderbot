"""Request limits per visitor, and one JSON log line per request.

Counts live in this process only. That is enough to stop a script from using up the free AI
quota on a small site; several busy servers would need one shared store (Redis) instead.
"""
from __future__ import annotations

import json
import os
import sys
import time

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

WINDOW = 60.0


def _ip(request: Request) -> str:
    # Vercel writes these headers itself; anywhere else a visitor could fake them.
    if os.environ.get("VERCEL"):
        found = request.headers.get("x-real-ip") or request.headers.get("x-forwarded-for", "").split(",")[0]
        if found:
            return found.strip()
    return request.client.host if request.client else "?"


def add_guard(app: FastAPI, per_path: dict[str, int], everything: int) -> None:
    """per_path: POST/PATCH (or GET when nothing is written) hits a minute for one path."""
    hits: dict[tuple[str, str], list[float]] = {}

    def over(ip: str, name: str, most: int) -> bool:
        now = time.monotonic()
        recent = [t for t in hits.get((ip, name), []) if now - t < WINDOW]
        if len(recent) < most:
            recent.append(now)
            blocked = False
        else:
            blocked = True
        hits[(ip, name)] = recent
        if len(hits) > 5000:
            for key in [k for k, v in hits.items() if not v or now - v[-1] > WINDOW]:
                del hits[key]
        return blocked

    @app.middleware("http")
    async def guard(request: Request, call_next):
        path = request.url.path
        if not path.startswith("/api/"):
            return await call_next(request)
        start, ip, status = time.monotonic(), _ip(request), 500
        most = per_path.get(path)
        if most and request.method == "GET" and path != "/api/suggest":
            most = None
        try:
            if over(ip, "all", everything) or (most and over(ip, path, most)):
                status = 429
                return JSONResponse({"detail": "Too many requests. Please wait a minute and try again."},
                                    status_code=429, headers={"Retry-After": "60"})
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            if os.environ.get("VERCEL"):  # path, status and time only: no text, names or emails
                route = request.scope.get("route")
                print(json.dumps({"level": "error" if status >= 500 else "info", "msg": "request",
                                  "method": request.method, "path": getattr(route, "path", path),
                                  "status": status, "ms": round((time.monotonic() - start) * 1000)}),
                      file=sys.stdout, flush=True)
